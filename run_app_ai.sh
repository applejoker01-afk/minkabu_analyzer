#!/bin/bash

echo "=========================================="
echo " 株式売買シグナル分析ダッシュボード"
echo " AI強化版（Claude Sonnet 4 統合）"
echo "=========================================="
echo ""
echo "アプリケーションを起動しています..."
echo "ブラウザが自動的に開きます。"
echo ""
echo "AI機能を使用するには .env ファイルに"
echo "ANTHROPIC_API_KEY を設定してください。"
echo ""
echo "終了する場合は、Ctrl+C を押してください。"
echo "=========================================="
echo ""

streamlit run minkabu_app_ai.py
