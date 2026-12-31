#!/bin/sh
set -eu
python /service/app/seed_data.py
exec python -m uvicorn main:app --app-dir /service/app --host 0.0.0.0 --port "${PORT:-8000}"
