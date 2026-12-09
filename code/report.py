"""Render a compact experiment report from the generated JSON summary."""
import argparse
import json
from pathlib import Path


def pct(numerator, denominator):
    return f'{100 * numerator / denominator:.1f}%' if denominator else '—'


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('summary', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--exact-followup', type=Path)
    args = parser.parse_args()
    summary = json.loads(args.summary.read_text())
    total = summary['overall']
    grid = ['| Domain | Source instances | Goal-change pairs | Comparable | Divergent | Exact completed | Exact disjoint |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for name, row in [*summary['domains'].items(), ('**Total**', total)]:
        grid.append(f"| {name} | {row['instances']} | {row['scenarios']} | {row['comparable']} | "
                    f"{row['diverged']} | {row['exact_completed']} | {row['exact_disjoint']} |")
    operations = ['| Operation | Generated | Comparable | Divergent |',
                  '|---|---:|---:|---:|']
    for name, row in summary['operations'].items():
        operations.append(f"| {name} | {row['scenarios']} | {row['comparable']} | "
                          f"{row['diverged']} ({pct(row['diverged'], row['comparable'])}) |")
    lo, hi = total['instance_bootstrap_ci95'] or (0, 0)
    text = f"""# Goal evolution on public IPC planning benchmarks

The study executes paired replanning experiments on public IPC instances using Fast Downward. The benchmark's action models and initial states are retained and the experimental intervention changes the active goal at a reachable intermediate checkpoint. Both branches are invoked from the same checkpoint.

## Outcomes by domain

{chr(10).join(grid)}

There were {total['root_validated']} validated original plans. Among {total['comparable']} comparisons with two validated branches, {total['diverged']} ({pct(total['diverged'], total['comparable'])}) had different successor states and {total['unchanged']} had equal successor states. Averaging the divergence rate over the {total['instances_with_comparable']} covered instances gives {pct(total['instance_mean'] or 0, 1)} (95% instance-bootstrap interval {pct(lo, 1)}–{pct(hi, 1)}). Repeat controls agreed in {total['control_pass']} of {total['control_runs']} cases. Modified-branch statuses were {json.dumps(total['modified_branches'], sort_keys=True)}. There were {total['invalid_solved_branches']} solved branch records that failed validation.

## Outcomes by operation

{chr(10).join(operations)}

## Exact analysis

Breadth-first search completed {total['exact_completed']} of {total['exact_attempts']} selected pairs. In {total['exact_disjoint']} completed pairs, the sets of optimal first successor states were disjoint. In {total['exact_planner_cost_agreements']} completed pairs, both greedy planner plan lengths equaled the respective optimal lengths. The exact analysis is tied to the sampled checkpoints and unit-cost action models. Its budget and selection rules are described in the README.

## Interpretation

A divergent validated pair shows that a deterministic transition depending only on the observed state and current event cannot reproduce both traces. Equal successors at sampled checkpoints do not establish projection equivalence on the full reachable domain. A disjoint exact pair makes the difference robust to how optimal first steps are selected. The runtime schedules are experimental extensions of the public instances.
"""
    if args.exact_followup:
        followup = json.loads(args.exact_followup.read_text())
        done = [r for r in followup['pairs'] if r['status'] == 'exact']
        disjoint = [r for r in done if r['disjoint']]
        positive = sum(min(r['optimal_costs']) > 0 for r in disjoint)
        text += (f"\n## Follow-up on the observed divergent pairs\n\n"
                 f"With the larger state budget, exact search completed {len(done)} of "
                 f"{len(followup['pairs'])} selected divergent pairs. Optimal successor sets "
                 f"were disjoint for {len(disjoint)} completed pairs, including {positive} "
                 f"with nonempty plans on both branches. The selection was conditioned on "
                 f"divergence in the greedy planner and supports witness discovery.\n")
    args.output.write_text(text)
