set -eu
mkdir -p ../runs/full-maze
python=$(uv python find 3.12.8)
. ./env.sh
for v in 3.17.0 4.2.0; do
    uv venv --python "$python" "$work/$v"
    uv pip sync --python "$work/$v/bin/python" --require-hashes --only-binary :all: ../maze/common.txt "../maze/$v.txt"
done
