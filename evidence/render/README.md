# EXP-004 · Camera check

**The same poses did not produce byte-identical images across engines.** All 246 reference frames reproduced the original archived pixels exactly under 3.17.0. Re-rendering the same poses under 4.2.0 changed between 15 and 21 of the 307,200 pixels per image (median 16). A whole-frame hash would reject every image.

| Comparison | Result |
| --- | ---: |
| 3.17.0 vs. archived EXP-001 RGB, identical frames | 246 / 246 |
| 4.2.0 vs. archived EXP-001 RGB, identical frames | 0 / 246 |
| Pixel locations with at least one unequal channel, counted across frames | 4,095 / 75,571,200 |
| Frames with any channel differing by more than one level | 16 / 246 |
| Largest absolute difference on any 8-bit channel | 82 (blue, S001 wide, tick 2300, x=383, y=225) |
| Trace, events and result unchanged with capture enabled vs. disabled | 6 / 6 in each version |

## Two separate checks

1. **Hold pose fixed.** Decode the archived integration state only in the reference binding. Export `time`, `qpos`, `qvel` and `ctrl` at ticks 0, 100, …, 4000. These are the inputs that the original rendering path copies to scratch data. Use the `overview` camera and the original EXP-001 `Camera` class in each version (RGB, 640 × 480, 41 frames per episode). Compare decoded pixels, not PNG compression. Check that a vertical flip gives a larger mean absolute error. These data are for rendering, never for initializing a dynamics run.
2. **Hold engine fixed.** For each S001, S020 and S042 and each nominal and wide policy, settle natively and restore that same state twice, with and without saving images. Require equality of all trace arrays, the ordered event log and the result. The 3.17.0 run must also match the archived arrays and events. This check does not require equality between different engines.

Both used the classic renderer on Apple M4 Max, CGL, OpenGL 2.1 Metal – 91.7. [Reference inventory](3.17.0.json) · [Target inventory](4.2.0.json) · [Per-frame RGB hashes and differences](frames.csv). Pixel coordinates start at the upper left. The reported peak is the first maximum in row-major RGB order.

The controllers never use the images. This check does not establish perceptual equivalence for a vision policy or identify the cause of any pixel difference. A camera mismatch is not by itself evidence of a different physical trajectory.

## Reproduce from the EXP-004 root

Use a fresh directory and the original sibling EXP-001 checkout with its local `runs/exp001-v1` archive. Keep both engines on the same graphics backend. The original images and integration states are inputs; neither is modified.

```sh
set -e
for v in 3.17.0 4.2.0; do
  uv run --isolated --no-project --python 3.12.11 --with mujoco==$v --with numpy==2.6.0 --with pillow==13.0.0 python -B graphics.py runs/camera-repeat
done
uv run --isolated --no-project --python 3.12.11 --with numpy==2.6.0 --with pillow==13.0.0 python -B check_graphics.py runs/camera-repeat runs/camera-export
cmp evidence/render/frames.csv runs/camera-export/frames.csv
```

The checker reopens both sets of RGB files and the archive, recomputes every difference and validates the recorded hashes. Exact pixel hashes are platform-specific. Report a mismatch rather than using the new images as a replacement reference.
