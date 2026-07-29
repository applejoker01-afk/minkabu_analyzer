import numpy as np
import pandas as pd
from typing import Tuple, List, Dict, Any

def calculate_rsi_wilder(prices: pd.Series, period: int = 14) -> pd.Series:
    """
    Wilder's Smoothingを用いた標準RSIの計算
    """
    delta = prices.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    
    avg_gain = pd.Series(index=prices.index, dtype=float)
    avg_loss = pd.Series(index=prices.index, dtype=float)
    
    if len(prices) < period + 1:
        return pd.Series(index=prices.index, dtype=float)
        
    # 初期の単純平均
    avg_gain.iloc[period] = gain.iloc[1:period+1].mean()
    avg_loss.iloc[period] = loss.iloc[1:period+1].mean()
    
    # Wilderの平滑化
    for i in range(period + 1, len(prices)):
        avg_gain.iloc[i] = (avg_gain.iloc[i-1] * (period - 1) + gain.iloc[i]) / period
        avg_loss.iloc[i] = (avg_loss.iloc[i-1] * (period - 1) + loss.iloc[i]) / period
        
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def calculate_rsi_cutler(prices: pd.Series, period: int = 14) -> pd.Series:
    """
    Cutler's RSI (単純移動平均を用いたRSI) の計算
    """
    delta = prices.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    
    sma_gain = gain.rolling(window=period).mean()
    sma_loss = loss.rolling(window=period).mean()
    
    rs = sma_gain / sma_loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def calculate_rsi_bands(rsi: pd.Series, period: int = 20, std_dev: float = 2.0) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """
    RSIに対するボリンジャーバンド（Upper, Middle, Lower）の計算
    """
    middle = rsi.rolling(window=period).mean()
    std = rsi.rolling(window=period).std()
    upper = middle + (std * std_dev)
    lower = middle - (std * std_dev)
    return upper, middle, lower

def detect_divergence(df: pd.DataFrame, price_col: str = "Close", rsi_col: str = "RSI", window: int = 5) -> pd.DataFrame:
    """
    価格とRSIのダイバージェンス（逆行現象）を検出する
    - 強気ダイバージェンス (Bullish): 価格が安値更新(LL)かつRSIが底上げ(HL)
    - 弱気ダイバージェンス (Bearish): 価格が高値更新(HH)かつRSIが切り下げ(LH)
    
    返り値: df に 'Bullish_Divergence', 'Bearish_Divergence' カラムを追加
    """
    res = df.copy()
    res['Bullish_Divergence'] = False
    res['Bearish_Divergence'] = False
    
    prices = res[price_col]
    rsi = res[rsi_col]
    
    # ローカルボトム（安値の谷）とローカルピーク（高値の山）の検出
    lows = []
    highs = []
    
    n = len(res)
    for i in range(window, n - window):
        # ローカルボトム判定
        if prices.iloc[i] == prices.iloc[i-window:i+window+1].min():
            lows.append(i)
        # ローカルピーク判定
        if prices.iloc[i] == prices.iloc[i-window:i+window+1].max():
            highs.append(i)
            
    # 強気ダイバージェンスのチェック (直近2つのボトムを比較)
    for k in range(1, len(lows)):
        idx2 = lows[k]
        idx1 = lows[k-1]
        
        # ボトム間の距離制限 (例: 5~40バー)
        if 5 <= (idx2 - idx1) <= 50:
            p1, p2 = prices.iloc[idx1], prices.iloc[idx2]
            r1, r2 = rsi.iloc[idx1], rsi.iloc[idx2]
            
            # 価格が同等以下で安値を切り下げ (Lower Low) かつ RSIが切り上がり (Higher Low)
            if p2 < p1 and r2 > r1 and r2 < 50:
                res.iloc[idx2, res.columns.get_loc('Bullish_Divergence')] = True
                
    # 弱気ダイバージェンスのチェック (直近2つのピークを比較)
    for k in range(1, len(highs)):
        idx2 = highs[k]
        idx1 = highs[k-1]
        
        if 5 <= (idx2 - idx1) <= 50:
            p1, p2 = prices.iloc[idx1], prices.iloc[idx2]
            r1, r2 = rsi.iloc[idx1], rsi.iloc[idx2]
            
            # 価格が高値を更新 (Higher High) かつ RSIが切り下がり (Lower High)
            if p2 > p1 and r2 < r1 and r2 > 50:
                res.iloc[idx2, res.columns.get_loc('Bearish_Divergence')] = True
                
    return res

def add_full_rsi_metrics(df: pd.DataFrame, period: int = 14, method: str = "wilder") -> pd.DataFrame:
    """
    データフレームに各種RSI指標（RSI, Signal, Bands, Divergence）を追加する一括関数
    """
    res = df.copy()
    if method == "wilder":
        res['RSI'] = calculate_rsi_wilder(res['Close'], period=period)
    else:
        res['RSI'] = calculate_rsi_cutler(res['Close'], period=period)
        
    res['RSI_Signal'] = res['RSI'].rolling(window=9).mean()
    upper, middle, lower = calculate_rsi_bands(res['RSI'])
    res['RSI_Band_Upper'] = upper
    res['RSI_Band_Middle'] = middle
    res['RSI_Band_Lower'] = lower
    
    res = detect_divergence(res, price_col='Close', rsi_col='RSI')
    return res
