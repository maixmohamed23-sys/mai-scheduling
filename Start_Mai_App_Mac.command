#!/bin/bash
# Mai Scheduling Simulator: double-click to start (macOS). Also works on Linux: bash Start_Mai_App_Mac.command
cd "$(dirname "$0")"
echo "Starting Mai Scheduling Simulator..."
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.10-3.13 is needed. Install it from https://www.python.org/downloads/ and double-click this file again."
  read -r -p "Press Enter to close."; exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "First start: preparing the app. This takes a few minutes, only once."
  python3 -m venv .venv || { echo "Could not create the app environment."; read -r; exit 1; }
fi
if [ ! -f .venv/installed.ok ]; then
  .venv/bin/python -m pip install --upgrade pip && .venv/bin/python -m pip install -r requirements.txt && touch .venv/installed.ok || { echo "Installing failed. Check the internet connection."; read -r; exit 1; }
fi
echo "The app opens in your browser. Keep this window open while you use it; close it to stop the app."
.venv/bin/python -m streamlit run app.py
