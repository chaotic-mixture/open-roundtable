"""Review ordered roster preferences under a shared, finite search budget."""
from contextlib import closing
import os
from pathlib import Path
import tempfile

from examples.auto_consult import assert_post, encoded
from examples.compare_panel_receipts import candidate_score
from examples.repair_benchmark import schedule
from examples.roster_criteria import evaluate, matches
from examples.user_consult import preference_feasibility, repair_preview, validate_roster
from open_roundtable.accounting import budget_report
from open_roundtable.core import Kernel
from open_roundtable.schedule_expert import check


MODES = ('ranked', 'direct', 'delegated', 'selective')


def priority_bound(rows, rules):
    """Maximize the flag vector after relaxing interactions between shifts."""
    domains = {}
    flags = []
    for rule in rules:
        index = rule[0]
        hours = domains.get(index, range(169 - rows[index][2]))
        kept = [hour for hour in hours if matches(rule, rows, hour)]
        flags.append(bool(kept))
        if kept:
            domains[index] = kept
    return flags


def search_priorities(rows, rules, initial, budget):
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
            attempt = preference_feasibility(rows, required + [rule], remaining)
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


def prepare(spec, mode, review_nodes):
    if mode not in MODES:
        raise ValueError('unknown priority review mode')
    if type(review_nodes) is not int or review_nodes < 1:
        raise ValueError('review nodes must be a positive integer')
    rows, rules = validate_roster(spec)
    if not rules:
        raise ValueError('priority review requires explicit criteria')
    baseline = repair_preview(spec)
    flags = list(baseline['criteria_met'])
    bound = priority_bound(rows, rules)
    route = mode
    if mode == 'selective':
        route = 'bound_attained' if flags == bound else 'delegated'
    plan = dict(input=spec, mode=mode, route=route, review_limit=review_nodes, bound=bound,
                schedule=baseline['schedule'], criteria_met=flags, changed_shifts=baseline['changed_shifts'])
    return rows, rules, plan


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


def _record(kernel, rows, rules, plan):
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
        search = search_priorities(rows, rules, initial, plan['review_limit'])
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
    return report(kernel.db, root, child, plan, result)


def report(db, root, child, plan, result):
    def state(topic):
        return db.execute('SELECT state FROM topics WHERE id=?', (topic,)).fetchone()[0]

    return dict(topic=root, child=child, state=state(root), child_state=state(child) if child else None,
                mode=plan['mode'], route=plan['route'], review_limit=plan['review_limit'],
                initial_criteria_met=plan['criteria_met'], initial_changed_shifts=plan['changed_shifts'],
                bound=plan['bound'], account=budget_report(db, root), **result)


def review(spec, database, *, mode='selective', review_nodes=10000):
    """Publish only a complete ledger or an intentional budget-limited result."""
    if database.exists():
        raise FileExistsError('refusing existing review ledger')
    rows, rules, plan = prepare(spec, mode, review_nodes)
    with tempfile.TemporaryDirectory(dir=database.parent) as folder:
        staging = Path(folder) / 'review.sqlite3'
        with closing(Kernel(staging)) as kernel:
            result = _record(kernel, rows, rules, plan)
        if os.name == 'nt':
            staging.rename(database)
        else:
            os.link(staging, database)
    return result
