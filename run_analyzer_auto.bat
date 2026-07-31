@echo off
title Minkabu x Yahoo Finance Analyzer (Auto)

cd /d "%~dp0"

echo Starting automatic web scraping and analysis (JPX all-market full scan)...
py generate_report.py --market jp_all --limit 5000
