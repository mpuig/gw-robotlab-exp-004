# Robot Lab · EXP-004 — Does a MuJoCo upgrade change the verdict?

**Yes, in the maze.** Switching from MuJoCo 3.17.0 to 4.2.0 changed five of 2,004 live outcomes. Four goals became failures and one failure became a goal. The workcell kept every delivery verdict, including the decision to reject the EXP-003 controller change.

[Full report](REPORT.md) · [Reproduce the comparison](REPRODUCE.md) · [Protocol](FULL-PROTOCOL.md) · [Maze](full-maze/) · [Workcell](full-workcell/) · [Timing](benchmark/RESULTS.md)

![Randomized start 10030: the original policy and replay enter the goal, but the live policy on 4.2 stays outside.](evidence/arrival.svg)

On randomized start 10030, replaying the old commands on 4.2.0 reached the goal 40 ms earlier in simulated time. Running the same frozen policy on fresh observations timed out. A replay-only migration check would have missed this regression.

## Original pilot protocol

The [pilot](PILOT.md) found no verdict changes in its smaller selection. Its design and evidence are retained below. The [full comparison](FULL-PROTOCOL.md) includes those cases.

The primary question is whether the **same case and controller** get a different task outcome. Ask separately whether identical commands produce different motion, whether feedback changes the commands, and whether the cost of doing the same work changes. Neither engine is ground truth for a physical robot.

## Pilot selection, specified before looking at target outcomes

| Source | Fixed selection per version | Why these cases? |
| --- | --- | --- |
| [000 · maze](https://github.com/mpuig/gw-robotlab-exp-000/blob/c29491817228045563e9f2fc9fd73090bb5770b9/docs/protocol.md) | Existing smoke set: fixed seed 1000 and generated seed 10000, each marked and random. Both applicable frozen PPO policies, route expert and zero on each: 16 case/controller pairs. | Covers both board families and start modes without choosing runs by drift. |
| [001 · pick and place](https://github.com/mpuig/gw-robotlab-exp-001/blob/292c6a4bb6ffecb3f9879a95d62d751e868e472a/docs/exp001.md) | Frozen offsets S001, S020, S042, each nominal and wide: 6 pairs. | Existing replay examples include a miss, a controller contrast and interrupted bin dwell. |
| [003 · pickup shift](https://github.com/mpuig/gw-robotlab-exp-003/blob/489ee2582aa63ffe6ebd14eeafe896d9f6c11c51/PROTOCOL.md) | S030, S071, S072 in order, each REPLAY, BASELINE and CANDIDATE: 9 pairs. | Keep the complete development pilot, including both directions of the known trade-off. |

These are regression cases, not held-out samples. EXP-003 reuses the EXP-001 workcell and nominal data; do not pool them as independent evidence. No replacement starts, retuning, retraining or new shifts. The pilot preceded a [separate decision to run the full comparison](FULL-PROTOCOL.md). The [original pilot commit](https://github.com/mpuig/gw-robotlab-exp-004/tree/9232bf2b50b22335c744431afa59f38378a86b0f) preserves the initial selection and evidence.

## Establish what can be migrated

1. Keep the originals, locks, fixtures, evidence and version guards read-only. Use isolated environments per task and version on the same host. Match Python, NumPy, inference libraries, CPU threads and precision within each pair. Record package and native engine versions, build hashes, OS, hardware, environment, source and input digests, including checkpoints. Disclose unavoidable dependency changes as confounders.
2. First reproduce the frozen 3.17.0 cases with their original checks. Confirm the EXP-004 reference path reproduces them too. Resolve any failure before attributing differences to 4.2.0. In particular, [001 replay](https://github.com/mpuig/gw-robotlab-exp-001/blob/292c6a4bb6ffecb3f9879a95d62d751e868e472a/src/robot_lab/replay.py) and [003 pilot](https://github.com/mpuig/gw-robotlab-exp-003/blob/489ee2582aa63ffe6ebd14eeafe896d9f6c11c51/pilot.py) intentionally reject a different engine. A target run is a new comparison, not an official archive replay.
3. For 4.2.0 review intervening [release notes](https://mujoco.readthedocs.io/en/4.2.0/changelog.html) and installed bindings. Recompile original XML in each engine. Compare warnings, joint/actuator order, collision filters, masses, friction, solver and contact defaults, integrator and timestep. Check generated-maze geometry switches after reset, batched stepping, state access, contact arrays, warning counters and rendering independently. Record each required adapter change, its version, reason and parity test in EXP-004. Preserve native defaults in the primary comparison; label any matched-default diagnostic separately. Stop the affected comparison if a change would require redefining the task.

### A matching vector length is not a state format

The local [preflight](preflight.py) read 100 archived EXP-001 and 433 EXP-003 initial states (533 records, **530 distinct requested offsets**, since the three known incidents overlap). It also checked one default XML maze pose, not a reset or a generated board. It did not advance time. Both runs used Python 3.12.11 and NumPy 2.6.0 for schema inspection; the maze policy comparison used the separate pinned EXP-000 inference stack.

The extra bit in 4.2.0 is `mjSTATE_PLASTIC` (16384). It has **zero entries** in both models. All shared fields survived named export, import and read-back exactly. Native snapshot/restore also passed. At tick zero the largest absolute difference across body positions and orientation matrix components was zero. This says nothing about the first contact, subsequent steps, solver defaults, or policy outputs.

[Source inventory](evidence/full/source.json) · [Target inventory](evidence/full/target.json)

With sibling EXP-000 and EXP-003 checkouts, repeat the small check in a fresh directory:

```sh
uv run --isolated --no-project --python 3.12.11 --with mujoco==3.17.0 --with numpy==2.6.0 python preflight.py source runs/check
uv run --isolated --no-project --python 3.12.11 --with mujoco==4.2.0 --with numpy==2.6.0 python preflight.py target runs/check
```

For the full local preflight, append `--full` to the source command in a new directory. This requires the original EXP-001 and EXP-003 run directories. The included bundles contain only named initial fields and derived poses, not rollout data. The workcell XML is byte-identical across EXP-001 and EXP-003.

| MuJoCo | `mjSTATE_INTEGRATION` | Workcell state size | Maze state size |
| --- | ---: | ---: | ---: |
| 3.17.0 | 16383 | 99 | 54 |
| 4.2.0 | 32767 | 99 | 54 |

Recheck each compiled model with its own `mj_stateSize`. Inventory the individual state flags, meanings, lengths and order, including zero-length components. Never relabel a mask, copy an opaque vector between engines or interpret different raw hashes as pose drift.

For a **common-start** comparison, decode in 3.17.0 and export named fields with shapes, units and object order. Map by meaning into fresh native data in each version, including time, positions, velocities, control, activation, warm start, applied forces and any other active integration fields. Document target-only defaults and prove they are inert for this model; otherwise mark common-start replay unsupported. Require exact source round-trip, target read-back of shared values and native snapshot/restore checks before stepping. Compare derived tick-zero poses separately on scratch data. Never use later reference states to steer a run.

## Separate initialization, commands and dynamics

**000 — reset, then compare two modes.** Rebuild the board from the frozen seed, without settling. Verify the [scenario fingerprint](https://github.com/mpuig/gw-robotlab-exp-000/blob/c29491817228045563e9f2fc9fd73090bb5770b9/src/robot_lab/evaluation.py) (`geom_contype`, site positions, `qpos`, `qvel`), collision affinities, goal and initial observation. Preserve the environment's tilt accumulator, route cell and original observation and scoring order; do not insert an extra forward pass on live data.

- **Open loop:** replay the verified 3.17.0 action sequence in both engines through the original clipping and tilt update. Check applied controls match. Compare only the common prefix through the first terminal or tape end. If the tape ends before the target terminates, report it as censored, not a timeout; never pad it.
- **Closed loop:** recompute deterministic CPU PPO and expert actions from each engine's observations, with one inference thread. Zero is a constant control, not feedback. Run to each engine's own terminal. Record the first observation, action and applied-control differences separately from pose drift.

**001 — include settlement and isolate it.** In the native-start comparison, run [prepare](https://github.com/mpuig/gw-robotlab-exp-001/blob/292c6a4bb6ffecb3f9879a95d62d751e868e472a/src/robot_lab/simulation.py) once per offset per engine: parked, 40 mm opening, 250 × 2 ms. Require the original clock, warning, velocity and block-position checks. Log the settled pose, velocity, warm start and their differences before issuing commands. Restore separate copies of that engine's snapshot for nominal and wide. Repeat using the common 3.17.0 settled start **without** settling again to distinguish initialization effects from subsequent dynamics. Keep both comparisons separate even if their verdicts agree.

**003 — no new settlement.** Use the [pinned fixtures](https://github.com/mpuig/gw-robotlab-exp-003/blob/489ee2582aa63ffe6ebd14eeafe896d9f6c11c51/fixtures/pins.json) via the common-start procedure, restoring afresh per arm. REPLAY uses archived nominal commands. BASELINE generates nominal commands live. CANDIDATE adds 1 mm to X at waypoints 1–4 only; verify the original ramp and all unchanged axes. If migration fails, do not substitute a newly settled start.

Both workcell scripts are **open loop**, even when called live. Require exact agreement of each script's commands across versions and of nominal with its archive. A command mismatch is a controller or migration issue, not an identical-input physics comparison.

## Clocks, endpoints and reporting

- **Maze:** ten 2 ms steps per command. Score at command boundaries using the original sampled ball `xpos`: horizontal distance to the nominal world goal strictly below 40 mm, then fall below 0.2 m, then timeout at 1,500 commands. Score before rounding. Record outcome, terminal command/time, goal margin, sampled path length and peak axis tilt. Compare ball position and board tilt at aligned commands.
- **Workcell:** tick zero precedes the first command; measure elapsed time relative to the restored clock. Keep all 4,001 states through 8 s and 800 commands at ticks 0, 5, …, 3995. Use scratch forward kinematics every tick. Measure M (all phases and 50 continuous parked intervals) independently of D (all eight corners inside with 0.1 mm allowance for 500 continuous intervals). Record both flags, first qualifying ticks or null, classification, entry/exit sequence, bilateral lift contact and peak lift height. No early stop.
- **Trace comparison:** report first unequal sample, maximum Euclidean position error and sign-invariant quaternion angle where applicable. Flag first workcell errors above 10 µm or 0.0001 rad, and ordered event count/type changes or shifts over one tick. These are inherited replay diagnostics, not a license to ignore a verdict flip. Keep exact hashes separate from numerical tolerances.
- **Paired report:** show both versions per case, mode and start method. List unchanged outcomes, gains and losses separately, including whether wide versus nominal or candidate versus baseline changes direction. Compute time deltas only for shared events. List missing, censored and invalid cases with reasons. Stop affected runs on unstable physics, nonfinite values, failed input checks or broken schedules; never score them as misses. Preserve valid divergent traces for review.

## Rendering and wall time are separate checks

Run physics without RGB first. Separately test EXP-001's [offscreen renderer](https://github.com/mpuig/gw-robotlab-exp-001/blob/292c6a4bb6ffecb3f9879a95d62d751e868e472a/src/robot_lab/rendering.py) on identical saved poses: `overview`, 640 × 480 RGB, every 100 ticks including both endpoints (41 frames). Record renderer API, backend, driver and camera settings. Check frame count, shape, orientation and pixel differences; verify enabling capture does not change the same-version state or event trace. Report unavailable rendering separately. Headless physics is not an official rendered EXP-001 reproduction. No viewer pacing or image-based scoring.

For timing, use a monotonic wall clock, one worker, one untimed warm-up per version and five paired repetitions alternating which version goes first. Time model compilation, reset/settlement, fixed-command stepping, policy inference, evaluation, rendering and file I/O separately. Compare stepping on the same number of intervals, excluding setup and logging; report steps/s and simulated seconds per wall second. Also report end-to-end time with actual step counts for live episodes. Show raw repetitions, median, range and paired 4.2.0/3.17.0 ratios. Repetitions measure timing variability, not additional task samples. Keep timing claims separate from simulated completion times and outcome agreement.
