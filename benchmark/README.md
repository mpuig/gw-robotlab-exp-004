# EXP-004 · Paired wall time

This benchmark times **two pilot cases**, not the full suites. It does not add trials to the [verdict comparison](../PILOT.md).

| Case | Fixed work at 2 ms per step | Required live result in each engine |
|---|---:|---|
| EXP-001 S020, nominal script | 800 commands × 5 = 4,000 steps | Native settlement (250 additional steps), motion complete, delivery missed |
| EXP-000 fixed board, marked start S, seed 1000, waypoint PPO (`ppo_maze`) | 157 commands × 10 = 1,570 steps | Goal on command 157; no settlement |

## Run from the EXP-004 root

Use the pilot's Apple Silicon macOS host, offscreen CGL backend and driver, `uv`, Python 3.12.8 and 3.12.11. Keep the original sibling EXP-000 checkout including the frozen checkpoint and EXP-001 `runs/exp001-v1/frozen` directory in place. The benchmark needs the checked-in EXP-004 pilot evidence, **not** an additional replay or EXP-003.

The two existing `workcell/.runtime/001-{source,target}` environments are read-only prerequisites (Python 3.12.11, NumPy 2.6.0). If missing on a fresh checkout, first provision just those environments using `setup 001-source 3.17.0` and `setup 001-target 4.2.0` after sourcing `./env.sh` in a separate shell in `workcell/`. Do not run the workcell suites. The benchmark setup below uses the default uv cache and `maze/{common,3.17.0,4.2.0}.txt` wheel hashes to sync separate Python 3.12.8 / NumPy 2.5.4 maze environments under ignored `runs/benchmark-dev/`.

```sh
sh benchmark/setup.sh
python3 -B benchmark/test_run.py -v
python3 -B benchmark/run.py --smoke
```

Smoke runs one warm-up and one disposable pair per case, with all native, RGB and verdict checks. It saves no results. **For measurement**, close other workloads, let the host idle, use a fresh output name and run once:

```sh
python3 -B benchmark/run.py --measure pilot-v1
python3 -B benchmark/report.py runs/benchmark-dev/pilot-v1.json
```

The second command checks the pair order, counts, verdicts, timings and recomputed summaries and prints Markdown. The JSON contains host and clock details, script hashes, warm-up checks with package/build/input hashes, individual `pairs` and `metrics` (raw arrays in pair order, paired ratios, medians and min–max ranges). Paths in it are relative. The runner refuses to overwrite a report. A failed check stops the run; an unavailable or changed renderer is a failed camera prerequisite, not a physics loss or zero render time.

## What is timed?

One active worker. For each task, the source (3.17.0) and target (4.2.0) run in isolated persistent interpreters. Only one receives a request at a time; the other blocks. Each runs **one untimed warm-up** of all operations, then five pairs in order ST, TS, ST, TS, ST. The worker uses monotonic `perf_counter_ns` inside each operation, not process launch, imports, model weight loading, IPC or report generation. CPU thread controls are set to one, including Torch intra- and inter-op threads. The 4.2.0 distribution adds separate core, studio and studio-wasm packages. These are build comparisons, not attribution to a particular code change.

| Seconds field | Measured scope |
|---|---|
| `compile_s` | Fresh `MjModel.from_xml_string` on original XML already in memory. Other operations reuse a precompiled native model. |
| `reset_s` | Workcell `prepare` including allocation, settlement, original checks and snapshot; maze seeded `reset` through initial observation. |
| `fixed_s` | Assign each stored **applied control** from 3.17.0 and call `mj_step(nstep=5 or 10)` once per command. Includes Python dispatch and control copies, excludes setup, inference, scoring, logging and checks. This is batched stepping, not the live loop. |
| `live_s` | End to end, headless, from native settlement/reset through verdict. Workcell runs the frozen `Episode.run` with live script, scratch kinematics, judge, events and trace. Maze runs deterministic CPU PPO on each new observation, the original `env.step` (including reward and terminal checks), retaining poses and actions. Neither includes compilation, graphics or disk. Actual `episode_steps` and `settlement_steps` are separate. |
| `inference_s` | 800 script `act` calls or 157 individual deterministic CPU policy predictions on saved native observations, collecting commands. |
| `evaluation_s` | Workcell `Evaluator.update` on 4,001 prepared inputs and `result`, excluding scratch forward. Maze goal/fall/timeout tests in that order on saved command-boundary ball `xpos`, excluding reward. |
| `render_s` | Workcell only. Warm `overview` renderer: scene update and RGB readback for 41 identical saved source poses (ticks 0:100:4000), 640 × 480. Only the source decodes its integration mask; both use named fields on scratch data. Excludes forward, context creation and encoding. No maze camera in this protocol. |
| `write_s`, `read_s` | Create/write/close, then open/read/close the same pre-encoded reference trace NPZ per task, including filesystem cache effects. No compression, `fsync`, cold-cache claim or timed cleanup. |

The component probes are **not additive**. Checks outside their timers include pilot hashes, engine and dependency versions, fixed endpoints, native live traces and commands, verdicts, warnings, [per-engine RGB hashes](../evidence/render/frames.csv) and file bytes. These checks deliberately target the pilot host, not arbitrary drivers or builds.

`fixed_steps_per_s` divides the fixed step count by `fixed_s`; `fixed_sim_s_per_wall_s` multiplies this rate by 0.002. Every ratio is target/source **within the same pair**, then summarized. Below one means less wall time for durations but lower throughput for rates. Five repetitions describe local timing variability, not additional task samples, a hardware-independent speedup or a difference in simulated arrival time.
