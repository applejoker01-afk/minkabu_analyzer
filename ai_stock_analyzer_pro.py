import streamlit as st
import pandas as pd
import os
from dotenv import load_dotenv
from datetime import datetime
import subprocess

from core.ai_analyzer import MultiAIAnalyzer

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

default_options = [
    "自動検出・最新推奨 (Auto)",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-1.5-pro",
    "gemini-1.5-flash",
    "✏️ カスタムモデルIDを直接入力",
    "ルールベース (API不要)",
    "Claude Sonnet (要Key)"
]

if st.session_state["gemini_models_list"]:
    model_options = st.session_state["gemini_models_list"] + ["✏️ カスタムモデルIDを直接入力", "ルールベース (API不要)"]
else:
    model_options = default_options

ai_model_choice = st.sidebar.selectbox("使用するAIモデル", model_options, index=0)

final_selected_model = ai_model_choice
if ai_model_choice == "✏️ カスタムモデルIDを直接入力":
    final_selected_model = st.sidebar.text_input("モデルIDを直接入力", value="gemini-2.0-flash")
elif ai_model_choice == "自動検出・最新推奨 (Auto)":
    final_selected_model = "gemini-2.0-flash"

# ==================== DATA LOADING ====================
@st.cache_data
def load_data():
    if os.path.exists("minkabu_analysis_report.xlsx"):
        return pd.read_excel("minkabu_analysis_report.xlsx")
    return pd.DataFrame()

df = load_data()

if df.empty:
    st.warning("⚠️ データファイル `minkabu_analysis_report.xlsx` が読み込めません。[Data Manager] タブからデータ更新を行ってください。")

tab1, tab2, tab3, tab4 = st.tabs(["📊 Data Manager", "🔍 Single Analysis", "📈 Batch Analysis", "📋 Stock List"])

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
            
            st.dataframe(df[["銘柄コード", "銘柄名", "現在値(円)", "ROE(%)", "PBR(倍)"]].head(10), use_container_width=True)
    
    with col2:
        st.subheader("Update Data")
        st.info("Fetch latest data from minkabu & Yahoo Finance")
        
        if st.button("🔄 Update 100 Stocks", type="primary", use_container_width=True):
            with st.spinner("Fetching... (5-10 min)"):
                try:
                    result = subprocess.run(["python", "generate_report.py"], capture_output=True, text=True, timeout=900)
                    if result.returncode == 0:
                        st.success("✅ Updated successfully!")
                        st.balloons()
                    else:
                        st.error("❌ Update failed")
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
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Code", code)
        with col2:
            st.metric("Price", f"¥{stock.get('現在値(円)', 0):,.0f}")
        with col3:
            st.metric("ROE", f"{stock.get('ROE(%)', 0)}%")
        with col4:
            st.metric("PBR", f"{stock.get('PBR(倍)', 0)}")
        
        if st.button("🚀 Analyze with Selected AI Model", type="primary", use_container_width=True):
            analyzer = MultiAIAnalyzer(gemini_api_key=gemini_key_input)
            metrics_pack = {
                'Close': stock.get('現在値(円)', 'N/A'),
                'RSI': 'N/A',
                'ROE': stock.get('ROE(%)', 'N/A'),
                'PBR': stock.get('PBR(倍)', 'N/A')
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
            analyzer = MultiAIAnalyzer(gemini_api_key=gemini_key_input)
            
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
        search = st.text_input("Search stock name or code")
        
        if search:
            display_df = df[df["銘柄名"].str.contains(search) | df["銘柄コード"].astype(str).str.contains(search)]
        else:
            display_df = df
        
        st.dataframe(
            display_df[["銘柄コード", "銘柄名", "現在値(円)", "ROE(%)", "PBR(倍)", "【極致的シグナル】"]],
            use_container_width=True,
            height=600
        )
        
        st.caption(f"Showing {len(display_df)} stocks")

st.markdown("---")
st.caption("AI Stock Analyzer Pro v3.0 - Powered by Gemini / Multi-AI & Streamlit")
