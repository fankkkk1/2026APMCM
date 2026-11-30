@echo off
setlocal
cd /d "%~dp0"
"E:/Program Files/MATLAB/R2026b/bin/matlab.exe" -sd "%~dp0." -r "addpath(fullfile(pwd,'utils'));"
