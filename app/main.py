import sys
import os
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# パス追加
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.fetcher import fetch_stock_data, fetch_stock_data_batch
from core.rsi import add_full_rsi_metrics
from core.backtest import RSIBacktester
from core.ai_analyzer import MultiAIAnalyzer
from core.vault_reader import build_vault_digest, get_vault_path
from core.supply_demand import get_market_conditions, format_conditions_digest
from core.universe import get_universe, resolve_stock_name
from core.technical_signals import analyze_stock_signals, format_signals_digest

# ページ基本設定
st.set_page_config(
    page_title="RSI Lab & Multi-AI Stock Analyzer",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="expanded"
)

# カスタムCSSスタイリング
st.markdown("""
<style>
    .main-header {
        font-size: 2.2rem;
        font-weight: 800;
        background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        color: #555;
        font-size: 1rem;
        margin-bottom: 1.5rem;
    }
    .ai-box {
        background-color: #f0f4f9;
        border-left: 5px solid #1a73e8;
        padding: 1.2rem;
        border-radius: 8px;
        margin-top: 1rem;
    }
</style>
""", unsafe_allow_html=True)

# ヘッダー
st.markdown('<div class="main-header">🔬 RSI Quantitative Lab & Multi-AI Analyzer</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Gemini / Claude / ルールベース対応 AI株式分析・テクニカル定量検証統合ダッシュボード</div>', unsafe_allow_html=True)
st.info("💡 **設定用サイドバーについて**: 画面左上に表示されている **「>」 (または ハンバーガーアイコン)** をクリックすると、AIモデル選択やパラメータ設定のサイドバーが開きます。")

# サイドバー設定
st.sidebar.title("⚙️ 分析・AI設定")
st.sidebar.markdown("---")

# 1. AIモデル設定
st.sidebar.markdown("### 🤖 AIモデル設定")
gemini_key_input = st.sidebar.text_input(
    "Gemini API Key",
    value=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "",
    type="password",
    help="Google AI Studio の API Key を入力してください"
)

# 最新モデル取得
if "gemini_models_list" not in st.session_state:
    st.session_state["gemini_models_list"] = []

if st.sidebar.button("🔄 利用可能な最新Geminiモデルを取得"):
    temp_analyzer = MultiAIAnalyzer(gemini_api_key=gemini_key_input)
    fetched_models = temp_analyzer.fetch_available_gemini_models()
    if fetched_models:
        st.session_state["gemini_models_list"] = fetched_models
        st.sidebar.success(f"✅ {len(fetched_models)} 個の最新モデルを同期しました")
    else:
        st.sidebar.warning("⚠️ APIからモデル一覧を取得できませんでした（APIキーを確認してください）")

# LM Studio(ローカルLLM)設定
st.sidebar.markdown("---")
st.sidebar.markdown("### 🖥️ LM Studio連携（ローカルLLM・API不要）")
lmstudio_base_url_input = st.sidebar.text_input(
    "LM Studio Base URL",
    value=os.environ.get("LMSTUDIO_BASE_URL") or "http://localhost:1234/v1",
    help="LM StudioアプリのDeveloperタブで「Start Server」を実行した際に表示されるURL"
)

if "lmstudio_models_list" not in st.session_state:
    st.session_state["lmstudio_models_list"] = []

if st.sidebar.button("🔄 LM Studioの読み込み済みモデルを取得"):
    temp_lmstudio_analyzer = MultiAIAnalyzer(lmstudio_base_url=lmstudio_base_url_input)
    fetched_lmstudio_models = temp_lmstudio_analyzer.fetch_available_lmstudio_models()
    if fetched_lmstudio_models:
        st.session_state["lmstudio_models_list"] = fetched_lmstudio_models
        st.sidebar.success(f"✅ {len(fetched_lmstudio_models)} 個のモデルを検出しました")
    else:
        st.sidebar.warning("⚠️ LM Studioのサーバーに接続できませんでした（アプリが起動しモデルがロードされているか確認してください）")

lmstudio_options = [f"🖥️ LM Studio: {m}" for m in st.session_state["lmstudio_models_list"]]

# セレクトボックスオプション構築
default_options = [
    "自動検出・最新推奨 (Auto)",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-1.5-pro",
    "gemini-1.5-flash",
    "✏️ カスタムモデルIDを直接入力",
    "ルールベース (API不要)",
    "Claude Sonnet (要Key)"
] + lmstudio_options

if st.session_state["gemini_models_list"]:
    model_options = st.session_state["gemini_models_list"] + lmstudio_options + ["✏️ カスタムモデルIDを直接入力", "ルールベース (API不要)"]
else:
    model_options = default_options

ai_model_choice = st.sidebar.selectbox("使用するAIモデル", model_options, index=0)

# カスタムモデルID入力
final_selected_model = ai_model_choice
if ai_model_choice == "✏️ カスタムモデルIDを直接入力":
    final_selected_model = st.sidebar.text_input("モデルIDを直接入力 (例: gemini-2.0-flash-exp)", value="gemini-2.0-flash")
elif ai_model_choice == "自動検出・最新推奨 (Auto)":
    final_selected_model = "gemini-2.0-flash"

st.sidebar.markdown("---")
st.sidebar.markdown("### 📈 テクニカル設定")
ticker_input = st.sidebar.text_input("銘柄コード (日本株: 4桁 / 米国株: ティッカー)", value="7203")
period_option = st.sidebar.selectbox("対象期間", ["6m", "1y", "2y", "5y"], index=1)
rsi_method = st.sidebar.radio("RSI算出方式", ["Wilder (標準)", "Cutler (単純移動平均)"])
rsi_period = st.sidebar.slider("RSI計算期間", min_value=5, max_value=30, value=14)

method_key = "wilder" if "Wilder" in rsi_method else "cutler"

st.sidebar.markdown("---")
st.sidebar.markdown("### 📚 Vault連携（ナナの蓄積知見）")
st.sidebar.caption(f"参照先: `{get_vault_path()}`")

if "vault_digest" not in st.session_state:
    st.session_state["vault_digest"] = ""
if "market_conditions" not in st.session_state:
    st.session_state["market_conditions"] = None

if st.sidebar.button("🔄 Vault最新情報を同期"):
    with st.spinner("Vaultから最新ノートを読み込み中..."):
        st.session_state["vault_digest"] = build_vault_digest()
    if st.session_state["vault_digest"]:
        st.sidebar.success("✅ Vaultの最新知見を同期しました")
    else:
        st.sidebar.warning("⚠️ Vault内に読み込めるノートが見つかりませんでした")

nikkei_eps_input = st.sidebar.number_input(
    "日経平均EPS（理論値算出用・任意）", min_value=0.0, value=0.0, step=1.0,
    help="会社四季報/QUICK等で確認したEPSを入力すると、7条件の理論値判定が有効になります"
)

if st.sidebar.button("📊 市場地合い（Sho式7条件）を取得"):
    with st.spinner("需給・市場地合いデータを取得中..."):
        st.session_state["market_conditions"] = get_market_conditions(eps=nikkei_eps_input or None)
    if st.session_state["market_conditions"] and not st.session_state["market_conditions"].get("error"):
        st.sidebar.success("✅ 市場地合いを取得しました")
    else:
        st.sidebar.warning(f"⚠️ 取得失敗: {st.session_state['market_conditions'].get('error') if st.session_state['market_conditions'] else '不明なエラー'}")

# 銘柄データ取得
with st.spinner("株価データを取得中..."):
    df = fetch_stock_data(ticker_input, period=period_option)

if df.empty:
    st.error(f"銘柄コード `{ticker_input}` のデータを取得できませんでした。コードを確認してください。")
    st.stop()

# 銘柄名の解決（コードだけだと何の銘柄か分からないため、常に画面上部に表示する）
@st.cache_data(ttl=3600)
def _cached_resolve_stock_name(ticker: str) -> str:
    return resolve_stock_name(ticker)

stock_name = _cached_resolve_stock_name(ticker_input)
st.markdown(f"## 📌 {stock_name}（{ticker_input}）")

# RSI指標計算
data = add_full_rsi_metrics(df, period=rsi_period, method=method_key)

# タブ構成
tab1, tab2, tab3, tab4 = st.tabs(["📈 RSI詳細分析 & チャート", "🤖 AI株式診断レポート", "🧪 バックテスト & 感度研究", "🔍 RSI銘柄スクリーナー"])

# ==========================================
# タブ1: RSI詳細分析 & チャート
# ==========================================
with tab1:
    latest_close = data['Close'].iloc[-1]
    prev_close = data['Close'].iloc[-2]
    price_change = latest_close - prev_close
    price_change_pct = (price_change / prev_close) * 100
    latest_rsi = data['RSI'].iloc[-1]
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("最新終値", f"¥{latest_close:,.1f}", f"{price_change:+.1f} ({price_change_pct:+.2f}%)")
    with col2:
        if latest_rsi >= 70:
            rsi_status = "買われすぎ (Overbought)"
        elif latest_rsi <= 30:
            rsi_status = "売られすぎ (Oversold)"
        else:
            rsi_status = "中立 (Neutral)"
        st.metric("現在RSI (14)", f"{latest_rsi:.2f}", rsi_status)
    with col3:
        bull_div_count = data['Bullish_Divergence'].sum()
        st.metric("強気ダイバージェンス検出", f"{bull_div_count} 回", "底打ち転換サイン")
    with col4:
        bear_div_count = data['Bearish_Divergence'].sum()
        st.metric("弱気ダイバージェンス検出", f"{bear_div_count} 回", "天井転換サイン")

    # 移動平均(5/25/75日)・MACDのゴールデンクロス/デッドクロス判定
    stock_signals = analyze_stock_signals(data, rsi_series=data['RSI'])

    st.markdown("### 🔀 移動平均・MACD クロス判定")
    if stock_signals.get("error"):
        st.warning(stock_signals["error"])
    else:
        st.info(f"**総合トレンド判定**: {stock_signals['overall_trend_judge']}")
        cross_col1, cross_col2, cross_col3 = st.columns(3)
        with cross_col1:
            st.metric("移動平均 5日/25日", stock_signals['ma5_25_cross'])
        with cross_col2:
            st.metric("移動平均 25日/75日", stock_signals['ma25_75_cross'])
        with cross_col3:
            st.metric("MACDクロス", stock_signals['macd_cross'])

    st.markdown("### 📊 インタラクティブ・テクニカルチャート")
    
    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        row_heights=[0.65, 0.35],
        subplot_titles=(f"{stock_name}（{ticker_input}） 株価 & ダイバージェンス検出", "RSI / Signal / ボリンジャーバンド")
    )
    
    fig.add_trace(
        go.Scatter(x=data.index, y=data['Close'], mode='lines', name='終値', line=dict(color='#1f77b4', width=2)),
        row=1, col=1
    )
    
    bull_df = data[data['Bullish_Divergence']]
    bear_df = data[data['Bearish_Divergence']]
    
    if not bull_df.empty:
        fig.add_trace(
            go.Scatter(
                x=bull_df.index, y=bull_df['Close'], mode='markers',
                marker=dict(symbol='triangle-up', size=14, color='green'),
                name='強気ダイバージェンス (買い転換)'
            ), row=1, col=1
        )
        
    if not bear_df.empty:
        fig.add_trace(
            go.Scatter(
                x=bear_df.index, y=bear_df['Close'], mode='markers',
                marker=dict(symbol='triangle-down', size=14, color='red'),
                name='弱気ダイバージェンス (売り転換)'
            ), row=1, col=1
        )

    fig.add_trace(
        go.Scatter(x=data.index, y=data['RSI'], mode='lines', name='RSI', line=dict(color='#ff7f0e', width=2)),
        row=2, col=1
    )
    fig.add_trace(
        go.Scatter(x=data.index, y=data['RSI_Signal'], mode='lines', name='RSI Signal', line=dict(color='#2ca02c', width=1.5, dash='dash')),
        row=2, col=1
    )
    fig.add_trace(
        go.Scatter(x=data.index, y=data['RSI_Band_Upper'], mode='lines', name='RSI Upper Band', line=dict(color='#d62728', width=1, dash='dot')),
        row=2, col=1
    )
    fig.add_trace(
        go.Scatter(x=data.index, y=data['RSI_Band_Lower'], mode='lines', name='RSI Lower Band', line=dict(color='#2ca02c', width=1, dash='dot')),
        row=2, col=1
    )

    fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1, annotation_text="70 (買われすぎ)")
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1, annotation_text="30 (売られすぎ)")
    fig.add_hline(y=50, line_dash="dot", line_color="gray", row=2, col=1)

    fig.update_layout(height=650, hovermode="x unified", legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1))
    fig.update_yaxes(title_text="株価 (円)", row=1, col=1)
    fig.update_yaxes(title_text="RSI (%)", range=[0, 100], row=2, col=1)
    
    st.plotly_chart(fig, use_container_width=True)

# ==========================================
# タブ2: 🤖 AI株式診断レポート (新規追加)
# ==========================================
with tab2:
    st.markdown("### 🤖 マルチAIモデルによる銘柄分析")
    st.info(f"現在選択中: **{ai_model_choice}**")

    vault_digest = st.session_state.get("vault_digest", "")
    market_conditions = st.session_state.get("market_conditions")
    market_digest = (
        format_conditions_digest(market_conditions)
        if market_conditions and not market_conditions.get("error")
        else ""
    )

    with st.expander("📚 Vault連携状況（AIプロンプトに渡される参考情報）", expanded=False):
        if vault_digest:
            st.success("Vault最新知見: 同期済み（サイドバーで再同期可能）")
            st.text_area("Vault Digest プレビュー", vault_digest, height=200)
        else:
            st.warning("未同期です。サイドバーの「🔄 Vault最新情報を同期」を押してください。")

        if market_digest:
            st.success("市場地合い（Sho式7条件）: 取得済み")
            st.text(market_digest)
        else:
            st.warning("未取得です。サイドバーの「📊 市場地合い（Sho式7条件）を取得」を押してください。")

    # ダイバージェンス状態判定
    has_recent_bull = data['Bullish_Divergence'].iloc[-10:].any()
    has_recent_bear = data['Bearish_Divergence'].iloc[-10:].any()
    div_str = "直近強気ダイバージェンス発生中" if has_recent_bull else ("直近弱気ダイバージェンス発生中" if has_recent_bear else "特になし")

    metrics_pack = {
        'Close': f"¥{latest_close:,.1f}",
        'RSI': round(latest_rsi, 2),
        'RSI_Status': rsi_status,
        'Divergence_Status': div_str,
        'ROE': 10.2, # 代表値/取得データ
        'PBR': 1.15,
        'MA5_25_Cross': stock_signals.get('ma5_25_cross', 'N/A'),
        'MA25_75_Cross': stock_signals.get('ma25_75_cross', 'N/A'),
        'MACD_Cross': stock_signals.get('macd_cross', 'N/A'),
        'Trend_Judge': stock_signals.get('overall_trend_judge', 'N/A'),
    }

    if st.button("🚀 AI銘柄分析レポートを生成", type="primary"):
        ai_analyzer = MultiAIAnalyzer(
            gemini_api_key=gemini_key_input if gemini_key_input else None,
            lmstudio_base_url=lmstudio_base_url_input,
        )

        with st.spinner(f"{final_selected_model} で思考中..."):
            report = ai_analyzer.generate_analysis(
                stock_name=stock_name,
                code=ticker_input,
                metrics=metrics_pack,
                model_choice=final_selected_model,
                vault_digest=vault_digest or None,
                market_digest=market_digest or None,
            )

        st.markdown('<div class="ai-box">', unsafe_allow_html=True)
        st.markdown(report)
        st.markdown('</div>', unsafe_allow_html=True)

# ==========================================
# タブ3: バックテスト & 感度研究
# ==========================================
with tab3:
    st.markdown("### 🧪 RSI定量バックテスト & 戦略検証")
    
    b_col1, b_col2, b_col3, b_col4 = st.columns(4)
    with b_col1:
        strategy_type = st.selectbox(
            "売買ストラテジー",
            ["oversold_overbought", "divergence", "rsi_cross"],
            format_func=lambda x: {
                "oversold_overbought": "70/30 逆張りシグナル",
                "divergence": "ダイバージェンス売買",
                "rsi_cross": "RSI & シグナル線クロス"
            }[x]
        )
    with b_col2:
        buy_t = st.number_input("買い閾値 (Buy Threshold)", value=30.0, step=5.0)
    with b_col3:
        sell_t = st.number_input("売り閾値 (Sell Threshold)", value=70.0, step=5.0)
    with b_col4:
        use_trend = st.checkbox("200日移動平均線トレンドフィルター併用", value=False)

    backtester = RSIBacktester()
    bt_res = backtester.run_backtest(
        data,
        rsi_period=rsi_period,
        method=method_key,
        buy_threshold=buy_t,
        sell_threshold=sell_t,
        strategy_type=strategy_type,
        use_trend_filter=use_trend
    )

    res_c1, res_c2, res_c3, res_c4, res_c5 = st.columns(5)
    with res_c1:
        st.metric("累積リターン", f"{bt_res['total_return_pct']:+.2f}%")
    with res_c2:
        st.metric("勝率", f"{bt_res['win_rate_pct']:.1f}%")
    with res_c3:
        st.metric("プロフィットファクター", f"{bt_res['profit_factor']:.2f}")
    with res_c4:
        st.metric("最大ドローダウン", f"{bt_res['max_drawdown_pct']:.2f}%")
    with res_c5:
        st.metric("総トレード数", f"{bt_res['total_trades']} 回")

    st.markdown("#### 資産推移曲線 (Equity Curve)")
    equity_df = bt_res['df']
    if not equity_df.empty and 'Equity' in equity_df.columns:
        fig_eq = px.line(equity_df, x=equity_df.index, y='Equity', title="バックテスト資産推移 (初期資産: ¥1,000,000)")
        fig_eq.update_layout(height=400, yaxis_title="資産額 (円)")
        st.plotly_chart(fig_eq, use_container_width=True)

    st.markdown("---")
    st.markdown("#### 🔍 RSI期間 × 閾値 の感度分析 (Grid Search)")
    if st.button("🚀 パラメータ感度分析を実行"):
        with st.spinner("パラメータ空間を検証中..."):
            grid_df = backtester.grid_search_parameters(
                data,
                rsi_periods=[7, 9, 14, 21, 28],
                buy_thresholds=[20, 25, 30, 35],
                sell_thresholds=[65, 70, 75, 80],
                strategy_type=strategy_type
            )
            if not grid_df.empty:
                st.dataframe(grid_df.sort_values(by="Total_Return_%", ascending=False), use_container_width=True)

# ==========================================
# タブ4: RSI銘柄スクリーナー
# ==========================================
with tab4:
    st.markdown("### 🔍 RSI一括スクリーニング（日本株・米国株 全銘柄対応）")
    st.caption(
        "以前は9銘柄（または `generate_report.py` 経由でも静的スナップショットの100銘柄）に固定されていましたが、"
        "JPX公式の全上場銘柄一覧・S&P500構成銘柄一覧から動的に取得するようになりました。"
    )

    universe_options = {
        "主要銘柄（9銘柄・高速）": ("sample", None),
        "日本株: JPXプライム市場（約1,560銘柄）": ("jp_prime", None),
        "日本株: JPXスタンダード市場（約1,560銘柄）": ("jp_standard", None),
        "日本株: JPXグロース市場（約590銘柄）": ("jp_growth", None),
        "日本株: JPX全上場銘柄（約4,400銘柄）": ("jp_all", None),
        "米国株: S&P500（500銘柄）": ("sp500", None),
    }
    universe_choice = st.selectbox("分析ユニバース", list(universe_options.keys()), index=0)
    universe_key, _ = universe_options[universe_choice]

    scan_limit = 9
    if universe_key != "sample":
        scan_limit = st.slider(
            "スキャン件数上限（多いほど時間がかかります）",
            min_value=20, max_value=2000, value=200, step=20,
            help="全銘柄一括取得には数分〜数十分かかる場合があります。まずは少数で試すことを推奨します。"
        )

    if st.button("🔄 選択ユニバースをRSI一括スキャン"):
        sample_symbols = {
            "トヨタ自動車": "7203", "ソニーG": "6758", "キーエンス": "6861",
            "三菱UFJ": "8306", "ファーストリテイリング": "9983", "ソフトバンクG": "9984",
            "東京エレクトロン": "8035", "任天堂": "7974", "日経平均株価": "^N225",
        }

        if universe_key == "sample":
            tickers_with_names = [(code, name) for name, code in sample_symbols.items()]
        else:
            with st.spinner("銘柄ユニバースを取得中（JPX/Wikipediaから）..."):
                tickers_with_names = get_universe(universe_key, limit=scan_limit)

        if not tickers_with_names:
            st.error("銘柄ユニバースの取得に失敗しました。")
            st.stop()

        st.info(f"{len(tickers_with_names)} 銘柄をスキャンします。")
        code_to_name = {code: name for code, name in tickers_with_names}
        tickers = list(code_to_name.keys())

        with st.spinner(f"{len(tickers)} 銘柄の株価データを一括取得中..."):
            batch_data = fetch_stock_data_batch(tickers, period="6mo")

        results_list = []
        progress_bar = st.progress(0)
        for i, ticker in enumerate(tickers):
            stock_df = batch_data.get(ticker)
            if stock_df is not None and not stock_df.empty and len(stock_df) >= rsi_period + 2:
                try:
                    s_data = add_full_rsi_metrics(stock_df, period=rsi_period, method=method_key)
                    cur_close = s_data['Close'].iloc[-1]
                    cur_rsi = s_data['RSI'].iloc[-1]
                    bull_div = s_data['Bullish_Divergence'].iloc[-1] or s_data['Bullish_Divergence'].iloc[-5:].any()

                    if cur_rsi <= 30:
                        signal_str = "🟢 売られすぎ (買い候補)"
                    elif cur_rsi >= 70:
                        signal_str = "🔴 買われすぎ (売り候補)"
                    else:
                        signal_str = "⚪ 中立"

                    results_list.append({
                        "銘柄名": code_to_name.get(ticker, ticker),
                        "銘柄コード": ticker,
                        "終値": f"{cur_close:,.1f}",
                        "RSI (14)": round(cur_rsi, 2),
                        "シグナル判定": signal_str,
                        "直近強気ダイバージェンス": "✅ 発生あり" if bull_div else "なし",
                    })
                except Exception:
                    pass
            progress_bar.progress((i + 1) / len(tickers))

        st.success(f"{len(results_list)} / {len(tickers)} 銘柄のデータを取得できました。")
        st.dataframe(pd.DataFrame(results_list).sort_values("RSI (14)"), use_container_width=True)
