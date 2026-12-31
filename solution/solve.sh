#!/bin/sh
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cp -R "$ROOT/solution/reference/." "$ROOT/environment/app/"
find "$ROOT/environment/app" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$ROOT/environment/app" -type f -name '*.pyc' -delete
