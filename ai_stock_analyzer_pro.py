import streamlit as st
import pandas as pd
import os
from dotenv import load_dotenv
from datetime import datetime
import subprocess

from core.ai_analyzer import MultiAIAnalyzer
from core.technical_signals import analyze_stock_signals, format_signals_digest
from data.fetcher import fetch_stock_data

st.set_page_config(page_title="AI Stock Analyzer Pro", layout="wide", initial_sidebar_state="expanded")
load_dotenv()

st.title("AI Stock Analyzer Pro (Multi-AI Support)")
st.markdown("---")

# ==================== SIDEBAR CONFIG ====================
st.sidebar.title("⚙️ AI & System Settings")

gemini_key_input = st.sidebar.text_input(
    "Gemini API Key",
    value=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "",
    type="password",
    help="Google AI Studio の API Key を入力してください"
)

if "gemini_models_list" not in st.session_state:
    st.session_state["gemini_models_list"] = []

if st.sidebar.button("🔄 利用可能な最新Geminiモデルを取得"):
    temp_analyzer = MultiAIAnalyzer(gemini_api_key=gemini_key_input)
    fetched_models = temp_analyzer.fetch_available_gemini_models()
    if fetched_models:
        st.session_state["gemini_models_list"] = fetched_models
        st.sidebar.success(f"✅ {len(fetched_models)} 個の最新モデルを同期しました")
    else:
        st.sidebar.warning("⚠️ APIからモデル一覧を取得できませんでした")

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
        st.sidebar.warning("⚠️ LM Studioのサーバーに接続できませんでした")

lmstudio_options = [f"🖥️ LM Studio: {m}" for m in st.session_state["lmstudio_models_list"]]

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

final_selected_model = ai_model_choice
if ai_model_choice == "✏️ カスタムモデルIDを直接入力":
    final_selected_model = st.sidebar.text_input("モデルIDを直接入力", value="gemini-2.0-flash")
elif ai_model_choice == "自動検出・最新推奨 (Auto)":
    final_selected_model = "gemini-2.0-flash"

# ==================== DATA LOADING ====================
REPORT_FILE = "minkabu_analysis_report.xlsx"

@st.cache_data
def load_data(_cache_key):
    # _cache_key(ファイル更新時刻)が変わるとキャッシュが自動的に破棄され、
    # generate_report.py 実行後の最新データが反映されるようになる。
    if os.path.exists(REPORT_FILE):
        return pd.read_excel(REPORT_FILE)
    return pd.DataFrame()

report_mtime = os.path.getmtime(REPORT_FILE) if os.path.exists(REPORT_FILE) else None
df = load_data(report_mtime)

if df.empty:
    st.warning("⚠️ データファイル `minkabu_analysis_report.xlsx` が読み込めません。[Data Manager] タブからデータ更新を行ってください。")

tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 Data Manager", "🔍 Single Analysis", "📈 Batch Analysis", "📋 Stock List", "🏆 最高評価銘柄"])

# ==================== TAB 1: Data Manager ====================
with tab1:
    st.header("Data Manager - Update Stock Data")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Current Data")
        st.success(f"Loaded: {len(df)} stocks")
        
        if not df.empty:
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                st.metric("Total", len(df))
            with col_b:
                st.metric("Avg ROE", f"{df.get('ROE(%)', pd.Series([0])).mean():.2f}%")
            with col_c:
                st.metric("Avg PBR", f"{df.get('PBR(倍)', pd.Series([0])).mean():.2f}")
            
            st.dataframe(df[["銘柄コード", "銘柄名", "現在値(円)", "PER(倍)", "ROE(%)", "PBR(倍)"]].head(10), use_container_width=True)
    
    with col2:
        st.subheader("Update Data")
        st.info("Fetch latest data from Yahoo Finance Japan / yfinance")

        market_options = {
            "日本株: JPXプライム市場（約1,560銘柄）": "jp_prime",
            "日本株: JPXスタンダード市場（約1,560銘柄）": "jp_standard",
            "日本株: JPXグロース市場（約590銘柄）": "jp_growth",
            "日本株: JPX全上場銘柄（約4,400銘柄）": "jp_all",
            "米国株: S&P500（500銘柄）": "sp500",
        }
        market_label = st.selectbox("対象ユニバース", list(market_options.keys()), index=0)
        market_key = market_options[market_label]

        update_limit = st.slider(
            "スキャン件数上限", min_value=20, max_value=5000, value=100, step=20,
            help="件数が多いほど時間がかかります(1銘柄あたり数秒)。全銘柄対応にするには件数を大きくしてください。"
        )

        if st.button(f"🔄 {update_limit}銘柄を更新", type="primary", use_container_width=True):
            with st.spinner(f"{update_limit}銘柄を取得中... (件数に応じて数分〜数時間かかる場合があります)"):
                try:
                    result = subprocess.run(
                        ["python", "generate_report.py", "--market", market_key, "--limit", str(update_limit)],
                        capture_output=True, text=True, timeout=6 * 3600
                    )
                    if result.returncode == 0:
                        st.success("✅ Updated successfully!")
                        st.cache_data.clear()
                        st.balloons()
                    else:
                        st.error("❌ Update failed")
                        st.code(result.stderr[-2000:] if result.stderr else "(no stderr)")
                except Exception as e:
                    st.error(f"Error: {e}")

# ==================== TAB 2: Single Analysis ====================
with tab2:
    st.header("Single Stock Analysis")
    st.info(f"AI Model: **{final_selected_model}**")
    
    if not df.empty:
        stock_names = df["銘柄名"].tolist()
        selected_name = st.selectbox("Select Stock", stock_names)
        
        stock = df[df["銘柄名"] == selected_name].iloc[0]
        code = str(stock["銘柄コード"])
        
        col1, col2, col3, col4, col5 = st.columns(5)
        with col1:
            st.metric("Code", code)
        with col2:
            st.metric("Price", f"¥{stock.get('現在値(円)', 0):,.0f}")
        with col3:
            st.metric("PER", f"{stock.get('PER(倍)', 'N/A')}")
        with col4:
            st.metric("ROE", f"{stock.get('ROE(%)', 0)}%")
        with col5:
            st.metric("PBR", f"{stock.get('PBR(倍)', 0)}")

        # ライブ株価からMACD/移動平均クロス・RSIを計算
        with st.spinner("テクニカルシグナルを計算中..."):
            price_df = fetch_stock_data(code, period="1y")
            signals = analyze_stock_signals(price_df) if not price_df.empty else {"error": "株価データを取得できませんでした"}

        st.markdown("#### 🔀 移動平均・MACD クロス判定")
        if signals.get("error"):
            st.warning(signals["error"])
        else:
            st.info(f"**総合トレンド判定**: {signals['overall_trend_judge']}")
            sig_col1, sig_col2, sig_col3, sig_col4 = st.columns(4)
            sig_col1.metric("RSI(14)", signals['rsi'], signals['rsi_status'])
            sig_col2.metric("移動平均 5/25日", signals['ma5_25_cross'])
            sig_col3.metric("移動平均 25/75日", signals['ma25_75_cross'])
            sig_col4.metric("MACDクロス", signals['macd_cross'])

        if st.button("🚀 Analyze with Selected AI Model", type="primary", use_container_width=True):
            analyzer = MultiAIAnalyzer(gemini_api_key=gemini_key_input, lmstudio_base_url=lmstudio_base_url_input)
            metrics_pack = {
                'Close': stock.get('現在値(円)', 'N/A'),
                'RSI': signals.get('rsi', 'N/A'),
                'RSI_Status': signals.get('rsi_status', 'N/A'),
                'ROE': stock.get('ROE(%)', 'N/A'),
                'PBR': stock.get('PBR(倍)', 'N/A'),
                'PER': stock.get('PER(倍)', 'N/A'),
                'MA5_25_Cross': signals.get('ma5_25_cross', 'N/A'),
                'MA25_75_Cross': signals.get('ma25_75_cross', 'N/A'),
                'MACD_Cross': signals.get('macd_cross', 'N/A'),
                'Trend_Judge': signals.get('overall_trend_judge', 'N/A'),
            }
            with st.spinner(f"Analyzing with {final_selected_model}..."):
                report = analyzer.generate_analysis(
                    stock_name=stock['銘柄名'],
                    code=code,
                    metrics=metrics_pack,
                    model_choice=final_selected_model
                )

            st.markdown("### Analysis Result")
            st.markdown(report)

# ==================== TAB 3: Batch Analysis ====================
with tab3:
    st.header("Batch Analysis")
    st.info(f"AI Model: **{final_selected_model}**")
    
    if not df.empty:
        num_stocks = st.slider("Number of stocks to analyze", 3, len(df), 5)
        
        if st.button("🚀 Run Batch Analysis with AI", type="primary", use_container_width=True):
            codes = df.head(num_stocks)["銘柄コード"].tolist()
            results = []
            
            progress_bar = st.progress(0)
            status_text = st.empty()
            analyzer = MultiAIAnalyzer(gemini_api_key=gemini_key_input, lmstudio_base_url=lmstudio_base_url_input)
            
            for i, code in enumerate(codes):
                stock = df[df["銘柄コード"] == code].iloc[0]
                status_text.text(f"Analyzing {i+1}/{num_stocks}: {stock['銘柄名']}")
                
                metrics_pack = {
                    'Close': stock.get('現在値(円)', 'N/A'),
                    'ROE': stock.get('ROE(%)', 'N/A'),
                    'PBR': stock.get('PBR(倍)', 'N/A')
                }
                
                res_text = analyzer.generate_analysis(
                    stock_name=stock['銘柄名'],
                    code=str(code),
                    metrics=metrics_pack,
                    model_choice=final_selected_model
                )
                
                results.append({
                    "Stock": stock["銘柄名"],
                    "Code": code,
                    "Analysis": res_text
                })
                
                progress_bar.progress((i + 1) / len(codes))
            
            st.success("Analysis complete!")
            
            st.markdown("### Results")
            for result in results:
                st.markdown(f"**[{result['Stock']}] ({result['Code']})**")
                st.markdown(result["Analysis"])
                st.markdown("---")

# ==================== TAB 4: Stock List ====================
with tab4:
    st.header("All Stocks")

    if not df.empty:
        # --- 検索・絞り込みバー（全銘柄から素早く見つけるためのレイアウト） ---
        search_col, signal_col, sort_col = st.columns([2, 2, 1])

        with search_col:
            search = st.text_input("🔍 銘柄名 または コードで検索", placeholder="例: トヨタ / 7203")

        with signal_col:
            signal_choices = sorted(df["【極致的シグナル】"].dropna().unique().tolist()) if "【極致的シグナル】" in df.columns else []
            selected_signals = st.multiselect("シグナルで絞り込み", signal_choices, placeholder="すべて表示")

        with sort_col:
            sort_key = st.selectbox("並び替え", ["銘柄コード", "ROE(%)", "PBR(倍)", "現在値(円)"], index=0)

        range_col1, range_col2 = st.columns(2)
        with range_col1:
            if "ROE(%)" in df.columns and df["ROE(%)"].notna().any():
                roe_min = st.slider("ROE(%) 下限", float(df["ROE(%)"].min(skipna=True) or 0), float(df["ROE(%)"].max(skipna=True) or 0), float(df["ROE(%)"].min(skipna=True) or 0))
            else:
                roe_min = None
        with range_col2:
            if "PBR(倍)" in df.columns and df["PBR(倍)"].notna().any():
                pbr_max = st.slider("PBR(倍) 上限", float(df["PBR(倍)"].min(skipna=True) or 0), float(df["PBR(倍)"].max(skipna=True) or 0), float(df["PBR(倍)"].max(skipna=True) or 0))
            else:
                pbr_max = None

        # --- 絞り込み適用 ---
        display_df = df
        if search:
            display_df = display_df[
                display_df["銘柄名"].astype(str).str.contains(search, case=False, na=False)
                | display_df["銘柄コード"].astype(str).str.contains(search, case=False, na=False)
            ]
        if selected_signals:
            display_df = display_df[display_df["【極致的シグナル】"].isin(selected_signals)]
        if roe_min is not None:
            display_df = display_df[display_df["ROE(%)"].fillna(-999) >= roe_min]
        if pbr_max is not None:
            display_df = display_df[display_df["PBR(倍)"].fillna(999) <= pbr_max]

        display_df = display_df.sort_values(sort_key, na_position="last")

        # --- 件数サマリー（全銘柄中どれだけヒットしたか一目でわかるように） ---
        m1, m2, m3 = st.columns(3)
        m1.metric("全銘柄数", len(df))
        m2.metric("絞り込み後", len(display_df))
        m3.metric("平均ROE(絞り込み後)", f"{display_df['ROE(%)'].mean():.2f}%" if "ROE(%)" in display_df.columns and display_df['ROE(%)'].notna().any() else "N/A")

        st.dataframe(
            display_df[["銘柄コード", "銘柄名", "現在値(円)", "ROE(%)", "PBR(倍)", "【極致的シグナル】"]],
            use_container_width=True,
            height=700,
            column_config={
                "銘柄コード": st.column_config.TextColumn(width="small"),
                "銘柄名": st.column_config.TextColumn(width="medium"),
                "現在値(円)": st.column_config.NumberColumn(format="¥%.0f"),
                "ROE(%)": st.column_config.NumberColumn(format="%.2f%%"),
                "PBR(倍)": st.column_config.NumberColumn(format="%.2f倍"),
            },
        )

        st.caption(f"Showing {len(display_df)} / {len(df)} stocks")
    else:
        st.warning("データが読み込まれていません。[Data Manager] タブでユニバースを選択して更新してください。")

# ==================== TAB 5: 最高評価銘柄 ====================
with tab5:
    st.header("🏆 最高評価銘柄（複合スコア最上位）")

    if not df.empty and "複合スコア" in df.columns:
        # 配点ロジック上の理論上限(core/composite_score.py)はパターン最大3点+未検証キャップ1点=4点だが、
        # 実際にその日届く最高点は相場状況次第で変わる(バックテスト勝率3点満点のパターンが
        # 出るか、地合い係数による割引がかかるかに依存するため)。
        # 固定の閾値ではなく「その日の実績最高スコア」を動的に基準にする。
        max_score = int(df["複合スコア"].max())
        top_df = df[df["複合スコア"] == max_score].sort_values("ROE(%)", ascending=False)

        st.info(f"本日の実績最高スコア: **{max_score}点**（理論上限4点） / 該当銘柄 **{len(top_df)}件**")

        st.dataframe(
            top_df[["銘柄コード", "銘柄名", "現在値(円)", "ROE(%)", "PBR(倍)", "【極致的シグナル】", "星評価", "スコア内訳"]],
            use_container_width=True,
            height=700,
            column_config={
                "銘柄コード": st.column_config.TextColumn(width="small"),
                "銘柄名": st.column_config.TextColumn(width="medium"),
                "現在値(円)": st.column_config.NumberColumn(format="¥%.0f"),
                "ROE(%)": st.column_config.NumberColumn(format="%.2f%%"),
                "PBR(倍)": st.column_config.NumberColumn(format="%.2f倍"),
                "スコア内訳": st.column_config.TextColumn(width="large"),
            },
        )
    else:
        st.warning("データが読み込まれていません。[Data Manager] タブでユニバースを選択して更新してください。")

st.markdown("---")
st.caption("AI Stock Analyzer Pro v3.0 - Powered by Gemini / Multi-AI & Streamlit")
