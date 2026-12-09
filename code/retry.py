import argparse
import hashlib
import json
import re
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from pyperplan.pddl.parser import Parser

from run import atom, reference_run


def on_cycle(facts):
    support = {a[1]: a[2] for a in facts if a[0] == 'on'}
    for start in sorted(support):
        trail = []
        position = {}
        current = start
        while current in support:
            if current in position:
                return trail[position[current]:] + [current]
            position[current] = len(trail)
            trail.append(current)
            current = support[current]
    return None


def retry(job):
    record, index, benchmarks, planner, validator, limit = job
    path = benchmarks / record['domain'] / record['instance']
    domain = path.parent / 'domain.pddl'
    assert hashlib.sha256(path.read_bytes()).hexdigest() == record['instance_sha256']
    parser = Parser(str(domain), str(path))
    problem = parser.parse_problem(parser.parse_domain())
    if index is None:
        state = frozenset(map(atom, problem.initial_state))
        goal = frozenset(map(atom, problem.goal))
    else:
        pair = record['scenarios'][index]
        state = frozenset(map(tuple, pair['state']))
        goal = frozenset(map(tuple, pair['new_goal']))
    cycle = on_cycle(goal) if record['domain'] == 'blocks' else None
    if cycle:
        assert not on_cycle(state)
        result = {'status': 'invariant_unsolvable', 'cycle': cycle}
    else:
        source = re.sub(r';[^\n]*', '', path.read_text())
        with tempfile.TemporaryDirectory() as directory:
            result = reference_run(problem, source, (domain, planner, validator), state, goal,
                                   limit, Path(directory))
    row = {'domain': record['domain'], 'instance': record['instance'], 'scenario_index': index,
           'previous_status': 'timeout', 'retry': result}
    if index is not None:
        row['kind'] = pair['kind']
        if result.get('validated') and pair['baseline'].get('validated'):
            # Compare ground fact sets after normalizing JSON lists and replay tuples.
            baseline_next = frozenset(map(tuple, pair['baseline']['next']))
            modified_next = frozenset(map(tuple, result['next']))
            row['diverged'] = modified_next != baseline_next
    return row


def summarize(records, retries, limit):
    roots = [row for row in retries if row['scenario_index'] is None]
    branches = [row for row in retries if row['scenario_index'] is not None]
    original = [pair for row in records for pair in row['scenarios'] if 'diverged' in pair]
    additional = [row for row in branches if 'diverged' in row]
    return {'retry_limit_seconds': limit,
            'root_retries': dict(Counter(row['retry']['status'] for row in roots)),
            'root_validated_recoveries': sum(row['retry'].get('validated', False) for row in roots),
            'branch_retries': dict(Counter(row['retry']['status'] for row in branches)),
            'branch_validated_recoveries': sum(row['retry'].get('validated', False) for row in branches),
            'original_comparable': len(original), 'original_diverged': sum(r['diverged'] for r in original),
            'additional_comparable': len(additional), 'additional_diverged': sum(r['diverged'] for r in additional),
            'updated_comparable': len(original) + len(additional),
            'updated_diverged': sum(r['diverged'] for r in original + additional)}


def main():
    parser = argparse.ArgumentParser()
    for name in ('raw', 'benchmarks', 'planner', 'validator', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--workers', type=int, default=8)
    parser.add_argument('--limit', type=float, default=60)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    records = [json.loads(path.read_text()) for path in sorted(args.raw.glob('*__*.json'))]
    if not records:
        raise SystemExit('No source records')
    jobs = []
    shared = tuple(getattr(args, n).resolve() for n in ('benchmarks', 'planner', 'validator')) + (args.limit,)
    for record in records:
        if record['root']['status'] == 'timeout':
            jobs.append((record, None, *shared))
    for record in records:
        jobs += [(record, i, *shared) for i, pair in enumerate(record['scenarios'])
                 if pair['modified']['status'] == 'timeout']

    def key(domain, instance, index):
        return f'{domain}__{instance}.{index if index is not None else "root"}.json'

    with ProcessPoolExecutor(args.workers) as pool:
        pending = {pool.submit(retry, job) for job in jobs
                   if not (args.output / key(job[0]['domain'], job[0]['instance'], job[1])).exists()}
        for future in as_completed(pending):
            row = future.result()
            path = args.output / key(row['domain'], row['instance'], row['scenario_index'])
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(row) + '\n')
            temp.replace(path)
            print(row['domain'], row['instance'], row['scenario_index'], row['retry']['status'], flush=True)
    results = [json.loads((args.output / key(rec['domain'], rec['instance'], ix)).read_text())
               for rec, ix, *_ in jobs]
    summary = summarize(records, results, args.limit)
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
