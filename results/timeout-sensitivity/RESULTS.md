# Timeout sensitivity results

| Domain | Cohort | Outcome | Count |
|---|---|---|---:|
| blocks | modified branch | invariant_unsolvable | 100 |
| depot | modified branch | solved | 12 |
| depot | modified branch | timeout | 12 |
| depot | original problem | solved | 1 |
| depot | original problem | timeout | 5 |
| driverlog | modified branch | solved | 3 |
| driverlog | original problem | solved | 1 |

The original analysis contained 608 divergent comparisons among 1743 comparable pairs (34.88%). The sensitivity check recovered 15 comparable pairs, including 15 divergent pairs. The updated fixed cohort contained 623 divergent comparisons among 1758 comparable pairs (35.44%). The change was +0.56 percentage points.

Recovery of original problems is reported separately. The 100 Blocksworld timeout records were classified using cycle certificates. All other timeout records were retried using a 60-second planner budget. Planner-reported unsolvability and independently certified unsolvability remain separate statuses in the result files.
