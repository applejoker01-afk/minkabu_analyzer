"""
個別銘柄向けの複合テクニカルシグナル判定（MACD・移動平均クロス・RSI水準）。

core/supply_demand.py の日経平均向けクロス判定ロジックを、任意の個別銘柄の
株価データフレームに使える形で一般化したもの。
"""

from typing import Any, Dict

import pandas as pd


def macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    ema_fast = series.ewm(span=fast, adjust=False).mean()
    ema_slow = series.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    return macd_line, signal_line


def cross_state(fast: pd.Series, slow: pd.Series) -> str:
    """直近のfast/slowの交差状態を判定 (ゴールデンクロス/デッドクロス/継続中)"""
    if len(fast) < 2 or len(slow) < 2:
        return "判定不可(データ不足)"
    if pd.isna(fast.iloc[-1]) or pd.isna(slow.iloc[-1]) or pd.isna(fast.iloc[-2]) or pd.isna(slow.iloc[-2]):
        return "判定不可(データ不足)"
    if fast.iloc[-2] <= slow.iloc[-2] and fast.iloc[-1] > slow.iloc[-1]:
        return "ゴールデンクロス直近発生"
    if fast.iloc[-2] >= slow.iloc[-2] and fast.iloc[-1] < slow.iloc[-1]:
        return "デッドクロス直近発生"
    return "ゴールデン継続(短期>長期)" if fast.iloc[-1] > slow.iloc[-1] else "デッド継続(短期<長期)"


def analyze_stock_signals(df: pd.DataFrame, rsi_series: pd.Series = None) -> Dict[str, Any]:
    """
    株価データフレーム(Close列必須)から、移動平均クロス・MACD・RSI水準をまとめて判定する。
    rsi_series を渡さない場合は簡易RSI(Wilder法, 14日)を内部計算する。
    """
    close = df["Close"]
    if len(close) < 30:
        return {"error": "データ不足(30営業日以上が必要)"}

    ma5 = close.rolling(5).mean()
    ma25 = close.rolling(25).mean()
    ma75 = close.rolling(75).mean() if len(close) >= 75 else pd.Series(dtype=float)

    macd_line, macd_signal = macd(close)

    if rsi_series is None:
        delta = close.diff()
        gain = delta.clip(lower=0)
        loss = -delta.clip(upper=0)
        avg_gain = gain.rolling(14).mean()
        avg_loss = loss.rolling(14).mean()
        rs = avg_gain / avg_loss
        rsi_series = 100 - (100 / (1 + rs))

    latest_rsi = rsi_series.iloc[-1] if not rsi_series.empty and not pd.isna(rsi_series.iloc[-1]) else None
    if latest_rsi is None:
        rsi_status = "判定不可"
    elif latest_rsi >= 70:
        rsi_status = "買われすぎ(70以上)"
    elif latest_rsi <= 30:
        rsi_status = "売られすぎ(30以下)"
    else:
        rsi_status = "中立"

    ma5_25_cross = cross_state(ma5, ma25)
    ma25_75_cross = cross_state(ma25, ma75) if not ma75.empty else "判定不可(75日分のデータ不足)"
    macd_cross = cross_state(macd_line, macd_signal)

    # 総合判定: 短期線・MACDともにデッド方向なら警戒、ともにゴールデン方向なら強気
    dead_signals = sum(1 for s in [ma5_25_cross, ma25_75_cross, macd_cross] if "デッド" in s)
    golden_signals = sum(1 for s in [ma5_25_cross, ma25_75_cross, macd_cross] if "ゴールデン" in s)
    if dead_signals >= 2:
        overall = "⚠️ 下降トレンド優勢(デッドクロス系シグナルが多数)"
    elif golden_signals >= 2:
        overall = "🟢 上昇トレンド優勢(ゴールデンクロス系シグナルが多数)"
    else:
        overall = "🟡 方向感が定まらない(シグナル混在)"

    return {
        "rsi": None if latest_rsi is None else round(float(latest_rsi), 2),
        "rsi_status": rsi_status,
        "ma5_25_cross": ma5_25_cross,
        "ma25_75_cross": ma25_75_cross,
        "macd_cross": macd_cross,
        "macd_value": round(float(macd_line.iloc[-1]), 2) if not pd.isna(macd_line.iloc[-1]) else None,
        "macd_signal_value": round(float(macd_signal.iloc[-1]), 2) if not pd.isna(macd_signal.iloc[-1]) else None,
        "overall_trend_judge": overall,
    }


def format_signals_digest(signals: Dict[str, Any]) -> str:
    """AIプロンプトや画面表示用の短い日本語サマリーを生成する。"""
    if signals.get("error"):
        return f"（テクニカルシグナル判定不可: {signals['error']}）"

    return (
        f"総合トレンド判定: {signals['overall_trend_judge']}\n"
        f"- RSI(14): {signals['rsi']}（{signals['rsi_status']}）\n"
        f"- 移動平均 5日/25日クロス: {signals['ma5_25_cross']}\n"
        f"- 移動平均 25日/75日クロス: {signals['ma25_75_cross']}\n"
        f"- MACDクロス: {signals['macd_cross']}（MACD: {signals['macd_value']}, Signal: {signals['macd_signal_value']}）"
    )
