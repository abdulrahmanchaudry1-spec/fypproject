@echo off
setlocal

REM One-file Windows .exe builder for Waiter App
REM Output will be in .\dist\WaiterApp.exe

cd /d "%~dp0"

echo ============================================================
echo  Building WaiterApp.exe (one-file)...
echo ============================================================

REM Ensure build tools are installed
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m pip install pyinstaller

REM Run the Python build script (PyInstaller wrapper)
py setup.py

echo.
echo ============================================================
echo  Done.
echo  EXE: %cd%\dist\WaiterApp.exe
echo ============================================================
pause


