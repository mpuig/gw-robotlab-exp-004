set -eu
. ./env.sh
python="$work/3.17.0/bin/python"
"$python" pins.py "$1"
"$python" -m robot_lab.cli verify
"$python" -m robot_lab.cli audit "$1" --workers 4 --replay
