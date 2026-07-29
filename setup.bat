@echo off
echo ==========================================
echo  株式売買シグナル分析ダッシュボード
echo  セットアップスクリプト
echo ==========================================
echo.
echo 必要なライブラリをインストールしています...
echo この処理には数分かかる場合があります。
echo.

pip install --upgrade pip
pip install -r requirements.txt

echo.
echo ==========================================
echo セットアップ完了！
echo ==========================================
echo.
echo 次のファイルをダブルクリックしてアプリを起動してください:
echo   run_app.bat
echo.
pause
