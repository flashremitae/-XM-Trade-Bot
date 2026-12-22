@echo off
setlocal
title XM MT5 Read-Only Bridge Setup

echo ==========================================
echo XM MT5 READ-ONLY MARKET DATA BRIDGE
echo Demo account only - order execution OFF
echo ==========================================
echo.

cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher was not found.
  echo Install Python 3.12 x64 from https://www.python.org/downloads/windows/
  echo Enable "Add Python to PATH" and "Install launcher for all users".
  pause
  exit /b 1
)

py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 x64 is required for this setup.
  echo Install it from https://www.python.org/downloads/windows/
  pause
  exit /b 1
)

if not exist "windows_mt5_bridge.py" (
  echo windows_mt5_bridge.py is missing.
  echo Extract the complete GitHub repository ZIP, then run this file again.
  pause
  exit /b 1
)

set "MT5_TERMINAL_PATH=C:\Program Files\MetaTrader 5\terminal64.exe"
if not exist "%MT5_TERMINAL_PATH%" (
  set /p MT5_TERMINAL_PATH=Enter full path to XM MT5 terminal64.exe:
)
if not exist "%MT5_TERMINAL_PATH%" (
  echo MT5 terminal file was not found. Install XM MT5 first.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating isolated Python environment...
  py -3.12 -m venv .venv
  if errorlevel 1 goto :failed
)

echo Updating pip and installing bridge dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m pip install -r bridge\requirements.txt
if errorlevel 1 goto :failed

set "XM_BOT_API_URL=https://xm-trade-bot-api.onrender.com"
set /p XM_BOT_API_URL=Backend URL [https://xm-trade-bot-api.onrender.com]:
if "%XM_BOT_API_URL%"=="" set "XM_BOT_API_URL=https://xm-trade-bot-api.onrender.com"

echo.
echo Paste the bridge token configured privately on the Render service.
echo The token is used only for this running Windows session and is not saved.
set /p MT5_BRIDGE_TOKEN=Bridge token:
if "%MT5_BRIDGE_TOKEN%"=="" (
  echo Bridge token is required. No files were changed.
  pause
  exit /b 1
)

echo.
echo IMPORTANT: Open XM MT5 and sign in to the XM DEMO account
echo on server XMGlobalMU-MT5 2 before continuing.
echo This bridge rejects live accounts and never places trades.
pause

set "MT5_TERMINAL_PATH=%MT5_TERMINAL_PATH%"
".venv\Scripts\python.exe" windows_mt5_bridge.py
goto :end

:failed
echo.
echo Setup failed. Review the error above; no existing project files were removed.
pause
exit /b 1

:end
echo.
echo Bridge stopped. Press any key to close.
pause
