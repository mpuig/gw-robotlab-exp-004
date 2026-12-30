# EXP-004 · Full workcell comparison

**No motion-completion, delivery or classification changes** between MuJoCo 3.17.0 and 4.2.0 in the full inventory. But 75 comparisons exceeded a block-pose replay threshold, and three deliveries shifted by one tick. The small [pilot](../workcell/README.md) saw neither effect. This is agreement on task outcomes, not trajectory equivalence.

All 1,266 task comparisons and three extra replay diagnostics completed. No missing, invalid or censored cases; no command, clock, warning or schedule failures. Both versions completed motion at tick 3059 (6.118 s) in every run. Each row below counts paired comparisons, not two independent engine samples.

| Group | Pairs | Deliveries 3.17 → 4.2 | D gains / losses | Position >10 µm | Angle >0.0001 rad | D tick changed |
|---|---:|---:|---:|---:|---:|---:|
| 001 native settlement | 200 | 115 → 115 | 0 / 0 | 10 | 15 | 1 |
| 001 shared settlement | 200 | 115 → 115 | 0 / 0 | 4 | 4 | 0 |
| 003 known | 6 | 4 → 4 | 0 / 0 | 0 | 0 | 0 |
| 003 local | 60 | 38 → 38 | 0 / 0 | 1 | 1 | 1 |
| 003 previously held out | 800 | 339 → 339 | 0 / 0 | 31 | 55 | 1 |
| 003 REPLAY diagnostics only | 3 | 2 → 2 | 0 / 0 | 0 | 0 | 0 |

**Controller comparisons did not change direction.** On both engines and with either 001 start method, wide delivered 73/100 versus nominal 42/100 (31 gains, no losses). On 003 the +1 mm candidate versus baseline delivered 2 vs 2 known (one gain, one loss), 20 vs 18 local (9 gains, 7 losses) and 169 vs 170 previously held out (10 gains, 11 losses). The candidate **fails the original replacement rule on both engines**. Replay and live baseline arrays matched exactly within each engine.

### What changed

- **Delivery timing:** ordered event types and counts always matched. Only the re-entry and verified-delivery events in three runs shifted. Native S071 nominal and L015 CANDIDATE re-entered at 2133 instead of 2132, qualifying at 2633 instead of 2632. H275 CANDIDATE did the reverse. All shifts were within the one-tick tolerance. L015 did not exceed either pose threshold. No missed delivery was assigned a time.
- **Pose:** every position exceedance was also an angle exceedance somewhere in that run. First threshold crossings occurred during closure or lift (ticks 665–962). The largest block displacement was **1.224752 mm** at tick 939 (H077 BASELINE); the largest angle was **0.0174791 rad** at tick 743 (H309 CANDIDATE). Both missed on both engines. The [summary](summary.json) lists every flagged ID/arm per group; the [CSV](cases.csv) gives first drift and peak ticks. Exact integration-state drift began at tick 0 in every native comparison and tick 1 in every shared comparison. Exact block position differences first appeared at ticks 1–10 for shared starts.
- **Initialization:** native settled block centers differed by at most 8.26 × 10⁻¹¹ m. Switching 4.2 between native and shared starts changed block motion by up to 0.441213 mm and 0.010078 rad (S085 nominal), without changing a verdict. Source native and shared arrays matched exactly. Shared-start drift rules out settlement as the sole source of differences; this does not identify a causal engine change.
- **Contact:** the total scratch contact count differed at some tick in 37 native and 14 shared 001 rows, and 1 known, 5 local, 122 previously held-out and 1 diagnostic 003 rows. Bilateral flags differed only in native S048 nominal, S069 wide, S071 nominal, L024 BASELINE and H124 CANDIDATE. These differences began during closure; bilateral lift counts agreed throughout the inventory.

## Evidence guide

- [Cases](cases.csv) has one source/target comparison per row. Filter by task, mode, suite, ID and arm together. `source` means 3.17.0 and `target` means 4.2.0. `offset_mm` is requested X; `anchor` and signed `delta_mm` locate local perturbations. The two 001 modes reuse the **same** 200 inputs. The three known 003 starts overlap 001, and REPLAY duplicates the nominal commands. Do not pool rows as independent tests or generalize these rates to another start distribution.
- `M` requires completing all phases and parking for 50 continuous intervals. `D` independently requires all eight corners inside the bin with 0.1 mm allowance for 500 continuous intervals. Ticks are elapsed 2 ms steps from restoration, not wall time. `+`/`-` denote enter/exit at the indicated tick. First qualifying ticks are blank for a timeout. Time differences are target minus source **only for shared events**. Lift columns give bilateral contact samples out of 400 and peak center Z in metres.
- `first_*_tick` identifies the first unequal sample for each field or the first strict exceedance for `*_over_tick`. Blank means none; tick 0 is a real sample. `first_state_tick` covers all active integration fields. Position error is Euclidean; orientation uses `2 acos(clip(abs(dot(q,r)),0,1))` in radians (roundoff can give nonzero error for equal quaternions). Pose thresholds: 10 µm and 0.0001 rad. `event_flag` means unequal event count or ordered types, or a corresponding shift over one tick. Contact count refers to the entire scratch model, not a particular contact or force.
- [Summary](summary.json) distinguishes two comparisons. `by_arm` counts **engine** transitions for a fixed arm (gain = false → true); `controller_contrast` counts **controller** transitions within each engine (nominal → wide or BASELINE → CANDIDATE). Histograms map signed shared-event tick differences to counts. [Verification](verification.json) gives gate order, report hashes, clock checks and original EXP-003 replacement blockers. That rule requires complete verified suites, a delivery fix somewhere, and no lost deliveries or motion completions anywhere.
- [Settlement](settlement.csv) gives native tick-zero block distance and maximum absolute **component** differences per offset. Positions mix slides and free pose, velocities and acceleration warm starts mix linear and angular quantities. They are not physical vector norms. For 001 shared rows `target_start_effect_*` compares **4.2 native vs 4.2 shared** over the entire trajectory. Other rows leave these fields blank.

## Reference first

1. [Plan](PLAN.md) and [input lock](inputs.json) preceded the runs. Archive tree hashes cover 700 and 1,735 files respectively: the SHA-256 of a compact sorted JSON map of relative path to file SHA-256, excluding rendered frames. The frozen 001 replayer passed all 200 episodes without output frames. The original 003 `evaluate.check` regenerated the roster and matched the published v1 audit exactly, including checks on all saved traces. These are checks on local data, not external preregistration.
2. [Capture seal](capture.json) bound the gate reports and rollout wrapper before comparison trajectories. Every 3.17 episode had to reproduce **all** archived arrays (dtype, shape, bytes), ordered events and measured result fields. Both source inventories and trace hashes were required before either 4.2 rollout. The original guards were never disabled. The target is not an official archive replay.
3. Model and runtime metadata matched the [pilot](../workcell/README.md) reports exactly, including native library and binding hashes, solver options, XML and layout. Same Apple M4 Max host, CPython 3.12.11, NumPy 2.6.0, float64, one thread per worker, at most three workers. Different MuJoCo builds and packaging remain confounders. Neither rendering nor timing was evaluated here.
4. Native 001 ran unmodified `prepare` once per engine and offset (250 steps, parked at 40 mm). Both arms restored independent copies. All shared starts came from the [named bundle](../evidence/full/workcell.npz), checked against the original snapshots on 3.17. State masks differ (16383 vs 32767); shared fields passed exact read-back, native round-trip and scratch body pose checks. The added plastic field has zero length. No raw vector crossed versions. Native packing was checked against field reads at both endpoints. See the [pilot field inventory](../workcell/README.md#settlement-and-state-adapter) for order and units.
5. No 003 resettlement. All 433 starts used the original arm order. Only REPLAY used recorded actions. BASELINE ran live; CANDIDATE regenerated the smooth +1 mm X intervention at waypoints 1–4, checking the profile and unchanged axes. All scripts are open loop. Every episode retained 4,001 states and 800 five-axis commands (ticks 0:5:3995) with no early stop. Applied controls were checked on the next five states. The offline audit re-read trace hashes, decoded fields per engine, checked clocks, reconstructed geometry from joints, compared the projected-extents and eight-corner tests, recomputed dwell, events and lift summaries, and checked duplicate-input parity. It did not rerun a policy or independently infer contact identities from counts.

## Check or repeat

From `full-workcell/`, with the public repository and Python 3.12 + NumPy 2.6.0:

```sh
shasum -a 256 -c SHA256SUMS
python -I -B summary.py
python -I -B test_workcell.py -v
```

Full trace verification also needs the original sibling checkouts with local `runs/exp001-v1` and `runs/exp003-v1`, the four existing pilot `.runtime` environments, and the ignored `../runs/full-workcell/` captures. From this directory run `. ./env.sh`, `py 001-source gate.py verify` and `py 001-source audit.py`. The trace audit compares regenerated CSV and verification data against the published files. Each capture folder contains a `report.json` and `<mode>-<ID>-<arm>.npz`; the report binds each compressed file and array. These local traces are not part of the compact public release.

To repeat the full sequence use a **separate clean copy** with the original archives and matching pilot environments. Create `full-workcell/` with only this directory's `.py`, `.sh` and `PLAN.md` files and no existing `runs/full-workcell/`. Do not overwrite a run. In that copy:

```sh
. ./env.sh
py 001-source gate.py freeze
py 001-source gate.py archive 001
py 003-source gate.py archive 003
py 001-source rollout.py seal
sh capture.sh
py 001-source audit.py --write
py 001-source summary.py --write
py 001-source test_workcell.py -v
```

Compare the CSVs and summary, not run timestamps or seals that include them. A failed gate or partial capture is not a valid result; no imputation or replacement cases.
