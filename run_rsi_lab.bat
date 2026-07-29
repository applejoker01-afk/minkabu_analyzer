@echo off
chcp 65001 > nul
echo ==========================================
echo  🔬 RSI Quantitative Lab & Stock Analyzer
echo ==========================================
echo Streamlit アプリケーションを起動しています...
streamlit run app/main.py
pause
