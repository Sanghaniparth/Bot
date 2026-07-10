#!/usr/bin/env bash
# One-click launcher for macOS / Linux (MT5 live trading needs Windows, but the
# dashboard and offline simulator run anywhere).
set -e
cd "$(dirname "$0")"

echo "[1/2] Installing dependencies (first run only)..."
python3 -m pip install -r requirements.txt

echo "[2/2] Starting the dashboard at http://127.0.0.1:5000"
( sleep 2; (xdg-open http://127.0.0.1:5000 2>/dev/null || open http://127.0.0.1:5000 2>/dev/null) ) &
python3 server.py
