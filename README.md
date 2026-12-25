# Modeling and Analyzing Goal Evolution in Discrete-Time Dynamical Systems

## Authors

-   Ninh-Thuan Truong --- VNU University of Engineering and Technology, Hanoi, Vietnam.
-   Thanh-Binh Trinh (corresponding author) --- Faculty of Information Systems, Phenikaa University, Hanoi, Vietnam.

## Description

This research artifact accompanies the manuscript by Ninh-Thuan Truong and Thanh-Binh Trinh. The study investigates whether omitting the active goal configuration prevents exact prediction of the next observable state in goal-driven dynamical systems (GDS). It evaluates paired revisions of runtime goals on public IPC planning instances, examines divergence across optimal successor sets, and investigates minimal goal representations for exact one-step prediction.

## Dataset Information

The dataset comprises 120 public International Planning Competition (IPC) instances across Blocksworld, Depot, Driverlog, Logistics, Rovers, and Satellite. The primary experiment includes 113 original instances with validated plans and 2,111 generated paired comparisons. Archived records include planning outcomes, observable successors, goal configurations, validation results, timeouts, and supplementary analyses. The source instance is the statistical analysis unit. Source instance SHA-256 hashes and upstream revisions are recorded.

## Repository Contents

  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Location                                                     Contents
  ------------------------------------------------------------ ---------------------------------------------------------------------------------------------------------------------------------------
  [code](code)                                                 Experiment driver, audit, table generator, exact search, timeout sensitivity, A\* replay, goal compression and witness reconstruction

  [data/main](data/main)                                       JSON records for the 120 original IPC instances, including all 2,111 generated comparisons

  [data/timeout-sensitivity](data/timeout-sensitivity)         134 timeout follow-up records and Blocksworld cycle certificates

  [data/astar/results.json](data/astar/results.json)           Complete A\* replay logs for the 26 exact pairs

  [results/main](results/main)                                 Per-domain and per-operation summaries, exact follow-up and audit results

  [results/timeout-sensitivity](results/timeout-sensitivity)   Sensitivity report, CSV table and summary JSON

  [results/supplement](results/supplement)                     Goal compression (RQ4) and stratified exact follow-up (RQ3)

  [witness](witness)                                           PDDL branches, plans and VAL logs for the Blocksworld counterexample

  [addon](addon)                                               Structural infeasibility analysis and certificates

  [PROTOCOL.md](PROTOCOL.md)                                   Detailed experimental protocol

  [requirements.txt](requirements.txt)                         Primary Python dependencies

  [requirements-supplement.txt](requirements-supplement.txt)   Supplementary Python dependencies
  ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## Main Results

-   **RQ1 --- Validation and repeatability.** 113 of 120 original instances yielded validated plans. All 113 same-goal repeat controls reproduced the recorded outcomes.
-   **RQ2 --- Observable successor divergence.** 608 of 1,743 comparable pairs (34.88%) produced different observable successors. Among pairs with nonempty plans in both branches, 602 of 1,737 (34.66%) diverged.
-   **Timeout sensitivity.** Including recovered pairs yields 616 divergent pairs out of 1,758 comparable pairs (35.04%). Eight of the 15 recovered comparable pairs diverged.
-   **RQ3 --- Optimal successor divergence.** Exact enumeration completed 26 of 76 targeted comparisons. Seven have disjoint optimal successor sets, including four with nonempty plans in both branches. All 52 A\* branches matched the exact optimal cost and returned a successor belonging to the enumerated set.
-   **RQ4 --- Minimal goal representations.** Across 110 instances with conflicting successors, minimum goal-atom projections retain 488 of 2,024 candidate atoms (24.1%) while preserving all 2,720 observed conflicts. Exactness on unseen contexts is not established.
-   **Structural infeasibility.** Domain-specific invariants and reachability conditions establish infeasibility for 341 of 368 excluded comparisons (92.66%).

## Experimental Environment and Dependencies

  ---------------------------------------------------------------------------------------------------------------------------
  Component                                                                        Version or revision
  -------------------------------------------------------------------------------- ------------------------------------------
  Operating system                                                                 Debian GNU/Linux 13

  Architecture                                                                     Linux x86-64

  Processor                                                                        AMD EPYC 9V74

  [Fast Downward IPC benchmarks](https://github.com/aibasel/downward-benchmarks)   e21d49c2cb61d147a46c5966f2581bf6fd422b9f

  [Fast Downward](https://github.com/aibasel/downward)                             00e36209479b0159b3880ac9d73a19fcd57883e5

  [VAL](https://github.com/KCL-Planning/VAL)                                       3c7a1f330bdab0ba28a4762bb45c3f06c27fb6d4

  Python                                                                           3.12.16

  Pyperplan                                                                        2.1

  SciPy                                                                            1.17.0
  ---------------------------------------------------------------------------------------------------------------------------

Check out the upstream repositories at the listed revisions. Build Fast Downward using its `build.py` script and VAL using CMake. CMake 4 may require `-DCMAKE_POLICY_VERSION_MINIMUM=3.5` for VAL.

``` bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-supplement.txt
```

The upstream tools and benchmark collection have their own provenance and terms. The witness domain is derived from the pinned benchmark collection.

## Experimental Methodology

1.  Select original planning instances from six public IPC domains.
2.  Generate and validate reference plans.
3.  Replay reference plans to obtain reachable intermediate checkpoints.
4.  Generate controlled goal edits using addition, removal, replacement and refinement.
5.  Replan both goal configurations from the same observable checkpoint.
6.  Validate plans using VAL and independently reconstruct successors through action replay.
7.  Compare observable successors to identify divergence.
8.  Enumerate optimal successor sets for selected comparisons and cross-check optimal costs and successor membership using A\*.
9.  Construct conflict graphs and compute minimal goal representations using graph coloring and minimum hitting sets.
10. Analyze structural infeasibility and sensitivity to the planning time budget.

See [PROTOCOL.md](PROTOCOL.md) for operational details.

## Usage and Reproduction Instructions

Run all commands from the repository root, setting `BENCHMARKS`, `PLANNER`, and `VALIDATOR` to the relevant absolute paths.

### 1. Audit and summarize archived records

``` bash
python code/audit.py data/main "$BENCHMARKS"
python code/summarize.py data/main --output rerun/summary
python code/exact_followup.py data/main "$BENCHMARKS" rerun/summary/exact_followup.json
```

### 2. Reproduce the primary planning experiment

``` bash
python code/run.py --benchmarks "$BENCHMARKS" --planner "$PLANNER" \
  --validator "$VALIDATOR" --output rerun/main \
  --instances 20 --variants 5 --limit 8 --workers 8
```

The timeout is measured in wall-clock time; hardware availability and processor contention can affect recovered counts.

### 3. Reproduce timeout sensitivity

``` bash
python code/retry.py --raw data/main --benchmarks "$BENCHMARKS" \
  --planner "$PLANNER" --validator "$VALIDATOR" \
  --output rerun/sensitivity --limit 60 --workers 8
```

### 4. Reproduce the A\* cross-check

``` bash
python code/check_astar.py --exact results/main/exact_followup.json \
  --raw data/main --benchmarks "$BENCHMARKS" --planner "$PLANNER" \
  --validator "$VALIDATOR" --output rerun/astar.json
```

The A\* cohort consists of completed exact follow-up pairs selected from observed divergent cases. It supports witness discovery and cost and successor membership checks within that cohort, not population-wide prevalence estimation.

### 5. Validate the packaged Blocksworld witness

``` bash
"$VALIDATOR" witness/domain.pddl witness/baseline.pddl witness/baseline.plan
"$VALIDATOR" witness/domain.pddl witness/modified.pddl witness/modified.plan
```

## Supplementary Experiments

Install supplementary dependencies if not already installed:

``` bash
python -m pip install -r requirements-supplement.txt
```

Use the same pinned benchmark checkout.

### 6. Reproduce goal compression (RQ4)

``` bash
python code/goal_compression.py data/main rerun/supplement
```

The resulting representations preserve exact one-step prediction on recorded contexts. The guarantee does not automatically extend to unseen contexts or multi-step prediction.

### 7. Reproduce stratified exact follow-up (RQ3)

``` bash
python code/p2_stratified.py data/main "$BENCHMARKS" rerun/supplement/p2_stratified.json
```

See [the supplementary results](results/supplement/README.md) for the observed-domain compression guarantees and stratified completion counts.

## Structural Infeasibility Certificates

The supplementary structural analysis establishes infeasibility for 341 of 368 excluded comparisons (92.66%) using domain-specific invariants and reachability conditions.

  Domain          Certified infeasible tasks
  ------------- ----------------------------
  Blocksworld                            122
  Logistics                              178
  Satellite                               39
  Driverlog                                1
  Rovers                                   1
  **Total**                          **341**

The analysis covers all 241 planner-reported unsolvable modified tasks and 100 modified tasks that reached the primary time limit. The remaining 27 modified tasks are evaluated separately in the timeout sensitivity analysis.

### 8. Reproduce structural infeasibility analysis

``` bash
python addon/certificates.py data/main reproduced_certificates.json
```

The archived certificates are available in [certificates.json](addon/certificates.json).

## Reproducibility Notes

Archived records support auditing and regeneration of summaries without a complete re-execution of the primary planning experiment. Use pinned revisions and recorded dependencies. Wall-clock limits may affect completion counts. A timeout does not establish infeasibility. Exact enumeration provides complete optimal successor sets only for finished queries. Goal compression guarantees apply to the recorded observation domain. The targeted exact follow-up establishes concrete witnesses rather than estimating population-wide divergence rates.

## Citation

If you use this artifact, its source code, or its experimental results, please cite the accompanying manuscript:

Ninh-Thuan Truong and Thanh-Binh Trinh. *Modeling and Analyzing Goal Evolution in Discrete-Time Dynamical Systems*.

Please also acknowledge the original IPC benchmark collection, Fast Downward, VAL, and other third-party tools where applicable.

## License and Third-Party Resources

The repository contains research code, experimental records, analysis results, and materials derived from publicly available planning benchmarks. Upstream benchmarks and third-party software remain subject to their respective licenses and terms of use. Public availability does not supersede applicable licensing conditions. For questions concerning reuse or redistribution of original research materials, please contact the corresponding author.

## Contact

**Thanh-Binh Trinh (Corresponding Author)**

Faculty of Information Systems\
Phenikaa University\
Hanoi, Vietnam

Email: <binh.trinhthanh@phenikaa-uni.edu.vn>

GitHub: [gds-goal-evolution-artifact](https://github.com/binhtrinhthanh/gds-goal-evolution-artifact)
