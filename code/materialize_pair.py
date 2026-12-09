"""Reconstruct both PDDL branches and plans from a manifest record."""
import argparse
import json
import re
from pathlib import Path

from run import pddl_atom, replace_section


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('instance_record', type=Path)
    parser.add_argument('scenario_index', type=int, help='Zero-based scenario index.')
    parser.add_argument('benchmarks', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    record = json.loads(args.instance_record.read_text())
    folder = args.benchmarks / record['domain']
    scenario = record['scenarios'][args.scenario_index]
    instance = re.sub(r';[^\n]*', '', (folder / record['instance']).read_text())
    seeded = replace_section(instance, 'init',
                             '(:init ' + ' '.join(map(pddl_atom, scenario['state'])) + ')')
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'domain.pddl').write_bytes((folder / 'domain.pddl').read_bytes())
    for branch, key in (('baseline', 'goal'), ('modified', 'new_goal')):
        task = replace_section(seeded, 'goal',
                               '(:goal (and ' + ' '.join(map(pddl_atom, scenario[key])) + '))')
        (args.output / f'{branch}.pddl').write_text(task)
        plan = scenario[branch].get('plan')
        plan_path = args.output / f'{branch}.plan'
        if plan is None:
            plan_path.unlink(missing_ok=True)
        else:
            plan_path.write_text('\n'.join(map(pddl_atom, plan)) + '\n; end of plan\n')
