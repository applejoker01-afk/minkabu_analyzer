@echo off
title Minkabu x Yahoo Finance Analyzer

cd /d "%~dp0"

echo ===================================================
echo    Minkabu x Yahoo Finance Analyzer
echo ===================================================
echo.
echo  Starting automatic web scraping and analysis...
echo  (This may take a few minutes for 100 stocks)
echo.

py generate_report.py

echo.
echo ===================================================
echo    All processes completed successfully!
echo    Please check the generated Excel file.
echo ===================================================
pause
