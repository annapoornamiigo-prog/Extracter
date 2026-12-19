#!/bin/bash
set -e
cd "$(dirname "$0")"
PYTHON=${PYTHON:-python3}
$PYTHON -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"'
[ -d .venv ] || $PYTHON -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
