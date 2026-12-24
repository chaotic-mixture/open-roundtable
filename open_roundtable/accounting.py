"""Read a delegation tree without counting delivered work a second time."""
from collections import Counter


BRANCH = '''WITH RECURSIVE branch(id) AS (
    VALUES (?) UNION SELECT child FROM delegations JOIN branch ON parent=branch.id
) '''


def budget_report(db, topic):
    """Reconstruct credit use from one snapshot, including pending children."""
    if db.in_transaction:
        return _read_budget(db, topic)
    with db:
        db.execute('BEGIN')
        return _read_budget(db, topic)


def _funding(db, branch, topic, allocation, accounted):
    opening = allocation
    source = 'delegation' if allocation is not None else 'reconstructed'
    top_ups = total = 0
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='funding_entries'").fetchone():
        entries = db.execute(branch + '''
            SELECT topic,kind,amount FROM funding_entries WHERE topic IN branch ORDER BY id''', (topic,))
        for owner, kind, amount in entries:
            if owner != topic or allocation is not None:
                raise ValueError('unexpected funding for a delegated topic')
            if type(amount) is not int or amount < 0:
                raise ValueError('invalid funding amount')
            if kind == 'opening' and opening is None and not top_ups:
                opening = amount
                source = 'entries'
            elif kind == 'top_up' and amount > 0:
                top_ups += 1
                total += amount
            else:
                raise ValueError('invalid funding entry')
    recorded = None if opening is None else opening + total
    if total > accounted or (recorded is not None and accounted != recorded):
        raise ValueError('recorded funding does not reconcile with balances and work')
    return dict(source=source, opening_credits=opening, top_ups=top_ups,
                top_up_credits=total, recorded_credits=recorded)


def _read_budget(db, topic):
    has_links = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='delegations'").fetchone()
    branch = BRANCH if has_links else 'WITH branch(id) AS (VALUES (?)) '
    balances = dict(db.execute(branch + 'SELECT id,credits FROM topics JOIN branch USING(id)', (topic,)))
    if topic not in balances:
        raise ValueError('unknown topic')
    if any(type(amount) is not int or amount < 0 for amount in balances.values()):
        raise ValueError('invalid topic balance')

    reserved = Counter()
    refunds = Counter()
    budgets = {}
    seats = set()
    if has_links:
        links = db.execute(branch + '''
            SELECT d.parent, d.member, d.child, d.budget, d.spent, t.state,
                   seat.kind, seat.source, m.id, m.cost,
                   m.body=(SELECT body FROM proposals WHERE topic=d.child ORDER BY version DESC LIMIT 1)
            FROM delegations d
            LEFT JOIN topics t ON t.id=d.child
            LEFT JOIN members seat ON seat.topic=d.parent AND seat.id=d.member
            LEFT JOIN messages m ON m.topic=d.parent AND m.member=d.member
            WHERE d.child IN branch OR d.parent IN branch''', (topic,))
        for parent, member, child, budget, spent, state, kind, source, message, cost, matches in links:
            if child not in balances or (child == topic and parent in balances):
                raise ValueError('missing or cyclic delegation')
            if kind != 'roundtable' or source != child:
                raise ValueError('invalid delegated seat')
            if child in budgets:
                raise ValueError('duplicate child settlement')
            if type(budget) is not int or budget < 1:
                raise ValueError('invalid delegation budget')
            budgets[child] = budget
            seats.add((parent, member))
            if spent is None:
                if message is not None:
                    raise ValueError('delivery before settlement')
                reserved[parent] += budget
            else:
                if (type(spent) is not int or not 0 <= spent <= budget or balances[child]
                        or state != 'RESOLVED' or cost != spent or matches != 1):
                    raise ValueError('inconsistent child settlement')
                refunds[child] = budget - spent

    posted = Counter()
    work = count = 0
    charges = db.execute(branch + 'SELECT topic,member,cost FROM messages WHERE topic IN branch', (topic,))
    for owner, member, cost in charges:
        if type(cost) is not int or cost < 0:
            raise ValueError('invalid message cost')
        posted[owner] += cost
        if (owner, member) not in seats:
            if not cost:
                raise ValueError('uncharged work message')
            work += cost
            count += 1

    # A settled child has returned its unused balance. A pending one still
    # holds its allocation, including any reservations for its own children.
    for child, budget in budgets.items():
        if balances[child] + posted[child] + reserved[child] + refunds[child] != budget:
            raise ValueError('child budget does not reconcile')
    accounted = balances[topic] + posted[topic] + reserved[topic] + refunds[topic]
    if accounted != sum(balances.values()) + work + refunds[topic]:
        raise ValueError('subtree budget does not reconcile')
    funding = _funding(db, branch, topic, budgets.get(topic), accounted)
    return dict(topic=topic, funding=funding, accounted_credits=accounted, available_credits=balances[topic],
                delegated_available_credits=sum(balances.values()) - balances[topic],
                reserved_credits=reserved[topic], refunded_credits=refunds[topic],
                posted_credits=posted[topic], work_credits=work, work_messages=count,
                unsettled_work_credits=work - posted[topic])
