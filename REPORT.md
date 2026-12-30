# EXP-004 · The replay got there. The policy didn’t.

On generated maze 10030, randomized start, the ball had to come within 40 mm of the goal. The frozen waypoint policy did it on command 450 in MuJoCo 3.17.0. When 4.2.0 played back those commands, it got there on command 448. So far, the migration looked fine.

Then I let the policy steer. On 4.2.0 the closest the ball ever came was **55.96 mm**. It was still outside at the 30-second limit.

![Horizontal goal distance for commands 430–450 on randomized start 10030. Only the original run and the replay cross below 40 mm.](evidence/arrival.svg)

*Figure 1. Each dot is a scored sample, 20 ms apart. The two successful traces end at their first qualifying sample. The live 4.2.0 run continues beyond this window through command 1,500. [All samples](evidence/arrival.csv) · [Plot code](arrival.py)*

Replay asks what the new simulator does with the old commands. Live execution asks what happens when the controller sees the consequences of its own decisions. The weights stayed frozen in both versions. The observations didn’t.

## Five changes hide behind three fewer goals

The [pilot](PILOT.md) preserved every verdict. The [expanded study](FULL-PROTOCOL.md) covered all 501 EXP-000 conditions, four controllers per condition. The source runs first had to reproduce the archive. The two modes reuse the same cases.

| 3.17.0 → 4.2.0 | Live | Fixed commands |
|---|---:|---:|
| Same goal, fall or timeout classification | 1,999 | 1,923 |
| Goal → failure | 4 | 6 |
| Failure → goal | 1 | 1 |
| Timeout → fall | 0 | 1 |
| Tape ended without a verdict | — | 73 |
| Missing or invalid | 0 | 0 |

Live goals went from 1,073 to 1,070. All five changes involved the waypoint PPO on generated boards. The marked start on 10088 went from goal to fall. Marked 10125 and randomized 10030 and 10186 went from goal to timeout. Randomized 10145 went the other way, from timeout to goal.

**None of the six goals lost on fixed replay were lost in live execution.** Across 1,602,842 aligned replay commands, actions and applied controls matched exactly. When a tape ended early, the run stopped. Counting the 73 unresolved cases as failures would penalize the target for running out of recorded instructions.

Even two successes can take different routes. On randomized 10065 with the waypoint policy, the sampled ball centers were 932.68 mm apart at command 536. Both reached the goal, on commands 582 and 731 respectively. That separation is a three-dimensional distance at the same sample, not a final goal error. [Paired rows](full-maze/results/pairs.csv) · [Maze analysis](full-maze/)

## The workcell kept the decision, not the trajectory

For EXP-001, both versions delivered 42 of 100 parts at the nominal opening and 73 at the wider opening. That held whether each engine settled its own block or both started from the same named state. No individual success or miss switched sides.

For EXP-003, both versions reproduced the original held-out comparison: 159 shared deliveries, 10 fixes, 11 losses and 220 shared misses across 400 starts. These are changes **between controllers**, not engines. The +1 mm controller still fails the replacement rule. The known and local sets stayed separate.

Across 400 EXP-001 comparisons, 866 EXP-003 controller comparisons and three historical replay checks, all motions finished at 6.118 s. **75** comparisons exceeded the inherited position or orientation threshold (10 µm or 0.0001 rad). Three delivery confirmations moved by one 2 ms tick: native S071 nominal and shared L015 candidate later, shared H275 candidate earlier. Each shift followed a corresponding shift in bin entry. [Workcell audit](full-workcell/) · [Case table](full-workcell/cases.csv)

## Every frame changed, usually by 16 pixels

The source renderer reproduced all 8,200 archived RGB frames exactly. Rendering the same poses on 4.2.0 changed 15–21 pixels per 640 × 480 frame, median 16. In total, 136,566 of 2,519,040,000 pixel locations differed. In 554 frames at least one channel changed by more than one level; the largest change was 123 on an 8-bit scale.

Separately, enabling capture left the trace, events and result unchanged in all 200 native episodes in each engine. Neither test establishes what a vision policy would do. These controllers did not use camera images. [Frame table](evidence/camera/frames.csv) · [Audit summary](evidence/camera/summary.json)

## Less wall time for two specific runs

One Apple M4 Max, one worker, one untimed warm-up per version and workload, then five alternating pairs. The live timer includes reset or settlement through verdict, without graphics, compilation or disk I/O. Fixed stepping is a separate equal-work measurement.

| Median wall time | 3.17.0 | 4.2.0 | Median paired ratio, 4.2 / 3.17 |
|---|---:|---:|---:|
| S020 nominal, 4,000 fixed steps | 17.69 ms | 11.59 ms | 0.651 |
| S020 nominal, live | 99.62 ms | 87.28 ms | 0.875 |
| Fixed maze 1000, 1,570 fixed steps | 6.38 ms | 4.60 ms | 0.719 |
| Fixed maze 1000, live waypoint PPO | 18.24 ms | 15.95 ms | 0.873 |

The live runs took about 13% less wall time in these two cases. Neither completed earlier in simulated time. The ratios summarize paired measurements, not a division of column medians. Five repetitions on one host do not establish a general speedup. [Method](benchmark/) · [Ranges and throughput](benchmark/RESULTS.md) · [Raw repetitions](benchmark/full-v1.json)

## Migration decision

Keep the published experiments on 3.17.0. For a new workcell experiment, 4.2.0 is a reasonable starting point with a new baseline and both arms pinned to the same build. Do not substitute it for a historical run. For a feedback controller, run the controller again before accepting the migration, even when the command replay succeeds.

This comparison measures the effect of changing the installed simulator build on these frozen tasks. It does not isolate a particular solver change, tell us which engine better represents hardware, or estimate a failure probability for new mazes. [Reproduction guide](REPRODUCE.md)
