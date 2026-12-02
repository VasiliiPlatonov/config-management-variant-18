@echo off
setlocal
python "%~dp0src\main.py" %*
exit /b %errorlevel%
