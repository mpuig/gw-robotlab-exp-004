# One fewer contact point at lift-off

**Post hoc diagnostic, not a new pilot case.** At 1.616 s (tick 808) of the S030 baseline, the contact list contained ten points in 3.17.0 and nine in 4.2.0. The two block centers were about 0.361 µm apart. Did the collision detectors disagree about the same pose?

I decoded each native trace in its own binding, exported joint positions at ticks 805–811 and evaluated each pose in both versions. The probe checks the joint names, types and coordinate addresses and uses `mj_fwdPosition` on fresh data. It never steps the simulator. At tick 808:

| Input pose | Block/table points in 3.17.0 | Block/table points in 4.2.0 |
| --- | ---: | ---: |
| From 3.17.0 | 2 | 2 |
| From 4.2.0 | 1 | 1 |

Both fingers still had four contact points apiece in all four combinations. The difference in count followed the pose. Over the fourteen fixed poses, both engines agreed on counts for every geometry pair. The largest difference between sorted contact distances within a pair was below 4 × 10⁻¹⁸ m. These distances come from the collision computation, not measured surface deflections.

This isolates a difference in the contact list, not the cause of the earlier pose drift. It does not establish equal forces or equal long-term behavior. Both baseline runs verified delivery at 5.266 s. The recorded-command replay repeats this observation; it is not an independent second incident.

## Reproduce

After the [workcell pilot](../../workcell/) has produced both native archives, run from the experiment root with the two workcell environments. Use a new output directory. `source` denotes 3.17.0 and `target` denotes 4.2.0. Each JSON file identifies the **evaluating** engine by filename; its two keys identify the **input** pose sources.

```sh
set -e
for stage in extract inspect; do
  for v in source target; do
    workcell/.runtime/003-$v/bin/python -B contact_probe.py "$stage" runs/probe-repeat
  done
done
for v in 3.17.0 4.2.0; do
  cmp "evidence/contact/$v.json" "runs/probe-repeat/$v.json"
done
```

[3.17.0 contact distances](3.17.0.json) · [4.2.0 contact distances](4.2.0.json) · [Probe](../../contact_probe.py)
