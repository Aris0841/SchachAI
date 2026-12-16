#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
.venv/bin/python -c 'import sys; sys.exit("Python 3.11 oder neuer erforderlich" if sys.version_info < (3,11) else 0)'
.venv/bin/python -m pip --disable-pip-version-check install -r requirements.txt
exec .venv/bin/python app.py
