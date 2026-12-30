# EXP-004 · Workcell pilot: same verdict, different motion

**All 21 paired comparisons kept the same M, D and classification on MuJoCo 4.2.0 as on 3.17.0.** Every pair had some state drift, despite identical commands and clocks. The largest block position error was **0.937373 µm** (S030 REPLAY and BASELINE at tick 810); the largest orientation error was **0.0000468568 rad** (native S001 nominal at tick 949). Neither exceeded the inherited replay diagnostics. This is evidence about six selected starts, not a compatibility guarantee.

| Comparison | Pairs | M: 3.17 → 4.2 | D: 3.17 → 4.2 | Same classification | Gains / losses | Exact ordered events |
|---|---:|---:|---:|---:|---:|---:|
| EXP-001 native settlement | 6 | 6 → 6 | 3 → 3 | 6 | 0 / 0 | 87 / 87 |
| EXP-001 common start | 6 | 6 → 6 | 3 → 3 | 6 | 0 / 0 | 87 / 87 |
| EXP-003 common start | 9 | 9 → 9 | 6 → 6 | 9 | 0 / 0 | 135 / 135 |

**Missing, censored, invalid: 0 each.** No unstable-physics, warning, schedule, input, clock or nonfinite failures. No event count/type changes or tick shifts. All 21 shared M events and all 12 shared D events had 0-tick time differences. A miss has no delivery-time delta. The two 001 comparisons reuse the same cases; 003 shares the workcell and nominal controller and deliberately duplicates nominal inputs. Do not interpret these counts as independent samples or success-rate estimates.

## Paired results

Every row completed motion at tick **3059** (6.118 s elapsed) on **both** engines. D columns give first qualifying tick, or `—` for false. Thus an integer means `completed_delivered`, `—` means `completed_missed`. Lift columns show bilateral contact ticks out of 400 (identical in each pair) and peak block center Z in mm, rounded for display. `First p` is the first exactly unequal position sample. Peak errors are across 4,001 aligned ticks. All first excursions above 10 µm or 0.0001 rad are null. The [full comparison](evidence/comparison.json) includes unrounded measures, first unequal ticks by field, first qualifying ticks, ordered entry/exit sequences and event deltas.

| Start / arm | D 3.17 | D 4.2 | Bilateral | Peak Z 3.17 → 4.2 (mm) | First p | Max Δp (µm) | Max angle (rad) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 001 native S001 nominal | — | — | 0 | 15.640991 → 15.641205 | 0 | 0.690999 | 4.686e-5 |
| 001 native S001 wide | — | — | 0 | 15.265748 → 15.265775 | 0 | 0.294772 | 1.699e-5 |
| 001 native S020 nominal | — | — | 0 | 15.207895 → 15.207893 | 0 | 0.383149 | 2.171e-5 |
| 001 native S020 wide | 2617 | 2617 | 400 | 133.102645 → 133.102645 | 0 | 0.000359 | 1.075e-7 |
| 001 native S042 nominal | 2632 | 2632 | 400 | 133.119492 → 133.119508 | 0 | 0.022205 | 3.377e-6 |
| 001 native S042 wide | 2617 | 2617 | 400 | 133.140617 → 133.140624 | 0 | 0.176381 | 9.092e-6 |
| 001 common S001 nominal | — | — | 0 | 15.640991 → 15.641056 | 5 | 0.344070 | 1.313e-5 |
| 001 common S001 wide | — | — | 0 | 15.265748 → 15.265748 | 5 | 0.001964 | 9.424e-8 |
| 001 common S020 nominal | — | — | 0 | 15.207895 → 15.207884 | 4 | 0.247903 | 3.354e-5 |
| 001 common S020 wide | 2617 | 2617 | 400 | 133.102645 → 133.102645 | 4 | 0.0000681 | 1.032e-7 |
| 001 common S042 nominal | 2632 | 2632 | 400 | 133.119492 → 133.119492 | 4 | 0.001868 | 1.264e-7 |
| 001 common S042 wide | 2617 | 2617 | 400 | 133.140617 → 133.140617 | 4 | 0.002010 | 1.075e-7 |
| 003 common S030 REPLAY | 2633 | 2633 | 400 | 133.092228 → 133.092244 | 3 | 0.937373 | 2.232e-5 |
| 003 common S030 BASELINE | 2633 | 2633 | 400 | 133.092228 → 133.092244 | 3 | 0.937373 | 2.232e-5 |
| 003 common S030 CANDIDATE | — | — | 0 | 15.198395 → 15.198294 | 3 | 0.877930 | 4.201e-5 |
| 003 common S071 REPLAY | 2632 | 2632 | 400 | 133.117055 → 133.117055 | 4 | 0.0000839 | 2.365e-7 |
| 003 common S071 BASELINE | 2632 | 2632 | 400 | 133.117055 → 133.117055 | 4 | 0.0000839 | 2.365e-7 |
| 003 common S071 CANDIDATE | 2632 | 2632 | 400 | 133.124408 → 133.124408 | 4 | 0.0000295 | 2.384e-7 |
| 003 common S072 REPLAY | — | — | 126 | 15.065443 → 15.065554 | 4 | 0.497273 | 2.765e-5 |
| 003 common S072 BASELINE | — | — | 126 | 15.065443 → 15.065554 | 4 | 0.497273 | 2.765e-5 |
| 003 common S072 CANDIDATE | 2632 | 2632 | 400 | 133.125952 → 133.125952 | 4 | 0.000105 | 1.115e-7 |

- **Controller contrasts did not reverse.** In both 001 start modes wide gained S020, tied S001 (both missed) and S042 (both delivered, wide 15 ticks earlier), and lost none. In 003 the +1 mm candidate lost S030, tied S071 and gained S072 versus baseline. REPLAY and BASELINE had identical trace arrays within each engine.
- **Dwell was interrupted on every delivery.** In both engines the enter / exit / re-enter sequences were 2092 / 2107 / 2117 for D=2617, 2107 / 2121 / 2132 for D=2632 and 2107 / 2121 / 2133 for D=2633. Misses never entered. The bilateral and inside booleans agreed at every tick. The scratch contact **count** nevertheless changed from 10 to 9 at tick 808 of S030 REPLAY and BASELINE only. Count alone does not identify which contact or the cause.
- **Exact equality is stricter than the replay tests.** First unequal integration field samples (qpos, qvel, warm start) and block quaternion components occurred at tick 0 for all six native pairs, tick 1 for all 15 common pairs. Clock, control and applied forces never differed. Maximum TCP displacement was 0.789 µm. Position errors use Euclidean distance; angles use the original `2 acos(clip(abs(dot(q,r)),0,1))`. Roundoff can give a tiny nonzero angle even for equal arrays. Exact hashes are not a pose metric.

## What was verified and how

1. **Archive gate, 3.17.0 only.** The frozen [001 replay](evidence/001-archive/report.json) passed all six cases with no output frames or viewer. The original [003 pilot](evidence/003-archive/report.json) passed all nine arms; its `starts` matched `results.json` exactly, including state/action digests. Original guards remained in force. Inputs were checked against the manifest and pilot pins; no updates to any sibling source or lock.
2. **Reference path gate.** Before running any target trajectory, both 001 start modes reproduced every archived trajectory array byte-for-byte, exact events and measured result fields. All 003 reference state/action hashes, flags, times and classifications matched the published development pilot. Its nominal poses/events also passed its original fixture checks. These 15 archive checks were separate from the 42 retained comparison episodes (21 per engine). Only the specified cases were run.
3. **Starts.** For 001 each engine ran unmodified `prepare` once per offset, parked at 40 mm opening for 250 batched 2 ms steps, with original clock, warning, velocity and pickup checks. Fresh copies of each snapshot served nominal and wide. The common path instead restored the named source start without settling. For 003 the three pinned fixtures alone supplied common starts, with a fresh restore per arm, no new settlement. The source native and common 001 trace arrays were identical. On 4.2, switching between these starts changed peak pairwise block displacement by up to 0.387116 µm and orientation by up to 3.632e-5 rad without changing any verdict. Common-start drift shows settlement alone cannot explain cross-version drift.
4. **Open-loop commands and clock.** Both versions used frozen `Episode.stream` and its scratch forward each tick. All 800 five-axis commands at ticks 0:5:3995 matched exactly across engines, including live scripts versus their archive where available. Each command was checked against the next five states' control fields. 003 REPLAY used archived commands, BASELINE generated them live, and CANDIDATE shifted only X at waypoints 1–4. Original checks covered the smooth ramp (0–200 ticks in, 1200–1800 out, absolute X tolerance 1e-18 m), and exact unchanged axes. Every episode had 4,001 states, from elapsed 0 through 8 s, no early stop. Native absolute time ran from 0.5000000000000003 to 8.499999999999508 s; maximum elapsed-clock error was 6.60e-13 s or less. Totals per engine: 84,021 state records, 16,800 commands and 84,000 rollout steps, excluding settlement and archive checks.
5. **Independent offline audit.** [compare.py](compare.py) verified retained trace hashes and schedules, reconstructed the eight rotated block corners in this fixed axis-aligned bin, and independently checked the original judge: all phases followed by 50 continuous parked intervals for M; 500 continuous intervals with all corners inside plus 0.1 mm allowance for D. It checked first ticks, classification, entry/exit events, lift and applied controls. The paired check treats any event count/type mismatch or ordered shift over one tick as a flag. These are sampled simulated events, not wall-clock timings.

### Settlement and state adapter

Native settled differences (target minus source; maxima are absolute component magnitudes). Velocity and warm-start entries mix translational and angular components; these columns are not norms across units. Raw vectors are in both 001 reports and their signed differences in `comparison.json`.

| Offset ID | Requested X (mm) | Block distance (m) | Max Δqvel | Max Δwarm start |
|---|---:|---:|---:|---:|
| S001 | -19.803590250 | 4.039e-11 | 3.498e-10 | 1.034e-7 |
| S020 | -12.279851402 | 3.999e-11 | 1.182e-9 | 5.762e-8 |
| S042 | -3.333302360 | 4.664e-11 | 4.818e-10 | 7.956e-9 |

The adapter in [run.py](run.py) reuses [preflight.py](../preflight.py) on only these six archived inputs, exporting one named NPZ per start under the source folders. `mjSTATE_INTEGRATION` changed from 16383 to 32767. No opaque state crosses engines. Both sizes are 99 float64 values. Each report lists the full ordered layout and per-flag lengths including empty fields. Active named arrays have shape `(1,n)`:

- Time (1, s); qpos (12: Y, X, Z, left, right slides and free XYZ in m, then unit wxyz); qvel and acceleration warm start (11 each, same slide order then free translation and rotation, m/s and rad/s or their derivatives).
- Control (5: X, Y, Z, left, right in m); generalized applied force (11, N or N·m); body applied wrenches (48, force then torque per world, bin, bridge, carriage, wrist, left, right, part).
- Activation, history, equality, mocap, user and plugin fields were empty. The 4.2-only plastic field has length zero. All shared fields passed exact read-back, source archive round-trip and native snapshot/restore checks. Scratch tick-zero body position and orientation matrix maximum absolute differences were zero for all six common starts. The recorded native packing was checked against named API reads at every tick; no later state steered a rollout.

### Environment and model review

Four task/version virtual environments on one Apple M4 Max, macOS 27.2.1 arm64; CPython 3.12.11, NumPy 2.6.0, float64, CPU thread controls set to one. Package and native versions agree. All non-MuJoCo packages matched; 4.2 splits out `mujoco-core`, `mujoco-studio` and `mujoco-studio-wasm`. These are different native builds, not an isolated test of a single algorithm. See the reports for input, interpreter, native library, binding and NumPy hashes.

Reviewed the [4.0.0–4.2.0 changes](https://mujoco.readthedocs.io/en/4.2.0/changelog.html) (HTML SHA-256 `194f77f612bfe953b40cd37f16d0345fbd4a59b79177aeaee5f159a6b52db510`), including plastic state, contact mixing, elliptic Newton factors, SIMD changes and binding packaging. The original XML compiled without warnings in both engines. Joint/actuator layout, collision filters, geom dimensions, masses, friction, contact parameters and shared option values matched. Both used implicitfast at 2 ms, elliptic cone, impratio 10, Newton 100 iterations, tolerance 1e-8. Source `geom_solmix` was uniformly 1; target uses global `fricmix=MAX`, `solmix=AVERAGE`. Native defaults were not overridden. `mj_step(nstep=250)`, contact geom/dist access, warning counters and scratch FK worked without runner changes. Only migration and the new comparison wrapper were needed; the 4.2 run is not an official replay. No causal attribution to a specific release change, rendering, timing benchmark or real-robot inference.

## Evidence and reproduction

[001 source](evidence/001-source/report.json) · [001 target](evidence/001-target/report.json) · [003 source](evidence/003-source/report.json) · [003 target](evidence/003-target/report.json) · [Paired diagnostics](evidence/comparison.json). Each case's compressed trace sits beside its report as `<start>-<id>-<arm>.npz`. `states` must be decoded using that report's native schema, not the other engine's mask.

From `workcell/`, verify saved evidence without stepping (Python 3.12.11 and NumPy 2.6.0):

```sh
shasum -a 256 -c SHA256SUMS
python -I -B compare.py evidence
```

To repeat the full pilot with the original siblings and archives, use a clean workcell runtime (`.runtime/` absent), uv, macOS arm64 and an installed Python 3.12.11. `sh run.sh reproduction` creates local environments and caches, runs both archive gates, both sources, both targets, then the offline comparison into a **new** folder. The retained run used the same staged commands individually with output name `evidence` (uv 0.11.28). Existing evidence is not overwritten. No other offset, shift, controller, renderer or benchmark is included.
