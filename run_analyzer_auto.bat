@echo off
title Minkabu x Yahoo Finance Analyzer (Auto)

cd /d "%~dp0"

echo Starting automatic web scraping and analysis...
py generate_report.py
