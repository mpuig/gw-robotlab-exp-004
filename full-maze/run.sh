# From full-maze/ after setup.sh. Refuse to overwrite an earlier run.
set -eu
. ./env.sh
archive=${1:?Path to the full EXP-000 evaluation directory}
out="$work/raw"
mkdir "$out"
bash audit.sh "$archive" > "$out/audit.log" 2>&1
for v in 3.17.0 4.2.0; do
    "$work/$v/bin/python" run.py "$archive" "$out" "$v"
done
"$work/3.17.0/bin/python" analyze.py "$out" "$work/results"
