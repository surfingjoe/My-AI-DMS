#!/bin/sh
set -eu
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
run=evidence/http-runs/$(date -u +%Y%m%dT%H%M%S%NZ)
mkdir "$run"
echo "$run"
(date -u; hostname; .venv/bin/python -V) > "$run/environment"
sha256sum src/dms/*.py src/dms/static/*.css src/dms/static/*.js src/dms/static/tabulator/* tests/*.cjs tests/*.py tests/*.sh tests/fixtures/*/* > "$run/manifest"
.venv/bin/python -u tests/http_suite.py > "$run/log" 2>&1 || { tail -40 "$run/log"; exit 1; }
tail -5 "$run/log"
