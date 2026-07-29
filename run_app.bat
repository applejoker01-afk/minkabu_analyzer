@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo Starting AI Stock Analyzer Pro...
echo.
python -m streamlit run ai_stock_analyzer_pro.py
pause
