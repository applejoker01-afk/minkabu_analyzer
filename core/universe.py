"""
分析対象銘柄の動的ユニバース（銘柄リスト）取得。

これまで `script.js` に埋め込まれた静的な100銘柄スナップショットに固定されていた
問題を解消し、日本株はJPX公式の全上場銘柄一覧、米国株はS&P500構成銘柄一覧を
その都度取得することで、日本株・米国株ともに全銘柄を分析対象にできるようにする。

取得結果は data_cache/ に日次キャッシュする（毎回ネットワークアクセスしないため）。
"""

import io
import os
from datetime import datetime
from typing import List, Optional, Tuple

import pandas as pd
import requests

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data_cache")

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}

JPX_LISTED_ISSUES_URL = "https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xls"
SP500_WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"

MARKET_LABELS = {
    "prime": "プライム（内国株式）",
    "standard": "スタンダード（内国株式）",
    "growth": "グロース（内国株式）",
}


def _ensure_cache_dir():
    os.makedirs(CACHE_DIR, exist_ok=True)


def _cache_is_fresh(path: str, max_age_hours: int = 20) -> bool:
    if not os.path.exists(path):
        return False
    age_hours = (datetime.now().timestamp() - os.path.getmtime(path)) / 3600
    return age_hours < max_age_hours


def fetch_jpx_listing(force_refresh: bool = False) -> pd.DataFrame:
    """
    JPX公式の全上場銘柄一覧（コード・銘柄名・市場区分・業種）を取得する。
    内国株式（プライム/スタンダード/グロース）のみに絞ったDataFrameを返す。
    """
    _ensure_cache_dir()
    cache_path = os.path.join(CACHE_DIR, "jpx_listing.parquet")

    if not force_refresh and _cache_is_fresh(cache_path):
        try:
            return pd.read_parquet(cache_path)
        except Exception:
            pass

    resp = requests.get(JPX_LISTED_ISSUES_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    df = pd.read_excel(io.BytesIO(resp.content))
    df = df.rename(columns={"コード": "code", "銘柄名": "name", "市場・商品区分": "market"})
    df["code"] = df["code"].astype(str)
    df = df[df["market"].isin(MARKET_LABELS.values())].reset_index(drop=True)

    try:
        df.to_parquet(cache_path)
    except Exception:
        pass

    return df


def get_jp_tickers(market: str = "prime", limit: Optional[int] = None) -> List[Tuple[str, str]]:
    """
    日本株ティッカー一覧を (yfinanceコード, 銘柄名) のタプルで返す。
    market: "prime" / "standard" / "growth" / "all"
    """
    df = fetch_jpx_listing()
    if market != "all":
        label = MARKET_LABELS.get(market)
        if label:
            df = df[df["market"] == label]

    df = df.sort_values("code")
    if limit:
        df = df.head(limit)

    return [(f"{row.code}.T", row.name) for row in df.itertuples()]


def get_sp500_tickers(force_refresh: bool = False, limit: Optional[int] = None) -> List[Tuple[str, str]]:
    """米国株S&P500構成銘柄を (ティッカー, 会社名) のタプルで返す。"""
    _ensure_cache_dir()
    cache_path = os.path.join(CACHE_DIR, "sp500_listing.parquet")

    if not force_refresh and _cache_is_fresh(cache_path, max_age_hours=24 * 7):
        try:
            df = pd.read_parquet(cache_path)
        except Exception:
            df = None
    else:
        df = None

    if df is None:
        resp = requests.get(SP500_WIKI_URL, headers=HEADERS, timeout=20)
        resp.raise_for_status()
        tables = pd.read_html(io.StringIO(resp.text), header=0)
        df = tables[0][["Symbol", "Security"]].rename(columns={"Symbol": "code", "Security": "name"})
        df["code"] = df["code"].str.replace(".", "-", regex=False)  # yfinance表記に合わせる (例: BRK.B -> BRK-B)
        try:
            df.to_parquet(cache_path)
        except Exception:
            pass

    if limit:
        df = df.head(limit)

    return [(row.code, row.name) for row in df.itertuples()]


def get_universe(universe_key: str, limit: Optional[int] = None) -> List[Tuple[str, str]]:
    """
    universe_key: "jp_prime" / "jp_standard" / "jp_growth" / "jp_all" / "sp500"
    """
    if universe_key.startswith("jp_"):
        return get_jp_tickers(market=universe_key[3:], limit=limit)
    if universe_key == "sp500":
        return get_sp500_tickers(limit=limit)
    raise ValueError(f"未知のuniverse_key: {universe_key}")


def resolve_stock_name(ticker_input: str) -> str:
    """
    ユーザーが入力した銘柄コード/ティッカーから会社名を解決する。
    画面に「何の銘柄を見ているか」を表示するために使う。

    1. 日本株(4桁コード or "XXXX.T"): JPX全上場銘柄一覧から検索
    2. それ以外(米国株ティッカー等): S&P500一覧から検索、なければyfinanceに問い合わせ
    3. どれも見つからなければコードをそのまま返す
    """
    raw = ticker_input.strip()
    code_part = raw[:-2] if raw.upper().endswith(".T") else raw

    if code_part.isdigit() and len(code_part) == 4:
        try:
            df = fetch_jpx_listing()
            match = df[df["code"] == code_part]
            if not match.empty:
                return str(match.iloc[0]["name"])
        except Exception:
            pass

    try:
        sp500 = get_sp500_tickers()
        for code, name in sp500:
            if code.upper() == raw.upper():
                return name
    except Exception:
        pass

    try:
        import yfinance as yf
        info = yf.Ticker(raw).info
        name = info.get("longName") or info.get("shortName")
        if name:
            return name
    except Exception:
        pass

    return raw
