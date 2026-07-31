import os
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
from typing import Dict, List

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data_cache")

def ensure_cache_dir():
    if not os.path.exists(CACHE_DIR):
        os.makedirs(CACHE_DIR, exist_ok=True)

def fetch_stock_data(ticker_symbol: str, period: str = "2y", interval: str = "1d", use_cache: bool = True) -> pd.DataFrame:
    """
    指定された銘柄の株価データを取得します。
    日本株で数字4桁の場合は '.T' を自動補完します。
    """
    ensure_cache_dir()
    
    # 銘柄コード整形
    clean_ticker = ticker_symbol.strip()
    if clean_ticker.isdigit() and len(clean_ticker) == 4:
        clean_ticker = f"{clean_ticker}.T"
        
    cache_file = os.path.join(CACHE_DIR, f"{clean_ticker.replace('^', 'INDEX_')}_{period}_{interval}.parquet")
    
    # キャッシュチェック (本日作成されたキャッシュがあれば使用)
    if use_cache and os.path.exists(cache_file):
        mtime = datetime.fromtimestamp(os.path.getmtime(cache_file))
        if mtime.date() == datetime.now().date():
            try:
                df = pd.read_parquet(cache_file)
                if "Close" in df.columns:
                    df = df[df["Close"].notna()]
                if not df.empty:
                    return df
            except Exception:
                pass
                
    try:
        ticker = yf.Ticker(clean_ticker)
        df = ticker.history(period=period, interval=interval)
        if df.empty:
            return pd.DataFrame()

        # 当日分の未確定足はCloseがNaNになることがあるため除外する
        # (最新株価・RSI・移動平均クロス判定などが狂う原因になっていた)
        if "Close" in df.columns:
            df = df[df["Close"].notna()]
        if df.empty:
            return pd.DataFrame()

        # インデックスの整頓 (タイムゾーン解除など)
        if isinstance(df.index, pd.DatetimeIndex):
            df.index = df.index.tz_localize(None)
            
        # キャッシュ保存
        try:
            df.to_parquet(cache_file)
        except Exception:
            pass
            
        return df
    except Exception as e:
        print(f"Error fetching data for {clean_ticker}: {e}")
        return pd.DataFrame()


def fetch_stock_data_batch(tickers: List[str], period: str = "6mo", batch_size: int = 100) -> Dict[str, pd.DataFrame]:
    """
    多数の銘柄を yf.download() でまとめて取得する（1件ずつ yf.Ticker().history() するより高速）。
    数百〜数千銘柄をスクリーニングする際に使用する。
    """
    results: Dict[str, pd.DataFrame] = {}

    for i in range(0, len(tickers), batch_size):
        chunk = tickers[i:i + batch_size]
        try:
            raw = yf.download(chunk, period=period, group_by="ticker", threads=True, progress=False, auto_adjust=False)
        except Exception as e:
            print(f"Batch download error ({chunk[0]}...): {e}")
            continue

        for ticker in chunk:
            try:
                if len(chunk) == 1:
                    df = raw
                else:
                    df = raw[ticker] if ticker in raw.columns.get_level_values(0) else pd.DataFrame()
                df = df.dropna(how="all")
                if "Close" in df.columns:
                    df = df[df["Close"].notna()]
                if isinstance(df.index, pd.DatetimeIndex):
                    df.index = df.index.tz_localize(None)
                if not df.empty:
                    results[ticker] = df
            except Exception:
                continue

    return results
