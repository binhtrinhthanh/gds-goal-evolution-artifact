"""Audit stored comparisons and replay the successful plans against original domains."""
import argparse
import hashlib
import json
from pathlib import Path

from pyperplan.pddl.parser import Parser

from run import applicable_step, atom


def state(value):
    return frozenset(map(tuple, value))


def audit(path, benchmarks):
    item = json.loads(path.read_text())
    directory = benchmarks / item['domain']
    problem = directory / item['instance']
    assert hashlib.sha256(problem.read_bytes()).hexdigest() == item['instance_sha256']
    parser = Parser(str(directory / 'domain.pddl'), str(problem))
    parsed = parser.parse_problem(parser.parse_domain())
    initial = frozenset(map(atom, parsed.initial_state))
    original = frozenset(map(atom, parsed.goal))
    if item['root']['status'] != 'solved':
        assert not item['scenarios']
        return 0, 0
    trace = [initial]
    for action in item['root']['plan']:
        trace.append(applicable_step(parsed, trace[-1], action))
    assert original <= trace[-1]
    assert state(item['root']['final']) == trace[-1]
    visited = set()
    branches = 0
    actions = len(trace) - 1
    for pair in item['scenarios']:
        point = pair['checkpoint']
        start = trace[point]
        assert start == state(pair['state'])
        assert original == state(pair['goal'])
        goal = state(pair['new_goal'])
        assert (point, goal) not in visited
        visited.add((point, goal))
        if pair['kind'] in ('add', 'refine'):
            assert original < goal
            assert len(goal - original) == 1
            if pair['kind'] == 'refine':
                assert not goal <= trace[-1]
        elif pair['kind'] == 'drop':
            assert goal < original
            assert len(original - goal) == 1
        else:
            assert len(goal - original) == len(original - goal) == 1
        for label, target in (('baseline', original), ('modified', goal)):
            branch = pair[label]
            if not branch.get('validated'):
                continue
            current = start
            for index, action in enumerate(branch['plan']):
                current = applicable_step(parsed, current, action)
                if index == 0:
                    assert current == state(branch['next'])
            if not branch['plan']:
                assert start == state(branch['next'])
            assert current == state(branch['final']) and target <= current
            branches += 1
            actions += len(branch['plan'])
        if 'diverged' in pair:
            assert pair['baseline']['validated'] and pair['modified']['validated']
            assert pair['diverged'] == (pair['baseline']['next'] != pair['modified']['next'])
    return branches, actions


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('data', type=Path)
    cli.add_argument('benchmarks', type=Path)
    args = cli.parse_args()
    files = sorted(args.data.glob('*__*.json'))
    totals = [audit(path, args.benchmarks) for path in files]
    print(json.dumps({'audited_instances': len(totals), 'audited_validated_branches': sum(x[0] for x in totals),
                      'replayed_action_records_including_roots': sum(x[1] for x in totals)}, indent=2))
