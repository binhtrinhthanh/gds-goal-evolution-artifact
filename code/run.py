import argparse
import hashlib
import json
import os
import random
import re
import signal
import subprocess
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from pyperplan.pddl.parser import Parser
from pyperplan import grounding

DOMAINS = ('blocks', 'logistics00', 'depot', 'driverlog', 'rovers', 'satellite')
KINDS = ('add', 'drop', 'replace', 'refine')
SEARCH = 'lazy_greedy([ff()], preferred=[ff()])'


def atom(predicate, binding=None):
    binding = binding or {}
    return (predicate.name, *(binding.get(term, term) for term, _ in predicate.signature))


def pddl_atom(value):
    return '(' + ' '.join(value) + ')'


def replace_section(source, name, replacement):
    first = re.search(r'\(\s*:' + name + r'\b', source, re.I).start()
    depth = 0
    for index in range(first, len(source)):
        depth += (source[index] == '(') - (source[index] == ')')
        if depth == 0:
            return source[:first] + replacement + source[index + 1:]
    raise ValueError(name)


def applicable_step(problem, state, action):
    schema = problem.domain.actions[action[0]]
    if len(action) - 1 != len(schema.signature):
        raise ValueError(f'Invalid action arity: {action}')
    binding = dict(zip((key for key, _ in schema.signature), action[1:]))
    if not all(atom(pre, binding) in state for pre in schema.precondition):
        raise ValueError(f'Inapplicable action: {action}')
    return (state - {atom(p, binding) for p in schema.effect.dellist}) | {
        atom(p, binding) for p in schema.effect.addlist
    }


def reference_run(problem, source, files, state, goal, limit, tmp):
    domain, planner, validator = files
    generated = tmp / 'problem.pddl'
    planfile = tmp / 'sas_plan'
    planfile.unlink(missing_ok=True)
    (tmp / 'output.sas').unlink(missing_ok=True)
    generated.write_text(replace_section(
        replace_section(source, 'init', '(:init ' + ' '.join(map(pddl_atom, sorted(state))) + ')'),
        'goal', '(:goal (and ' + ' '.join(map(pddl_atom, sorted(goal))) + '))'
    ))
    if goal <= state:
        planfile.write_text('; empty plan\n')
    command = [str(planner), '--plan-file', str(planfile), str(domain), str(generated),
               '--search', SEARCH]
    if not planfile.exists():
        failure = invoke_planner(command, limit, tmp)
        if failure:
            return failure
    plan = [tuple(line[1:-1].lower().split()) for line in planfile.read_text().splitlines()
            if line.startswith('(')]
    validation = subprocess.run([str(validator), str(domain), str(generated), str(planfile)],
                                cwd=tmp, capture_output=True, text=True, timeout=10)
    final = state
    next_state = state
    for i, action in enumerate(plan):
        final = applicable_step(problem, final, action)
        if i == 0:
            next_state = final
    return {'status': 'solved', 'validated': validation.returncode == 0
            and 'Plan valid' in validation.stdout and goal <= final,
            'plan': plan, 'next': sorted(next_state), 'final': sorted(final)}


def invoke_planner(command, limit, tmp):
    with subprocess.Popen(command, cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, start_new_session=True) as process:
        try:
            stdout, stderr = process.communicate(timeout=limit)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            return {'status': 'timeout'}
    if process.returncode or not (tmp / 'sas_plan').is_file():
        status = 'unsolvable' if process.returncode in (10, 11) else 'tool_error'
        return {'status': status, 'code': process.returncode, 'log_tail': (stdout + stderr)[-1600:]}
    return None


def candidate_atoms(domain, problem, initial, goal):
    def members(predicate):
        return sorted(f[1] for f in initial if f[0] == predicate)

    if domain == 'blocks':
        blocks = sorted(problem.objects)
        return ({('on', x, y) for x in blocks for y in blocks if x != y}
                | {('clear', x) for x in blocks} | {('ontable', x) for x in blocks})
    if domain in ('logistics00', 'driverlog'):
        subjects, locations = ('package', 'location') if domain == 'logistics00' else ('obj', 'location')
        mobile = members(subjects) + members('truck')
        if domain == 'driverlog':
            mobile += members('driver')
            return {('at', x, y) for x in mobile for y in members(locations)
                    if y.startswith('s') or x in members('driver')}
        return {('at', x, y) for x in mobile for y in members(locations)}
    if domain == 'depot':
        return ({('on', x, y) for x in members('crate') for y in members('surface') if x != y}
                | {('at', x, y) for x in members('truck') for y in members('place')})
    if domain == 'satellite':
        return {('have_image', x, f[2]) for x in members('direction')
                for f in initial if f[0] == 'supports'} | {('pointing', x, y) for x in members('satellite')
                                                        for y in members('direction')}
    if domain == 'rovers':
        return ({('communicated_soil_data', x) for x in members('at_soil_sample')}
                | {('communicated_rock_data', x) for x in members('at_rock_sample')}
                | {('communicated_image_data', o, f[2])
                   for o, t in problem.objects.items() if t.name == 'objective'
                   for f in initial if f[0] == 'supports'})
    raise ValueError(domain)


def compatible(domain, additions, retained):
    predicates = {'blocks': 'on', 'depot': 'on', 'logistics00': 'at', 'driverlog': 'at'}
    if domain not in predicates:
        return True
    exclusive = {predicates[domain], 'at'}
    for old in retained:
        for new in additions:
            if old[0] == new[0] in exclusive and (old[1] == new[1] or
                                                   (new[0] == 'on' and old[2] == new[2])):
                return False
            if (old[0] == 'on' and new[0] == 'clear' and old[2] == new[1]) or (
                    old[0] == 'on' and new[0] == 'ontable' and old[1] == new[1]):
                return False
    return True


def variants(domain, goal, state, atoms, kind):
    additions = (atoms - goal) - state
    if kind == 'drop':
        return sorted({tuple(sorted(goal - {old})) for old in goal if len(goal) > 1})
    if kind in ('add', 'refine'):
        return sorted({tuple(sorted(goal | {new})) for new in additions
                       if compatible(domain, (new,), goal)})
    return sorted({tuple(sorted((goal - {old}) | {new})) for old in goal for new in additions
                   if old[0] == new[0] and compatible(domain, (new,), goal - {old})})


def exact_successors(task, state, goal, cap):
    if goal <= state:
        return {state}, 0
    # A bit identifies each distinct first successor. Merge tags from all equal-depth paths.
    first = list(dict.fromkeys(op.apply(state) for op in task.operators if op.applicable(state)
                              and op.apply(state) != state))
    frontier = {successor: 1 << i for i, successor in enumerate(first)}
    seen = {state}
    depth = 1
    while frontier:
        winners = 0
        for successor, bits in frontier.items():
            if goal <= successor:
                winners |= bits
        if winners:
            return {x for i, x in enumerate(first) if winners & (1 << i)}, depth
        seen.update(frontier)
        if len(seen) > cap:
            return None, None
        following = {}
        for current, bits in frontier.items():
            for op in task.operators:
                if op.applicable(current):
                    successor = op.apply(current)
                    if successor not in seen:
                        following[successor] = following.get(successor, 0) | bits
        frontier = following
        depth += 1
    return set(), None


def run_instance(job):
    domain, path, dependencies, output, count, limit, do_exact = job
    problem_path = Path(path)
    file = problem_path.parent / 'domain.pddl'
    files = (file, *map(Path, dependencies))
    p = Parser(str(file), path)
    problem = p.parse_problem(p.parse_domain())
    initial = frozenset(map(atom, problem.initial_state))
    original = frozenset(map(atom, problem.goal))
    source = re.sub(r';[^\n]*', '', problem_path.read_text())
    artifacts = []
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        root = reference_run(problem, source, files, initial, original, limit, tmp)
        if root['status'] == 'solved' and root['validated']:
            trace = [initial]
            for action in root['plan']:
                trace.append(applicable_step(problem, trace[-1], action))
            n = len(trace) - 1
            points = sorted({min(n - 1, max(1, round(n * q))) for q in (.25, .5, .75)}) if n > 1 else []
            atoms = candidate_atoms(domain, problem, initial, original)
            rng = random.Random(f'GDS-2026:{domain}:{problem_path.name}')
            pairs = set()
            cache = {}
            exact_cache = {}
            exact_kinds = set()
            task = grounding.ground(problem, False, False) if do_exact and points else None
            for kind in KINDS:
                pools = {}
                for point in points:
                    pool = variants(domain, original, trace[point], atoms, kind)
                    rng.shuffle(pool)
                    if kind == 'refine':
                        terminal = set(map(tuple, root['final']))
                        pool = [variant for variant in pool if not set(variant) <= terminal]
                    pools[point] = pool
                for index in range(count):
                    order = points[index % len(points):] + points[:index % len(points)] if points else []
                    picked = None
                    for point in order:
                        while pools[point]:
                            candidate = pools[point].pop()
                            if (point, candidate) not in pairs:
                                picked = point, candidate
                                break
                        if picked:
                            break
                    if not picked:
                        break
                    point, candidate = picked
                    pairs.add(picked)
                    state = trace[point]
                    if point not in cache:
                        cache[point] = reference_run(problem, source, files, state, original, limit, tmp)
                    baseline = cache[point]
                    modified = reference_run(problem, source, files, state, frozenset(candidate), limit, tmp)
                    row = {'kind': kind, 'checkpoint': point, 'state': sorted(state), 'goal': sorted(original),
                           'new_goal': candidate, 'baseline': baseline, 'modified': modified}
                    matched = baseline.get('validated') and modified.get('validated')
                    if matched:
                        row['diverged'] = baseline['next'] != modified['next']
                    if task and matched and kind not in exact_kinds and len(task.operators) <= 1500:
                        exact_kinds.add(kind)
                        start = frozenset(map(pddl_atom, state))
                        if point not in exact_cache:
                            exact_cache[point] = exact_successors(task, start, frozenset(map(pddl_atom, original)), 1500)
                        left, left_cost = exact_cache[point]
                        right, right_cost = exact_successors(task, start, frozenset(map(pddl_atom, candidate)), 1500)
                        if left is not None and right is not None:
                            row['exact'] = {'disjoint': not bool(left & right), 'left': len(left), 'right': len(right),
                                            'left_cost': left_cost, 'right_cost': right_cost,
                                            'planner_cost_agrees': (left_cost, right_cost) ==
                                            (len(baseline['plan']), len(modified['plan']))}
                        else:
                            row['exact'] = {'status': 'cap'}
                    artifacts.append(row)
            if points and artifacts:
                point = points[0]
                control = reference_run(problem, source, files, trace[point], original, limit, tmp)
                expected = cache.get(point)
                if expected is None:
                    expected = reference_run(problem, source, files, trace[point], original, limit, tmp)
                root['repeat_control'] = {'checkpoint': point, 'equal': expected == control,
                                          'validated': bool(expected.get('validated') and control.get('validated'))}
    item = {'domain': domain, 'instance': problem_path.name,
            'instance_sha256': hashlib.sha256(problem_path.read_bytes()).hexdigest(),
            'root': root, 'scenarios': artifacts}
    destination = Path(output) / f'{domain}__{problem_path.stem}.json'
    intermediate = destination.with_suffix('.tmp')
    intermediate.write_text(json.dumps(item, separators=(',', ':')))
    intermediate.replace(destination)
    return domain, problem_path.name, root['status'], len(artifacts)


def main():
    parser = argparse.ArgumentParser()
    for name in ('benchmarks', 'planner', 'validator', 'output'):
        parser.add_argument(f'--{name}', type=Path, required=True)
    parser.add_argument('--instances', type=int, default=20)
    parser.add_argument('--variants', type=int, default=5)
    parser.add_argument('--limit', type=float, default=8)
    parser.add_argument('--workers', type=int, default=7)
    opts = parser.parse_args()
    output = opts.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    jobs = []
    for domain in DOMAINS:
        folder = opts.benchmarks.resolve() / domain
        for i, path in enumerate(sorted(p for p in folder.glob('*.pddl') if not p.name.startswith('domain'))[:opts.instances]):
            if not (output / f'{domain}__{path.stem}.json').exists():
                jobs.append((domain, str(path), (str(opts.planner.resolve()), str(opts.validator.resolve())),
                             str(output), opts.variants, opts.limit, i < 5))
    with ProcessPoolExecutor(max_workers=opts.workers) as executor:
        for result in executor.map(run_instance, jobs):
            print(*result, flush=True)


if __name__ == '__main__':
    main()
