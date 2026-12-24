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
        links = db.execute(branch + '''SELECT parent,member,child,budget,spent
            FROM delegations WHERE child IN branch OR parent IN branch''', (topic,))
        for parent, member, child, budget, spent in links:
            if child not in balances or (child == topic and parent in balances):
                raise ValueError('missing or cyclic delegation')
            if type(budget) is not int or budget < 1:
                raise ValueError('invalid delegation budget')
            budgets[child] = budget
            seats.add((parent, member))
            delivery = db.execute('''SELECT cost, body=(SELECT body FROM proposals
                WHERE topic=? ORDER BY version DESC LIMIT 1) FROM messages
                WHERE topic=? AND member=?''', (child, parent, member)).fetchall()
            if spent is None:
                if delivery:
                    raise ValueError('delivery before settlement')
                reserved[parent] += budget
            else:
                state = db.execute('SELECT state FROM topics WHERE id=?', (child,)).fetchone()[0]
                if (type(spent) is not int or not 0 <= spent <= budget or balances[child]
                        or state != 'RESOLVED' or [tuple(row) for row in delivery] != [(spent, 1)]):
                    raise ValueError('inconsistent child settlement')
                refunds[child] = budget - spent

    posted = Counter()
    work = count = 0
    for owner, member, cost in db.execute(branch + '''SELECT topic,member,cost FROM messages
                                                        WHERE topic IN branch''', (topic,)):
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
