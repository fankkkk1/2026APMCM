@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" "competition\tools\verify_setup.py"
set "APMCM_EXIT=%ERRORLEVEL%"
echo.
echo Report: competition\validation\setup_report.json
pause
exit /b %APMCM_EXIT%
