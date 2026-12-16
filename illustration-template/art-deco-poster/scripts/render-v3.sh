#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PY="${OKOU_PYTHON:-$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3}"
if [ ! -x "$PY" ]; then PY=python3; fi
export PYTHONDONTWRITEBYTECODE=1
exec "$PY" "$HERE/poster.py" "$@"
