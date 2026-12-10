# Supplementary experiments

The supplementary analyses use the archived primary planner records in
`data/main/`. The planning benchmarks and original experimental settings
are described in the repository README.

## Goal compression (RQ4)

`compression.json` contains the selected ground atoms, optimal coloring,
and counts by instance. `compression_by_domain.csv` gives the aggregates.

Across 113 instances with validated records, the analysis identified 339
observable contexts, 2,082 context–goal observations, and 2,720 conflicts.
Of these conflicts, 2,112 involved two edited configurations. The exact
color counts sum to 400 codes across 1,561 observed configurations. On the
110 instances with at least one conflict, the exact atom projections keep
488 of 2,024 candidate atoms (24.1%). Both encodings preserve all archived
one-step successors. Size-matched random selections separate 57.2% of
recorded conflicts when pooled across trials.

The encodings are optimized and checked on the same observed contexts
within each instance. The counts measure compression on those contexts.

## Stratified exact follow-up (RQ3)

`p2_stratified.json` contains the selected comparisons, statuses, and
optimal successor sets when exact search completed. The fixed-seed sample
selected up to three pairs per nonempty domain–operation stratum from
the 1,743 pairs with validated results in both branches. Observed greedy
divergence was not used for selection.

Six of 69 pairs completed and all six shared an optimal successor.
Twenty-five exceeded the 1,500-grounded-operator threshold and 38 reached
the 8,000-state search cap. These 63 pairs remain unresolved. The original
targeted cohort supplies the disjoint-set witnesses.
