#!/bin/sh
# Run from workcell/ with a new output directory name.
set -eu
. ./env.sh
out=${1:?new output directory name required}
test ! -e "$out"
for task in 001 003; do
    setup "$task-source" 3.17.0
    setup "$task-target" 4.2.0
done
for stage in archive source target; do
    engine=$stage
    if [ "$stage" = archive ]; then engine=source; fi
    for task in 001 003; do
        ".runtime/$task-$engine/bin/python" -I -B run.py "$task" "$stage" "$out"
    done
done
.runtime/001-source/bin/python -I -B compare.py "$out"
