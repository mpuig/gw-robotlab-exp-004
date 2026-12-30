# EXP-004 · Full comparison plan

Expansion of the [pilot protocol](https://github.com/mpuig/gw-robotlab-exp-004/tree/9232bf2b50b22335c744431afa59f38378a86b0f), after seeing the pilot. These cases have existing outcomes and include the pilot. This is a finite regression inventory, not a blind test of generalization, a hardware validation or an external preregistration.

Use the original versioned inputs in sibling checkouts, unchanged, with local archives from the original experiments. Check the 3.17.0 reference path before the 4.2.0 target for each task. Keep both engines on the same host and match dependencies within a comparison, except for the MuJoCo packages. Do not overwrite any run or original inputs. Report incompatible cases rather than changing the task.

| Source revision | Selection, per engine | Comparison |
| --- | --- | --- |
| [EXP-000](https://github.com/mpuig/gw-robotlab-exp-000/tree/c29491817228045563e9f2fc9fd73090bb5770b9) | All 501 conditions × 4 controllers | 2,004 native and 2,004 fixed-command episodes. Preserve independent termination. Report exhausted nonterminal tapes as censored, never as timeouts. |
| [EXP-001](https://github.com/mpuig/gw-robotlab-exp-001/tree/292c6a4bb6ffecb3f9879a95d62d751e868e472a) | 100 offsets × 2 openings | 200 native and 200 common-start episodes, plus the independent camera check below. |
| [EXP-003](https://github.com/mpuig/gw-robotlab-exp-003/tree/489ee2582aa63ffe6ebd14eeafe896d9f6c11c51) | 3 known, 30 nearby and 400 previously held-out starts × 2 controllers | 866 common-start episodes plus 3 historical replays. Keep the sets separate; retain the original replacement rule. |

The primary endpoint is a change of **task outcome for the same case and controller**, not net wins. Report paired transitions, shared-event times, missing/invalid cases, censored prefixes and trajectory differences separately by mode. Preserve signs, endpoints, sampling order, thresholds and diagnostics in the pilot protocol. Do not pool repeated positions, replays or alternate start methods as independent trials. A pass on one criterion need not imply a pass on another. Keep historical studies pinned regardless of results.

Camera check: repeat the pilot's fixed-pose comparison on all 8,200 archived workcell frames. Compare capture enabled vs. disabled within each engine on all 200 native episodes. Count RGB pixels with at least one changed channel, and keep per-frame evidence and hashes. These repetitions are diagnostics, not task samples.

Benchmark: separately measure the representative pilot workloads S020 nominal and fixed marked maze 1000 with waypoint PPO. Use the isolated, alternating five-pair timing procedure in the pilot protocol, after bulk jobs finish. No extrapolation of timing to other tasks or machines.
