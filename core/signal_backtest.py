"""
generate_report.py の【極致的シグナル】のうち、ROE/PBR(ファンダメンタル、Yahoo
スクレイピング時点のスナップショットしか手に入らず時系列で遡れない)に依存しない
「テクニカル判定のみで構成されるシグナル」について、過去の株価データを使って
「シグナル発生後N営業日でどれだけ勝てたか」を検証するモジュール。

対象シグナル(いずれもgenerate_report.pyの判定ロジックを時系列に一般化したもの):
  - 決算前利益確定(材料出尽くし警戒)  : 短期急騰(10日騰落がボラの2倍超) + 25日線乖離3%超
  - 強い利益確定シグナル(過熱+上値重い) : 25日線乖離3%超 + 高値圏(直近3ヶ月上位30%)での上影線
  - 利益確定目安(過熱警戒)            : 25日線乖離3%超 単独
  - 短期ショート(上値警戒)            : 高値圏での上影線 単独
  - 押し目買い(日経7万シナリオ)       : 安値圏(直近3ヶ月下位30%)での下影線
  - 大口介入(買い)                   : 出来高急増(直近5日平均の2倍超) + 下影線

ROE/PBRに依存する「極致的 強気買い」「極致的 売り警戒」「バリュエーション警戒」
「ファンダメンタルズ良好」は、Yahoo財務データの時系列が取得できないため検証対象外
(is_fundamental_dependent=Trueとしてマークし、レポート上は「未検証」扱いにする)。

勝敗の定義: 「利益確定/ショート/売り警戒」系(弱気シグナル)はN営業日後の株価が
シグナル発生時点より下落していれば勝ち。「押し目買い/大口介入」系(強気シグナル)は
逆に上昇していれば勝ち。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
import yfinance as yf

DATA_CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data_cache")
STATS_PATH = os.path.join(DATA_CACHE_DIR, "signal_backtest_stats.json")

HORIZONS = (5, 10, 20, 40, 60)  # 検証する保有営業日数
# 目安: 5営業日=スイング(~1週間) / 10・20営業日=中期(2週間~1ヶ月) / 40・60営業日=長期(2~3ヶ月)
HORIZON_LABELS = {5: "スイング(1週間)", 10: "中期(2週間)", 20: "中期(1ヶ月)", 40: "長期(2ヶ月)", 60: "長期(3ヶ月)"}

# 往復取引コストの想定(%)。主要ネット証券の手数料(片道0.055〜0.1%程度)に加え、
# スプレッド・スリッページの影響も含めた保守的な概算として往復0.25%とする。
# これを引かないと「勝率56%・平均+2%」のような見かけ上のエッジが、
# 実際に売買した場合も残るのか判断できない。
ROUND_TRIP_COST_PCT = 0.25

# シグナル名 -> 弱気(下落を当てれば勝ち)かどうか
SIGNAL_DIRECTION = {
    "決算前利益確定(材料出尽くし警戒)": "bearish",
    "強い利益確定シグナル(過熱+上値重い)": "bearish",
    "利益確定目安(過熱警戒)": "bearish",
    "短期ショート(上値警戒)": "bearish",
    "押し目買い(日経7万シナリオ)": "bullish",
    "大口介入(買い)": "bullish",
    # 「過熱=売り」の反対仮説(モメンタム継続=買い)の検証用。同じ技術パターンを買い方向として評価する。
    "モメンタム継続(材料出尽くしでも上昇)": "bullish",
    "モメンタム継続(過熱+高値圏陽線基調)": "bullish",
    "モメンタム継続(25日線上方乖離)": "bullish",
    "モメンタム継続(高値圏陽線基調)": "bullish",
}

# ファンダメンタル依存でバックテスト対象外のシグナル(レポート上「未検証」と明記する用)
FUNDAMENTAL_DEPENDENT_SIGNALS = {
    "極致的 強気買い",
    "極致的 売り警戒",
    "バリュエーション警戒",
    "ファンダメンタルズ良好",
    "決算PEAD狙い(大口介入)",  # 大口介入の技術的トリガーは検証対象だが、月ゲートの複合条件版は対象外
}


def _compute_technical_flags(hist: pd.DataFrame) -> pd.DataFrame:
    """generate_report.pyの技術シグナル判定を全営業日について再現する(ベクトル化版)。"""
    # yfinanceのバージョンによっては単一銘柄でも列がMultiIndexになることがあるためsqueezeする
    high = hist["High"].squeeze()
    low = hist["Low"].squeeze()
    close = hist["Close"].squeeze()
    open_p = hist["Open"].squeeze()
    volume = hist["Volume"].squeeze()

    body_size = (close - open_p).abs()
    lower_shadow = pd.concat([close, open_p], axis=1).min(axis=1) - low
    upper_shadow = high - pd.concat([close, open_p], axis=1).max(axis=1)
    is_lower_shadow = (lower_shadow > body_size * 2) & (lower_shadow > 0)
    is_upper_shadow = (upper_shadow > body_size * 2) & (upper_shadow > 0)

    avg_vol_5d = volume.shift(1).rolling(5).mean()
    vol_surge = (volume > avg_vol_5d * 2.0) & (avg_vol_5d > 0)

    period_high = high.rolling(63, min_periods=20).max()  # 3ヶ月 ≒ 63営業日
    period_low = low.rolling(63, min_periods=20).min()
    price_range = period_high - period_low
    position_pct = (close - period_low) / price_range.replace(0, np.nan)
    is_high_zone = position_pct >= 0.7
    is_low_zone = position_pct <= 0.3

    ma5 = close.rolling(5).mean()
    ma25 = close.rolling(25).mean()
    ma25_dev = (close - ma25) / ma25 * 100
    ma75 = close.rolling(75).mean()
    # トレンドレジーム判定: 25日線が75日線を上回っている(ゴールデンクロス状態) = 中期上昇トレンド中
    golden_cross_regime = (ma25 > ma75)
    ma5_25_dead = (ma5 < ma25)  # 短期線が中期線を下回っている(デッド方向)

    # RSI(14, Wilder法簡易版)とMACD(core/technical_signals.pyと同じ定義)。
    # Sho'ｓ投資情報局・田畑大学とも単一パターンではなく複数条件の一致度で判断しているため、
    # 「過熱パターン」単独ではなくRSI・MACD・短期MAの向きも合わせた確度スコアとして検証する。
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    rsi_overbought = (rsi >= 70)
    rsi_oversold = (rsi <= 30)

    ema_fast = close.ewm(span=12, adjust=False).mean()
    ema_slow = close.ewm(span=26, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    macd_signal_line = macd_line.ewm(span=9, adjust=False).mean()
    macd_dead = (macd_line < macd_signal_line)

    close_10d_ago = close.shift(10)
    return_10d = (close - close_10d_ago) / close_10d_ago * 100
    daily_pct_change = close.pct_change(fill_method=None)
    std_10d = daily_pct_change.rolling(10).std() * (10 ** 0.5) * 100
    is_return_10d_excessive = (return_10d > (2 * std_10d)) & (std_10d > 0)

    df = pd.DataFrame({
        "close": close,
        "is_lower_shadow": is_lower_shadow.fillna(False),
        "is_upper_shadow": is_upper_shadow.fillna(False),
        "vol_surge": vol_surge.fillna(False),
        "is_high_zone": is_high_zone.fillna(False),
        "is_low_zone": is_low_zone.fillna(False),
        "ma25_dev": ma25_dev,
        "is_return_10d_excessive": is_return_10d_excessive.fillna(False),
        "golden_cross_regime": golden_cross_regime.fillna(False),
        "rsi_overbought": rsi_overbought.fillna(False),
        "rsi_oversold": rsi_oversold.fillna(False),
        "macd_dead": macd_dead.fillna(False),
        "ma5_25_dead": ma5_25_dead.fillna(False),
    })

    # 個別シグナル(generate_report.pyのsignals一覧の技術版)
    df["材料出尽くし警戒"] = df["is_return_10d_excessive"] & (df["ma25_dev"] >= 3.0)
    df["利益確定目安"] = (df["ma25_dev"] >= 3.0) & ~df["材料出尽くし警戒"]
    df["短期売り仕込み"] = df["is_high_zone"] & df["is_upper_shadow"]
    df["中長期押し目買い"] = df["is_low_zone"] & df["is_lower_shadow"]
    df["大口買い集め検知"] = df["vol_surge"] & df["is_lower_shadow"]

    # 確度スコア: Sho'ｓ投資情報局の「7条件中何個点灯」と同じ発想で、単一パターンに加えて
    # RSI・MACD・短期MAの向きが何個一致しているかを0〜3点でスコア化する。
    df["bearish_confirm_score"] = (
        df["rsi_overbought"].astype(int) + df["macd_dead"].astype(int) + df["ma5_25_dead"].astype(int)
    )
    df["bullish_confirm_score"] = (
        df["rsi_oversold"].astype(int) + (~df["macd_dead"]).astype(int) + (~df["ma5_25_dead"]).astype(int)
    )

    # extreme_signal相当(generate_report.pyのelif優先順位を技術シグナルのみで再現)
    def pick(row) -> Optional[str]:
        if row["材料出尽くし警戒"]:
            return "決算前利益確定(材料出尽くし警戒)"
        if row["利益確定目安"] and row["短期売り仕込み"]:
            return "強い利益確定シグナル(過熱+上値重い)"
        if row["利益確定目安"]:
            return "利益確定目安(過熱警戒)"
        if row["短期売り仕込み"]:
            return "短期ショート(上値警戒)"
        if row["中長期押し目買い"]:
            return "押し目買い(日経7万シナリオ)"
        if row["大口買い集め検知"]:
            return "大口介入(買い)"
        return None

    df["signal"] = df.apply(pick, axis=1)

    # モメンタム継続(買い)再解釈: 「過熱=売り」ではなく「強いモメンタム=まだ上がる」という
    # 逆の仮説を直接検証するため、同じ技術パターンを反転せずそのまま「買い継続」シグナルとしても評価する。
    # 優先順位はpick()と同様(同日に複数該当する場合はより強いパターンを優先)。
    def pick_momentum(row) -> Optional[str]:
        if row["材料出尽くし警戒"]:
            return "モメンタム継続(材料出尽くしでも上昇)"
        if row["利益確定目安"] and row["短期売り仕込み"]:
            return "モメンタム継続(過熱+高値圏陽線基調)"
        if row["利益確定目安"]:
            return "モメンタム継続(25日線上方乖離)"
        if row["短期売り仕込み"]:
            return "モメンタム継続(高値圏陽線基調)"
        return None

    df["momentum_signal"] = df.apply(pick_momentum, axis=1)
    return df


def backtest_ticker(ticker: str, period: str = "3y") -> pd.DataFrame:
    """1銘柄について、シグナル発生日ごとの forward return を計算して返す。"""
    hist = yf.download(ticker, period=period, progress=False)
    if hist.empty or len(hist) < 80:
        return pd.DataFrame()

    flags = _compute_technical_flags(hist)
    close = flags["close"]

    rows = []
    signal_days = flags.index[flags["signal"].notna()]
    for day in signal_days:
        idx = flags.index.get_loc(day)
        entry_price = close.iloc[idx]
        if pd.isna(entry_price) or entry_price == 0:
            continue
        signal_name = flags["signal"].iloc[idx]
        direction = SIGNAL_DIRECTION.get(signal_name)
        confirm_score_col = "bullish_confirm_score" if direction == "bullish" else "bearish_confirm_score"
        rec = {
            "date": day, "ticker": ticker, "signal": signal_name,
            "golden_cross_regime": bool(flags["golden_cross_regime"].iloc[idx]),
            "confirm_score": int(flags[confirm_score_col].iloc[idx]),
        }
        for h in HORIZONS:
            if idx + h < len(close):
                fut = close.iloc[idx + h]
                rec[f"fwd_return_{h}d"] = float((fut - entry_price) / entry_price * 100) if not pd.isna(fut) else None
            else:
                rec[f"fwd_return_{h}d"] = None
        rows.append(rec)

    # モメンタム継続(買い)再解釈シグナルも同様にイベント化する(confirm_scoreは対象外のため付与しない)
    momentum_days = flags.index[flags["momentum_signal"].notna()]
    for day in momentum_days:
        idx = flags.index.get_loc(day)
        entry_price = close.iloc[idx]
        if pd.isna(entry_price) or entry_price == 0:
            continue
        rec = {
            "date": day, "ticker": ticker, "signal": flags["momentum_signal"].iloc[idx],
            "golden_cross_regime": bool(flags["golden_cross_regime"].iloc[idx]),
        }
        for h in HORIZONS:
            if idx + h < len(close):
                fut = close.iloc[idx + h]
                rec[f"fwd_return_{h}d"] = float((fut - entry_price) / entry_price * 100) if not pd.isna(fut) else None
            else:
                rec[f"fwd_return_{h}d"] = None
        rows.append(rec)

    return pd.DataFrame(rows)


def aggregate_stats(all_signal_events: pd.DataFrame) -> Dict[str, Dict]:
    """複数銘柄分のシグナル発生イベントをシグナル種類ごとにプールして勝率・平均リターンを集計する。"""
    stats: Dict[str, Dict] = {}
    if all_signal_events.empty:
        return stats

    def _horizon_stats(rows: pd.DataFrame, direction: str) -> Dict:
        result = {}
        for h in HORIZONS:
            col = f"fwd_return_{h}d"
            valid = rows[col].dropna()
            if valid.empty:
                continue
            wins = (valid > 0).sum() if direction == "bullish" else (valid < 0).sum()

            # 往復コスト控除後(net)の指標。方向をトレード損益の符号に揃えてからコストを引く。
            trade_return = valid if direction == "bullish" else -valid
            net_return = trade_return - ROUND_TRIP_COST_PCT
            wins_net = (net_return > 0).sum()

            result[str(h)] = {
                "n": int(len(valid)),
                "win_rate_pct": round(float(wins / len(valid) * 100), 1),
                "avg_return_pct": round(float(valid.mean()), 2),
                "win_rate_pct_net": round(float(wins_net / len(valid) * 100), 1),
                "avg_return_pct_net": round(float(net_return.mean()), 2),
            }
        return result

    for signal_name, group in all_signal_events.groupby("signal"):
        direction = SIGNAL_DIRECTION.get(signal_name)
        if direction is None:
            continue
        entry: Dict = {
            "sample_size": int(len(group)),
            "direction": direction,
            "horizons": _horizon_stats(group, direction),
        }
        # トレンドレジーム別の内訳(ゴールデンクロス中=中期上昇トレンド中 か否か)
        if "golden_cross_regime" in group.columns:
            entry["by_regime"] = {
                "golden_cross": _horizon_stats(group[group["golden_cross_regime"] == True], direction),
                "non_golden_cross": _horizon_stats(group[group["golden_cross_regime"] == False], direction),
            }
        # 確度スコア別の内訳(RSI・MACD・短期MAのうち何個が同方向で一致していたか。0〜3)
        if "confirm_score" in group.columns:
            entry["by_confirm_score"] = {
                str(score): _horizon_stats(group[group["confirm_score"] == score], direction)
                for score in range(4)
            }
        stats[signal_name] = entry

    return stats


def run_backtest_over_universe(tickers: List[Tuple[str, str]], period: str = "3y", verbose: bool = True) -> Dict[str, Dict]:
    """複数銘柄をループしてシグナルイベントを集め、集計統計を返す。"""
    all_events = []
    for i, (code, name) in enumerate(tickers, 1):
        if verbose:
            print(f"[{i}/{len(tickers)}] バックテスト中: {code} {name}", flush=True)
        try:
            ev = backtest_ticker(code, period=period)
            if not ev.empty:
                all_events.append(ev)
        except Exception as e:
            if verbose:
                print(f"  -> スキップ({e})", flush=True)

    if not all_events:
        return {}

    combined = pd.concat(all_events, ignore_index=True)
    return aggregate_stats(combined)


def save_stats(stats: Dict[str, Dict], sample_tickers: int) -> None:
    os.makedirs(DATA_CACHE_DIR, exist_ok=True)
    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "sample_tickers": sample_tickers,
        "horizons_days": list(HORIZONS),
        "stats": stats,
    }
    with open(STATS_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def load_stats() -> Optional[Dict]:
    if not os.path.exists(STATS_PATH):
        return None
    try:
        with open(STATS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def annotate_signal(extreme_signal: str, primary_horizon: int = 10) -> str:
    """
    【極致的シグナル】の文字列に、検証済み勝率があれば付記する。
    例: "利益確定目安(過熱警戒)" -> "利益確定目安(過熱警戒) [検証:10日後勝率62.0%(n=143)]"
    ファンダメンタル依存や未検証の場合は "[未検証]" を付ける。
    """
    if extreme_signal in FUNDAMENTAL_DEPENDENT_SIGNALS:
        return f"{extreme_signal} [ファンダメンタル依存・未検証]"

    stats = load_stats()
    if not stats:
        return f"{extreme_signal} [未検証]"

    entry = stats.get("stats", {}).get(extreme_signal)
    if not entry:
        return f"{extreme_signal} [未検証]"

    h = entry.get("horizons", {}).get(str(primary_horizon))
    if not h:
        return f"{extreme_signal} [未検証]"

    net_part = ""
    if "win_rate_pct_net" in h:
        net_part = f"・コスト後勝率{h['win_rate_pct_net']}%・コスト後平均{h['avg_return_pct_net']:+.2f}%"
    return f"{extreme_signal} [検証:{primary_horizon}日後勝率{h['win_rate_pct']}%(n={h['n']}){net_part}]"
