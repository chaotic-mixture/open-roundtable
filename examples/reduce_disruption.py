"""Move individual shifts closer to their original starts after a verified decision."""
from collections import defaultdict

from examples.compare_panel_receipts import candidate_score
from examples.repair_benchmark import schedule
from examples.roster_criteria import matches
from examples.user_consult import schedule_changes, validate_roster
from examples.verify_priority_review import verify_with_input
from open_roundtable.schedule_expert import check


def closer_starts(rows, rules, initial, limit):
    """Return the last witness, starts tried and whether a full pass found no move."""
    if type(limit) is not int or limit < 1:
        raise ValueError('checks must be a positive integer')
    starts = list(initial)
    fixed = defaultdict(list)
    for rule in rules:
        fixed[rule[0]].append((rule, matches(rule, rows, initial[rule[0]])))
    checks = 0
    while True:
        improved = False
        for i, (_, original, duration) in enumerate(rows):
            distance = abs(starts[i] - original)
            if not distance:
                continue
            hours = range(max(0, original - distance + 1), min(169 - duration, original + distance))
            for hour in sorted(hours, key=lambda h: abs(h - original)):
                if checks >= limit:
                    return starts, checks, False
                checks += 1
                if any(matches(rule, rows, hour) != met for rule, met in fixed[i]):
                    continue
                trial = starts.copy()
                trial[i] = hour
                if not any(check(schedule(rows, trial)).values()):
                    starts = trial
                    improved = True
                    break
        if not improved:
            return starts, checks, True


def effects(original, chosen):
    changes = schedule_changes(original, chosen)
    distances = [abs(c['old_start'] - c['new_start']) for c in changes]
    return dict(changed_shifts=len(changes), total_start_displacement_hours=sum(distances),
                max_start_displacement_hours=max(distances, default=0))


def build_draft(decision, spec, checks):
    if decision['state'] != 'RESOLVED' or decision['status'] != 'optimal':
        raise ValueError('a completed priority decision is required')
    rows, rules = validate_roster(spec)
    original = spec['shifts']
    selected = decision['schedule']
    before = [s['start'] for s in selected]
    starts, used, finished = closer_starts(rows, rules, before, checks)
    changed = [dict(item, start=start, end=start + row[2])
               for item, start, row in zip(original, starts, rows, strict=True)]
    flags = candidate_score(changed, original, rows, rules)
    if flags != decision['criteria_met'] or any(abs(h - row[1]) > abs(old - row[1])
                                                for h, old, row in zip(starts, before, rows, strict=True)):
        raise ValueError('draft worsens displacement or changes the priority flags')
    return dict(source_topic=decision['topic'], source_work_credits=decision['account']['work_credits'],
                new_work_credits=0, check_limit=checks, checks=used,
                search_status='local_minimum' if finished else 'limit_reached',
                proposal_status='draft' if starts != before else 'unchanged', criteria_met=flags,
                before=effects(original, selected), after=effects(original, changed),
                revisions=schedule_changes(selected, changed), schedule=changed)


def draft(source, *, checks=10000):
    decision, spec = verify_with_input(source)
    return build_draft(decision, spec, checks)
