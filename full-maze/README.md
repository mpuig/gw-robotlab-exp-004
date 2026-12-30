# EXP-004 · All 501 maze starts

**The upgrade changed five fresh-execution verdicts.** Four goals became failures and one timeout became a goal. All five were generated boards with the waypoint PPO (`ppo_rand_hint`). Replaying the old commands identified a different set of failures: all six goals lost on replay were still reached with live feedback. For randomized start 10030 the replay reached the goal two commands earlier, but fresh execution timed out.

[Per-case comparisons](results/pairs.csv) · [Totals and timing histograms](results/summary.json) · [Reproduction](#cpu-reproduction)

| Mode | 3.17.0 goals / falls / timeouts | 4.2.0 goals / falls / timeouts | Same verdict | Gain | Loss | Other change | Censored |
|---|---:|---:|---:|---:|---:|---:|---:|
| Native | 1,073 / 57 / 874 | 1,070 / 58 / 876 | 1,999 | 1 | 4 | 0 | 0 |
| Fixed | 1,073 / 57 / 874 | 996 / 63 / 872 | 1,923 | 1 | 6 | 1 | 73 |

No cases were missing or invalid. Only **1,931** fixed pairs have two known terminal outcomes. The 73 exhausted tapes ended at 72 reference goals and one reference fall (37 waypoint PPO and 36 expert tapes). The difference between 1,073 and 996 observed goals is **not** the number of losses.

### Every observed verdict change

Entries are status and command number. All are generated layouts. `S` is marked start; `hint` is `ppo_rand_hint`. The shared gain is one case, not two independent discoveries.

| Start, seed, controller | 3.17.0 both | 4.2.0 native | 4.2.0 fixed |
|---|---|---|---|
| S 10002 expert | goal 822 | goal 822 | fall 772 |
| S 10088 hint | goal 820 | fall 631 | censored 820 |
| S 10116 hint | goal 487 | goal 442 | fall 386 |
| S 10125 hint | goal 465 | timeout 1500 | censored 465 |
| S 10164 hint | timeout 1500 | timeout 1500 | fall 853 |
| S 10165 expert | goal 860 | goal 860 | fall 793 |
| random 10030 hint | goal 450 | timeout 1500 | goal 448 |
| random 10078 hint | goal 360 | goal 360 | fall 325 |
| random 10083 expert | goal 867 | goal 867 | fall 631 |
| random 10145 hint | timeout 1500 | goal 416 | goal 412 |
| random 10186 hint | goal 362 | timeout 1500 | censored 362 |
| random 10194 hint | goal 606 | goal 561 | fall 521 |

### Times and trajectories

- **Native:** of 1,069 shared goals, 27 arrived earlier, 1,015 at the same command and 27 later (range −45 to +149 commands, −0.90 to +2.98 simulated seconds). Of 57 shared falls, two shifted (−1 and +485 commands). All 873 shared timeouts matched. Across 1,603,907 aligned commands, actions differed in 934 pairs and controls in 932. The largest sampled ball separation was 0.933 m (random 10065 hint).
- **Fixed:** of 995 shared goals, 36 arrived earlier (up to 45 commands) and 959 matched. No later event is observable past tape end. All 56 shared falls and 872 shared timeouts matched. Every action and applied control matched across 1,602,842 aligned commands, yet sampled ball separation reached 0.986 m (S 10164 hint).
- **Pilot comparison:** all 32 overlapping rows and 64 trace hashes matched the pilot, including its single 20 ms earlier native goal. Its zero changes did not extend to the full suite. All verdict changes, censored tapes and shared-event timing shifts were on generated boards. Integrated poses differed in every pair, including fixed boards. These are regression results for these builds and frozen inputs, not evidence of physical accuracy, a particular solver cause, generalization to new layouts or better policy quality.

## What the two comparisons measure

This extends the [maze pilot](../maze/README.md) after its results were known. It uses all 501 frozen EXP-000 conditions: one marked and 100 randomized starts on the fixed board, plus both marked and randomized starts on each of 200 generated layouts. Each condition has two applicable frozen PPO policies, the original route expert and a zero control. The two modes and two versions produce **8,016 episodes**, not 8,016 independent trials. The historical replay audit adds no new cases. There is no training, selection by outcome, rendering or speed measurement.

- **Native (fresh execution):** each engine runs to its own terminal with deterministic CPU PPO, the expert on its own full-precision environment state, or constant zero. The expert does not consume the float32 PPO input. An action difference need not follow a recorded observation difference for that controller.
- **Fixed (tape replay):** each engine applies the archived 3.17.0 actions with their original dtype through the original clipping and accumulating tilt controller. Stop at first terminal or end of tape. If 4.2.0 has not terminated by tape end, its endpoint is **censored**: not a timeout, loss, or known later goal. Do not pad or correct the state. Applied controls as well as actions must agree byte for byte on the shared prefix.

Each run resets from the frozen seed without settling. Ten 2 ms steps make one command. Use the original sampled `xpos` without an extra forward pass, before rounding: horizontal distance to nominal goal strictly below 40 mm wins; otherwise height below 0.2 m (generated code: `0.3 - 0.1`) means fall; otherwise command 1,500 times out. A gain or loss crosses the goal/no-goal boundary; a fall/timeout switch is a changed failure. Timing deltas are target minus reference, **only for identical outcomes**, in commands or simulated seconds. Timeout is a fixed horizon, not a completion time.

## Evidence and audit

- [Pairs](results/pairs.csv) follows the [pilot table](../maze/results/pairs.csv). `case` is `board-start-seed-model`; `S` means marked start. Each row gives both endpoints (or last observed prefix), including raw clock, signed `40 mm − distance`, planar travel from successive `qpos` samples and peak absolute measured axis tilt. Compare commands 1…min(N,M) and boundaries 0…min(N,M), including the initial state. Observation i precedes action i+1. `*_first` is the first numerically unequal sample, blank if none; `*_unequal` counts samples, `*_bytes_equal` separately compares the aligned arrays. Norms are Euclidean, in metres for `xpos` and integrated `ball_xyz`, radians for measured two-axis `tilt` and applied `ctrl`; `*_peak_at` locates the first nonzero maximum. `ball_angle_max_rad` uses sign-invariant normalized quaternion distance. These diagnostics do not cover every substep.
- [Totals](results/summary.json) gives transitions, shared timing histograms (command delta → count), aligned counts and drift per mode. [Hashes](results/hashes.csv) gives each shared reset digest (SHA-256 of Python sorted-key JSON) and the four raw NPZ file digests. The large traces stay local. [Runtime and model inventories](results/provenance.json) include engine and native binary versions and hashes, dependencies, threading, the original audit and local inventory digests.
- [Input pins](inputs.json) were taken before running the comparison. They cover the EXP-000 [source revision](https://github.com/mpuig/gw-robotlab-exp-000/tree/c29491817228045563e9f2fc9fd73090bb5770b9) freeze, weights, published CSV, audit code, pilot inputs and all episodes from its existing `runs/exp000-v1` archive. [Array hashes](pins.py) include sorted keys, dtype, shape and bytes rather than ZIP encoding. The original `verify` and full `audit --replay` ran first. Both 3.17.0 paths then had to reproduce the archived poses and actions byte for byte, clocks, outcomes and endpoint metrics, and match each other on every recorded array. The target required completed reference coverage, unchanged pins, matching non-MuJoCo dependencies and rehashed reference traces.
- [Execution](run.py) directly reuses the pilot rollout and its reset, collision switch, state round-trip, scratch batch, clock, contact, warning, control and scoring checks. Compiled inventories must match the respective pilot; no defaults changed and no native snapshot crossed versions. See the [pilot migration review](../maze/README.md#migration-review) for build, mixing and inertia differences. [Analysis](analyze.py) checks exact file coverage, reset parity and hashes, independently re-scores each saved trace with the pilot reader, checks tape boundaries, compares every aligned sample and requires all 32 pilot rows to match. Invalid or missing runs stop publication instead of becoming misses.

## CPU reproduction

For the delivered tables alone, from `full-maze/` with Python 3.12 and NumPy (no archive or simulation needed):

```sh
shasum -a 256 -c SHA256SUMS
PYTHONPATH=../maze python -B test_results.py -v
```

For a new full run use the public EXP-000 checkout at the revision above as a sibling of EXP-004, `uv` and CPython 3.12.8 on Apple silicon macOS. The pilot wheel hashes are platform-specific. Floating-point differences on other builds can break the strict reference gate; do not relax the pins to force a match. Start with a fresh `../runs/full-maze/` location. The commands below use the original EXP-000 evaluation to regenerate the archive locally, without the historical run directory, then run its original verification and replay as part of `run.sh`:

```sh
bash setup.sh
. ./env.sh
python="$work/3.17.0/bin/python"
"$python" -m robot_lab.cli evaluate "$work/original" --workers 4
bash run.sh "$work/original"
for f in pairs.csv hashes.csv summary.json; do cmp "results/$f" "$work/results/$f"; done
```

With an existing archive skip `evaluate` and instead use `bash run.sh ../../gw-robotlab-exp-000/runs/exp000-v1`. The two engines run sequentially, four single-thread workers per pass. Environments, scratch, regenerated archive if needed, raw `VERSION/{native,fixed}/CASE.npz`, `verified.json` inventories and unpublished results stay in `../runs/full-maze/`; only uv's shared cache is reused. To repeat the raw audit without simulation after sourcing `env.sh`, use `"$work/3.17.0/bin/python" analyze.py "$work/raw" "$work/recheck"` with a new output name. Host-specific provenance can differ; ZIP hashes can also be sensitive to compression builds. Investigate differences rather than overwriting evidence.
