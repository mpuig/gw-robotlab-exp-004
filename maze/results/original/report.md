# EXP-000 · Retrospective results

Seconds are medians among goals. Travel and maximum single-axis tilt are medians across all attempts. Straightness uses successful attempts only; 1 is straight. A dash means no eligible values.

| Board | Start | Controller | Goals | Falls | Timeouts | Seconds | Travel (m) | Straightness | Tilt (°) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| fixed | S | ppo_maze | 1/1 | 0 | 0 | 3.140 | 1.637 | 0.588 | 14.317 |
| fixed | S | ppo_maze_nohint | 1/1 | 0 | 0 | 3.580 | 1.869 | 0.516 | 14.335 |
| fixed | S | expert | 1/1 | 0 | 0 | 6.440 | 1.583 | 0.613 | 9.645 |
| fixed | S | zero | 0/1 | 0 | 1 | — | 0.081 | — | 0.017 |
| fixed | random | ppo_maze | 1/1 | 0 | 0 | 0.980 | 0.484 | 0.997 | 14.131 |
| fixed | random | ppo_maze_nohint | 1/1 | 0 | 0 | 0.980 | 0.484 | 0.977 | 14.335 |
| fixed | random | expert | 1/1 | 0 | 0 | 1.960 | 0.462 | 0.999 | 8.986 |
| fixed | random | zero | 0/1 | 0 | 1 | — | 0.104 | — | 0.012 |
| generated | S | ppo_rand_hint | 1/1 | 0 | 0 | 4.060 | 1.374 | 0.472 | 13.387 |
| generated | S | ppo_rand_map | 0/1 | 0 | 1 | — | 0.833 | — | 14.330 |
| generated | S | expert | 1/1 | 0 | 0 | 4.680 | 1.254 | 0.506 | 9.753 |
| generated | S | zero | 0/1 | 0 | 1 | — | 0.036 | — | 0.003 |
| generated | random | ppo_rand_hint | 1/1 | 0 | 0 | 8.500 | 3.692 | 0.314 | 14.305 |
| generated | random | ppo_rand_map | 0/1 | 0 | 1 | — | 0.991 | — | 14.331 |
| generated | random | expert | 0/1 | 1 | 0 | — | 0.634 | — | 9.687 |
| generated | random | zero | 0/1 | 0 | 1 | — | 0.067 | — | 0.008 |

## Paired PPO outcomes

| Board | Start | Both | Waypoint only | Other only | Neither |
|---|---|---:|---:|---:|---:|
| fixed | S | 1 | 0 | 0 | 0 |
| fixed | random | 1 | 0 | 0 | 0 |
| generated | S | 0 | 1 | 0 | 0 |
| generated | random | 0 | 1 | 0 | 0 |

S denotes the marked start. The other policy gets six state values on the fixed board and a full map plus state on generated boards. The expert gets a computed route. Zero sends no tilt changes. These are saved policies, not independent training replicates. The two generated start conditions reuse the same 200 layouts. Training overlap is unknown.
