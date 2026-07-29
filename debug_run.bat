@echo off
cd /d "%~dp0"
echo =========================================
echo  Python Environment Check
echo =========================================
echo 1. Checking Python version...
python --version
echo 2. Checking if Python can run a simple command...
python -c "print('Python is alive!')"
echo 3. Running generate_report.py...
python -u generate_report.py
pause
