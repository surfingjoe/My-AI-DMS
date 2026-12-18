#!/bin/sh
set -eu
export PYTHONPATH=src PYTHONDONTWRITEBYTECODE=1
export RUN=evidence/runs/$(date -u +%Y%m%dT%H%M%S%NZ)
mkdir "$RUN"
echo "$RUN"
(date -u; uname -a; id; cat /proc/net/dev /proc/net/route /proc/net/ipv6_route; .venv/bin/python -c 'import sys,sqlite3;print(sys.version,sqlite3.sqlite_version)') > "$RUN/environment"
sha256sum src/dms/*.py tests/*.py tests/run.sh tests/fixtures/*/* tests/fixtures/manifest.json > "$RUN/manifest"
.venv/bin/python -u tests/runner.py > "$RUN/log" 2>&1 || { tail -50 "$RUN/log"; exit 1; }
tail -5 "$RUN/log"
