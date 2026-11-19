#!/usr/bin/env sh
set -e
cd "$(dirname "$0")"
python3 -m pip install -r requirements.txt
printf 'Open http://127.0.0.1:8765/general in your browser. Ctrl+C to stop.\n'
python3 app.py
