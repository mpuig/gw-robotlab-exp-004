# Reproducing EXP-004

There are three different checks: inspect the published measurements, run the policies again, or audit the original local archives. A regenerated archive can have identical trajectories but different timestamps and compression. Keep it separate. **Never replace an original archive, weaken a hash check or regenerate an input roster.**

The tested platform was macOS arm64 on an Apple M4 Max. Use `uv`, CPython 3.12.8 for the maze and 3.12.11 for the workcell. Package pins and binary hashes target that platform. An exact mismatch on another platform needs investigation; it is not a measured change of task outcome.

## Checkouts

Clone into a fresh parent directory. The names matter. EXP-004 is a comparison harness, not a replacement installation of the other labs.

```sh
set -e
git clone https://github.com/mpuig/gw-robotlab-exp-004.git
for lab in 000 001 003; do
  git clone "https://github.com/mpuig/gw-robotlab-exp-$lab.git"
done
git -C gw-robotlab-exp-000 checkout --detach c29491817228045563e9f2fc9fd73090bb5770b9
git -C gw-robotlab-exp-001 checkout --detach 292c6a4bb6ffecb3f9879a95d62d751e868e472a
git -C gw-robotlab-exp-003 checkout --detach 489ee2582aa63ffe6ebd14eeafe896d9f6c11c51
uv python install 3.12.8 3.12.11
cd gw-robotlab-exp-004
```

## Workcell: all 1,269 comparisons without original archives

Only EXP-003 and EXP-004 are needed for this part. EXP-003 includes the original workcell source, XML, configuration, three command tapes and both rosters. EXP-004 includes the [named initial states](evidence/full/workcell.npz) from the preflight. The extra 4.2.0 field is unused. The following two processes each run 400 EXP-001 episodes, 866 EXP-003 controller episodes and three replay diagnostics. No viewer, renderer or local `runs` directory is needed.

```sh
set -e
for version in 3.17.0 4.2.0; do
  uv run --isolated --no-project --python 3.12.11 --with numpy==2.6.0 --with mujoco==$version python -B repeat_cell.py --workers 2
done
```

`repeat_cell.py` independently constructs fresh episodes. It restores each named state and checks read-back; the native EXP-001 branch also settles the block separately in each engine. For each run, it compares a digest of the complete result, ordered events and the SHA-256 of each trace array (including actions, integration states, positions, orientations and contact counts) with [the full run ledger](evidence/workcell-hashes.csv). The ledger comes from the full run, not from the reimplementation. It deliberately excludes compression and wall-clock metadata. Do not use `--export` when reproducing. See the [full workcell audit](full-workcell/) for the stricter original-archive checks, which additionally require private run files including their original timestamps.

## Maze: generate the reference archive first

Only EXP-000 and EXP-004 are needed. Use an empty output path. No original training data or retraining is needed. The runner checks archived array contents, not ZIP timestamps.

```sh
set -e
(
  cd ../gw-robotlab-exp-000
  uv sync --frozen
  uv run --frozen robot-lab verify
  uv run --frozen robot-lab evaluate runs/reproduction --workers 4
)
(
  cd full-maze
  bash setup.sh
  bash run.sh "$(cd ../../gw-robotlab-exp-000/runs/reproduction && pwd)"
)
```

See [full-maze](full-maze/) for the comparisons and the distinction between live execution, fixed actions and exhausted tapes. Replaying a successful tape that ends too early in the other version cannot establish that version’s eventual outcome.

## Camera: verify the table or repeat image capture

To check the published frame table and its pilot overlap without rendering:

```sh
uv run --isolated --no-project --python 3.12.11 --with numpy==2.6.0 --with pillow==13.0.0 python -B audit_camera.py evidence/camera
```

For a new camera comparison, generate the EXP-001 3.17.0 archive in a **fresh checkout** with rendering enabled. The scripts expect the path below. Use the same graphics backend for both engines.

```sh
set -e
(
  cd ../gw-robotlab-exp-001
  test ! -e runs/exp001-v1
  uv sync --frozen
  uv run --frozen robot-lab compare --config configs/exp001.toml --out runs/exp001-v1
  uv run --frozen python scripts/audit_run.py runs/exp001-v1
)
for version in 3.17.0 4.2.0; do
  uv run --isolated --no-project --python 3.12.11 --with numpy==2.6.0 --with pillow==13.0.0 --with mujoco==$version python -B full_camera.py runs/camera-repeat --workers 2
done
uv run --isolated --no-project --python 3.12.11 --with numpy==2.6.0 --with pillow==13.0.0 python -B audit_camera.py runs/camera-export --archive runs/camera-repeat
cmp evidence/camera/frames.csv runs/camera-export/frames.csv
```

The audit recomputes every metric from decoded RGBs, checks the original 3.17.0 pixels, compares both sets of saved poses, checks capture with and without rendering and requires the 246 pilot comparisons to match. Graphics drivers can affect exact pixels. A mismatch is a diagnostic, not a verdict on physical accuracy.

## Timing

Run the [benchmark](benchmark/) after the bulk jobs finish. Do not compare throughput by timing the archive verification commands above. They include varying amounts of inference, compression, rendering and I/O.
