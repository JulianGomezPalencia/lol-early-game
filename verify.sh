#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python=python3
if [[ -x .venv/bin/python ]]; then python=.venv/bin/python; fi
"$python" src/test_minute15.py
"$python" src/verificar_privacidad.py data/derived
"$python" src/verificar_privacidad.py data/sample
