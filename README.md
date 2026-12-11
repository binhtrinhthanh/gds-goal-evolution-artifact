# Modeling and Analyzing Goal Evolution in Discrete-Time Dynamical Systems

This research artifact accompanies the manuscript by Ninh-Thuan Truong and Thanh-Binh Trinh. It evaluates whether dropping the active goal configuration prevents exact prediction of the next observable state. The study runs paired revisions of runtime goals on public IPC planning instances and tests the results against exact sets of optimal successors.

## Contents

| Location | Contents |
|---|---|
| [code](code) | Experiment driver, audit, table generator, exact search, timeout sensitivity, A* replay and witness reconstruction |
| [data/main](data/main) | JSON records for the 120 original IPC instances, including all 2,111 generated comparisons |
| [data/timeout-sensitivity](data/timeout-sensitivity) | 134 timeout follow-up records and Blocksworld cycle certificates |
| [data/astar/results.json](data/astar/results.json) | Complete A* replay logs for the 26 exact pairs |
| [results/main](results/main) | Per-domain and per-operation summaries, exact follow-up and audit results |
| [results/timeout-sensitivity](results/timeout-sensitivity) | Sensitivity report, CSV table and summary JSON |
| [results/supplement](results/supplement) | Goal compression (RQ4) and stratified exact follow-up (RQ3) |
| [witness](witness) | PDDL branches, plans and VAL logs for the Blocksworld counterexample |

## Results

- **Main run.** Across six IPC domains, 608 of 1,743 comparable pairs produced different successor states. The same-goal control agreed in 113 of 113 instances.
- **Timeout sensitivity.** The fixed cohort increased to 616 divergent pairs out of 1,758 comparable pairs (35.04%). Of 15 recovered comparable pairs, eight diverged. The sensitivity logs distinguish planner timeouts from invariant certificates for cyclic Blocksworld goals.
- **Exact and A*.** Of the 26 completed exact follow-up pairs, seven have disjoint optimal successor sets, including four with a nonempty plan in both branches. All 52 A* branches matched the exact optimal cost and returned a successor belonging to the enumerated set.

## Dependencies

| Component | Version or revision |
|---|---|
| [Fast Downward IPC benchmarks](https://github.com/aibasel/downward-benchmarks) | e21d49c2cb61d147a46c5966f2581bf6fd422b9f |
| [Fast Downward](https://github.com/aibasel/downward) | 00e36209479b0159b3880ac9d73a19fcd57883e5 |
| [VAL](https://github.com/KCL-Planning/VAL) | 3c7a1f330bdab0ba28a4762bb45c3f06c27fb6d4 |
| Python | 3.12.16 |
| Pyperplan | 2.1 |

Check out the upstream repositories at the listed revisions. Build Fast Downward with its build.py and VAL with CMake. CMake 4 may require the option -DCMAKE_POLICY_VERSION_MINIMUM=3.5 for VAL. Install the Python dependency with python -m pip install -r requirements.txt. The upstream tools and benchmark collection have their own provenance and terms. The witness domain is derived from the pinned benchmark collection.

## Reproduction

Run the commands from the repository root, setting BENCHMARKS, PLANNER, and VALIDATOR to the relevant absolute paths.

    python code/audit.py data/main "$BENCHMARKS"
    python code/summarize.py data/main --output rerun/summary
    python code/exact_followup.py data/main "$BENCHMARKS" rerun/summary/exact_followup.json

Re-run the main planner experiment with the fixed goal generator. The timeout is measured in wall time, so availability and processor contention can affect recovered counts.

    python code/run.py --benchmarks "$BENCHMARKS" --planner "$PLANNER" \
      --validator "$VALIDATOR" --output rerun/main \
      --instances 20 --variants 5 --limit 8 --workers 8

Reproduce the sensitivity and A* follow-up from the archived cohort.

    python code/retry.py --raw data/main --benchmarks "$BENCHMARKS" \
      --planner "$PLANNER" --validator "$VALIDATOR" \
      --output rerun/sensitivity --limit 60 --workers 8

    python code/check_astar.py --exact results/main/exact_followup.json \
      --raw data/main --benchmarks "$BENCHMARKS" --planner "$PLANNER" \
      --validator "$VALIDATOR" --output rerun/astar.json

Validate the packaged witness directly.

    "$VALIDATOR" witness/domain.pddl witness/baseline.pddl witness/baseline.plan
    "$VALIDATOR" witness/domain.pddl witness/modified.pddl witness/modified.plan

The source instance is the analysis unit. The A* cohort consists of completed exact follow-up pairs selected from observed divergent cases. It supports witness discovery and cost and successor membership checks within that cohort. See [PROTOCOL.md](PROTOCOL.md) for operational details.

## Supplementary experiments

Install the supplementary dependencies with `python -m pip install -r requirements-supplement.txt`.
Use the same pinned benchmark checkout as above. Run these commands from the repository root.

    python code/goal_compression.py data/main rerun/supplement
    python code/p2_stratified.py data/main "$BENCHMARKS" rerun/supplement/p2_stratified.json

See [the supplementary results](results/supplement/README.md) for the observed-domain
compression guarantees and the stratified sample's completion counts.
## Structural infeasibility certificates

The supplementary structural analysis establishes infeasibility
for 341 of the 368 excluded comparisons (92.66%) using
domain-specific invariants and reachability conditions.

| Domain | Certified infeasible tasks |
|---|---:|
| Blocksworld | 122 |
| Logistics | 178 |
| Satellite | 39 |
| Driverlog | 1 |
| Rovers | 1 |
| **Total** | **341** |

The analysis covers all 241 planner-reported unsolvable modified
tasks and 100 modified tasks that reached the primary time limit.
The remaining 27 modified tasks are evaluated separately in the
timeout sensitivity analysis.

To reproduce the structural analysis, run:

```bash
python addon/certificates.py data/main reproduced_certificates.json
```

The archived certificates are available in
[certificates.json](addon/certificates.json).

## Contact

Thanh-Binh Trinh, [binh.trinhthanh@phenikaa-uni.edu.vn](mailto:binh.trinhthanh@phenikaa-uni.edu.vn)
