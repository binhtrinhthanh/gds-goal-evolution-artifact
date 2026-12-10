"""Outcome-independent stratified sample analyzed with the artifact's exact BFS."""
import argparse
import json
import random
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pyperplan import grounding
from pyperplan.pddl.parser import Parser

from exact_followup import shortest_successors
from run import pddl_atom


def evaluate(job):
    baseline, candidates, benchmarks, cap, operator_cap = job
    folder = benchmarks / baseline['domain']
    parser = Parser(str(folder/'domain.pddl'), str(folder/baseline['instance']))
    problem = parser.parse_problem(parser.parse_domain())
    task = grounding.ground(problem, False, False)
    results = []
    facts = set(task.facts) | set(task.initial_state)
    for _, row in candidates:
        for k in ('state', 'goal', 'new_goal'):
            facts.update(map(pddl_atom, row[k]))
    codes = {f: 1 << i for i, f in enumerate(sorted(facts))}
    def encode(atoms):
        return sum(codes[a] for a in set(atoms))
    def decode(state):
        return [f for f, bit in codes.items() if state & bit]

    operators = [(encode(op.preconditions), encode(op.add_effects), encode(op.del_effects))
                 for op in task.operators]
    cache = {}
    for i, row in candidates:
        entry = {'domain': baseline['domain'], 'instance': baseline['instance'],
                 'index': i, 'kind': row['kind'], 'operators': len(operators)}
        if len(operators) > operator_cap:
            results.append({**entry, 'status': 'operator_cap'})
            continue
        start = encode(map(pddl_atom, row['state']))
        outcomes = []
        for key in ('goal', 'new_goal'):
            target = encode(map(pddl_atom, row[key]))
            lookup = (start, target)
            if lookup not in cache:
                cache[lookup] = shortest_successors(start, target, operators, cap)
            outcomes.append(cache[lookup])
        (left, a), (right, b) = outcomes
        if left is None or right is None:
            results.append({**entry, 'status': 'state_cap'})
        elif not left or not right:
            raise ValueError('Exact search contradicted validated plans')
        else:
            results.append({**entry, 'status': 'disjoint' if left.isdisjoint(right) else 'overlap',
                            'costs': [a, b], 'successors': [[decode(s) for s in sorted(side)]
                                                            for side in (left, right)]})
    return results


def main():
    p = argparse.ArgumentParser()
    p.add_argument('raw', type=Path)
    p.add_argument('benchmarks', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--seed', type=int, default=20261211)
    p.add_argument('--per-stratum', type=int, default=3)
    p.add_argument('--cap', type=int, default=8000)
    p.add_argument('--operator-cap', type=int, default=1500)
    p.add_argument('--workers', type=int, default=5)
    a = p.parse_args()
    strata = defaultdict(list)
    items = {}
    for path in sorted(a.raw.glob('*.json')):
        item = json.loads(path.read_text())
        items[path.name] = item
        for i, row in enumerate(item['scenarios']):
            if row['baseline'].get('validated') and row['modified'].get('validated'):
                strata[item['domain'], row['kind']].append((path.name, i))
    chosen = defaultdict(list)
    rng = random.Random(a.seed)
    for _, pool in sorted(strata.items()):
        for name, i in sorted(rng.sample(pool, min(a.per_stratum, len(pool)))):
            chosen[name].append((i, items[name]['scenarios'][i]))
    jobs = [(items[f], rows, a.benchmarks, a.cap, a.operator_cap)
            for f, rows in sorted(chosen.items())]
    with ProcessPoolExecutor(a.workers) as pool:
        results = [r for batch in pool.map(evaluate, jobs) for r in batch]
    counts = dict(Counter(r['status'] for r in results))
    payload = {'seed': a.seed, 'per_stratum': a.per_stratum, 'state_cap': a.cap,
               'operator_cap': a.operator_cap, 'population': sum(map(len, strata.values())),
               'strata': len(strata), 'sampled': len(results), 'counts': counts, 'pairs': results}
    a.output.write_text(json.dumps(payload,indent=2)+'\n')
    print(json.dumps(counts))


if __name__ == '__main__':
    main()
