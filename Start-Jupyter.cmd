@echo off
setlocal
cd /d "%~dp0"
set "PATH=C:\Users\DELL\AppData\Local\Programs\MathModeling\Graphviz-16.1.1\Graphviz-16.1.1-win64\bin;C:\Users\DELL\Documents\ChatGPT\2026APMCM\.venv\Lib\site-packages\pypandoc\files;%~dp0.venv\Scripts;%PATH%"
set "BROWSER_PATH=C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
set "PYTHONUTF8=1"
"%~dp0.venv\Scripts\python.exe" -m jupyterlab --ServerApp.ip=127.0.0.1 --notebook-dir=.
