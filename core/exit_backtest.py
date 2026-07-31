"""
検証済みエントリーシグナル(押し目買い・モメンタム継続系)が発生した後、
実際にどの利確・損切りルール(exitルール)が最も効率的かをトレードシミュレーションで比較する。

core/signal_backtest.py はこれまで「シグナル発生からN営業日後の株価」という
固定期間保有を前提に勝率を検証してきたが、実運用では可変期間のexitルールを使う。
generate_report.pyの現行ロジック(ATR×1損切り/ATR×1.5利確)を含め、複数のexitルールを
同一のエントリーシグナル群に対して直接比較する。

比較するexitルール:
  - atr_fixed    : generate_report.py現行ロジック。ATR×1下で損切り、ATR×1.5上で利確。
  - trailing_atr : 保有中の最高値からATR×1下回ったら決済(利益を伸ばす方向)。
  - ma_dead_cross: 5日線が25日線を下回ったら決済(トレンド終了サイン)。
  - time_limit   : 比較用ベースライン。20営業日(約1ヶ月)で機械的に決済。

いずれも最大60営業日(3ヶ月)で強制決済する。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import yfinance as yf

from core.signal_backtest import _compute_technical_flags

DATA_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data_cache")
EXIT_STATS_PATH = os.path.join(DATA_CACHE_DIR, "exit_backtest_stats.json")

MAX_HOLDING_DAYS = 250  # 約1年。25日線/75日線デッドクロス(ma25_75_dead_cross)が
# 育つ余地を確保するため、以前の60営業日(3ヶ月)上限から延長した。
EXIT_RULES = ["atr_fixed", "trailing_atr", "ma_dead_cross", "ma25_75_dead_cross", "time_limit_20d"]

# core/signal_backtest.py と同じ想定(往復0.25%: 手数料+スプレッド+スリッページの概算)。
# exitルールごとの実現リターンにも同様に効いてくるため、ここでも同じ値を使う。
ROUND_TRIP_COST_PCT = 0.25

# 検証対象のエントリーシグナル(いずれもバックテスト済みで現在generate_report.pyが実際に発火させているもの)
ENTRY_SIGNALS = [
    "押し目買い(日経7万シナリオ)",
    "モメンタム継続(材料出尽くしでも上昇)",
    "モメンタム継続(25日線上方乖離)",
    "モメンタム継続(高値圏陽線基調)",
    "モメンタム継続(過熱+高値圏陽線基調)",
]


def _compute_atr(hist: pd.DataFrame, period: int = 14) -> pd.Series:
    high = hist["High"].squeeze()
    low = hist["Low"].squeeze()
    close = hist["Close"].squeeze()
    prev_close = close.shift(1)
    tr = pd.concat([high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def _simulate_trade(close: pd.Series, ma5: pd.Series, ma25: pd.Series, atr: pd.Series,
                     entry_idx: int, exit_rule: str, ma75: Optional[pd.Series] = None) -> Optional[Dict]:
    entry_price = close.iloc[entry_idx]
    entry_atr = atr.iloc[entry_idx]
    if pd.isna(entry_price) or entry_price == 0:
        return None
    if exit_rule in ("atr_fixed", "trailing_atr") and (pd.isna(entry_atr) or entry_atr <= 0):
        return None
    if exit_rule == "ma25_75_dead_cross" and (ma75 is None or pd.isna(ma75.iloc[entry_idx])):
        return None

    stop = entry_price - entry_atr * 1.0 if not pd.isna(entry_atr) else None
    target = entry_price + entry_atr * 1.5 if not pd.isna(entry_atr) else None
    highest_close = entry_price

    for offset in range(1, MAX_HOLDING_DAYS + 1):
        idx = entry_idx + offset
        if idx >= len(close):
            break
        price = close.iloc[idx]
        if pd.isna(price):
            continue
        highest_close = max(highest_close, price)

        if exit_rule == "atr_fixed":
            if price <= stop:
                return {"return_pct": (stop - entry_price) / entry_price * 100, "days_held": offset, "reason": "stop"}
            if price >= target:
                return {"return_pct": (target - entry_price) / entry_price * 100, "days_held": offset, "reason": "target"}
        elif exit_rule == "trailing_atr":
            trail_stop = highest_close - entry_atr * 1.0
            if price <= trail_stop:
                return {"return_pct": (price - entry_price) / entry_price * 100, "days_held": offset, "reason": "trailing_stop"}
        elif exit_rule == "ma_dead_cross":
            m5, m25 = ma5.iloc[idx], ma25.iloc[idx]
            if not pd.isna(m5) and not pd.isna(m25) and m5 < m25:
                return {"return_pct": (price - entry_price) / entry_price * 100, "days_held": offset, "reason": "ma_dead_cross"}
        elif exit_rule == "ma25_75_dead_cross":
            # 中期トレンド追随: 5日/25日より反応を鈍くし、25日線が75日線を下回るまで
            # (=中期上昇トレンド自体が終わるまで)引っ張る長期保有版。
            if ma75 is None:
                return None
            m25, m75 = ma25.iloc[idx], ma75.iloc[idx]
            if not pd.isna(m25) and not pd.isna(m75) and m25 < m75:
                return {"return_pct": (price - entry_price) / entry_price * 100, "days_held": offset, "reason": "ma25_75_dead_cross"}
        elif exit_rule == "time_limit_20d":
            if offset >= 20:
                return {"return_pct": (price - entry_price) / entry_price * 100, "days_held": offset, "reason": "time_limit_20d"}

    # 上限日数(60営業日)まで到達したら最終日の価格で強制決済
    final_idx = min(entry_idx + MAX_HOLDING_DAYS, len(close) - 1)
    final_price = close.iloc[final_idx]
    if pd.isna(final_price):
        return None
    return {"return_pct": (final_price - entry_price) / entry_price * 100,
            "days_held": final_idx - entry_idx, "reason": "max_holding_limit"}


def backtest_ticker_exits(ticker: str, period: str = "3y") -> pd.DataFrame:
    """1銘柄について、対象エントリーシグナルの発生日ごとに全exitルールをシミュレーションする。"""
    hist = yf.download(ticker, period=period, progress=False)
    if hist.empty or len(hist) < 80:
        return pd.DataFrame()

    flags = _compute_technical_flags(hist)
    close = flags["close"]
    ma5 = close.rolling(5).mean()
    ma25 = close.rolling(25).mean()
    ma75 = close.rolling(75).mean()
    atr = _compute_atr(hist)

    # 押し目買いはflags["signal"]、モメンタム継続系はflags["momentum_signal"]に入っている
    entry_days = []
    for day in flags.index[flags["signal"] == "押し目買い(日経7万シナリオ)"]:
        entry_days.append((day, "押し目買い(日経7万シナリオ)"))
    for name in ENTRY_SIGNALS:
        if name == "押し目買い(日経7万シナリオ)":
            continue
        for day in flags.index[flags["momentum_signal"] == name]:
            entry_days.append((day, name))

    rows = []
    for day, signal_name in entry_days:
        entry_idx = flags.index.get_loc(day)
        for exit_rule in EXIT_RULES:
            result = _simulate_trade(close, ma5, ma25, atr, entry_idx, exit_rule, ma75=ma75)
            if result is None:
                continue
            rows.append({
                "date": day, "ticker": ticker, "signal": signal_name, "exit_rule": exit_rule,
                "return_pct": result["return_pct"], "days_held": result["days_held"], "reason": result["reason"],
            })

    return pd.DataFrame(rows)


def run_exit_backtest_over_universe(tickers: List[Tuple[str, str]], period: str = "3y", verbose: bool = True) -> pd.DataFrame:
    all_events = []
    for i, (code, name) in enumerate(tickers, 1):
        if verbose:
            print(f"[{i}/{len(tickers)}] exitバックテスト中: {code} {name}", flush=True)
        try:
            ev = backtest_ticker_exits(code, period=period)
            if not ev.empty:
                all_events.append(ev)
        except Exception as e:
            if verbose:
                print(f"  -> スキップ({e})", flush=True)

    if not all_events:
        return pd.DataFrame()
    return pd.concat(all_events, ignore_index=True)


def aggregate_exit_stats(events: pd.DataFrame) -> Dict[str, Dict]:
    """(シグナル, exitルール)ごとに勝率・平均リターン・プロフィットファクター・平均保有日数を集計する。"""
    stats: Dict[str, Dict] = {}
    if events.empty:
        return stats

    for (signal_name, exit_rule), group in events.groupby(["signal", "exit_rule"]):
        returns = group["return_pct"]
        wins = returns[returns > 0]
        losses = returns[returns <= 0]
        gross_profit = wins.sum()
        gross_loss = abs(losses.sum())
        profit_factor = (gross_profit / gross_loss) if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)

        # 往復コスト控除後(net)。1トレードごとに一律コストを引いてから勝敗・PFを再計算する。
        net_returns = returns - ROUND_TRIP_COST_PCT
        net_wins = net_returns[net_returns > 0]
        net_losses = net_returns[net_returns <= 0]
        net_gross_profit = net_wins.sum()
        net_gross_loss = abs(net_losses.sum())
        net_profit_factor = (net_gross_profit / net_gross_loss) if net_gross_loss > 0 else (999.0 if net_gross_profit > 0 else 0.0)

        stats.setdefault(signal_name, {})[exit_rule] = {
            "n": int(len(group)),
            "win_rate_pct": round(float((returns > 0).mean() * 100), 1),
            "avg_return_pct": round(float(returns.mean()), 2),
            "profit_factor": round(float(profit_factor), 2),
            "avg_days_held": round(float(group["days_held"].mean()), 1),
            "expectancy_pct": round(float(returns.mean()), 2),  # 1トレードあたりの期待リターン(%)
            "win_rate_pct_net": round(float((net_returns > 0).mean() * 100), 1),
            "avg_return_pct_net": round(float(net_returns.mean()), 2),
            "profit_factor_net": round(float(net_profit_factor), 2),
        }

    return stats


def save_exit_stats(stats: Dict[str, Dict], sample_tickers: int) -> None:
    os.makedirs(DATA_CACHE_DIR, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "sample_tickers": sample_tickers,
        "exit_rules": EXIT_RULES,
        "max_holding_days": MAX_HOLDING_DAYS,
        "stats": stats,
    }
    with open(EXIT_STATS_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def load_exit_stats() -> Optional[Dict]:
    if not os.path.exists(EXIT_STATS_PATH):
        return None
    try:
        with open(EXIT_STATS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


# シグナル別の推奨exitルール(150銘柄×3年のバックテストで最もプロフィットファクターが良かったもの)。
# 押し目買いは移動平均デッドクロス系だと即決済されすぎて機能しなかったため20営業日固定を採用。
# モメンタム継続系4種は、2026-08-01の再検証で25日線/75日線デッドクロス(中期トレンドが
# 終わるまで保有)が5日/25日デッドクロスを大きく上回ることが判明した
# (例: 25日線上方乖離のコスト後PFが1.62→3.57、平均リターンが+1.87%→+8.35%に改善、
# 平均保有日数は24日→68日に伸びる)。「頻繁に手仕舞わず、中期トレンドが続く限り持ち続ける」
# 方が短期の5日/25日クロスより明確に優位。
RECOMMENDED_EXIT_RULE = {
    "押し目買い(日経7万シナリオ)": "time_limit_20d",
    "モメンタム継続(材料出尽くしでも上昇)": "ma25_75_dead_cross",
    "モメンタム継続(25日線上方乖離)": "ma25_75_dead_cross",
    "モメンタム継続(高値圏陽線基調)": "ma25_75_dead_cross",
    "モメンタム継続(過熱+高値圏陽線基調)": "ma25_75_dead_cross",
}

EXIT_RULE_LABELS = {
    "atr_fixed": "ATR固定(損切りATR×1/利確ATR×1.5)",
    "trailing_atr": "トレーリングATR(最高値からATR×1下で決済)",
    "ma_dead_cross": "5日線が25日線を下回ったら手仕舞い",
    "ma25_75_dead_cross": "25日線が75日線を下回るまで保有(長期トレンドフォロー)",
    "time_limit_20d": "20営業日経過で機械的に決済",
}


def recommend_exit_text(extreme_signal: str, market_downtrend_regime: Optional[bool] = None) -> str:
    """
    【極致的シグナル】に対する推奨exitルールを、バックテスト実績付きの日本語文字列で返す。
    未検証(バックテスト未実施 or 対象外シグナル)の場合はその旨を明記する。

    押し目買いのみ、run_regime_backtest.pyでの検証(2024年8月急落期間)によりexitルールの
    優劣がレジームで逆転することが確認されているため、market_downtrend_regime に応じて
    ATR固定(急落期間PF4.09)と20営業日固定(通常期間PF1.96)を切り替える。
    """
    if extreme_signal == "押し目買い(日経7万シナリオ)" and market_downtrend_regime is True:
        rule = "atr_fixed"
    else:
        rule = RECOMMENDED_EXIT_RULE.get(extreme_signal)
    if not rule:
        return "未検証(ATR×1損切りを目安に)"

    stats = load_exit_stats()
    if not stats:
        return f"{EXIT_RULE_LABELS.get(rule, rule)} [exitバックテスト未実施]"

    entry = stats.get("stats", {}).get(extreme_signal, {}).get(rule)
    if not entry:
        return f"{EXIT_RULE_LABELS.get(rule, rule)} [exitバックテスト未実施]"

    net_part = ""
    if "profit_factor_net" in entry:
        net_part = f"・コスト後PF{entry['profit_factor_net']}・コスト後平均{entry['avg_return_pct_net']:+.2f}%"
    return (
        f"{EXIT_RULE_LABELS.get(rule, rule)} "
        f"[検証:勝率{entry['win_rate_pct']}%・平均{entry['avg_return_pct']:+.2f}%・"
        f"PF{entry['profit_factor']}・平均保有{entry['avg_days_held']}営業日{net_part}]"
    )
