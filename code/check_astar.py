"""Replay the completed exact follow-up cohort with Fast Downward A*–LM-cut."""
import argparse
import json
import re
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import run
from pyperplan.pddl.parser import Parser


def evaluate(job):
    case, raw, benchmarks, planner, validator = job
    domain = case['domain']
    file = benchmarks / domain / 'domain.pddl'
    instance = file.with_name(case['instance'])
    original = json.loads((raw / f'{domain}__{instance.stem}.json').read_text())
    scenario = original['scenarios'][case['scenario_index']]
    parser = Parser(str(file), str(instance))
    problem = parser.parse_problem(parser.parse_domain())
    source = re.sub(r';[^\n]*', '', instance.read_text())
    run.SEARCH = 'astar(lmcut())'
    state = frozenset(map(tuple, scenario['state']))
    with tempfile.TemporaryDirectory() as folder:
        branches = [
            run.reference_run(problem, source, (file, planner, validator), state,
                              frozenset(map(tuple, scenario[key])), 20, Path(folder))
            for key in ('goal', 'new_goal')
        ]
    check = []
    for branch, successors, cost in zip(branches, case['optimal_successors'], case['optimal_costs']):
        if branch.get('validated'):
            check.append({'optimal_cost': len(branch['plan']) == cost,
                          'in_optimal_successors': sorted(map(run.pddl_atom, branch['next']))
                          in [sorted(s) for s in successors]})
        else:
            check.append(None)
    return {**case, 'astar_branches': branches, 'cross_checks': check,
            'astar_diverged': branches[0]['next'] != branches[1]['next']
            if all(b.get('validated') for b in branches) else None}


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in ('exact', 'raw', 'benchmarks', 'planner', 'validator', 'output'):
        p.add_argument(f'--{key}', type=Path, required=True)
    args = p.parse_args()
    cases = [c for c in json.loads(args.exact.read_text())['pairs'] if c['status'] == 'exact']
    rest = tuple(getattr(args, a).resolve() for a in ('raw', 'benchmarks', 'planner', 'validator'))
    with ProcessPoolExecutor(7) as pool:
        rows = list(pool.map(evaluate, [(c, *rest) for c in cases]))
    checks = [b for r in rows for b in r['cross_checks']]
    summary = {'pairs': len(rows), 'branches': len(checks),
               'statuses': dict(Counter(b['status'] for r in rows for b in r['astar_branches'])),
               'validated': sum(c is not None for c in checks),
               'cost_matches': sum(c is not None and c['optimal_cost'] for c in checks),
               'successor_matches': sum(c is not None and c['in_optimal_successors'] for c in checks),
               'diverged': sum(r['astar_diverged'] is True for r in rows),
               'comparable': sum(r['astar_diverged'] is not None for r in rows),
               'diverged_disjoint': sum(r['astar_diverged'] is True and r['disjoint'] for r in rows),
               'diverged_overlapping': sum(r['astar_diverged'] is True and not r['disjoint'] for r in rows)}
    args.output.write_text(json.dumps({'summary': summary, 'pairs': rows}, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
