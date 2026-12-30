# EXP-004 · Maze pilot — same outcomes, different motion

**No verdict changed.** In each mode and each engine, 9 of 16 runs reached the goal, 1 fell and 6 timed out. The generated random-start waypoint PPO finished **one command earlier** with native feedback on 4.2.0. Replaying the same 3.17.0 actions kept its finish command unchanged, despite a **28.39 mm** maximum difference in the ball position used for scoring. Outcome agreement does not imply identical trajectories.

[Paired measurements](results/pairs.csv) · [Original smoke audit](results/archive.log) · [3.17.0 inventory and results](results/3.17.0/verified.json) · [4.2.0 inventory and results](results/4.2.0/verified.json) · [Protocol](../README.md)

## What ran

Only the preselected four conditions × four controllers. Each ran once per engine with native decisions and once with fixed commands: **64 comparison episodes, 32 paired comparisons**, not 64 independent cases. The original smoke evaluation and replay are separate verification passes over the same 16, not additional data. There was no training, tuning, substitution, rendering or wall-time benchmark.

- **Native:** deterministic frozen CPU PPO or the original route expert on each engine's own state. Zero is constant. Each episode stops at its own terminal command.
- **Fixed:** original verified 3.17.0 actions, including their original dtype, through unmodified clipping, tilt accumulation and saturation. Stop at first terminal or tape end, with a nonterminal tape end classified as censored. No padding or state correction.
- All runs reset from the frozen seed without settling. Each command advances ten 2 ms substeps. At the boundary the original `xpos` sample determines success (horizontal distance to the nominal world goal strictly below 40 mm), then fall (height below 0.2 m), then timeout (1,500 commands). No extra forward on live data. Generated boards retain the original `0.3 - 0.1` expression. The CSV reports signed **40 mm minus distance**, planar travel from successive boundary `qpos` samples and maximum measured absolute single-axis tilt, not the requested control. Scoring precedes rounding.

## Paired outcomes

Entries are **terminal command**. The outcome column applies to all four runs in each row; simulated seconds equal command × 0.02. Full precision clocks and endpoint metrics appear in the [32-row table](results/pairs.csv).

| Board / start | Controller | Outcome | Native 3.17 | Native 4.2 | Fixed 3.17 | Fixed 4.2 |
|---|---|---|---:|---:|---:|---:|
| Fixed 1000 / marked | ppo_maze | goal | 157 | 157 | 157 | 157 |
| | ppo_maze_nohint | goal | 179 | 179 | 179 | 179 |
| | expert | goal | 322 | 322 | 322 | 322 |
| | zero | timeout | 1500 | 1500 | 1500 | 1500 |
| Fixed 1000 / random | ppo_maze | goal | 49 | 49 | 49 | 49 |
| | ppo_maze_nohint | goal | 49 | 49 | 49 | 49 |
| | expert | goal | 98 | 98 | 98 | 98 |
| | zero | timeout | 1500 | 1500 | 1500 | 1500 |
| Generated 10000 / marked | ppo_rand_hint | goal | 203 | 203 | 203 | 203 |
| | ppo_rand_map | timeout | 1500 | 1500 | 1500 | 1500 |
| | expert | goal | 234 | 234 | 234 | 234 |
| | zero | timeout | 1500 | 1500 | 1500 | 1500 |
| Generated 10000 / random | ppo_rand_hint | goal | **425** | **424** | **425** | **425** |
| | ppo_rand_map | timeout | 1500 | 1500 | 1500 | 1500 |
| | expert | fall | 128 | 128 | 128 | 128 |
| | zero | timeout | 1500 | 1500 | 1500 | 1500 |

**Unchanged:** 16/16 in each mode. **Gains:** none. **Losses:** none. **Other outcome changes, missing, censored or invalid:** none. Both fixed-board policies still succeed on both starts; generated hint succeeds and map times out on both. The same generated layout is reused. These are regression cases, not a population estimate or a physical validity test.

## Where the trajectories differ

| Check | Native | Fixed commands |
|---|---:|---:|
| Commands, 3.17.0 / 4.2.0 | 10,844 / 10,843 | 10,844 / 10,844 |
| Aligned commands / states including resets | 10,843 / 10,859 | 10,844 / 10,860 |
| Unequal clocks | 0 | 0 |
| Unequal observations (pairs; samples) | 7; 6,980 | 9; 6,816 |
| Unequal actions (pairs; commands) | 6; 853 | 0; 0 |
| Unequal applied controls (pairs; commands) | 6; 2,094 | 0; 0 |
| Unequal sampled ball xyz (pairs; samples) | 16; 10,404 | 16; 10,299 |
| Unequal measured tilt (pairs; samples) | 16; 9,764 | 16; 9,357 |
| Peak sampled ball xyz error | 7.94810 mm | 28.39242 mm |
| Peak integrated ball xyz error | 7.99470 mm | 28.44321 mm |
| Peak measured two-axis tilt error | 0.0227865 rad | 0.00000927507 rad |
| Peak ball rotation error | 0.545750 rad | 1.645948 rad |

All aligned clocks were byte-identical. Maximum absolute deviation from `command × 0.02` was 5.75 × 10⁻¹² s (guard: 10⁻⁸ s). The sole unpaired native reference command, 425, is retained but excluded from drift. **21,687 aligned commands and 21,719 aligned states** were compared, not just terminal samples. Position and tilt errors use Euclidean norm; rotations use the sign-invariant angle between normalized ball quaternions. `xpos` is the original sampled score position, not a recomputation from integrated `qpos`.

All four experts changed actions (first at command 2 except generated random at 3). They use full-precision environment state, not the float32 PPO observation. The other two native action differences were generated marked map (first at 332) and generated random hint (209). The tilt accumulator can retain a command difference even when later actions agree. In the other 15 cases per mode the maximum sampled ball difference stayed below 0.52 µm.

**Generated random hint, the case with all four peak pose errors:** integrated orientation and tilt first differed at boundary 1, sampled ball position at 3, observation at 196, native action and applied control at command 209. At boundary 424 the reference was 7.546 mm outside the goal radius. With native feedback 4.2.0 was 0.201 mm inside: 8.48 s instead of 8.50 s, a −0.02 s simulated event shift. With the fixed tape 4.2.0 was still 1.565 mm outside at 424 and finished at 425 with 9.594 mm to spare (reference: 5.654 mm). Different motion under identical inputs is observable here; the comparison does not isolate a particular solver or compiler change as its cause.

### Reading the evidence

Each engine directory has `native/` and `fixed/` NPZs. `actions` and `ctrl` use command numbers 1…N; other arrays use boundary 0…N. Observation at i feeds command i+1 when present. `obs` is unchanged float32 data (map: vector followed by row-major flattened grid), `cell` is the route cell, `ncon` is the sampled contact count. `qpos` contains two tilt angles, ball xyz and quaternion. In the CSV, `*_first` is the first exactly unequal numeric sample (blank if none), `*_unequal` counts such samples, `*_bytes_equal` checks the entire common prefix separately, and `*_peak_at` locates a nonzero norm maximum. `ball_xyz` and `ball_quat` are from `qpos`. No tolerance suppresses a verdict or sample difference. These are command-boundary comparisons, not continuous or every-substep traces.

## Verification and environment

1. The unmodified EXP-000 `verify`, `evaluate --smoke` and `audit --smoke --replay` passed using one worker. The original smoke audit includes six historical pilot hash matches. Beyond those, **all 16** rows match the selected published and archived CSV rows, and every array (including actions and all 10,860 `qpos` samples) matches the local `runs/exp000-v1` subset by dtype, shape and bytes. [Frozen input and checkpoint digests](results/original/freeze.json).
2. Before the target ran, both EXP-004 3.17.0 modes reproduced those actions, poses, verdicts, clocks and endpoint metrics. All recorded fields matched between the two reference paths. The target required this completed reference inventory, the same original input digests, runtime settings and non-MuJoCo versions. It is not an official EXP-000 archive replay.
3. Each native model recompiled the original XML. Reset fingerprint, affinity, sites, nominal goal, cell, tilt, active integration fields, observation and derived body poses agreed exactly. Generated wall/floor/hole collision switches were checked against the grid. Native state access and scratch restore passed; the first ten-step batch on each restored scratch copy matched the original ten single steps in integration state and `xpos`. No snapshot crossed engines. Integration size was 54 in both models, mask 16383 → 32767; added `mjSTATE_PLASTIC` has zero entries. No compile or simulation warnings, nonfinite values or broken schedules were observed. Contact arrays and counters were checked at boundaries; sampled contact counts differed at 3 native and 10 fixed boundaries.
4. Same Apple M4 Max, macOS 27.2.1 arm64; separate CPython 3.12.8 virtual environments, NumPy 2.5.4, Torch 2.14.1 CPU float32, Stable-Baselines3 2.9.0, Gymnasium 1.4.0, float64 physics, one Torch intra/inter-op thread and single-thread math settings. Common wheel hashes and 3.17.0 come from the EXP-000 lock, target hashes from PyPI. Only MuJoCo packaging changed: 4.2.0 also installs core, studio and studio-wasm. The `gw-robotlab-exp-000` metadata visible via `PYTHONPATH` is the original source tree, not a project install. The versioned inventories contain package and native versions, binary hashes, model fields, source digests and episode hashes.

### Migration review

Reviewed the [4.0.0 through 4.2.0 release notes](https://mujoco.readthedocs.io/en/4.2.0/changelog.html) (HTML SHA-256 `194f77f612bfe953b40cd37f16d0345fbd4a59b79177aeaee5f159a6b52db510`) and installed bindings. Relevant changes include the 4.0 package split and collision changes, 4.0.1 sparse Newton fix, 4.1 SIMD/solver and contact-mixing changes and 4.2 solver optimizations and `solmix` compatibility. No task or stepping adapter was needed. Inventory code reads the available mixing fields and native state flags rather than assuming 3.17 layouts. No defaults were overridden.

The shared compiled options, joint and actuator ordering, geom filters, masses, friction and contact parameters match. Both use Euler, Newton, pyramidal cone, automatic Jacobian, 100 iterations, tolerance 10⁻⁸ and 0.002 s steps. The old per-geom `solmix` weights were all 1; the target global options select average solver parameters and maximum friction. The fixed tray's first principal inertia changed from 0.6659188433698993 to 0.6659188433698991 kg·m², with small inertial position and orientation differences. Generated inertial arrays matched. See [reference](results/3.17.0/compiled.json) and [target](results/4.2.0/compiled.json) values. These build and arithmetic differences limit causal attribution.

## Reproduction

From this directory on Apple silicon with `uv`, CPython 3.12.8 and a sibling EXP-000 checkout **including the local historical archive**, use a fresh directory name:

```sh
bash run.sh repeat
```

`run.sh` uses hash-pinned environments and redirects home, temp and caches under `.work/`, disables bytecode and reads EXP-000 directly. The saved run used `uv pip install --require-hashes` in fresh environments; `run.sh` uses `uv pip sync` against the same pins for repeatability. `compiled.py` only rechecks model compilation; `compare.py` reads traces without stepping. To check the delivered bundle without simulating:

```sh
shasum -a 256 -c SHA256SUMS
# With either pinned environment (or Python 3.12.8 + NumPy 2.5.4):
python -B test_results.py -v
```
