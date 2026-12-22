# Windows setup — XM MT5 read-only bridge

This setup is for the root-level `windows_mt5_bridge.py` only. It sends market quotes and completed candles from the XM MT5 desktop terminal to the existing Render API.

## Requirements

- Windows 10/11 64-bit PC or Windows VPS.
- XM MT5 desktop terminal installed and logged into the **XM demo** account on server `XMGlobalMU-MT5 2`.
- Python 3.12 x64 and the Python Launcher (`py`).
- A valid `MT5_BRIDGE_TOKEN` configured privately in the Render API environment.

## One-time setup

1. On GitHub, open the repository branch `feature/tradingview-lightweight-charts` and choose **Code → Download ZIP**.
2. Extract the ZIP on Windows. Do not run the setup from inside the ZIP preview.
3. Install Python 3.12 x64 from https://www.python.org/downloads/windows/ if it is not already installed. Enable the Python Launcher and Add Python to PATH.
4. Install and open XM MT5. Sign in to the demo account on `XMGlobalMU-MT5 2`.
5. Double-click `SETUP_XM_BRIDGE.bat` in the extracted repository folder.
6. Enter the private bridge token when prompted. It is held only in the running command window and is not written to a file.

The script creates an isolated `.venv` folder and installs `bridge/requirements.txt`. It does not overwrite source files or store credentials.

## Safety

- The bridge has a hard demo-account/server check.
- It only reads quotes and completed OHLC candles.
- It does not import or call broker order-placement functions.
- Keep `order_execution_enabled=false` on the backend.
- Never paste broker passwords, investor passwords, or bridge tokens into GitHub issues, source files, or public chats.

## Troubleshooting

- If Python is missing, install Python 3.12 x64 and run the batch file again.
- If MT5 cannot initialize, open the XM terminal, confirm the demo account is logged in, and check the terminal path.
- If the API returns 401/403, verify the private `MT5_BRIDGE_TOKEN` matches the backend environment.
- If the bridge reports a different server or live account, stop. Do not bypass the demo safety check.
- Keep the PC awake and the terminal open while live market data is required.

This setup script does not install Windows, XM MT5, create an XM account, configure Render secrets, or guarantee that a free VPS will remain online.
