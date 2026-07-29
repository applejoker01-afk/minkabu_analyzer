#!/bin/bash

echo "=========================================="
echo " 株式売買シグナル分析ダッシュボード"
echo " セットアップスクリプト"
echo "=========================================="
echo ""
echo "必要なライブラリをインストールしています..."
echo "この処理には数分かかる場合があります。"
echo ""

pip3 install --upgrade pip
pip3 install -r requirements.txt

echo ""
echo "=========================================="
echo "セットアップ完了！"
echo "=========================================="
echo ""
echo "次のコマンドでアプリを起動してください:"
echo "  ./run_app.sh"
echo ""
echo "または:"
echo "  streamlit run minkabu_app.py"
echo ""
