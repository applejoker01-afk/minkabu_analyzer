"""
ポートフォリオ単位のバックテスト。

core/signal_backtest.py・core/exit_backtest.py はいずれも「1シグナル単体を1回だけ
売買したら勝率・平均リターンはどうなるか」を検証するものだった。しかし実際の運用は
複数銘柄を同時に保有するポートフォリオなので、以下は単体の勝率だけでは分からない:

  - 同じタイミングで買いシグナルが集中し、資金が足りず入れなかった機会がどれだけあるか
  - 資産全体で見た時の最大ドローダウン(単体では良くても集中すると大きく下がることがある)
  - シャープレシオ(リターンの割にどれだけブレたか)
  - 日経平均・TOPIXへの単純な買い持ちと比べて実際に優位性があるか

このモジュールは、core/exit_backtest.py の ENTRY_SIGNALS・RECOMMENDED_EXIT_RULE・
ROUND_TRIP_COST_PCT をそのまま使い、複数銘柄のシグナルをプールして時系列順に
「資金が空いていれば入る、空いていなければ見送る」という単純な資金管理ルールで
ポートフォリオの資産推移を再現する。

簡略化している点(結果を見る際に踏まえること):
  - ポジションサイズは均等割り(建玉数上限で単純に資金を等分)。複利は掛けない
    (決済のたびに元の均等額に戻す、いわゆる固定額再投資)。
  - 日次の時価評価はせず、決済が発生したタイミングでのみ資産を更新する
    (完全な日次マーク・トゥ・マーケットではない、実現ベースの資産曲線)。
  - 建玉上限に空きがない場合、そのシグナルは「見送り」として記録するだけで
    キューに積んで後で拾うことはしない。
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import yfinance as yf

from core.signal_backtest import _compute_technical_flags
from core.exit_backtest import (
    ENTRY_SIGNALS,
    RECOMMENDED_EXIT_RULE,
    ROUND_TRIP_COST_PCT,
    MAX_HOLDING_DAYS,
    _compute_atr,
    _simulate_trade,
)

DATA_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data_cache")


@dataclass
class Trade:
    ticker: str
    signal: str
    entry_date: pd.Timestamp
    exit_date: pd.Timestamp
    return_pct_net: float  # コスト控除後の実現リターン(%)
    days_held: int
    priority: float = 0.0  # シグナル種別のバックテスト実績(コスト後PF)。枠競合時の優先順位付けに使う。


def _load_signal_priority() -> Dict[str, float]:
    """
    シグナル種別ごとの優先度(推奨exitルールでのコスト後プロフィットファクター)を返す。
    枠が競合した時、実績の良いシグナル種別を優先して枠に入れるために使う
    (以前は日付順=早いもの勝ちで、複合スコアや実績を全く見ていなかった)。
    バックテスト統計が無い場合は全シグナル優先度0(横並び=従来通り日付順)。
    """
    from core.exit_backtest import load_exit_stats
    stats = load_exit_stats()
    if not stats:
        return {}
    priorities: Dict[str, float] = {}
    for signal_name, rule in RECOMMENDED_EXIT_RULE.items():
        entry = stats.get("stats", {}).get(signal_name, {}).get(rule)
        if entry and "profit_factor_net" in entry:
            priorities[signal_name] = entry["profit_factor_net"]
    return priorities


def collect_trades_for_ticker(ticker: str, period: str = "3y", signal_priority: Optional[Dict[str, float]] = None) -> List[Trade]:
    """1銘柄分の、ENTRY_SIGNALS各シグナル×推奨exitルールでの実現トレード一覧を作る。"""
    hist = yf.download(ticker, period=period, progress=False)
    if hist.empty or len(hist) < 80:
        return []

    signal_priority = signal_priority or {}
    flags = _compute_technical_flags(hist)
    close = flags["close"]
    ma5 = close.rolling(5).mean()
    ma25 = close.rolling(25).mean()
    ma75 = close.rolling(75).mean()
    atr = _compute_atr(hist)

    entry_days: List[Tuple[pd.Timestamp, str]] = []
    for day in flags.index[flags["signal"] == "押し目買い(日経7万シナリオ)"]:
        entry_days.append((day, "押し目買い(日経7万シナリオ)"))
    for name in ENTRY_SIGNALS:
        if name == "押し目買い(日経7万シナリオ)":
            continue
        for day in flags.index[flags["momentum_signal"] == name]:
            entry_days.append((day, name))

    trades: List[Trade] = []
    for day, signal_name in entry_days:
        exit_rule = RECOMMENDED_EXIT_RULE.get(signal_name)
        if not exit_rule:
            continue
        entry_idx = flags.index.get_loc(day)
        result = _simulate_trade(close, ma5, ma25, atr, entry_idx, exit_rule, ma75=ma75)
        if result is None:
            continue
        exit_idx = min(entry_idx + result["days_held"], len(close) - 1)
        trades.append(Trade(
            ticker=ticker,
            signal=signal_name,
            entry_date=day,
            exit_date=close.index[exit_idx],
            return_pct_net=result["return_pct"] - ROUND_TRIP_COST_PCT,
            days_held=result["days_held"],
            priority=signal_priority.get(signal_name, 0.0),
        ))

    return trades


def collect_trades_over_universe(tickers: List[Tuple[str, str]], period: str = "3y", verbose: bool = True) -> List[Trade]:
    signal_priority = _load_signal_priority()
    all_trades: List[Trade] = []
    for i, (code, name) in enumerate(tickers, 1):
        if verbose:
            print(f"[{i}/{len(tickers)}] トレード収集中: {code} {name}", flush=True)
        try:
            trades = collect_trades_for_ticker(code, period=period, signal_priority=signal_priority)
            all_trades.extend(trades)
        except Exception as e:
            if verbose:
                print(f"  -> スキップ({e})", flush=True)
    return all_trades


@dataclass
class PortfolioResult:
    initial_capital: float
    final_capital: float
    total_return_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float
    n_trades_executed: int
    n_trades_skipped: int
    win_rate_pct: float
    equity_curve: List[Tuple[pd.Timestamp, float]] = field(default_factory=list)
    benchmark_return_pct: Optional[float] = None


def simulate_portfolio(
    trades: List[Trade],
    initial_capital: float = 1_000_000.0,
    max_concurrent_positions: int = 10,
    idle_cash_benchmark: Optional[pd.Series] = None,
    prioritize_by_score: bool = False,
) -> PortfolioResult:
    """
    シグナルを時系列順に処理し、「建玉上限に空きがあれば入る」という単純な資金管理ルールで
    ポートフォリオの資産推移を再現する。

    idle_cash_benchmark: 日次終値シリーズを渡すと、ポジションに入っていない待機中の現金を
        「その間ベンチマークを保有していた」とみなして評価する(フェアな比較用)。
        Noneなら待機中の現金は0%のまま(従来通り)。
    prioritize_by_score: Trueにすると、同日に複数シグナルが枠を競合した際、
        Trade.priority(シグナル種別のバックテスト実績)が高い方を優先して枠に入れる。
        Falseなら従来通りリストに現れた順(実質ランダム/日付順)。
    """
    if not trades:
        return PortfolioResult(initial_capital, initial_capital, 0.0, 0.0, 0.0, 0, 0, 0.0, [])

    position_size = initial_capital / max_concurrent_positions

    cash = initial_capital
    committed = 0.0  # 現在建玉に入っている元本の合計
    first_date = min(t.entry_date for t in trades)
    equity_curve: List[Tuple[pd.Timestamp, float]] = [(first_date, initial_capital)]
    trade_returns: List[float] = []
    executed = 0
    skipped = 0
    last_date = first_date

    # 全イベント(open/close)を日付順に処理。同日はcloseを先に処理して空きを作り、
    # openはprioritize_by_score有効時のみpriority降順(高実績シグナル優先)で並べる。
    all_events = []
    for idx, t in enumerate(trades):
        open_key = -t.priority if prioritize_by_score else 0.0
        all_events.append((t.entry_date, 1, open_key, idx, "open"))
        all_events.append((t.exit_date, 0, 0.0, idx, "close"))
    all_events.sort(key=lambda e: (e[0], e[1], e[2]))

    open_set: Dict[int, Trade] = {}

    for date, _, _, idx, kind in all_events:
        t = trades[idx]

        # 待機中の現金をベンチマーク保有とみなして、前回イベント日からこの日までの
        # ベンチマーク騰落率ぶん伸ばす(建玉に入っている分=committedは対象外)。
        if idle_cash_benchmark is not None and date != last_date:
            prev_px = idle_cash_benchmark.asof(last_date)
            curr_px = idle_cash_benchmark.asof(date)
            if pd.notna(prev_px) and pd.notna(curr_px) and prev_px > 0:
                cash *= float(curr_px / prev_px)
            last_date = date

        if kind == "close":
            if idx in open_set:
                pnl = position_size * (t.return_pct_net / 100.0)
                cash += position_size + pnl
                committed -= position_size
                trade_returns.append(t.return_pct_net)
                del open_set[idx]
                equity_curve.append((date, cash + committed))
        else:  # open
            if len(open_set) < max_concurrent_positions and cash >= position_size:
                cash -= position_size
                committed += position_size
                open_set[idx] = t
                executed += 1
            else:
                skipped += 1

    final_capital = cash + committed
    total_return_pct = (final_capital - initial_capital) / initial_capital * 100

    # 最大ドローダウン(実現ベースの資産曲線のピークから谷)
    equity_values = [v for _, v in equity_curve]
    peak = equity_values[0]
    max_dd = 0.0
    for v in equity_values:
        peak = max(peak, v)
        dd = (peak - v) / peak * 100 if peak > 0 else 0.0
        max_dd = max(max_dd, dd)

    # シャープレシオ(簡易版): 個別トレードのリターン分布の平均/標準偏差を年率換算せず、
    # そのまま「リターンの安定度」の目安として使う(無リスク金利は0と仮定)。
    if len(trade_returns) >= 2:
        arr = np.array(trade_returns)
        sharpe = float(arr.mean() / arr.std()) if arr.std() > 0 else 0.0
    else:
        sharpe = 0.0

    win_rate = float(np.mean([r > 0 for r in trade_returns]) * 100) if trade_returns else 0.0

    return PortfolioResult(
        initial_capital=initial_capital,
        final_capital=round(final_capital, 0),
        total_return_pct=round(total_return_pct, 2),
        max_drawdown_pct=round(max_dd, 2),
        sharpe_ratio=round(sharpe, 3),
        n_trades_executed=executed,
        n_trades_skipped=skipped,
        win_rate_pct=round(win_rate, 1),
        equity_curve=equity_curve,
    )


def get_benchmark_series(period: str = "3y", ticker: str = "1306.T") -> Optional[pd.Series]:
    """ベンチマーク(既定: TOPIX連動ETF)の日次終値シリーズ。idle_cash_benchmark用。"""
    hist = yf.download(ticker, period=period, progress=False)
    if hist.empty:
        return None
    close = hist["Close"].squeeze().dropna()
    return close if len(close) >= 2 else None


def compute_benchmark_return(period: str = "3y", ticker: str = "1306.T") -> Optional[float]:
    """比較用ベンチマーク(既定: TOPIX連動ETF)の同期間バイ&ホールドリターン(%)。"""
    hist = yf.download(ticker, period=period, progress=False)
    if hist.empty:
        return None
    close = hist["Close"].squeeze().dropna()
    if len(close) < 2:
        return None
    return round(float((close.iloc[-1] - close.iloc[0]) / close.iloc[0] * 100), 2)
