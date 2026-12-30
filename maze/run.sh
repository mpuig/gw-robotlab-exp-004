#!/bin/bash
# Run from maze/. Keep the checked-in results immutable.
set -eu
. ./env.sh
out=${1:?Use a new output directory name under maze/}
[[ "$out" =~ ^[a-zA-Z0-9_-]+$ ]] || exit 2
mkdir "$out"
for v in 3.17.0 4.2.0; do
    python=.work/$v/bin/python
    if [ ! -x "$python" ]; then
        uv venv --python 3.12.8 .work/"$v"
    fi
    uv pip sync --python "$python" --require-hashes --only-binary :all: common.txt "$v.txt"
    if [ "$v" = 3.17.0 ]; then
        bash archive.sh "$out" > "$out/archive.log" 2>&1
    fi
    "$python" pilot.py "$out" "$v"
    "$python" compiled.py "$out"
done
.work/3.17.0/bin/python compare.py "$out"
