@echo off
setlocal
cd /d "%~dp0"

echo Installing/updating PyInstaller...
py -m pip install --upgrade pyinstaller
if errorlevel 1 goto :error

echo Installing project dependencies...
py -m pip install -r requirements.txt
if errorlevel 1 goto :error

echo Building smss.exe...
py -m PyInstaller --noconfirm --clean --onefile --noconsole --name smss agent_a.py
if errorlevel 1 goto :error

echo Building ScreenController.exe...
py -m PyInstaller --noconfirm --clean --onefile --noconsole --name ScreenController controller_b.py
if errorlevel 1 goto :error

echo.
echo Build completed. Files are in the dist folder:
echo   dist\smss.exe
echo   dist\ScreenController.exe
pause
exit /b 0

:error
echo.
echo Build failed. Read the error above.
pause
exit /b 1
