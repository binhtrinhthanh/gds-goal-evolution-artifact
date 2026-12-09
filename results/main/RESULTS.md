# Goal evolution on public IPC planning benchmarks

The study executes paired replanning experiments on public IPC instances using Fast Downward. The benchmark's action models and initial states are retained and the experimental intervention changes the active goal at a reachable intermediate checkpoint. Both branches are invoked from the same checkpoint.

## Outcomes by domain

| Domain | Source instances | Goal-change pairs | Comparable | Divergent | Exact completed | Exact disjoint |
|---|---:|---:|---:|---:|---:|---:|
| blocks | 20 | 271 | 149 | 48 | 1 | 0 |
| depot | 20 | 280 | 256 | 88 | 4 | 0 |
| driverlog | 20 | 360 | 356 | 169 | 3 | 0 |
| logistics00 | 20 | 400 | 222 | 54 | 0 | 0 |
| rovers | 20 | 400 | 399 | 171 | 1 | 0 |
| satellite | 20 | 400 | 361 | 78 | 4 | 0 |
| **Total** | 120 | 2111 | 1743 | 608 | 13 | 0 |

There were 113 validated original plans. Among 1743 comparisons with two validated branches, 608 (34.9%) had different successor states and 1135 had equal successor states. Averaging the divergence rate over the 113 covered instances gives 33.7% (95% instance-bootstrap interval 30.4%–37.1%). Repeat controls agreed in 113 of 113 cases. Modified-branch statuses were {"solved": 1743, "timeout": 127, "unsolvable": 241}. There were 0 solved branch records that failed validation.

## Outcomes by operation

| Operation | Generated | Comparable | Divergent |
|---|---:|---:|---:|
| add | 526 | 384 | 148 (38.5%) |
| drop | 565 | 559 | 118 (21.1%) |
| replace | 565 | 432 | 188 (43.5%) |
| refine | 455 | 368 | 154 (41.8%) |

## Exact analysis

Breadth-first search completed 13 of 100 selected pairs. In 0 completed pairs, the sets of optimal first successor states were disjoint. In 10 completed pairs, both greedy planner plan lengths equaled the respective optimal lengths. The exact analysis is tied to the sampled checkpoints and unit-cost action models. Its budget and selection rules are described in the README.

## Interpretation

A divergent validated pair shows that a deterministic transition depending only on the observed state and current event cannot reproduce both traces. Equal successors at sampled checkpoints do not establish projection equivalence on the full reachable domain. A disjoint exact pair makes the difference robust to how optimal first steps are selected. The runtime schedules are experimental extensions of the public instances.

## Follow-up on the observed divergent pairs

With the larger state budget, exact search completed 26 of 76 selected divergent pairs. Optimal successor sets were disjoint for 7 completed pairs, including 4 with nonempty plans on both branches. The selection was conditioned on divergence in the greedy planner and supports witness discovery.
