@echo off
setlocal
cd /d "%~dp0"
pythonw.exe agent_a.py --token "CHANGE_ME" --log-file agent_a.log
endlocal
