@echo off
setlocal
cd /d "%~dp0"
pythonw.exe agent_a.py --no-auth --log-file agent_a.log
endlocal
