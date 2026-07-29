"""
Sho'ｓ投資情報局スタイルの需給・テクニカル地合いチェック。

Obsidian Vault (`_ツール/sho_market_check.py`) で確立した「日経平均下落の7条件」
フレームワークをminkabu_analyzerに移植し、Streamlitアプリから構造化データとして
利用できるようにしたもの。ロジックの由来・注意点はVault側のスクリプトと同一。

自動取得できないもの（要手動入力・別途確認）:
  - 信用評価損益率（日証金の別集計）
  - 好決算銘柄が下落しているか（個別ニュース確認、定量化不可）
"""

from datetime import datetime
from typing import Any, Dict, Optional

import pandas as pd
import requests
import yfinance as yf

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

TICKERS = {
    "nikkei": "^N225",
    "topix_proxy": "1306.T",  # TOPIX連動ETF。NT倍率は絶対値でなく方向性の目安
    "sp500": "^GSPC",
    "usdjpy": "JPY=X",
    "vix": "^VIX",
}

TAISYAKU_ZANDAKA_URL = "https://www.taisyaku.jp/data/zandaka.csv"


def _macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9):
    ema_fast = series.ewm(span=fast, adjust=False).mean()
    ema_slow = series.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    return macd_line, signal_line


def _cross_state(fast: pd.Series, slow: pd.Series) -> str:
    if fast.iloc[-2] <= slow.iloc[-2] and fast.iloc[-1] > slow.iloc[-1]:
        return "ゴールデンクロス直近発生"
    if fast.iloc[-2] >= slow.iloc[-2] and fast.iloc[-1] < slow.iloc[-1]:
        return "デッドクロス直近発生"
    return "ゴールデン継続" if fast.iloc[-1] > slow.iloc[-1] else "デッド継続"


def fetch_taisyaku_margin(target_code: str = "1570") -> Optional[Dict[str, Any]]:
    """日証金の日々公表銘柄別残高から市場合計と対象銘柄(既定: 日経レバレッジ1570)の信用倍率を取得"""
    try:
        resp = requests.get(TAISYAKU_ZANDAKA_URL, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        import io
        df = pd.read_csv(io.BytesIO(resp.content), encoding="shift_jis")
        df.columns = [c.strip() for c in df.columns]

        loan_col, short_col, code_col = "融資残高金額", "貸株残高金額", "銘柄コード"
        loan_total = pd.to_numeric(df[loan_col], errors="coerce").sum()
        short_total = pd.to_numeric(df[short_col], errors="coerce").sum()

        target = None
        target_row = df[df[code_col].astype(str) == target_code]
        if not target_row.empty:
            r = target_row.iloc[0]
            loan = pd.to_numeric(r[loan_col], errors="coerce")
            short = pd.to_numeric(r[short_col], errors="coerce")
            target = {
                "code": target_code,
                "name": r.get("銘柄名", ""),
                "ratio": (loan / short) if short else None,
            }

        return {
            "as_of": df["申込日"].iloc[0] if "申込日" in df.columns else None,
            "market_loan_total_oku": loan_total / 1e8,
            "market_short_total_oku": short_total / 1e8,
            "target": target,
        }
    except Exception as e:
        return {"error": str(e)}


def get_market_conditions(eps: Optional[float] = None) -> Dict[str, Any]:
    """
    「日経平均下落の7条件」のうち自動取得可能な項目を構造化データとして返す。
    条件1(日証金合計8000億円未満)/2(信用倍率)/3(NT・NS倍率)/4(理論値)/6(VIX MACD)を含む。
    条件5(海外投資家売買)/7(好決算銘柄下落)はJPX側のファイル更新頻度・個別ニュース確認が
    必要なため、ここでは対象外（Vault側の`_ツール/sho_market_check.py`を手動実行して補完）。
    """
    try:
        data = {name: yf.Ticker(t).history(period="6mo") for name, t in TICKERS.items()}
        for df in data.values():
            if isinstance(df.index, pd.DatetimeIndex):
                df.index = df.index.tz_localize(None)
    except Exception as e:
        return {"error": f"市場データ取得失敗: {e}"}

    nikkei = data["nikkei"]["Close"]
    topix = data["topix_proxy"]["Close"]
    sp500 = data["sp500"]["Close"]
    vix = data["vix"]["Close"]
    usdjpy = data["usdjpy"]["Close"]

    if len(nikkei) < 30:
        return {"error": "日経平均データが不足しています"}

    vix_macd_line, vix_macd_signal = _macd(vix)
    nt_ratio = (nikkei / (topix * 100)).dropna()
    ns_ratio = (nikkei / sp500).dropna()
    dollar_nikkei = (nikkei / usdjpy).dropna()

    conditions = {}

    margin = fetch_taisyaku_margin()
    margin_ok = margin and not margin.get("error")
    if margin_ok:
        conditions["1_日証金合計8000億円未満"] = bool(margin["market_short_total_oku"] < 8000)
        if margin.get("target") and margin["target"].get("ratio") is not None:
            conditions["2_日経レバレッジ信用倍率1倍以上"] = bool(margin["target"]["ratio"] >= 1.0)

    conditions["3_日本株優位性低下(NT倍率5日前比低下)"] = bool(nt_ratio.iloc[-1] < nt_ratio.iloc[-6])

    theoretical_prices = None
    if eps:
        theoretical_prices = {per: round(eps * per, 0) for per in (17, 18, 19, 21)}
        conditions["4_日経平均理論値の下落"] = bool(nikkei.iloc[-1] < theoretical_prices[19])

    conditions["6_VIXのMACDがゴールデンクロス"] = _cross_state(vix_macd_line, vix_macd_signal) == "ゴールデンクロス直近発生"

    lit_count = sum(1 for v in conditions.values() if v)

    return {
        "as_of": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "nikkei_close": float(nikkei.iloc[-1]),
        "nikkei_change": float(nikkei.iloc[-1] - nikkei.iloc[-2]),
        "usdjpy": float(usdjpy.iloc[-1]),
        "dollar_nikkei": float(dollar_nikkei.iloc[-1]),
        "vix": float(vix.iloc[-1]),
        "vix_macd_cross": _cross_state(vix_macd_line, vix_macd_signal),
        "nt_ratio": float(nt_ratio.iloc[-1]),
        "ns_ratio": float(ns_ratio.iloc[-1]),
        "theoretical_prices": theoretical_prices,
        "margin": margin,
        "conditions": conditions,
        "conditions_lit_count": lit_count,
        "conditions_total_checked": len(conditions),
        "note": "条件5(海外投資家売買)・7(好決算銘柄下落)は未自動化。手動確認が必要です。",
    }


def format_conditions_digest(mc: Dict[str, Any]) -> str:
    """AIプロンプトに埋め込むための短い日本語サマリーを生成する。"""
    if mc.get("error"):
        return f"（市場地合いデータ取得失敗: {mc['error']}）"

    lines = [
        f"日経平均下落の7条件チェック（{mc['as_of']}時点、自動取得分のみ）: "
        f"{mc['conditions_lit_count']}/{mc['conditions_total_checked']} 点灯"
    ]
    for label, lit in mc["conditions"].items():
        lines.append(f"- {label}: {'点灯' if lit else '非点灯'}")
    lines.append(
        f"- 参考: VIX={mc['vix']:.1f}（{mc['vix_macd_cross']}）, "
        f"NT倍率={mc['nt_ratio']:.3f}, NS倍率={mc['ns_ratio']:.2f}, "
        f"ドル建て日経平均={mc['dollar_nikkei']:.1f}"
    )
    lines.append(f"- {mc['note']}")
    return "\n".join(lines)
