import sys
print("=== プログラムの起動処理を開始します ===", flush=True)
import argparse
import json
import re
import time
import requests
from bs4 import BeautifulSoup
import pandas as pd
import numpy as np
print("株価データライブラリ(yfinance)を読み込んでいます...", flush=True)
import yfinance as yf
print("ライブラリの読み込み完了", flush=True)
import os
import datetime

from core.universe import get_universe

# 1. 分析対象銘柄を動的に取得する
# 以前は script.js に埋め込まれた静的な100銘柄スナップショット（みんかぶランキングの
# 手動コピー）に固定されていたが、JPX公式の全上場銘柄一覧・S&P500構成銘柄一覧から
# 動的取得するように変更。--market / --limit で対象を選べる。
parser = argparse.ArgumentParser(description="日本株・米国株の一括テクニカル/ファンダメンタル分析レポートを生成します")
parser.add_argument(
    "--market", default="jp_prime",
    choices=["jp_prime", "jp_standard", "jp_growth", "jp_all", "sp500"],
    help="分析対象ユニバース (既定: jp_prime)"
)
parser.add_argument("--limit", type=int, default=100, help="スキャンする銘柄数の上限 (既定: 100)")
args = parser.parse_args()

print(f"ユニバース '{args.market}' を取得中...", flush=True)
stocks_data = get_universe(args.market, limit=args.limit)
is_jp_market = args.market.startswith("jp_")

print(f"{len(stocks_data)}件の銘柄データを読み込みました。解析を開始します...", flush=True)

print("\n--- マクロ環境（NT倍率）の取得 ---", flush=True)
# '^TOPX' はYahoo Financeに存在しない無効なティッカーのため常にダウンロード失敗していた。
# TOPIX指数そのものではなく、連動ETF(1306.T)の価格で代用する（core/supply_demand.pyと同じ手法）。
# ETF価格は指数の絶対値とスケールが異なるため、NT倍率は絶対水準ではなく
# 「5営業日前と比べて上昇/低下しているか」という方向性の目安として扱う。
nt_ratio = None
nt_ratio_rising = None
try:
    print("NT倍率のデータをYahooからダウンロード中...", flush=True)
    macro_data = yf.download(['^N225', '1306.T'], period="10d", progress=False)['Close']
    print("NT倍率のデータダウンロード完了", flush=True)
    n225_series = macro_data['^N225'].dropna() if '^N225' in macro_data.columns else pd.Series(dtype=float)
    topix_series = macro_data['1306.T'].dropna() if '1306.T' in macro_data.columns else pd.Series(dtype=float)

    if not n225_series.empty and not topix_series.empty:
        nt_series = (n225_series / (topix_series * 100)).dropna()
        if not nt_series.empty:
            nt_ratio = float(nt_series.iloc[-1])
            if len(nt_series) >= 6:
                nt_ratio_rising = bool(nt_series.iloc[-1] > nt_series.iloc[-6])
            print(f"現在のNT倍率(ETF代用・方向性目安): {nt_ratio:.3f} "
                  f"(日経平均: {n225_series.iloc[-1]:.2f}, TOPIX ETF[1306]: {topix_series.iloc[-1]:.2f})\n")
        else:
            print("NT倍率の計算に必要なデータが不足しています。\n")
    else:
        print("NT倍率の取得に失敗しました。\n")
except Exception as e:
    print(f"NT倍率取得エラー: {e}\n")
    nt_ratio = None

import random

results = []

# ユーザーエージェントを偽装してYahooからのブロックを防ぐ
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
}

def safe_float(val):
    try:
        return float(val.replace(',', ''))
    except:
        return None

count = 0
for code, name in stocks_data:
    count += 1
    price = None

    print(f"[{count}/{len(stocks_data)}] 解析中: {code} {name}", end="  ...  ", flush=True)

    # 1. Yahooファイナンス(日本)からスクレイピング（みんなの評価）
    # 米国株(S&P500)は finance.yahoo.co.jp に掲載がないため対象外
    per, pbr, buy_pct, sell_pct, roe_html = None, None, None, None, None
    if is_jp_market:
        yahoo_url = f"https://finance.yahoo.co.jp/quote/{code}"
        try:
            res = requests.get(yahoo_url, headers=HEADERS, timeout=10)
            res.raise_for_status()
            html = res.text

            # Yahoo FinanceのHTML構造から正規表現で直接抽出
            per_match = re.search(r'PER.*?（会社予想）.*?class="[^"]*_DataListItem__value[^"]*">([^<]+)</span>', html)
            pbr_match = re.search(r'PBR.*?（実績）.*?class="[^"]*_DataListItem__value[^"]*">([^<]+)</span>', html)
            roe_match = re.search(r'ROE.*?（実績）.*?class="[^"]*_DataListItem__value[^"]*">([^<]+)</span>', html)

            # 感情分析は隠しテキストから取得する
            emo_match = re.search(r'強く買いたい\s*([\d\.]+)%.*?買いたい\s*([\d\.]+)%.*?様子見\s*([\d\.]+)%.*?売りたい\s*([\d\.]+)%.*?強く売りたい\s*([\d\.]+)%', html)

            try:
                per_str = per_match.group(1).replace(',', '').strip() if per_match else '---'
                per = float(per_str) if per_str != '---' else None
            except:
                per = None

            try:
                pbr_str = pbr_match.group(1).replace(',', '').strip() if pbr_match else '---'
                pbr = float(pbr_str) if pbr_str != '---' else None
            except:
                pbr = None

            try:
                roe_str = roe_match.group(1).replace(',', '').replace('%', '').strip() if roe_match else '---'
                roe_html = float(roe_str) / 100 if roe_str != '---' else None
            except:
                roe_html = None

            if emo_match:
                buy_val = float(emo_match.group(1)) + float(emo_match.group(2))
                sell_val = float(emo_match.group(4)) + float(emo_match.group(5))
                buy_pct = int(round(buy_val))
                sell_pct = int(round(sell_val))
            else:
                buy_pct, sell_pct = None, None
        except Exception as e:
            print(f"ScrapeError({e})", end=" ")

    # 2. yfinance からヒストリカルデータと財務データを取得
    atr_14 = None
    close_price = price
    roe, vol_surge, is_lower_shadow, is_upper_shadow = None, False, False, False
    is_high_zone, is_low_zone = False, False
    ma25_dev = None
    return_10d = None
    is_return_10d_excessive = False
    try:
        yf_ticker = code  # get_universe()がyfinance形式のコード(例: 7203.T / AAPL)を返す

        # yfinance.Ticker.info はYahooの仕様変更によりフリーズする原因になるため削除
        # ROEはYahoo JPから取得した値を使用
        roe = roe_html

        hist = yf.download(yf_ticker, period="3mo", progress=False)
        
        if not hist.empty:
            high = hist['High'].squeeze()
            low = hist['Low'].squeeze()
            close = hist['Close'].squeeze()
            open_p = hist['Open'].squeeze()
            volume = hist['Volume'].squeeze()
            
            prev_close = close.shift(1)
            tr1 = high - low
            tr2 = abs(high - prev_close)
            tr3 = abs(low - prev_close)
            
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            atr_series = tr.rolling(window=14).mean()
            atr_14 = float(atr_series.iloc[-1])
            close_price = float(close.iloc[-1])
            
            # マイクロストラクチャーの簡易検知（出来高・ボラティリティ）
            # 直近5日間の平均出来高と最新の出来高を比較
            avg_vol_5d = volume.tail(6).head(5).mean() if len(volume) >= 6 else volume.mean()
            latest_vol = volume.iloc[-1]
            vol_surge = latest_vol > (avg_vol_5d * 2.0) if avg_vol_5d > 0 else False
            
            # 下髭・上髭の判定
            latest_open = open_p.iloc[-1]
            latest_close = close.iloc[-1]
            latest_high = high.iloc[-1]
            latest_low = low.iloc[-1]
            
            body_size = abs(latest_close - latest_open)
            lower_shadow = min(latest_close, latest_open) - latest_low
            upper_shadow = latest_high - max(latest_close, latest_open)
            
            is_lower_shadow = lower_shadow > (body_size * 2) and lower_shadow > 0
            is_upper_shadow = upper_shadow > (body_size * 2) and upper_shadow > 0

            # 高値圏・安値圏の判定 (3ヶ月のレンジ)
            period_high = high.max()
            period_low = low.min()
            price_range = period_high - period_low
            
            if price_range > 0:
                position_pct = (latest_close - period_low) / price_range
                is_high_zone = position_pct >= 0.7  # 上位30%
                is_low_zone = position_pct <= 0.3   # 下位30%

            # 新規シグナル用：25日移動平均線乖離率
            if len(close) >= 25:
                ma25 = close.rolling(window=25).mean().iloc[-1]
                ma25_dev = ((latest_close - ma25) / ma25) * 100
                
            # 新規シグナル用：直近10営業日の上昇率と過熱感
            if len(close) >= 11:
                close_10d_ago = close.iloc[-11]
                return_10d = ((latest_close - close_10d_ago) / close_10d_ago) * 100
                daily_pct_change = close.pct_change(fill_method=None).dropna()
                std_10d = daily_pct_change.std() * (10 ** 0.5) * 100
                is_return_10d_excessive = (return_10d > (2 * std_10d)) if std_10d > 0 else False

    except Exception as e:
        print(f"YfinError({e})", end=" ")
        roe, vol_surge, is_lower_shadow, is_upper_shadow = None, False, False, False

    # 4. 極致的シグナル（ROE・PBROE・マイクロストラクチャー・マクロ）の判定
    theoretical_pbr = None
    pbr_diff = None
    extreme_signal = "中立"
    
    if roe is not None:
        # ROEを%表記に変換（例: 0.08 -> 8.0）
        roe_pct = roe * 100
        # PBROEモデル: ROE 8%でPBR 1.5倍となるように調整 (0.38 * 8 + b = 1.5 => b = -1.54)
        theoretical_pbr = (0.38 * roe_pct) - 1.54
        theoretical_pbr = max(1.0, theoretical_pbr) # 下限は解散価値1倍
        
        if pbr is not None:
            pbr_diff = pbr - theoretical_pbr
    
    # シグナルの総合判定
    signals = []
    
    # GW期間の判定
    today_date = datetime.date.today()
    is_gw_period = (today_date.month == 4 and today_date.day >= 25) or (today_date.month == 5 and today_date.day <= 6)
    if is_gw_period:
        signals.append("GW警戒(ポジション非保持推奨)")

    # 決算集中期の判定
    if today_date.month in [3, 5, 8, 11]:  # 日本市場の主な決算集中月
        signals.append("決算集中期(ボラティリティ・PEAD狙い)")

    if is_return_10d_excessive and ma25_dev is not None and ma25_dev >= 3.0:
        signals.append("材料出尽くし警戒(短期急騰+25日線乖離3%超)")
    elif ma25_dev is not None and ma25_dev >= 3.0:
        signals.append("利益確定目安(25日線上方乖離3%超)")

    if is_high_zone and is_upper_shadow:
        signals.append("短期売り仕込み(高値圏+上影線)")
        
    if is_low_zone and is_lower_shadow:
        signals.append("中長期押し目買い(安値圏+下影線)")

    if roe is not None and roe >= 0.08:
        signals.append("ROE高水準")
    if pbr_diff is not None and pbr_diff < -0.2:
        signals.append("割安(PBROE)")
    if vol_surge and is_lower_shadow:
        signals.append("大口買い集め検知(出来高+下髭)")
        
    if pbr_diff is not None and pbr_diff > 0.2:
        signals.append("割高(PBROE)")
    if is_upper_shadow and not vol_surge:
        signals.append("上値重い(大口不在)")
    if nt_ratio_rising:
        signals.append("NT倍率上昇中(日本株優位・出遅れ株より値がさ株優勢)")

    if "GW警戒(ポジション非保持推奨)" in signals:
        extreme_signal = "GW休止(リスク回避)"
    elif "材料出尽くし警戒(短期急騰+25日線乖離3%超)" in signals:
        extreme_signal = "決算前利益確定(材料出尽くし警戒)"
    elif "利益確定目安(25日線上方乖離3%超)" in signals and "短期売り仕込み(高値圏+上影線)" in signals:
        extreme_signal = "強い利益確定シグナル(過熱+上値重い)"
    elif "決算集中期(ボラティリティ・PEAD狙い)" in signals and "大口買い集め検知(出来高+下髭)" in signals:
        extreme_signal = "決算PEAD狙い(大口介入)"
    elif "利益確定目安(25日線上方乖離3%超)" in signals:
        extreme_signal = "利益確定目安(過熱警戒)"
    elif "短期売り仕込み(高値圏+上影線)" in signals:
        extreme_signal = "短期ショート(上値警戒)"
    elif "中長期押し目買い(安値圏+下影線)" in signals:
        extreme_signal = "押し目買い(日経7万シナリオ)"
    elif "大口買い集め検知(出来高+下髭)" in signals and ("ROE高水準" in signals or "割安(PBROE)" in signals):
        extreme_signal = "極致的 強気買い"
    elif "割高(PBROE)" in signals and "上値重い(大口不在)" in signals:
        extreme_signal = "極致的 売り警戒"
    elif "大口買い集め検知(出来高+下髭)" in signals:
        extreme_signal = "大口介入(買い)"
    elif "割高(PBROE)" in signals:
        extreme_signal = "バリュエーション警戒"
    elif "ROE高水準" in signals:
        extreme_signal = "ファンダメンタルズ良好"

    # 3. リスク管理ロジック
    stop_loss = None
    take_profit = None
    
    if atr_14 and close_price:
        stop_loss = close_price - (atr_14 * 1.0)
        take_profit = close_price + (atr_14 * 1.5)

    # 結果を保存
    # 以前は静的スナップショット(script.js)由来の「みんかぶ判断/目標株価」を格納していたが、
    # 動的なユニバース(全銘柄)には対応するみんかぶデータが存在しないため、
    # 実際に取得できるデータ(ROE/PBR・Yahoo感情・テクニカル)から算出する
    # 独自ロジックの総合判断(extreme_signal)に置き換えている。
    results.append({
        '銘柄コード': code,
        '銘柄名': name,
        '現在値(円)': round(close_price) if close_price is not None and not pd.isna(close_price) else None,
        'PER(倍)': per,
        'PBR(倍)': pbr,
        'Yahoo 買いたい(%)': buy_pct,
        'Yahoo 売りたい(%)': sell_pct,
        'ROE(%)': round(roe * 100, 2) if roe is not None and not pd.isna(roe) else None,
        '理論PBR(倍)': round(theoretical_pbr, 2) if theoretical_pbr is not None and not pd.isna(theoretical_pbr) else None,
        '25日線乖離率(%)': round(ma25_dev, 2) if ma25_dev is not None and not pd.isna(ma25_dev) else None,
        '検出シグナル一覧': ", ".join(signals) if signals else "なし",
        '【極致的シグナル】': extreme_signal,
        'ATR(14日)': round(atr_14, 2) if atr_14 is not None and not pd.isna(atr_14) else None,
        '★ロスカット(ATR-1倍)': round(stop_loss) if stop_loss is not None and not pd.isna(stop_loss) else None,
        '★利益確定(ATR+1.5倍)': round(take_profit) if take_profit is not None and not pd.isna(take_profit) else None,
    })
    
    print("OK")
    
    # サーバー負荷とBOT検知（500エラー）を避けるためのランダムな待機時間 (1.5〜3秒)
    time.sleep(random.uniform(1.5, 3.0))

df = pd.DataFrame(results)

# --- 注目銘柄のフィルタリング ---
# 条件:
# 1. 独自ロジックの総合判断(【極致的シグナル】)が強気系
# 2. PER・PBRがマイナスではない（欠損値も除外）
# 3. Yahoo 買いたい(%) が 売りたい(%) よりも多い（Yahoo感情データがある場合のみ）
filtered_df = df[
    (df['【極致的シグナル】'].str.contains('強気|買い|良好', na=False)) &
    (df['PER(倍)'].fillna(-1) >= 0) &
    (df['PBR(倍)'].fillna(-1) >= 0) &
    (df['Yahoo 買いたい(%)'].fillna(0) > df['Yahoo 売りたい(%)'].fillna(100))
]

print(f"\n==================================================")
print(f"【AIアナリスト 厳選銘柄】 {len(filtered_df)} 件の優良銘柄が抽出されました！")
print(f"==================================================")
if not filtered_df.empty:
    with pd.option_context('display.max_rows', None, 'display.max_columns', None, 'display.width', 1000):
        print(filtered_df[['銘柄コード', '銘柄名', '【極致的シグナル】', 'ROE(%)', 'PBR(倍)', 'Yahoo 買いたい(%)']].to_string(index=False))
print(f"==================================================\n")

output_xlsx = "minkabu_analysis_report.xlsx"
filtered_xlsx = "minkabu_filtered_report.xlsx"

try:
    df.to_excel(output_xlsx, index=False)
    filtered_df.to_excel(filtered_xlsx, index=False)
    print(f"・全件レポートを '{output_xlsx}' に保存しました。")
    print(f"・厳選レポートを '{filtered_xlsx}' に保存しました。")
except Exception as e:
    print(f"\nExcelの保存に失敗しました({e})。代わりにCSVで保存します。")
    output_csv = "minkabu_analysis_report.csv"
    filtered_csv = "minkabu_filtered_report.csv"
    df.to_csv(output_csv, index=False, encoding='utf-8-sig')
    filtered_df.to_csv(filtered_csv, index=False, encoding='utf-8-sig')
    print(f"・全件レポートを '{output_csv}' に保存しました。")
    print(f"・厳選レポートを '{filtered_csv}' に保存しました。")
