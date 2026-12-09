import argparse
import csv
import json
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean


def analyze(items):
    rows = [row for item in items for row in item['scenarios']]
    comparable = [r for r in rows if 'diverged' in r]
    active = [r for r in comparable if r['baseline']['plan'] and r['modified']['plan']]
    exact = [r['exact'] for r in rows if 'exact' in r]
    rates = [mean([r['diverged'] for r in i['scenarios'] if 'diverged' in r])
             for i in items if any('diverged' in r for r in i['scenarios'])]
    rng = random.Random(20261208)
    intervals = sorted(mean(rng.choices(rates, k=len(rates))) for _ in range(5000)) if rates else []
    return {
        'instances': len(items), 'roots': dict(Counter(i['root']['status'] for i in items)),
        'root_validated': sum(i['root'].get('validated', False) for i in items),
        'instances_with_comparable': len(rates),
        'scenarios': len(rows), 'comparable': len(comparable),
        'diverged': sum(r['diverged'] for r in comparable),
        'unchanged': sum(not r['diverged'] for r in comparable),
        'both_nonterminal': len(active),
        'both_nonterminal_diverged': sum(r['diverged'] for r in active),
        'terminal_in_either_branch': len(comparable) - len(active),
        'modified_branches': dict(Counter(r['modified']['status'] for r in rows)),
        'baseline_branches': dict(Counter(r['baseline']['status'] for r in rows)),
        'invalid_solved_branches': sum(b['status'] == 'solved' and not b.get('validated')
                                       for r in rows for b in (r['baseline'], r['modified'])),
        'instance_mean': mean(rates) if rates else None,
        'instance_bootstrap_ci95': [intervals[125], intervals[4874]] if intervals else None,
        'exact_attempts': len(exact), 'exact_completed': sum('disjoint' in x for x in exact),
        'exact_disjoint': sum(x.get('disjoint', False) for x in exact),
        'exact_planner_cost_agreements': sum(x.get('planner_cost_agrees', False) for x in exact),
        'control_pass': sum(i['root'].get('repeat_control', {}).get('equal', False)
                            and i['root']['repeat_control']['validated'] for i in items),
        'control_runs': sum('repeat_control' in i['root'] for i in items),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('data', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    items = [json.loads(f.read_text()) for f in sorted(args.data.glob('*__*.json'))]
    if not items:
        raise SystemExit('No experiment data')
    domains = defaultdict(list)
    kinds = defaultdict(list)
    for item in items:
        domains[item['domain']].append(item)
        for kind in ('add', 'drop', 'replace', 'refine'):
            kinds[kind].append({**item, 'scenarios': [r for r in item['scenarios'] if r['kind'] == kind]})
    overall = analyze(items)
    report = {'overall': overall, 'domains': {k: analyze(v) for k, v in domains.items()},
              'operations': {k: analyze(v) for k, v in kinds.items()}}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    with (args.output / 'pairs.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(('domain', 'instance', 'kind', 'checkpoint', 'baseline_status',
                         'modified_status', 'diverged', 'exact_disjoint'))
        for item in items:
            for row in item['scenarios']:
                writer.writerow((item['domain'], item['instance'], row['kind'], row['checkpoint'],
                                 row['baseline']['status'], row['modified']['status'],
                                 row.get('diverged'), row.get('exact', {}).get('disjoint')))
    examples = {}
    for item in items:
        for row in item['scenarios']:
            if 'diverged' in row:
                label = 'observed_divergence' if row['diverged'] else 'observed_equal'
                examples.setdefault(label, {'domain': item['domain'], 'instance': item['instance'],
                                            'prefix_plan': item['root']['plan'][:row['checkpoint']], **row})
                if row.get('exact', {}).get('disjoint'):
                    examples.setdefault('optimal_disjoint', {'domain': item['domain'],
                        'instance': item['instance'],
                        'prefix_plan': item['root']['plan'][:row['checkpoint']], **row})
    (args.output / 'witnesses.json').write_text(json.dumps(examples, indent=2) + '\n')
    print(json.dumps(overall, indent=2))


if __name__ == '__main__':
    main()
