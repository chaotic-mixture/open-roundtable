"""Read local majorities and compare only explicit, matching motions across tables."""
from .accounting import BRANCH, budget_report
from .advice import read_advice


def _tally(votes):
    yes, no = votes.count(1), votes.count(0)
    seats = len(votes)
    threshold = seats // 2 + 1
    uncast = seats - yes - no
    needed = max(0, threshold - yes)
    support = 'majority' if not needed else 'impossible' if needed > uncast else 'undecided'
    return dict(seats=seats, yes=yes, no=no, uncast=uncast, majority=threshold,
                additional_yes_needed=needed, support=support)


def _explain(state, tally, pending, requires_proposal):
    accepted = tally['support'] == 'majority'
    if (state == 'RESOLVED') != accepted or tally['yes'] > tally['majority']:
        raise ValueError('recorded state disagrees with strict majority')
    cast = tally['yes'] + tally['no']
    if state == 'DRAFT':
        if cast:
            raise ValueError('ballot on a draft topic')
        return 'draft'
    if state not in ('ACTIVE', 'PAUSED', 'RESOLVED') or not tally['seats']:
        raise ValueError('invalid active table')
    if pending:
        if cast:
            raise ValueError('vote before child settlement')
        return 'awaiting_settlement'
    if requires_proposal:
        if cast:
            raise ValueError('delegated vote before proposal')
        return 'awaiting_proposal'
    if accepted:
        return 'accepted'
    return 'insufficient_support' if tally['support'] == 'impossible' else 'awaiting_votes'


def decision_report(db, topic):
    """Compare the current ballot with the recorded votes of visible leaf seats."""
    if db.in_transaction:
        return _read_decision(db, topic)
    with db:
        db.execute('BEGIN')
        return _read_decision(db, topic)


def _read_decision(db, topic):
    account = budget_report(db, topic)
    tables = {}
    bodies = {}
    for key, state, version, body, parent, spent, parent_state in db.execute(BRANCH + '''
            SELECT t.id,t.state,p.version,p.body,d.parent,d.spent,owner.state
            FROM topics t JOIN branch b ON b.id=t.id
            LEFT JOIN delegations d ON d.child=t.id
            LEFT JOIN topics owner ON owner.id=d.parent
            LEFT JOIN proposals p ON p.topic=t.id AND p.version=(
                SELECT MAX(version) FROM proposals WHERE topic=t.id)
            ORDER BY t.id''', (topic,)):
        delivery = None
        if parent is not None:
            if spent is not None:
                delivery = 'settled'
            elif state != 'RESOLVED':
                delivery = 'waiting_for_decision'
            else:
                delivery = 'ready_to_settle' if parent_state in ('PAUSED', 'ACTIVE') else 'parent_not_started'
        tables[key] = dict(topic=key, state=state, version=version or 0, parent=parent, delivery=delivery,
                           pending_children=0, votes=[])
        bodies[key] = body
    if db.execute(BRANCH + '''
            SELECT 1 FROM votes v LEFT JOIN members m ON v.topic=m.topic AND v.member=m.id
            WHERE v.topic IN branch AND (m.id IS NULL OR v.agree NOT IN (0,1)) LIMIT 1''', (topic,)).fetchone():
        raise ValueError('unrecognized ballot')
    issues = []
    leaves = []
    unlinked = set()
    for key, kind, agree, child, spent in db.execute(BRANCH + '''
            SELECT m.topic,m.kind,v.agree,d.child,d.spent
            FROM members m
            LEFT JOIN votes v ON v.topic=m.topic AND v.member=m.id
            LEFT JOIN delegations d ON d.parent=m.topic AND d.member=m.id
            WHERE m.topic IN branch''', (topic,)):
        table = tables[key]
        table['votes'].append(agree)
        if child is not None:
            table['pending_children'] += int(spent is None)
        elif kind == 'roundtable':
            unlinked.add(key)
        else:
            leaves.append(agree)
    for key, table in tables.items():
        tally = _tally(table.pop('votes'))
        needs_motion = table['parent'] is not None and not table['version']
        table['status'] = _explain(table['state'], tally, table['pending_children'], needs_motion)
        table.update(tally)
        if not table['version']:
            issues.append(dict(topic=key, reason='missing_proposal'))
        elif bodies[topic] is not None and bodies[key] != bodies[topic]:
            issues.append(dict(topic=key, reason='different_proposal'))
        if key in unlinked:
            issues.append(dict(topic=key, reason='unlinked_panel'))
    root = tables.pop(topic)
    leaf_ballots = None if issues else _tally(leaves)
    if leaf_ballots and root['status'] == 'accepted' and leaf_ballots['support'] != 'majority':
        raise ValueError('resolved tree has no leaf majority on its motion')
    notes = read_advice(db, topic)
    return dict(root=root, descendants=list(tables.values()), leaf_ballots=leaf_ballots,
                advice=[n for n in notes if n['target_version'] == root['version']],
                prior_advice=[n for n in notes if n['target_version'] != root['version']],
                comparison_issues=issues, account=account)
