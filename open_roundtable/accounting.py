"""Read a delegation tree without counting delivered work a second time."""
from collections import Counter


def budget_report(db, topic):
    """Reconstruct credit use from one snapshot, including pending children."""
    if db.in_transaction:
        return _read_budget(db, topic)
    with db:
        db.execute('BEGIN')
        return _read_budget(db, topic)


def _read_budget(db, topic):
    has_links = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='delegations'").fetchone()
    branch = 'WITH branch(id) AS (VALUES (?)) '
    if has_links:
        branch = '''WITH RECURSIVE branch(id) AS (
            VALUES (?) UNION SELECT child FROM delegations JOIN branch ON parent=branch.id
        ) '''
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
    return dict(topic=topic, accounted_credits=accounted, available_credits=balances[topic],
                delegated_available_credits=sum(balances.values()) - balances[topic],
                reserved_credits=reserved[topic], refunded_credits=refunds[topic],
                posted_credits=posted[topic], work_credits=work, work_messages=count,
                unsettled_work_credits=work - posted[topic])
