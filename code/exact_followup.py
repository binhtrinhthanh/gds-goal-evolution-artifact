"""Search for optimal-policy witnesses among the observed divergent pairs."""
import argparse
import json
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pyperplan import grounding
from pyperplan.pddl.parser import Parser

from run import pddl_atom


def shortest_successors(start, target, operators, cap):
    if start & target == target:
        return {start}, 0
    first = list(dict.fromkeys((start & ~delete) | add for pre, add, delete in operators
                              if start & pre == pre))
    first = [s for s in first if s != start]
    frontier = {s: 1 << i for i, s in enumerate(first)}
    visited = {start}
    depth = 1
    while frontier:
        winning = 0
        for s, tags in frontier.items():
            if s & target == target:
                winning |= tags
        if winning:
            return {s for index, s in enumerate(first) if winning & (1 << index)}, depth
        visited.update(frontier)
        following = {}
        for s, tags in frontier.items():
            for pre, add, delete in operators:
                if s & pre == pre:
                    nxt = (s & ~delete) | add
                    if nxt not in visited:
                        following[nxt] = following.get(nxt, 0) | tags
            if len(visited) + len(following) > cap:
                return None, None
        frontier = following
        depth += 1
    return set(), None


def solve(job):
    item, directory, cap = job
    parser = Parser(str(directory / 'domain.pddl'), str(directory / item['instance']))
    problem = parser.parse_problem(parser.parse_domain())
    task = grounding.ground(problem, False, False)
    cases = [(index, row) for index, row in enumerate(item['scenarios']) if row.get('diverged')]
    if len(task.operators) > 1500:
        return []
    results = []
    facts = set(task.facts) | set(task.initial_state)
    for _, row in cases:
        for key in ('state', 'goal', 'new_goal'):
            facts.update(map(pddl_atom, row[key]))
    codes = {f: 1 << i for i, f in enumerate(sorted(facts))}

    def encode(values):
        return sum(codes[p] for p in set(values))

    def decode(s):
        return [f for f, bit in codes.items() if s & bit]

    operators = [(encode(op.preconditions), encode(op.add_effects), encode(op.del_effects))
                 for op in task.operators]
    used = set()
    cache = {}
    for index, row in cases:
        if row['kind'] in used:
            continue
        used.add(row['kind'])
        start = encode(map(pddl_atom, row['state']))
        targets = [encode(map(pddl_atom, row[key])) for key in ('goal', 'new_goal')]
        outcomes = []
        for target in targets:
            key = start, target
            if key not in cache:
                cache[key] = shortest_successors(start, target, operators, cap)
            outcomes.append(cache[key])
        entry = {'domain': item['domain'], 'instance': item['instance'],
                 'scenario_index': index, 'kind': row['kind'], 'checkpoint': row['checkpoint']}
        (left, a), (right, b) = outcomes
        if left is None or right is None:
            entry['status'] = 'cap'
        else:
            if not left or not right:
                raise RuntimeError('Exact search contradicts a validated plan')
            entry.update(status='exact', disjoint=not bool(left & right),
                         optimal_costs=[a, b],
                         optimal_successors=[[decode(s) for s in sorted(side)] for side in (left, right)])
        results.append(entry)
    return results


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('data', type=Path)
    cli.add_argument('benchmarks', type=Path)
    cli.add_argument('output', type=Path)
    cli.add_argument('--cap', type=int, default=8000)
    cli.add_argument('--workers', type=int, default=5)
    args = cli.parse_args()
    items = defaultdict(list)
    for path in sorted(args.data.glob('*__*.json')):
        item = json.loads(path.read_text())
        if item['root'].get('validated'):
            items[item['domain']].append(item)
    jobs = []
    for domain, values in items.items():
        values.sort(key=lambda x: (len(x['root']['plan']), x['instance']))
        jobs.extend((item, args.benchmarks / domain, args.cap) for item in values[:5])
    with ProcessPoolExecutor(args.workers) as executor:
        results = [r for group in executor.map(solve, jobs) for r in group]
    args.output.write_text(json.dumps({'cap': args.cap, 'selected_instances': len(jobs),
                                        'pairs': results}, indent=2) + '\n')
    print('attempted', len(results), 'completed', sum(r['status'] == 'exact' for r in results),
          'optimal_disjoint', sum(r.get('disjoint', False) for r in results))
