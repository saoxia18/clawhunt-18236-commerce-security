#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$ROOT"
if [ ! -x .venv/bin/python ]; then
  python3.11 -m venv .venv
fi
.venv/bin/python -m pip install --require-hashes -r environment/requirements.lock
.venv/bin/python tests/check_integrity.py
PYTHON="$ROOT/.venv/bin/python" .venv/bin/python -m pytest -q tests/test_commerce.py
