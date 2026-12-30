#!/bin/sh
# From the EXP-004 root. Use uv's default cache, not either pilot's scratch area.
set -eu
unset VIRTUAL_ENV PYTHONPATH UV_CACHE_DIR
export UV_NO_CONFIG=1 UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1
base=runs/benchmark-dev
mkdir -p "$base"
for side in source target; do
    if [ "$side" = source ]; then version=3.17.0; else version=4.2.0; fi
    cell=workcell/.runtime/001-$side
    if [ ! -x "$cell/bin/python" ]; then
        echo "Missing $cell; see benchmark/README.md" >&2
        exit 1
    fi
    maze=$base/maze-$side
    if [ ! -x "$maze/bin/python" ]; then
        uv venv --no-project --python 3.12.8 "$maze"
    fi
    uv pip sync --python "$maze/bin/python" --require-hashes --only-binary :all: maze/common.txt "maze/$version.txt"
done
