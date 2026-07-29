import streamlit as st
import pandas as pd
import numpy as np
import json
import re
import time
import requests
from bs4 import BeautifulSoup
import yfinance as yf
import datetime
import random
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path
import os
from dotenv import load_dotenv

# 環境変数読み込み
load_dotenv()

# Claude APIクライアント（オプション機能）
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
if ANTHROPIC_API_KEY:
    try:
        from anthropic import Anthropic
        claude_client = Anthropic(api_key=ANTHROPIC_API_KEY)
        CLAUDE_AVAILABLE = True
    except ImportError:
        CLAUDE_AVAILABLE = False
        st.sidebar.warning("⚠️ anthropic ライブラリがインストールされていません。AI機能は無効です。")
else:
    CLAUDE_AVAILABLE = False

# ページ設定
st.set_page_config(
    page_title="株式売買シグナル分析ダッシュボード（AI強化版）",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

# カスタムCSS
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
    }
    .signal-card {
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
        border-left: 4px solid #1f77b4;
    }
    .buy-signal {
        background-color: #d4edda;
        border-left-color: #28a745;
    }
    .sell-signal {
        background-color: #f8d7da;
        border-left-color: #dc3545;
    }
    .neutral-signal {
        background-color: #fff3cd;
        border-left-color: #ffc107;
    }
    .ai-report {
        background-color: #f0f8ff;
        padding: 1.5rem;
        border-radius: 0.5rem;
        border-left: 4px solid #4169e1;
        margin: 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# ヘッダー
st.markdown('<div class="main-header">📈 株式売買シグナル分析ダッシュボード（AI強化版）</div>', unsafe_allow_html=True)

if CLAUDE_AVAILABLE:
    st.success("🤖 Claude AI 機能が有効です")
else:
    st.info("💡 Claude AI 機能を使用するには、.env ファイルに ANTHROPIC_API_KEY を設定してください")

# サイドバー
st.sidebar.title("⚙️ 設定")
st.sidebar.markdown("---")

# 分析モード選択
analysis_mode = st.sidebar.radio(
    "分析モード",
    ["💾 保存済みデータを表示", "🔄 最新データを取得（時間がかかります）"]
)

# ユーザーエージェント設定
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept-Language': 'ja,en-US;q=0.9,en;q=0.8',
}

def safe_float(val):
    """文字列を安全にfloatに変換"""
    try:
        return float(str(val).replace(',', ''))
    except:
        return None

@st.cache_data(ttl=3600)
def load_stock_data_from_js(js_file_path):
    """script.jsから銘柄データを読み込む"""
    try:
        with open(js_file_path, "r", encoding="utf-8") as f:
            js_content = f.read()
        
        pattern = re.compile(r"\{r:\d+,c:'(\d+)',n:'(.*?)',j:'(.*?)',s:(\d+),t:(\d+),price:(\d+),target:(.*?)\}")
        stocks_data = re.findall(pattern, js_content)
        return stocks_data
    except FileNotFoundError:
        return None

def analyze_stock(code, name, j_str, s_val, t_val, price, target, nt_ratio, progress_bar=None, status_text=None):
    """個別銘柄の詳細分析"""
    
    # 判断の日本語化
    if j_str == 'strong':
        minkabu_judge = "強気買い"
    elif j_str == 'buy':
        minkabu_judge = "買い"
    else:
        minkabu_judge = "中立/売り"
    
    strong_buy_ratio = round(s_val / t_val * 100) if t_val > 0 else 0
    
    if status_text:
        status_text.text(f"解析中: {code} {name}")
    
    # Yahoo Finance からスクレイピング
    yahoo_url = f"https://finance.yahoo.co.jp/quote/{code}.T"
    per, pbr, roe_html, buy_pct, sell_pct = None, None, None, None, None
    
    try:
        res = requests.get(yahoo_url, headers=HEADERS, timeout=10)
        res.raise_for_status()
        html = res.text
        
        per_match = re.search(r'PER.*?（会社予想）.*?class="[^"]*_DataListItem__value[^"]*">([^<]+)</span>', html)
        pbr_match = re.search(r'PBR.*?（実績）.*?class="[^"]*_DataListItem__value[^"]*">([^<]+)</span>', html)
        roe_match = re.search(r'ROE.*?（実績）.*?class="[^"]*_DataListItem__value[^"]*">([^<]+)</span>', html)
        emo_match = re.search(r'強く買いたい\s*([\d\.]+)%.*?買いたい\s*([\d\.]+)%.*?様子見\s*([\d\.]+)%.*?売りたい\s*([\d\.]+)%.*?強く売りたい\s*([\d\.]+)%', html)
        
        per = safe_float(per_match.group(1)) if per_match else None
        pbr = safe_float(pbr_match.group(1)) if pbr_match else None
        roe_str = roe_match.group(1).replace('%', '').strip() if roe_match else None
        roe_html = safe_float(roe_str) / 100 if roe_str else None
        
        if emo_match:
            buy_val = float(emo_match.group(1)) + float(emo_match.group(2))
            sell_val = float(emo_match.group(4)) + float(emo_match.group(5))
            buy_pct = int(round(buy_val))
            sell_pct = int(round(sell_val))
    except Exception as e:
        pass
    
    # yfinance からデータ取得
    atr_14, close_price, roe = None, price, roe_html
    vol_surge, is_lower_shadow, is_upper_shadow = False, False, False
    is_high_zone, is_low_zone = False, False
    ma25_dev, return_10d, is_return_10d_excessive = None, None, False
    
    try:
        yf_ticker = f"{code}.T"
        hist = yf.download(yf_ticker, period="3mo", progress=False)
        
        if not hist.empty:
            high = hist['High'].squeeze()
            low = hist['Low'].squeeze()
            close = hist['Close'].squeeze()
            open_p = hist['Open'].squeeze()
            volume = hist['Volume'].squeeze()
            
            # ATR計算
            prev_close = close.shift(1)
            tr1 = high - low
            tr2 = abs(high - prev_close)
            tr3 = abs(low - prev_close)
            tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
            atr_series = tr.rolling(window=14).mean()
            atr_14 = float(atr_series.iloc[-1])
            close_price = float(close.iloc[-1])
            
            # 出来高急増検知
            avg_vol_5d = volume.tail(6).head(5).mean() if len(volume) >= 6 else volume.mean()
            latest_vol = volume.iloc[-1]
            vol_surge = latest_vol > (avg_vol_5d * 2.0) if avg_vol_5d > 0 else False
            
            # ローソク足パターン
            latest_open = open_p.iloc[-1]
            latest_close = close.iloc[-1]
            latest_high = high.iloc[-1]
            latest_low = low.iloc[-1]
            
            body_size = abs(latest_close - latest_open)
            lower_shadow = min(latest_close, latest_open) - latest_low
            upper_shadow = latest_high - max(latest_close, latest_open)
            
            is_lower_shadow = lower_shadow > (body_size * 2) and lower_shadow > 0
            is_upper_shadow = upper_shadow > (body_size * 2) and upper_shadow > 0
            
            # 高値圏・安値圏判定
            period_high = high.max()
            period_low = low.min()
            price_range = period_high - period_low
            
            if price_range > 0:
                position_pct = (latest_close - period_low) / price_range
                is_high_zone = position_pct >= 0.7
                is_low_zone = position_pct <= 0.3
            
            # 25日移動平均線乖離率
            if len(close) >= 25:
                ma25 = close.rolling(window=25).mean().iloc[-1]
                ma25_dev = ((latest_close - ma25) / ma25) * 100
            
            # 10日リターン
            if len(close) >= 11:
                close_10d_ago = close.iloc[-11]
                return_10d = ((latest_close - close_10d_ago) / close_10d_ago) * 100
                daily_pct_change = close.pct_change(fill_method=None).dropna()
                std_10d = daily_pct_change.std() * (10 ** 0.5) * 100
                is_return_10d_excessive = (return_10d > (2 * std_10d)) if std_10d > 0 else False
    except Exception as e:
        pass
    
    # PBROEモデル
    theoretical_pbr, pbr_diff = None, None
    if roe is not None:
        roe_pct = roe * 100
        theoretical_pbr = (0.38 * roe_pct) - 1.54
        theoretical_pbr = max(1.0, theoretical_pbr)
        if pbr is not None:
            pbr_diff = pbr - theoretical_pbr
    
    # シグナル判定
    signals = []
    today_date = datetime.date.today()
    
    # GW期間
    is_gw_period = (today_date.month == 4 and today_date.day >= 25) or (today_date.month == 5 and today_date.day <= 6)
    if is_gw_period:
        signals.append("GW警戒(ポジション非保持推奨)")
    
    # 決算集中期
    if today_date.month in [3, 5, 8, 11]:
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
    if nt_ratio is not None and nt_ratio > 14.5:
        signals.append("NT倍率警戒")
    
    # 極致的シグナル
    extreme_signal = "中立"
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
    
    # リスク管理
    stop_loss, take_profit = None, None
    if atr_14 and close_price:
        stop_loss = close_price - (atr_14 * 1.0)
        take_profit = close_price + (atr_14 * 1.5)
    
    return {
        '銘柄コード': code,
        '銘柄名': name,
        '現在値(円)': round(close_price) if close_price else None,
        'みんかぶ目標株価': round(target) if target else None,
        'みんかぶ判断': minkabu_judge,
        'みんかぶ強気買い比率(%)': strong_buy_ratio,
        'PER(倍)': per,
        'PBR(倍)': pbr,
        'Yahoo 買いたい(%)': buy_pct,
        'Yahoo 売りたい(%)': sell_pct,
        'ROE(%)': round(roe * 100, 2) if roe else None,
        '理論PBR(倍)': round(theoretical_pbr, 2) if theoretical_pbr else None,
        '25日線乖離率(%)': round(ma25_dev, 2) if ma25_dev else None,
        '検出シグナル一覧': ", ".join(signals) if signals else "なし",
        '【極致的シグナル】': extreme_signal,
        'ATR(14日)': round(atr_14, 2) if atr_14 else None,
        '★ロスカット(ATR-1倍)': round(stop_loss) if stop_loss else None,
        '★利益確定(ATR+1.5倍)': round(take_profit) if take_profit else None,
    }

def get_nt_ratio():
    """NT倍率を取得"""
    try:
        macro_data = yf.download(['^N225', '^TOPX'], period="5d", progress=False)['Close']
        if not macro_data.empty:
            latest_n225 = macro_data['^N225'].dropna().iloc[-1] if '^N225' in macro_data.columns else None
            latest_topx = macro_data['^TOPX'].dropna().iloc[-1] if '^TOPX' in macro_data.columns else None
            
            if latest_n225 and latest_topx and latest_topx > 0:
                return float(latest_n225 / latest_topx)
    except:
        pass
    return None

def generate_stock_report_with_claude(stock_data):
    """Claude APIを使用して個別銘柄の詳細レポートを生成"""
    if not CLAUDE_AVAILABLE:
        return "Claude API が設定されていません。"
    
    prompt = f"""あなたは経験豊富な株式アナリストです。以下の銘柄データを分析し、個人投資家向けの詳細レポートを作成してください。

# 銘柄データ
- 銘柄コード: {stock_data['銘柄コード']}
- 銘柄名: {stock_data['銘柄名']}
- 現在値: ¥{stock_data['現在値(円)']:,} 円
- みんかぶ目標株価: ¥{stock_data['みんかぶ目標株価']:,} 円
- みんかぶ判断: {stock_data['みんかぶ判断']}
- 強気買い比率: {stock_data['みんかぶ強気買い比率(%)']}%
- PER: {stock_data['PER(倍)']} 倍
- PBR: {stock_data['PBR(倍)']} 倍
- ROE: {stock_data['ROE(%)']}%
- 理論PBR: {stock_data['理論PBR(倍)']} 倍
- Yahoo 買いたい: {stock_data['Yahoo 買いたい(%)']}%
- Yahoo 売りたい: {stock_data['Yahoo 売りたい(%)']}%
- 検出シグナル: {stock_data['検出シグナル一覧']}
- 極致的シグナル: {stock_data['【極致的シグナル】']}
- ATR(14日): {stock_data['ATR(14日)']}
- ロスカット: ¥{stock_data['★ロスカット(ATR-1倍)']:,} 円
- 利益確定: ¥{stock_data['★利益確定(ATR+1.5倍)']:,} 円

# 出力形式
以下のMarkdown形式で、簡潔かつ実践的なレポートを作成してください：

## 📊 投資判断サマリー
（買い推奨 / 様子見 / 売り検討 のいずれかを明確に記載し、その理由を2-3行で）

## 💰 バリュエーション分析
（PER、PBR、ROEから見た割安・割高の判定）

## 📈 テクニカル分析
（シグナル、価格位置、トレンドの分析）

## ⚠️ リスク要因
（この銘柄に投資する際の注意点）

## 🎯 具体的な投資戦略
- エントリー価格: （推奨する購入価格）
- ロスカット: ¥{stock_data['★ロスカット(ATR-1倍)']:,} 円 (-X.X%)
- 利益確定: ¥{stock_data['★利益確定(ATR+1.5倍)']:,} 円 (+X.X%)
- 投資期間: （短期/中期/長期）

200文字以内で簡潔にまとめてください。
"""
    
    try:
        with st.spinner("🤖 Claude がレポートを生成中..."):
            message = claude_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=2000,
                temperature=0.7,
                messages=[{"role": "user", "content": prompt}]
            )
            return message.content[0].text
    except Exception as e:
        return f"エラー: {str(e)}"

def compare_stocks_with_claude(stocks_data):
    """複数銘柄の比較分析をClaude APIで生成"""
    if not CLAUDE_AVAILABLE:
        return "Claude API が設定されていません。"
    
    stocks_summary = "\n".join([
        f"- {s['銘柄名']}({s['銘柄コード']}): {s['【極致的シグナル】']}, ROE {s['ROE(%)']}%, PBR {s['PBR(倍)']}倍"
        for s in stocks_data
    ])
    
    prompt = f"""以下の{len(stocks_data)}銘柄を比較分析し、どの銘柄が最も投資価値が高いか順位付けしてください。

# 銘柄一覧
{stocks_summary}

# 出力形式
## 🏆 推奨順位
1. 銘柄名 - 理由（50文字以内）
2. 銘柄名 - 理由（50文字以内）
...

## 📊 比較分析
（各銘柄の強み・弱みを簡潔に比較）

300文字以内でまとめてください。
"""
    
    try:
        with st.spinner("🤖 Claude が比較分析中..."):
            message = claude_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=1500,
                temperature=0.7,
                messages=[{"role": "user", "content": prompt}]
            )
            return message.content[0].text
    except Exception as e:
        return f"エラー: {str(e)}"

def generate_portfolio_with_claude(df, budget=1000000):
    """ポートフォリオ提案をClaude APIで生成"""
    if not CLAUDE_AVAILABLE:
        return "Claude API が設定されていません。"
    
    # 厳選銘柄から上位10銘柄を抽出
    top_stocks = df.nlargest(10, 'ROE(%)')
    
    stocks_info = "\n".join([
        f"- {row['銘柄名']}({row['銘柄コード']}): 現在値¥{row['現在値(円)']:,}, ROE {row['ROE(%)']}%, シグナル: {row['【極致的シグナル】']}"
        for _, row in top_stocks.iterrows()
    ])
    
    prompt = f"""投資予算¥{budget:,}円で、以下の銘柄からバランスの良いポートフォリオを提案してください。

# 候補銘柄
{stocks_info}

# 制約条件
- 予算: ¥{budget:,}円
- 分散投資を重視（3-5銘柄）
- リスク管理を考慮

# 出力形式
## 💼 ポートフォリオ提案

| 銘柄名 | 株数 | 投資額 | 比率 |
|--------|------|--------|------|
| ... | ... | ¥... | ...% |

**合計**: ¥... (予算の...%)

## 📌 ポートフォリオの特徴
（リスク分散、期待リターン、投資戦略を2-3行で）

300文字以内でまとめてください。
"""
    
    try:
        with st.spinner("🤖 Claude がポートフォリオを最適化中..."):
            message = claude_client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=2000,
                temperature=0.7,
                messages=[{"role": "user", "content": prompt}]
            )
            return message.content[0].text
    except Exception as e:
        return f"エラー: {str(e)}"

# メイン処理
if analysis_mode == "💾 保存済みデータを表示":
    st.sidebar.info("📊 保存済みのExcelファイルを読み込んでいます...")
    
    try:
        df = pd.read_excel("minkabu_analysis_report.xlsx")
        filtered_df = pd.read_excel("minkabu_filtered_report.xlsx")
        
        st.success(f"✅ データ読み込み完了！（全{len(df)}銘柄、厳選{len(filtered_df)}銘柄）")
        
    except FileNotFoundError:
        st.error("❌ 保存済みデータが見つかりません。先に「最新データを取得」を実行してください。")
        st.stop()

else:
    # 最新データを取得（既存のコードと同じ）
    st.sidebar.warning("⚠️ データ取得には20〜30分かかります")
    
    js_file_path = "script.js"
    stocks_data = load_stock_data_from_js(js_file_path)
    
    if not stocks_data:
        st.error("❌ script.js が見つかりません")
        st.stop()
    
    with st.spinner("NT倍率を取得中..."):
        nt_ratio = get_nt_ratio()
        if nt_ratio:
            st.sidebar.success(f"NT倍率: {nt_ratio:.2f}")
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    
    results = []
    total = len(stocks_data)
    
    for idx, (code, name, j_str, s_str, t_str, price_str, target_str) in enumerate(stocks_data):
        target = safe_float(target_str) if target_str and target_str != 'null' else None
        price = safe_float(price_str)
        s_val = int(s_str)
        t_val = int(t_str)
        
        result = analyze_stock(code, name, j_str, s_val, t_val, price, target, nt_ratio, progress_bar, status_text)
        results.append(result)
        
        progress_bar.progress((idx + 1) / total)
        time.sleep(random.uniform(1.5, 3.0))
    
    df = pd.DataFrame(results)
    
    filtered_df = df[
        (df['みんかぶ判断'] == '強気買い') &
        (df['みんかぶ強気買い比率(%)'].fillna(0) >= 51) &
        (df['PER(倍)'].fillna(-1) >= 0) &
        (df['PBR(倍)'].fillna(-1) >= 0) &
        (df['Yahoo 買いたい(%)'].fillna(0) > df['Yahoo 売りたい(%)'].fillna(100))
    ]
    
    df.to_excel("minkabu_analysis_report.xlsx", index=False)
    filtered_df.to_excel("minkabu_filtered_report.xlsx", index=False)
    
    progress_bar.empty()
    status_text.empty()
    st.success(f"✅ 分析完了！（全{len(df)}銘柄、厳選{len(filtered_df)}銘柄）")

# --- ダッシュボード表示 ---
st.markdown("---")

# タブ作成（AI機能追加）
tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "📊 全銘柄一覧", 
    "⭐ 厳選銘柄", 
    "📈 シグナル分析", 
    "💰 個別銘柄詳細",
    "🤖 AI分析（Claude）"
])

# タブ1〜4は既存と同じ（省略...前のコードと同じ内容）
with tab1:
    st.header("📊 全銘柄一覧")
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("総銘柄数", len(df))
    with col2:
        buy_count = len(df[df['みんかぶ判断'].str.contains('買い', na=False)])
        st.metric("買い推奨", buy_count)
    with col3:
        avg_roe = df['ROE(%)'].mean()
        st.metric("平均ROE", f"{avg_roe:.2f}%" if not pd.isna(avg_roe) else "N/A")
    with col4:
        avg_pbr = df['PBR(倍)'].mean()
        st.metric("平均PBR", f"{avg_pbr:.2f}" if not pd.isna(avg_pbr) else "N/A")
    
    col1, col2 = st.columns(2)
    with col1:
        signal_filter = st.multiselect(
            "極致的シグナルでフィルター",
            options=df['【極致的シグナル】'].unique().tolist()
        )
    with col2:
        judge_filter = st.multiselect(
            "みんかぶ判断でフィルター",
            options=df['みんかぶ判断'].unique().tolist()
        )
    
    display_df = df.copy()
    if signal_filter:
        display_df = display_df[display_df['【極致的シグナル】'].isin(signal_filter)]
    if judge_filter:
        display_df = display_df[display_df['みんかぶ判断'].isin(judge_filter)]
    
    st.dataframe(display_df, use_container_width=True, height=600)
    
    csv = display_df.to_csv(index=False, encoding='utf-8-sig')
    st.download_button(
        label="📥 CSVダウンロード",
        data=csv,
        file_name="minkabu_analysis.csv",
        mime="text/csv"
    )

with tab2:
    st.header("⭐ 厳選銘柄（AIアナリスト推奨）")
    
    st.info(f"""
    **抽出条件:**
    - みんかぶ判断: 強気買い
    - 強気買い比率: 51%以上
    - PER・PBR: 0以上
    - Yahoo 買いたい > 売りたい
    
    **抽出結果: {len(filtered_df)}銘柄**
    """)
    
    if len(filtered_df) > 0:
        display_cols = ['銘柄コード', '銘柄名', '現在値(円)', '【極致的シグナル】', 
                       'ROE(%)', 'PBR(倍)', 'Yahoo 買いたい(%)', 
                       '★ロスカット(ATR-1倍)', '★利益確定(ATR+1.5倍)']
        
        st.dataframe(filtered_df[display_cols], use_container_width=True, height=600)
        
        csv = filtered_df.to_csv(index=False, encoding='utf-8-sig')
        st.download_button(
            label="📥 厳選銘柄CSVダウンロード",
            data=csv,
            file_name="minkabu_filtered.csv",
            mime="text/csv"
        )
    else:
        st.warning("条件に合致する銘柄が見つかりませんでした。")

with tab3:
    st.header("📈 シグナル分析")
    
    signal_counts = df['【極致的シグナル】'].value_counts()
    
    fig = px.bar(
        x=signal_counts.index,
        y=signal_counts.values,
        labels={'x': 'シグナル', 'y': '銘柄数'},
        title="極致的シグナル別 銘柄分布",
        color=signal_counts.values,
        color_continuous_scale='RdYlGn_r'
    )
    fig.update_layout(showlegend=False, height=500)
    st.plotly_chart(fig, use_container_width=True)
    
    st.subheader("📋 シグナル別銘柄一覧")
    
    selected_signal = st.selectbox(
        "シグナルを選択",
        options=signal_counts.index.tolist()
    )
    
    signal_stocks = df[df['【極致的シグナル】'] == selected_signal]
    st.dataframe(
        signal_stocks[['銘柄コード', '銘柄名', '現在値(円)', 'ROE(%)', 'PBR(倍)', '検出シグナル一覧']],
        use_container_width=True
    )

with tab4:
    st.header("💰 個別銘柄詳細分析")
    
    stock_list = df['銘柄コード'].astype(str) + " - " + df['銘柄名']
    selected_stock = st.selectbox("銘柄を選択", options=stock_list.tolist())
    
    if selected_stock:
        code = selected_stock.split(" - ")[0]
        stock_data = df[df['銘柄コード'] == code].iloc[0]
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("現在値", f"¥{stock_data['現在値(円)']:,.0f}" if pd.notna(stock_data['現在値(円)']) else "N/A")
        with col2:
            st.metric("目標株価", f"¥{stock_data['みんかぶ目標株価']:,.0f}" if pd.notna(stock_data['みんかぶ目標株価']) else "N/A")
        with col3:
            st.metric("ROE", f"{stock_data['ROE(%)']:.2f}%" if pd.notna(stock_data['ROE(%)']) else "N/A")
        with col4:
            st.metric("PBR", f"{stock_data['PBR(倍)']:.2f}" if pd.notna(stock_data['PBR(倍)']) else "N/A")
        
        st.markdown("### 🎯 極致的シグナル")
        signal = stock_data['【極致的シグナル】']
        
        if any(keyword in signal for keyword in ['買い', '押し目', '介入', '良好', 'PEAD']):
            st.markdown(f'<div class="signal-card buy-signal"><h3>🟢 {signal}</h3></div>', unsafe_allow_html=True)
        elif any(keyword in signal for keyword in ['売り', '警戒', '確定', '休止']):
            st.markdown(f'<div class="signal-card sell-signal"><h3>🔴 {signal}</h3></div>', unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="signal-card neutral-signal"><h3>🟡 {signal}</h3></div>', unsafe_allow_html=True)
        
        st.markdown("### 📊 検出シグナル詳細")
        signals_text = stock_data['検出シグナル一覧']
        if signals_text and signals_text != "なし":
            for signal in signals_text.split(", "):
                st.markdown(f"- {signal}")
        else:
            st.info("特筆すべきシグナルはありません")
        
        st.markdown("### 💰 リスク管理 (ATRベース)")
        
        current_price = stock_data['現在値(円)']
        stop_loss = stock_data['★ロスカット(ATR-1倍)']
        take_profit = stock_data['★利益確定(ATR+1.5倍)']
        
        if pd.notna(current_price) and pd.notna(stop_loss) and pd.notna(take_profit):
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("現在値", f"¥{current_price:,.0f}")
            with col2:
                loss_pct = ((stop_loss - current_price) / current_price) * 100
                st.metric("ロスカット", f"¥{stop_loss:,.0f}", f"{loss_pct:.2f}%", delta_color="inverse")
            with col3:
                profit_pct = ((take_profit - current_price) / current_price) * 100
                st.metric("利益確定", f"¥{take_profit:,.0f}", f"{profit_pct:.2f}%")
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=['ロスカット', '現在値', '利益確定'],
                y=[stop_loss, current_price, take_profit],
                mode='lines+markers',
                marker=dict(size=15, color=['red', 'blue', 'green']),
                line=dict(color='gray', dash='dash')
            ))
            fig.update_layout(
                title="価格レベル",
                yaxis_title="価格 (円)",
                height=300,
                showlegend=False
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.warning("ATRデータが不足しています")

# 新しいAI分析タブ
with tab5:
    st.header("🤖 AI分析（Claude）")
    
    if not CLAUDE_AVAILABLE:
        st.error("❌ Claude API が設定されていません。")
        st.info("""
        **設定方法:**
        1. `.env` ファイルを作成
        2. `ANTHROPIC_API_KEY=your_api_key` を追加
        3. アプリを再起動
        """)
    else:
        ai_function = st.selectbox(
            "AI機能を選択",
            [
                "📄 個別銘柄の詳細レポート生成",
                "🔍 複数銘柄の比較分析",
                "💼 ポートフォリオ提案"
            ]
        )
        
        if ai_function == "📄 個別銘柄の詳細レポート生成":
            st.subheader("📄 個別銘柄の詳細レポート")
            
            stock_list = df['銘柄コード'].astype(str) + " - " + df['銘柄名']
            selected_stock_ai = st.selectbox("銘柄を選択", options=stock_list.tolist(), key="ai_stock")
            
            if st.button("🤖 Claude でレポート生成", type="primary"):
                code = selected_stock_ai.split(" - ")[0]
                code = str(code).strip()
                matching = df[df['銘柄コード'].astype(str) == code]
                if len(matching) == 0:
                    st.error(f'銘柄 {code} が見つかりません')
                    st.stop()
                stock_data = matching.iloc[0].to_dict().to_dict()
                
                report = generate_stock_report_with_claude(stock_data)
                
                st.markdown(f'<div class="ai-report">{report}</div>', unsafe_allow_html=True)
        
        elif ai_function == "🔍 複数銘柄の比較分析":
            st.subheader("🔍 複数銘柄の比較分析")
            
            stock_list = df['銘柄コード'].astype(str) + " - " + df['銘柄名']
            selected_stocks_compare = st.multiselect(
                "比較する銘柄を選択（2〜5銘柄）",
                options=stock_list.tolist(),
                max_selections=5
            )
            
            if len(selected_stocks_compare) >= 2 and st.button("🤖 Claude で比較分析", type="primary"):
                codes = [s.split(" - ")[0] for s in selected_stocks_compare]
                stocks_data = [df[df['銘柄コード'] == code].iloc[0].to_dict() for code in codes]
                
                comparison = compare_stocks_with_claude(stocks_data)
                
                st.markdown(f'<div class="ai-report">{comparison}</div>', unsafe_allow_html=True)
        
        elif ai_function == "💼 ポートフォリオ提案":
            st.subheader("💼 ポートフォリオ提案")
            
            budget = st.number_input(
                "投資予算（円）",
                min_value=100000,
                max_value=100000000,
                value=1000000,
                step=100000
            )
            
            if st.button("🤖 Claude でポートフォリオ最適化", type="primary"):
                portfolio = generate_portfolio_with_claude(filtered_df, budget)
                
                st.markdown(f'<div class="ai-report">{portfolio}</div>', unsafe_allow_html=True)

# フッター
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: gray;'>
    <p>📈 株式売買シグナル分析ダッシュボード（AI強化版） v2.0</p>
    <p>データソース: みんかぶ、Yahoo Finance Japan、yfinance | AI: Claude Sonnet 4</p>
</div>
""", unsafe_allow_html=True)
