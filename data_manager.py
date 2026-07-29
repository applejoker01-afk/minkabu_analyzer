import streamlit as st
import pandas as pd
import subprocess
import os

st.set_page_config(page_title="Stock Data Manager", layout="wide")
st.title("Stock Data Management")

st.markdown("---")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Current Data")
    try:
        df = pd.read_excel("minkabu_analysis_report.xlsx")
        st.success(f"Loaded: {len(df)} stocks")
        st.dataframe(df[["銘柄コード", "銘柄名", "現在値(円)", "ROE(%)"]].head(10))
    except:
        st.warning("No data file found")

with col2:
    st.subheader("Update Data")
    if st.button("Update 100 Stocks (takes 5-10 min)", type="primary"):
        with st.spinner("Fetching latest data..."):
            try:
                result = subprocess.run(["python", "generate_report.py"], capture_output=True, text=True, timeout=600)
                if result.returncode == 0:
                    st.success("Data updated successfully!")
                    st.balloons()
                else:
                    st.error(f"Error: {result.stderr}")
            except subprocess.TimeoutExpired:
                st.error("Update took too long (timeout)")
            except FileNotFoundError:
                st.error("generate_report.py not found")

st.markdown("---")
st.info("Click the button above to update stock data from minkabu & Yahoo Finance")
