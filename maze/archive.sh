set -eu
python=.work/3.17.0/bin/python
"$python" -m robot_lab.cli verify
"$python" -m robot_lab.cli evaluate "$1/original" --smoke --workers 1
"$python" -m robot_lab.cli audit "$1/original" --smoke --workers 1 --replay
