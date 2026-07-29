import streamlit as st
import pandas as pd
import os
from anthropic import Anthropic
from dotenv import load_dotenv

# ページ設定
st.set_page_config(page_title="AI Stock Analyzer", layout="wide")

# 環境変数読み込み
load_dotenv()
api_key = os.getenv("ANTHROPIC_API_KEY")

if not api_key:
    st.error("ERROR: ANTHROPIC_API_KEY not found")
    st.stop()

client = Anthropic(api_key=api_key)

# タイトル
st.title("AI Stock Analysis Tool - Claude")
st.markdown("---")

# Excelデータ読み込み
@st.cache_data
def load_data():
    return pd.read_excel("minkabu_analysis_report.xlsx")

df = load_data()

# サイドバー
st.sidebar.title("Settings")
tab = st.sidebar.radio("Select Mode", ["Single Analysis", "Batch Analysis", "Stock List"])

if tab == "Single Analysis":
    st.header("Single Stock Analysis")
    
    stock_names = df["銘柄名"].tolist()
    selected_name = st.selectbox("Select Stock", stock_names)
    
    stock = df[df["銘柄名"] == selected_name].iloc[0]
    code = stock["銘柄コード"]
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Code", code)
    with col2:
        st.metric("Price", f"¥{stock.get('現在値(円)', 'N/A'):,.0f}")
    with col3:
        st.metric("ROE", f"{stock.get('ROE(%)', 'N/A')}%")
    with col4:
        st.metric("PBR", f"{stock.get('PBR(倍)', 'N/A')}")
    
    if st.button("Analyze with Claude", type="primary"):
        prompt = f"Analyze: {stock['銘柄名']} (ROE:{stock.get('ROE(%)', 'N/A')}%, PBR:{stock.get('PBR(倍)', 'N/A')}). Buy/hold/sell in 150 words."
        
        with st.spinner("Analyzing..."):
            msg = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=500,
                messages=[{"role": "user", "content": prompt}]
            )
        
        st.markdown("### Analysis Result")
        st.write(msg.content[0].text)

elif tab == "Batch Analysis":
    st.header("Batch Analysis")
    
    num_stocks = st.slider("Number of stocks to analyze", 3, 10, 5)
    
    if st.button("Run Batch Analysis", type="primary"):
        codes = df.head(num_stocks)["銘柄コード"].tolist()
        results = []
        
        progress_bar = st.progress(0)
        
        for i, code in enumerate(codes):
            stock = df[df["銘柄コード"] == code].iloc[0]
            
            prompt = f"Quick: {stock['銘柄名']} (ROE:{stock.get('ROE(%)', 'N/A')}%, PBR:{stock.get('PBR(倍)', 'N/A')}). Buy/hold/sell in 50 words."
            
            msg = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=200,
                messages=[{"role": "user", "content": prompt}]
            )
            
            results.append({
                "Stock": stock["銘柄名"],
                "Code": code,
                "Analysis": msg.content[0].text
            })
            
            progress_bar.progress((i + 1) / len(codes))
        
        st.markdown("### Batch Results")
        for result in results:
            st.markdown(f"**[{result['Stock']}] ({result['Code']})**")
            st.write(result["Analysis"])
            st.markdown("---")

elif tab == "Stock List":
    st.header("Stock List")
    st.dataframe(df[["銘柄コード", "銘柄名", "現在値(円)", "ROE(%)", "PBR(倍)"]], use_container_width=True)

st.markdown("---")
st.caption("Powered by Claude AI & Streamlit")
