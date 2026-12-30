# The ball was still outside the goal in the replay

EXP-004 · Local pilot · December 30, 2026 · Apple M4 Max · MuJoCo 3.17.0 vs. 4.2.0

At 8.48 simulated seconds the waypoint policy had reached the goal under 4.2.0. Replaying the old commands in the same engine had not. The original policy in 3.17.0 was still outside, too.

![Three views of command 424. The ball is 47.55 mm from the goal in the reference, 41.56 mm away in the new engine replay and 39.80 mm away in the new engine with live feedback.](evidence/finish.svg)

**Figure 1.** Generated board 10000, randomized start, waypoint PPO. The cross is the nominal goal. Success requires the center of the ball strictly inside the 40 mm radius. Orange markers are centers at command 424; hollow markers are the previous two samples, 20 ms apart. Marker sizes are symbolic. This close-up was chosen after the pilot. [Plot code](finish.py) reads the archived `xpos` values used by the original scorer.

| Run | Distance at command 424 | First successful command | Simulated time |
| --- | ---: | ---: | ---: |
| 3.17.0, live | 47.55 mm | 425 | 8.50 s |
| 4.2.0, replay of reference commands | 41.56 mm | 425 | 8.50 s |
| 4.2.0, live | 39.80 mm | 424 | 8.48 s |

For this case, the first different sampled observation was at boundary 196 and the first different policy action was command 209. There is no sample 425 in the live target run. At the last shared sample the 3D ball centers in the two live runs were 7.95 mm apart; the replay and the reference were 27.87 mm apart. Those are distances between trajectories, not distances to the goal. One earlier arrival does not establish a faster engine or a better policy.

## Which checks passed?

| Source and comparison | Paired checks | Task verdict changes | Timing of shared events |
| --- | ---: | ---: | --- |
| EXP-000, original commands | 16 | 0 | All terminal commands matched |
| EXP-000, live controllers | 16 | 0 | One goal 20 ms earlier |
| EXP-001, settle in each engine | 6 | 0 | Identical event ticks |
| EXP-001, shared initial states | 6 | 0 | Identical event ticks |
| EXP-003, incident replay and two scripts | 9 | 0 | Identical event ticks |

These are overlapping regression checks, not 53 independent starts. No comparisons were missing, invalid or censored. In each maze mode, each engine produced nine goals, one fall and six timeouts. Six live runs differed in at least one command. With fixed commands the largest separation between sampled ball positions reached 28.39 mm at command 425. [Maze pairs](maze/results/pairs.csv)

All workcell commands matched. Settlement already produced numerical differences at tick zero. Starting instead from the same named state delayed the first exact state difference to tick one. The largest block-center difference was 0.9374 µm. The 1 mm shift still fixed S072 and lost S030. At lift-off in S030 one table contact point disappeared from the target trace. [Crossing the two poses with both engines](evidence/contact/README.md) showed that the contact count followed the pose. [Workcell comparison](workcell/evidence/comparison.json)

Every one of 246 identical-pose camera comparisons produced a different pixel hash, but at most 21 pixels changed in any frame. Recording RGB did not change the trace or events within either version. [Camera evidence](evidence/render/README.md)

## Decision

Keep the published experiments pinned. The pilot supports testing a larger migration, not declaring compatibility. An exact trace check, a task verdict and a latency check answer different questions. Keep all three. Nothing here measures physical accuracy, hardware reliability or wall-clock throughput.

The [protocol](README.md) records the scope and remaining timing plan. The [maze](maze/README.md) and [workcell](workcell/README.md) guides document local dependencies and verification. Run `python -B finish.py` with NumPy installed to regenerate the figure on stdout. Repeating the complete pilot requires the original sibling archives. No model was retrained and no source experiment was upgraded.
