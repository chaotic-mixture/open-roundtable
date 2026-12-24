"""Review ordered roster preferences under a shared, finite search budget."""
from contextlib import closing
import os
from pathlib import Path
import tempfile

from examples.auto_consult import assert_post, encoded
from examples.compare_panel_receipts import candidate_score
from examples.repair_benchmark import schedule
from examples.roster_criteria import evaluate, matches
from examples.user_consult import preference_feasibility, repair_preview, schedule_changes, validate_roster
from open_roundtable.accounting import budget_report
from open_roundtable.core import Kernel
from open_roundtable.schedule_expert import check


MODES = ('ranked', 'direct', 'delegated', 'selective')
STRATEGIES = ('basic', 'pairs', 'tight-first', 'combined')


def pair_possible(left, hours, right, other):
    """Necessary pair conditions on two sorted, nonempty start domains."""
    a, _, duration = left
    b, _, length = right
    same_worker = a[1] == b[1]
    if not same_worker and a[2] != b[2]:
        return True
    rest = 8 if same_worker else 0
    if hours[0] + duration + rest <= other[-1] or other[0] + length + rest <= hours[-1]:
        return True
    if not same_worker or duration + length > 8:
        return False
    # Another shift may fill a short gap and make one legal work block.
    return any((start + duration <= second and second + length <= start + 8)
               or (second + length <= start and start + duration <= second + 8)
               for start in hours for second in other)


def priority_bound(rows, rules, *, pairs=False):
    """Bound the flag vector by relaxing interactions between shifts."""
    domains = {}
    flags = []
    exclusions = []
    for position, rule in enumerate(rules):
        index = rule[0]
        hours = domains.get(index, range(169 - rows[index][2]))
        kept = [hour for hour in hours if matches(rule, rows, hour)]
        conflict = None
        if pairs and kept:
            conflict = next((j for j, other in domains.items() if j != index
                             and not pair_possible(rows[index], kept, rows[j], other)), None)
        if kept and conflict is None:
            domains[index] = kept
            flags.append(True)
        else:
            given = [i for i, met in enumerate(flags) if met and rules[i][0] in (index, conflict)]
            exclusions.append((position, conflict, given))
            flags.append(False)
    return flags, exclusions


def search_priorities(rows, rules, initial, budget, *, tight_first=False):
    """Keep a feasible witness and decide the longest possible priority prefix."""
    if type(budget) is not int or budget < 1:
        raise ValueError('review nodes must be a positive integer')
    if (len(initial) != len(rows)
            or any(type(h) is not int or not 0 <= h <= 168 - row[2] for row, h in zip(rows, initial))
            or any(check(schedule(rows, initial)).values())):
        raise ValueError('review requires a hard-feasible starting schedule')
    starts = list(initial)
    required = []
    steps = []
    remaining = budget
    for index, rule in enumerate(rules):
        visits = 0
        if matches(rule, rows, starts[rule[0]]):
            status = 'witness'
        elif remaining:
            attempt = preference_feasibility(rows, required + [rule], remaining, tight_first=tight_first)
            visits = attempt['nodes']
            remaining -= visits
            status = attempt['status']
            if status == 'feasible':
                starts = attempt['plan']
                status = 'improved'
        else:
            status = 'unknown'
        steps.append(dict(criterion=index, status=status, nodes=visits))
        if status == 'unknown':
            break
        # Earlier negatives were impossible under a subset of the current
        # requirements. Only the witnessed positives need to be constrained.
        if status != 'infeasible':
            required.append(rule)
    complete = len(steps) == len(rules) and (not steps or steps[-1]['status'] != 'unknown')
    return dict(starts=starts, criteria_met=list(evaluate(rules, rows, starts)),
                status='optimal' if complete else 'unknown', steps=steps,
                optimal_prefix=len(steps) if complete else len(steps) - 1, review_nodes=budget - remaining)


def prepare(spec, mode, review_nodes, strategy):
    if mode not in MODES:
        raise ValueError('unknown priority review mode')
    if strategy not in STRATEGIES:
        raise ValueError('unknown priority review strategy')
    if type(review_nodes) is not int or review_nodes < 1:
        raise ValueError('review nodes must be a positive integer')
    rows, rules = validate_roster(spec)
    if not rules:
        raise ValueError('priority review requires explicit criteria')
    baseline = repair_preview(spec)
    flags = list(baseline['criteria_met'])
    bound, excluded = priority_bound(rows, rules, pairs=strategy in ('pairs', 'combined'))
    explanations = []
    for position, conflict, given in excluded:
        reason = dict(criterion=position, shift=spec['criteria'][position]['shift'], given=given,
                      reason='empty_domain' if conflict is None else 'incompatible_pair')
        if conflict is not None:
            reason['other_shift'] = spec['shifts'][conflict]['id']
        explanations.append(reason)
    route = mode
    if mode == 'selective':
        route = 'bound_attained' if flags == bound else 'delegated'
    plan = dict(input=spec, mode=mode, route=route, review_limit=review_nodes, bound=bound,
                schedule=baseline['schedule'], criteria_met=flags, changed_shifts=baseline['changed_shifts'])
    if strategy != 'basic':
        plan['strategy'] = strategy
    return rows, rules, plan, explanations


def proposal(plan, rows, search):
    if search is None:
        complete = plan['route'] == 'bound_attained'
        return dict(schedule=plan['schedule'], criteria_met=plan['criteria_met'],
                    changed_shifts=plan['changed_shifts'], status='optimal' if complete else 'ranked',
                    optimal_prefix=len(plan['bound']) if complete else 0, review_nodes=0, steps=[])
    original = plan['input']['shifts']
    chosen = [dict(shift, start=h, end=h + row[2])
              for shift, h, row in zip(original, search['starts'], rows, strict=True)]
    moved = sum(before['start'] != after['start'] for before, after in zip(original, chosen))
    return dict(schedule=chosen, changed_shifts=moved, criteria_met=search['criteria_met'],
                status=search['status'], optimal_prefix=search['optimal_prefix'],
                steps=search['steps'], review_nodes=search['review_nodes'])


def inspect_witness(plan, rows, rules, result):
    """Check the offered schedule using the hourly scorer, independently of interval search."""
    original = plan['input']['shifts']
    flags = candidate_score(result['schedule'], original, rows, rules)
    if flags != result['criteria_met'] or not plan['criteria_met'] <= flags <= plan['bound']:
        raise ValueError('invalid priority witness')
    return dict(hard_pass=True, criteria_met=flags, priority_improved=flags > plan['criteria_met'])


def _record(kernel, rows, rules, plan, explanations):
    root = kernel.create(plan['input']['title'], credits=3)
    kernel.join(root, 'planner', kind='expert')
    route = plan['route']
    child = None
    if route == 'delegated':
        child = kernel.delegate(root, 'panel', 'Check ordered priorities', 2)
    topic = child or root
    reviewing = route in ('direct', 'delegated')
    if reviewing:
        kernel.join(topic, 'searcher', kind='expert')
        kernel.join(topic, 'reviewer', kind='expert')
    kernel.start(root)
    assert_post(kernel, root, 'planner', encoded(plan))
    if child:
        kernel.start(child)
    search = None
    if reviewing:
        initial = [shift['start'] for shift in plan['schedule']]
        search = search_priorities(rows, rules, initial, plan['review_limit'],
                                   tight_first=plan.get('strategy') in ('tight-first', 'combined'))
        assert_post(kernel, topic, 'searcher', encoded(search))
    result = proposal(plan, rows, search)
    if reviewing:
        inspection = inspect_witness(plan, rows, rules, result)
        assert_post(kernel, topic, 'reviewer', encoded(inspection))
    body = encoded(result)
    version = kernel.propose(topic, body, previous_version=0)
    # An interrupted search leaves the provisional witness available for review.
    # No vote or settlement presents an undecided prefix as complete.
    if result['status'] != 'unknown':
        if reviewing:
            kernel.vote(topic, 'reviewer', True, version=version)
            kernel.vote(topic, 'searcher', True, version=version)
        else:
            kernel.vote(root, 'planner', True, version=version)
        if child:
            kernel.settle(child)
            delivered = kernel.get(root)['messages'][-1]['body']
            version = kernel.propose(root, delivered, previous_version=0)
            kernel.vote(root, 'panel', True, version=version)
            kernel.vote(root, 'planner', True, version=version)
    return report(kernel.db, root, child, plan, result, explanations)


def report(db, root, child, plan, result, explanations):
    def state(topic):
        return db.execute('SELECT state FROM topics WHERE id=?', (topic,)).fetchone()[0]

    changes = schedule_changes(plan['input']['shifts'], result['schedule'])
    displacement = sum(abs(change['old_start'] - change['new_start']) for change in changes)
    return dict(topic=root, child=child, state=state(root), child_state=state(child) if child else None,
                mode=plan['mode'], route=plan['route'], strategy=plan.get('strategy', 'basic'),
                review_limit=plan['review_limit'],
                initial_criteria_met=plan['criteria_met'], initial_changed_shifts=plan['changed_shifts'],
                changes=changes, total_start_displacement_hours=displacement,
                bound=plan['bound'], bound_exclusions=explanations, account=budget_report(db, root), **result)


def review(spec, database, *, mode='selective', review_nodes=10000, strategy='combined'):
    """Publish only a complete ledger or an intentional budget-limited result."""
    if database.exists():
        raise FileExistsError('refusing existing review ledger')
    rows, rules, plan, explanations = prepare(spec, mode, review_nodes, strategy)
    with tempfile.TemporaryDirectory(dir=database.parent) as folder:
        staging = Path(folder) / 'review.sqlite3'
        with closing(Kernel(staging)) as kernel:
            result = _record(kernel, rows, rules, plan, explanations)
        if os.name == 'nt':
            staging.rename(database)
        else:
            os.link(staging, database)
    return result
