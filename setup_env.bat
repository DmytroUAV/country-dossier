@echo off
cd /d "%~dp0"
py -m venv venv
call venv\Scripts\activate
pip install -r requirements.txt
echo.
echo Done. Run: python app.py
pause
