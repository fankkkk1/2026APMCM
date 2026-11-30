@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" "competition\tools\submission.py" preflight
set "APMCM_EXIT=%ERRORLEVEL%"
echo.
echo Report: competition\submission\preflight.json
pause
exit /b %APMCM_EXIT%
