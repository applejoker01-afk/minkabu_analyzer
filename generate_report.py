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
from dotenv import load_dotenv

load_dotenv()

from core.universe import get_universe
from core.signal_backtest import annotate_signal
from core.notifier import notify_from_env
from core.composite_score import compute_composite_score
from core.exit_backtest import recommend_exit_text

# ファンダメンタル(ROE/PBR)に依存せず技術指標のみで判定される弱気/強気シグナル。
# core/signal_backtest.py のバックテスト対象カテゴリと対応させている。
#
# 「決算前利益確定(材料出尽くし警戒)」「利益確定目安(過熱警戒)」「強い利益確定シグナル(過熱+上値重い)」
# 「短期ショート(上値警戒)」の4パターンは、逆張り売りシグナルとしては100銘柄×3年のバックテストで
# 一貫して50%割れ(長期ほど悪化)だったため廃止し、代わりに同じ技術パターンを「モメンタム継続」の
# 買いシグナルとして再定義した(こちらは全パターンでバックテスト上の優位性を確認済み)。
# 「極致的 売り警戒」「バリュエーション警戒」はPBRファンダメンタル依存で今回のバックテスト対象外
# (時系列データが取得できないため)、引き続き「未検証」として残す。
BULLISH_EXTREME_SIGNALS = {
    "決算PEAD狙い(大口介入)", "押し目買い(日経7万シナリオ)",
    "モメンタム継続(材料出尽くしでも上昇)", "モメンタム継続(25日線上方乖離)",
    "モメンタム継続(高値圏陽線基調)", "モメンタム継続(過熱+高値圏陽線基調)",
    "極致的 強気買い", "大口介入(買い)", "ファンダメンタルズ良好",
}
BEARISH_EXTREME_SIGNALS = {
    "極致的 売り警戒", "バリュエーション警戒",
}

NOTIFIED_STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_cache", "last_notified_signals.json")


def load_notified_state():
    if not os.path.exists(NOTIFIED_STATE_PATH):
        return {"buy": {}, "sell": {}}
    try:
        with open(NOTIFIED_STATE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"buy": {}, "sell": {}}


def save_notified_state(state):
    os.makedirs(os.path.dirname(NOTIFIED_STATE_PATH), exist_ok=True)
    with open(NOTIFIED_STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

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
parser.add_argument(
    "--batch-count", type=int, default=1,
    help="ユニバースをN個に分割し、1回の実行では1/Nだけをスキャンする(既定: 1=分割なし)。"
         "Yahoo Financeの1日あたりリクエスト数を抑えてブロックを回避しつつ、"
         "N日間ローテーションすれば結果的に全銘柄をカバーできる(例: --batch-count 7で週次一巡)。"
)
parser.add_argument(
    "--batch-index", type=int, default=None,
    help="スキャンするバッチ番号(0始まり)。省略した場合は今日の曜日から自動選択する"
         "(月曜=0 … 日曜=6を--batch-countで割った余り)ので、同じコマンドを毎日実行するだけでよい。"
)
args = parser.parse_args()

print(f"ユニバース '{args.market}' を取得中...", flush=True)
stocks_data = get_universe(args.market, limit=args.limit)
is_jp_market = args.market.startswith("jp_")

if args.batch_count > 1:
    batch_index = args.batch_index if args.batch_index is not None else (datetime.date.today().weekday() % args.batch_count)
    batch_index = batch_index % args.batch_count
    stocks_data = [item for i, item in enumerate(stocks_data) if i % args.batch_count == batch_index]
    print(f"バッチ分割: 全体を{args.batch_count}分割中の第{batch_index}バッチ({batch_index + 1}/{args.batch_count})のみ実行します。", flush=True)

print(f"{len(stocks_data)}件の銘柄データを読み込みました。解析を開始します...", flush=True)

print("\n--- マクロ環境（NT倍率）の取得 ---", flush=True)
# '^TOPX' はYahoo Financeに存在しない無効なティッカーのため常にダウンロード失敗していた。
# TOPIX指数そのものではなく、連動ETF(1306.T)の価格で代用する（core/supply_demand.pyと同じ手法）。
# ETF価格は指数の絶対値とスケールが異なるため、NT倍率は絶対水準ではなく
# 「5営業日前と比べて上昇/低下しているか」という方向性の目安として扱う。
nt_ratio = None
nt_ratio_rising = None
# 市場全体の下落レジーム判定(日経平均自体の25日線/75日線クロス)。
# 2024年8月の日本株急落(円キャリー巻き戻し、日経平均最大ドローダウン-25.5%)期間で
# run_regime_backtest.pyを使って検証したところ、モメンタム継続系の買いシグナルは
# 通常期間で勝率55〜60%だったのが急落期間では39〜41%まで崩壊し、平均リターンの符号も
# 反転することが確認された。一方「押し目買い」は急落期間でも崩れず、むしろ改善した。
# そのため、市場全体が下落トレンド(日経平均の25日線が75日線を下回る)の時は
# モメンタム継続系シグナルの発火を停止し、押し目買いのみ有効にする。
market_downtrend_regime = None
try:
    print("NT倍率・市場全体のトレンド判定用データをYahooからダウンロード中...", flush=True)
    # 75日移動平均の計算に必要なため6ヶ月分取得する(NT倍率自体は直近の方向性判定のみに使う)
    macro_data = yf.download(['^N225', '1306.T'], period="6mo", progress=False)['Close']
    print("マクロデータダウンロード完了", flush=True)
    n225_series = macro_data['^N225'].dropna() if '^N225' in macro_data.columns else pd.Series(dtype=float)
    topix_series = macro_data['1306.T'].dropna() if '1306.T' in macro_data.columns else pd.Series(dtype=float)

    if not n225_series.empty and not topix_series.empty:
        nt_series = (n225_series / (topix_series * 100)).dropna()
        if not nt_series.empty:
            nt_ratio = float(nt_series.iloc[-1])
            if len(nt_series) >= 6:
                nt_ratio_rising = bool(nt_series.iloc[-1] > nt_series.iloc[-6])
            print(f"現在のNT倍率(ETF代用・方向性目安): {nt_ratio:.3f} "
                  f"(日経平均: {n225_series.iloc[-1]:.2f}, TOPIX ETF[1306]: {topix_series.iloc[-1]:.2f})")
        else:
            print("NT倍率の計算に必要なデータが不足しています。")
    else:
        print("NT倍率の取得に失敗しました。")

    if len(n225_series) >= 75:
        n225_ma25 = n225_series.rolling(25).mean().iloc[-1]
        n225_ma75 = n225_series.rolling(75).mean().iloc[-1]
        if not pd.isna(n225_ma25) and not pd.isna(n225_ma75):
            market_downtrend_regime = bool(n225_ma25 < n225_ma75)
            state = "下落トレンド(25日線<75日線)" if market_downtrend_regime else "上昇/中立トレンド(25日線>=75日線)"
            print(f"市場全体のトレンド判定: {state}\n")
    if market_downtrend_regime is None:
        print("市場全体のトレンド判定に必要なデータが不足しています(モメンタム継続シグナルは安全側に倒して停止します)。\n")
except Exception as e:
    print(f"マクロデータ取得エラー: {e}\n")
    nt_ratio = None

import random

# ユーザーエージェントを偽装してYahooからのブロックを防ぐ
# 毎回requests.get()で新規接続するとcookie無しのアクセスが連続し「いかにもボット」な
# パターンになりやすいため、Sessionで接続とcookieを使い回して実ブラウザのアクセスに近づける。
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
    'Referer': 'https://finance.yahoo.co.jp/',
}
session = requests.Session()
session.headers.update(HEADERS)

# 当日分の取得成功キャッシュ。500エラーで実行が長時間ブロックされて中断しても、
# 同じ日にもう一度実行すれば取得済み銘柄はネットアクセスなしでスキップできる。
YAHOO_CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data_cache")
YAHOO_CACHE_PATH = os.path.join(YAHOO_CACHE_DIR, f"yahoo_scrape_cache_{datetime.date.today().isoformat()}.json")


def _load_yahoo_cache():
    if not os.path.exists(YAHOO_CACHE_PATH):
        return {}
    try:
        with open(YAHOO_CACHE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_yahoo_cache_entry(cache, code, entry):
    cache[code] = entry
    os.makedirs(YAHOO_CACHE_DIR, exist_ok=True)
    with open(YAHOO_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)


yahoo_cache = _load_yahoo_cache()
consecutive_failures = 0  # ブロック検知用の連続失敗カウンタ
CIRCUIT_BREAKER_THRESHOLD = 6   # これだけ連続失敗したら「ブロックされた」とみなす
CIRCUIT_BREAKER_COOLDOWN = 180  # クールダウン秒数(1銘柄ごとに待つより、まとめて長く待つ方が効率的)

# --- 途中経過チェックポイント ---
# 全銘柄(特にjp_all=約4,400件)を一括実行すると数時間かかり、Ctrl+Cや強制終了で
# 中断すると最終出力(xlsx)は完了時にしか書かれないため、それまでの結果が全て失われていた
# (2026-07実績: 手動停止時に460銘柄分のデータが消失)。
# これを防ぐため、CHECKPOINT_INTERVAL銘柄ごとに現在までの結果をCSVへ保存する。
# 同日中に同じ--marketで再実行すると、このチェックポイントを自動的に読み込んで
# 処理済み銘柄をスキップし、続きから再開する。チェックポイント自体もフルレポートと
# 同じ列を持つCSVなので、完走を待たずに開いて中間結果を確認することもできる。
CHECKPOINT_INTERVAL = 10
CHECKPOINT_PATH = os.path.join(YAHOO_CACHE_DIR, f"checkpoint_{args.market}_{datetime.date.today().isoformat()}.csv")

results = []
done_codes = set()
if os.path.exists(CHECKPOINT_PATH):
    try:
        checkpoint_df = pd.read_csv(CHECKPOINT_PATH, dtype={'銘柄コード': str})
        results = checkpoint_df.to_dict('records')
        done_codes = set(checkpoint_df['銘柄コード'].astype(str))
        print(f"[RESUME] 本日分のチェックポイントを検出しました({len(done_codes)}銘柄分)。続きから再開します。", flush=True)
    except Exception as e:
        print(f"[WARN] チェックポイントの読み込みに失敗したため最初から実行します({e})", flush=True)
        results = []
        done_codes = set()


def _save_checkpoint():
    try:
        os.makedirs(YAHOO_CACHE_DIR, exist_ok=True)
        pd.DataFrame(results).to_csv(CHECKPOINT_PATH, index=False, encoding='utf-8-sig')
    except Exception as e:
        print(f"[WARN] チェックポイント保存に失敗しました({e})", flush=True)


def safe_float(val):
    try:
        return float(val.replace(',', ''))
    except:
        return None

count = 0
for code, name in stocks_data:
    count += 1

    if code in done_codes:
        print(f"[{count}/{len(stocks_data)}] {code} {name} ... チェックポイント済みのためスキップ", flush=True)
        continue

    price = None

    print(f"[{count}/{len(stocks_data)}] 解析中: {code} {name}", end="  ...  ", flush=True)

    # 1. Yahooファイナンス(日本)からスクレイピング（みんなの評価）
    # 米国株(S&P500)は finance.yahoo.co.jp に掲載がないため対象外
    per, pbr, buy_pct, sell_pct, roe_html = None, None, None, None, None
    if is_jp_market and code in yahoo_cache:
        cached = yahoo_cache[code]
        per, pbr, roe_html, buy_pct, sell_pct = (
            cached.get('per'), cached.get('pbr'), cached.get('roe'), cached.get('buy_pct'), cached.get('sell_pct')
        )
        print("(本日分キャッシュ利用)", end=" ", flush=True)
    elif is_jp_market:
        yahoo_url = f"https://finance.yahoo.co.jp/quote/{code}"
        try:
            # 連続して一定件数ブロックされている場合は、1銘柄ごとに短いリトライを繰り返すより
            # 一度まとめて長く待った方がクールダウンとして効果的かつ時間の無駄が少ない。
            if consecutive_failures >= CIRCUIT_BREAKER_THRESHOLD:
                print(f"\n[WARN] 直近{consecutive_failures}件連続失敗、ブロックの可能性が高いため{CIRCUIT_BREAKER_COOLDOWN}秒クールダウンします...", flush=True)
                time.sleep(CIRCUIT_BREAKER_COOLDOWN)
                consecutive_failures = 0

            # 500エラー(レート制限/ブロックの可能性)発生時は待機して最大2回リトライする。
            # 大量銘柄を連続スクレイピングすると一定件数を超えたあたりからブロックされやすいため。
            res = None
            for attempt in range(3):
                res = session.get(yahoo_url, timeout=10)
                if res.status_code != 500:
                    break
                print(f"(500エラー、{10 * (attempt + 1)}秒待機してリトライ{attempt + 1}/2)", end=" ", flush=True)
                time.sleep(10 * (attempt + 1))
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

            consecutive_failures = 0
            _save_yahoo_cache_entry(yahoo_cache, code, {
                'per': per, 'pbr': pbr, 'roe': roe_html, 'buy_pct': buy_pct, 'sell_pct': sell_pct,
            })
        except Exception as e:
            print(f"ScrapeError({e})", end=" ")
            consecutive_failures += 1

    # 2. yfinance からヒストリカルデータと財務データを取得
    atr_14 = None
    close_price = price
    roe, vol_surge, is_lower_shadow, is_upper_shadow = None, False, False, False
    is_high_zone, is_low_zone = False, False
    ma25_dev = None
    return_10d = None
    is_return_10d_excessive = False
    golden_cross_regime = None  # 25日線が75日線を上回っている(中期上昇トレンド中)か
    try:
        yf_ticker = code  # get_universe()がyfinance形式のコード(例: 7203.T / AAPL)を返す

        # yfinance.Ticker.info はYahooの仕様変更によりフリーズする原因になるため削除
        # ROEはYahoo JPから取得した値を使用
        roe = roe_html

        # 75日移動平均(トレンドレジーム判定用)を計算するため、3ヶ月では足りず6ヶ月分取得する
        hist = yf.download(yf_ticker, period="6mo", progress=False)
        # 当日分の未確定足はCloseがNaNになることがあるため除外する(現在値が空欄になるバグの原因)。
        # yfinanceのバージョンによりcolumnsがMultiIndexになるため、hist['Close']は
        # DataFrameで返る場合がありsqueeze()でSeries化してからマスクを作る。
        if not hist.empty and 'Close' in hist.columns:
            close_notna_mask = hist['Close'].squeeze().notna()
            hist = hist.loc[close_notna_mask]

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

            # 高値圏・安値圏の判定 (直近3ヶ月・約63営業日のレンジ。取得期間自体は75日線計算のため6ヶ月分あるが、
            # レンジ判定の意味合いを変えないよう直近63営業日に絞る)
            recent_high = high.tail(63)
            recent_low = low.tail(63)
            period_high = recent_high.max()
            period_low = recent_low.min()
            price_range = period_high - period_low

            if price_range > 0:
                position_pct = (latest_close - period_low) / price_range
                is_high_zone = position_pct >= 0.7  # 上位30%
                is_low_zone = position_pct <= 0.3   # 下位30%

            # 新規シグナル用：25日移動平均線乖離率
            if len(close) >= 25:
                ma25 = close.rolling(window=25).mean().iloc[-1]
                ma25_dev = ((latest_close - ma25) / ma25) * 100

                # トレンドレジーム判定：25日線が75日線を上回っている(ゴールデンクロス状態)か。
                # バックテスト(core/signal_backtest.py)により、この状態下では「過熱=売り」の
                # 逆張りシグナルが順張りモメンタムに負けて機能しないことが分かっているため、
                # 極致的シグナルの判定でこのレジームを考慮する。
                if len(close) >= 75:
                    ma75 = close.rolling(window=75).mean().iloc[-1]
                    if not pd.isna(ma75):
                        golden_cross_regime = bool(ma25 > ma75)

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

    # バックテスト検証(core/signal_backtest.py, 100銘柄×3年、保有1週間〜3ヶ月の5ホライゾンで検証)により、
    # 「材料出尽くし警戒」「利益確定目安」「強い利益確定シグナル」「短期ショート」の4つの逆張り売り解釈は
    # 全て、保有期間を延ばすほど勝率が下がり平均リターンがプラス方向に拡大する(3ヶ月後勝率30〜41%・平均
    # +5〜8%)ことが判明し、売りシグナルとしては廃止した。一方、同じ技術パターンを反転させ
    # 「モメンタム継続(買い)」として評価し直したところ、全パターンで安定した優位性が確認できた
    # (例: 25日線上方乖離3%超は n=14,774で1週間後52%→3ヶ月後63%と保有を延ばすほど改善)。
    # そのためこれらは「モメンタム継続」の買いシグナルとして採用する。
    # 「押し目買い(日経7万シナリオ)」(逆張り・安値圏からの反発)は引き続き最優先で維持する。
    #
    # 市場全体の下落レジームフィルター: run_regime_backtest.pyによる2024年8月急落期間の検証で、
    # モメンタム継続系は市場全体が下落トレンドの時に勝率39〜41%まで崩壊し平均リターンも
    # マイナスに転じることが確認された。そのため日経平均自体が下落トレンド(25日線<75日線)の
    # 時、あるいは判定不能(データ不足)の時は、モメンタム継続系シグナルの発火を停止する。
    # 押し目買いは同じ検証で急落期間の方がむしろ成績が良かったため、レジームに関わらず維持する。
    market_uptrend_ok = (market_downtrend_regime is False)

    if "GW警戒(ポジション非保持推奨)" in signals:
        extreme_signal = "GW休止(リスク回避)"
    elif "中長期押し目買い(安値圏+下影線)" in signals:
        extreme_signal = "押し目買い(日経7万シナリオ)"
    elif "利益確定目安(25日線上方乖離3%超)" in signals and "短期売り仕込み(高値圏+上影線)" in signals and market_uptrend_ok:
        extreme_signal = "モメンタム継続(過熱+高値圏陽線基調)"
    elif "決算集中期(ボラティリティ・PEAD狙い)" in signals and "大口買い集め検知(出来高+下髭)" in signals:
        extreme_signal = "決算PEAD狙い(大口介入)"
    elif "材料出尽くし警戒(短期急騰+25日線乖離3%超)" in signals and market_uptrend_ok:
        extreme_signal = "モメンタム継続(材料出尽くしでも上昇)"
    elif "利益確定目安(25日線上方乖離3%超)" in signals and market_uptrend_ok:
        extreme_signal = "モメンタム継続(25日線上方乖離)"
    elif "短期売り仕込み(高値圏+上影線)" in signals and market_uptrend_ok:
        extreme_signal = "モメンタム継続(高値圏陽線基調)"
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
    # 旧: ATR×1損切り/ATR×1.5利確の固定幅exitを使っていたが、core/exit_backtest.py での
    # 100銘柄×3年バックテストにより、このATR固定ルールは5シグナル中ほぼ全てで最も成績が悪い
    # (勝ちトレードを早く切りすぎてプロフィットファクターが低い)ことが判明した。
    # モメンタム継続系は「5日線が25日線を割るまで」トレンドを追う方が、押し目買いは
    # 「20営業日固定で機械的に決済」する方が、いずれも平均リターン・プロフィットファクターで
    # 明確に優れていたため、シグナル別の推奨exitルールに置き換える。
    # ATRの損切り水準自体は急落時の最終防衛ラインの参考値として残す。
    stop_loss = None
    if atr_14 and close_price:
        stop_loss = close_price - (atr_14 * 1.0)

    # 結果を保存
    # 以前は静的スナップショット(script.js)由来の「みんかぶ判断/目標株価」を格納していたが、
    # 動的なユニバース(全銘柄)には対応するみんかぶデータが存在しないため、
    # 実際に取得できるデータ(ROE/PBR・Yahoo感情・テクニカル)から算出する
    # 独自ロジックの総合判断(extreme_signal)に置き換えている。
    row = {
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
        '中期上昇トレンド中(GC)': golden_cross_regime,
        '検出シグナル一覧': ", ".join(signals) if signals else "なし",
        '【極致的シグナル】': extreme_signal,
        'ATR(14日)': round(atr_14, 2) if atr_14 is not None and not pd.isna(atr_14) else None,
        '緊急ロスカット目安(ATR-1倍)': round(stop_loss) if stop_loss is not None and not pd.isna(stop_loss) else None,
        '市場下落レジーム中': market_downtrend_regime,
        '推奨エグジット': recommend_exit_text(extreme_signal, market_downtrend_regime),
        '取得日': datetime.date.today().isoformat(),
    }
    composite = compute_composite_score(row)
    row['複合スコア'] = composite['score']
    row['星評価'] = composite['stars']
    row['スコア内訳'] = "; ".join(composite['breakdown']) if composite['breakdown'] else "なし"
    results.append(row)
    if len(results) % CHECKPOINT_INTERVAL == 0:
        _save_checkpoint()

    print("OK")

    # サーバー負荷とBOT検知（500エラー）を避けるためのランダムな待機時間 (1.5〜3秒)
    time.sleep(random.uniform(1.5, 3.0))

# 全銘柄処理完了時点の最終状態も保存しておく(次回同日再実行時に全件スキップ判定できるように)
_save_checkpoint()

df = pd.DataFrame(results)

# --- バッチ分割時の結果蓄積 ---
# --batch-countで分割実行している場合、今回スキャンした銘柄だけでは全体を代表できないため、
# 過去バッチの結果(data_cache/accumulated_scan_<market>.csv)と統合する。
# 今回スキャンした銘柄は最新データで上書きし、それ以外は前回までの蓄積(取得日が古い)を維持する。
# これにより、レポートは常に「直近1バッチサイクル分の全銘柄」を反映する。
if args.batch_count > 1 and not df.empty:
    accumulated_path = os.path.join(YAHOO_CACHE_DIR, f"accumulated_scan_{args.market}.csv")
    try:
        accumulated_df = pd.read_csv(accumulated_path, dtype={'銘柄コード': str})
    except Exception:
        accumulated_df = pd.DataFrame()

    if not accumulated_df.empty:
        accumulated_df = accumulated_df[~accumulated_df['銘柄コード'].isin(df['銘柄コード'])]
        df = pd.concat([accumulated_df, df], ignore_index=True)

    os.makedirs(YAHOO_CACHE_DIR, exist_ok=True)
    df.to_csv(accumulated_path, index=False, encoding='utf-8-sig')
    print(f"バッチ蓄積: 累積{len(df)}銘柄分(うち今回新規取得{len(results)}件)のデータでレポートを作成します。", flush=True)

# バックテスト検証済みの勝率があれば【極致的シグナル】に付記する別列を追加
# (フィルタ条件には元の【極致的シグナル】列をそのまま使うため、ここでは表示用の別列にする)
if not df.empty:
    df['シグナル検証'] = df['【極致的シグナル】'].apply(annotate_signal)

# --- 買いシグナル銘柄のフィルタリング ---
# 条件:
# 1. 独自ロジックの総合判断(【極致的シグナル】)が強気系(BULLISH_EXTREME_SIGNALS)
# 2. PER・PBRがマイナスではない（欠損値も除外）
# 3. Yahoo 買いたい(%) が 売りたい(%) よりも多い（Yahoo感情データがある場合のみ）
filtered_df = df[
    (df['【極致的シグナル】'].isin(BULLISH_EXTREME_SIGNALS)) &
    (df['PER(倍)'].fillna(-1) >= 0) &
    (df['PBR(倍)'].fillna(-1) >= 0) &
    (df['Yahoo 買いたい(%)'].fillna(0) > df['Yahoo 売りたい(%)'].fillna(100))
]

# --- 売りシグナル銘柄のフィルタリング ---
# 条件は買いシグナルの逆(弱気系シグナル + Yahoo感情も売り優勢)
sell_filtered_df = df[
    (df['【極致的シグナル】'].isin(BEARISH_EXTREME_SIGNALS)) &
    (df['PER(倍)'].fillna(-1) >= 0) &
    (df['PBR(倍)'].fillna(-1) >= 0) &
    (df['Yahoo 売りたい(%)'].fillna(0) > df['Yahoo 買いたい(%)'].fillna(100))
]

print(f"\n==================================================")
print(f"【AIアナリスト 厳選銘柄】 買い{len(filtered_df)}件 / 売り{len(sell_filtered_df)}件 抽出されました")
print(f"==================================================")
if not filtered_df.empty:
    with pd.option_context('display.max_rows', None, 'display.max_columns', None, 'display.width', 1000):
        print("[買いシグナル]")
        print(filtered_df[['銘柄コード', '銘柄名', '【極致的シグナル】', 'ROE(%)', 'PBR(倍)', 'Yahoo 買いたい(%)']].to_string(index=False))
if not sell_filtered_df.empty:
    with pd.option_context('display.max_rows', None, 'display.max_columns', None, 'display.width', 1000):
        print("[売りシグナル]")
        print(sell_filtered_df[['銘柄コード', '銘柄名', '【極致的シグナル】', 'ROE(%)', 'PBR(倍)', 'Yahoo 売りたい(%)']].to_string(index=False))
print(f"==================================================\n")

output_xlsx = "minkabu_analysis_report.xlsx"
filtered_xlsx = "minkabu_filtered_report.xlsx"
sell_xlsx = "minkabu_sell_signal_report.xlsx"

try:
    df.to_excel(output_xlsx, index=False)
    filtered_df.to_excel(filtered_xlsx, index=False)
    sell_filtered_df.to_excel(sell_xlsx, index=False)
    print(f"・全件レポートを '{output_xlsx}' に保存しました。")
    print(f"・買いシグナル厳選レポートを '{filtered_xlsx}' に保存しました。")
    print(f"・売りシグナル厳選レポートを '{sell_xlsx}' に保存しました。")
except Exception as e:
    print(f"\nExcelの保存に失敗しました({e})。代わりにCSVで保存します。")
    output_csv = "minkabu_analysis_report.csv"
    filtered_csv = "minkabu_filtered_report.csv"
    sell_csv = "minkabu_sell_signal_report.csv"
    df.to_csv(output_csv, index=False, encoding='utf-8-sig')
    filtered_df.to_csv(filtered_csv, index=False, encoding='utf-8-sig')
    sell_filtered_df.to_csv(sell_csv, index=False, encoding='utf-8-sig')
    print(f"・全件レポートを '{output_csv}' に保存しました。")
    print(f"・買いシグナル厳選レポートを '{filtered_csv}' に保存しました。")
    print(f"・売りシグナル厳選レポートを '{sell_csv}' に保存しました。")

# --- 新規シグナルの検出とDiscord/メール通知 ---
# 前回実行時の通知済み銘柄と比較し、「新規に出現した」「シグナル内容が変わった」銘柄のみ通知する
# (毎回同じ銘柄を通知し続けると通知疲れするため)。
state = load_notified_state()
prev_buy = state.get("buy", {})
prev_sell = state.get("sell", {})

new_buy_rows = [
    row for row in filtered_df.to_dict("records")
    if prev_buy.get(str(row['銘柄コード'])) != row['【極致的シグナル】']
]
new_sell_rows = [
    row for row in sell_filtered_df.to_dict("records")
    if prev_sell.get(str(row['銘柄コード'])) != row['【極致的シグナル】']
]

notify_from_env(
    new_buy_rows,
    new_sell_rows,
    meta={
        "market": args.market,
        "universe_size": len(stocks_data),
        "nt_ratio_rising": nt_ratio_rising,
        "note": "PER/PBR/ROEは取得時点のスナップショット。シグナルの検証済み勝率は"
                "minkabu_analysis_report.xlsxの「シグナル検証」列、または未検証の場合は"
                "run_signal_backtest.pyの実行を推奨。投資助言ではありません。",
    },
)

save_notified_state({
    "buy": {str(r['銘柄コード']): r['【極致的シグナル】'] for r in filtered_df.to_dict("records")},
    "sell": {str(r['銘柄コード']): r['【極致的シグナル】'] for r in sell_filtered_df.to_dict("records")},
})
