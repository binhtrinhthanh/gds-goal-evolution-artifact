"""Exact one-step compression on archived primary validated branch records."""
import argparse
import csv
import json
import random
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
import scipy
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix


def facts(values):
    return frozenset(map(tuple, values))


def observations(item):
    contexts = defaultdict(dict)
    for pair in item['scenarios']:
        for label, goal_key in (('baseline', 'goal'), ('modified', 'new_goal')):
            branch = pair[label]
            if not branch.get('validated'):
                continue
            # The recorded replanning/execution input is fixed in this cohort.
            state = facts(pair['state'])
            goal = facts(pair[goal_key])
            successor = facts(branch['next'])
            prior = contexts[state].setdefault(goal, successor)
            if prior != successor:
                raise ValueError(f"Non-deterministic archive entry in {item['instance']}")
    return contexts


def minimum_coloring(n, edges):
    neighbors = [set() for _ in range(n)]
    for a, b in edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    colors = [-1] * n

    def feasible(k, left, used=0):
        if not left:
            return True
        def blocked(v):
            return {colors[i] for i in neighbors[v] if colors[i] >= 0}

        v = max(left, key=lambda x: (len(blocked(x)), len(neighbors[x]), -x))
        unavailable = blocked(v)
        for c in range(min(k, used + 1)):
            if c in unavailable:
                continue
            colors[v] = c
            if feasible(k, left - {v}, max(used, c + 1)):
                return True
            colors[v] = -1
        return False

    for k in range(1, n + 1):
        if feasible(k, set(range(n))):
            assert len(set(colors)) == k and all(colors[a] != colors[b] for a, b in edges)
            return k, colors.copy()
    raise AssertionError('No proper coloring')


def minimum_atoms(edges):
    if not edges:
        return frozenset()
    rows = sorted(set(edges), key=lambda e: (len(e), sorted(e)))
    assert all(rows)
    all_atoms = sorted(set().union(*rows))
    by_atom = {atom: k for k, atom in enumerate(all_atoms)}
    entries = [(row, by_atom[a]) for row, atoms in enumerate(rows) for a in atoms]
    i, j = zip(*entries)
    matrix = coo_matrix((np.ones(len(entries)), (i, j)), shape=(len(rows), len(all_atoms))).tocsc()
    res = milp(np.ones(len(all_atoms)), integrality=np.ones(len(all_atoms)),
               bounds=Bounds(0, 1), constraints=LinearConstraint(matrix, 1, np.inf),
               options={'mip_rel_gap': 0})
    if res.status != 0:
        raise RuntimeError(res.message)
    selected = frozenset(a for a, x in zip(all_atoms, res.x) if x > 0.5)
    assert int(round(res.fun)) == len(selected) and all(atoms & selected for atoms in rows)
    return selected


def measure(item, trials, seed):
    groups = observations(item)
    if not groups:
        return None
    goals = sorted({g for group in groups.values() for g in group}, key=lambda g: sorted(g))
    atoms = sorted(set().union(*goals))
    indexes = {goal: i for i, goal in enumerate(goals)}
    edges = set()
    differences = []
    distinct_pairs = 0
    variant_variant = 0
    conflict_contexts = 0
    baseline = facts(item['scenarios'][0]['goal'])
    for group in groups.values():
        conflict_contexts += len(set(group.values())) > 1
        for (a, sa), (b, sb) in combinations(group.items(), 2):
            distinct_pairs += 1
            if sa != sb:
                edges.add(tuple(sorted((indexes[a], indexes[b]))))
                differences.append(a ^ b)
                variant_variant += a != baseline and b != baseline
    selected = minimum_atoms(differences)
    k, colors = minimum_coloring(len(goals), edges)
    for group in groups.values():
        for encoder in (lambda g: g & selected, lambda g: colors[indexes[g]]):
            projected = {}
            for goal, successor in group.items():
                assert projected.setdefault(encoder(goal), successor) == successor
    rng = random.Random(f'{seed}:{item["domain"]}:{item["instance"]}')
    failures = []
    for _ in range(trials):
        sample = set(rng.sample(atoms, len(selected)))
        failures.append(sum(not sample.intersection(d) for d in differences))
    return {
        'domain': item['domain'], 'instance': item['instance'], 'contexts': len(groups),
        'context_goal_observations': sum(map(len, groups.values())),
        'goals': len(goals), 'candidate_atoms': len(atoms), 'pairs': distinct_pairs,
        'conflict_contexts': conflict_contexts, 'conflicting_pairs': len(differences),
        'variant_variant_conflicts': variant_variant, 'graph_edges': len(edges),
        'minimum_codes': k, 'minimum_atoms': len(selected), 'selected_atoms': sorted(selected),
        'assignment': [{'configuration': sorted(g), 'color': c} for g, c in zip(goals, colors)],
        'random_total_missed': sum(failures), 'random_exact_trials': failures.count(0),
    }


def summarize(rows, trials):
    active = [r for r in rows if r['conflicting_pairs']]
    keys = ('contexts', 'context_goal_observations', 'goals', 'candidate_atoms', 'pairs',
            'conflict_contexts', 'conflicting_pairs', 'variant_variant_conflicts', 'graph_edges',
            'minimum_codes', 'minimum_atoms')
    counts = {k: sum(r[k] for r in rows) for k in keys}
    active_atoms = sum(r['candidate_atoms'] for r in active)
    return {**counts, 'instances': len(rows), 'conflicting_instances': len(active),
            'active_candidate_atoms': active_atoms,
            'active_atom_retention': counts['minimum_atoms'] / active_atoms if active_atoms else None,
            'random_conflict_recall': 1 - sum(r['random_total_missed'] for r in rows) /
            (trials * counts['conflicting_pairs']) if counts['conflicting_pairs'] else None,
            'random_exact_rate_active': sum(r['random_exact_trials'] for r in active) /
            (trials * len(active)) if active else None,
            'strict_atom_compression_active': sum(r['minimum_atoms'] < r['candidate_atoms'] for r in active),
            'strict_code_compression_active': sum(r['minimum_codes'] < r['goals'] for r in active)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('raw', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--seed', type=int, default=20261211)
    p.add_argument('--trials', type=int, default=250)
    a = p.parse_args()
    assert a.trials > 0
    files = sorted(a.raw.glob('*.json'))
    rows = [r for f in files if (r := measure(json.loads(f.read_text()), a.trials, a.seed))]
    overall = summarize(rows, a.trials)
    domains = {d: summarize([r for r in rows if r['domain'] == d], a.trials)
               for d in sorted({r['domain'] for r in rows})}
    a.output.mkdir(parents=True, exist_ok=True)
    payload = {'input_records': len(files), 'scipy': scipy.__version__, 'seed': a.seed,
               'trials_per_instance': a.trials, 'overall': overall, 'domains': domains,
               'instances': rows}
    (a.output/'compression.json').write_text(json.dumps(payload, indent=2)+'\n')
    with (a.output/'compression_by_domain.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['domain', *overall])
        writer.writeheader()
        writer.writerows({'domain': d, **stats} for d, stats in {**domains, 'overall': overall}.items())
    print(json.dumps(overall, indent=2))


if __name__ == '__main__':
    main()
