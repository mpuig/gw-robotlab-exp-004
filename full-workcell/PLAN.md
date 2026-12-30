# Full workcell input and scoring plan

Before running either engine, bind the original archives (physics data only),
rosters, existing named start bundle, pilot comparison functions and this plan.
Use the two task-specific pairs of existing pilot runtimes, one thread each,
at most three workers. Run the frozen 001 replay on all 200 episodes and the
original 003 evaluation audit (433 pairs and three replays). Require exact
3.17.0 reproduction of every recorded array, event and measured result on
the comparison path before any 4.2.0 trajectory. Stop on failed checks,
including warning, nonfinite, clock, schedule, input and command failures.
No replacements. No rendering or speed measurements.

* 001: all 100 frozen offsets × nominal and wide. Report two comparisons
  separately: engine-native prepare once per offset (250 steps), and shared
  source settlement via named fields. Restore a fresh copy per arm.
* 003: use the sealed v1 order, no new settlement. Restore each archived
  start via named fields for fresh live BASELINE and fresh +1 mm CANDIDATE.
  Only the three extra known REPLAY diagnostics use recorded commands.
  Keep known (3), local (30), held_out (400) and replays separate.

Use unchanged scripts, judge, XML and native defaults. Audit all 4,001 samples
and 800 commands per run as in the pilot. Compare M and D independently,
classification, first ticks (differences only if both qualify), ordered events,
lift, controller gains/losses, first unequal fields and peak block errors.
Flag first position >10 µm, sign-invariant angle >0.0001 rad, event count or
type change or ordered shift >1 tick. A timeout is a valid negative. Any
verdict change matters regardless of thresholds. Keep divergent traces.
