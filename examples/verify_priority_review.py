"""Replay deterministic priority searches and reconcile the saved ballots and charges."""
from contextlib import closing
import json
import sqlite3

from examples.auto_consult import encoded
from examples.priority_review import inspect_witness, prepare, proposal, report, search_priorities


def verify(path, *, expected_input=None):
    return verify_with_input(path, expected_input=expected_input)[0]


def verify_with_input(path, *, expected_input=None):
    """Read the verified decision and its original request from a single snapshot."""
    with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or db.execute('PRAGMA foreign_key_check').fetchone():
            raise ValueError('invalid priority ledger integrity')
        try:
            return _replay(db, expected_input)
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError('invalid priority evidence') from exc


def _replay(db, expected_input):
    messages = db.execute('SELECT topic, member, body, cost FROM messages ORDER BY id').fetchall()
    if not messages or messages[0][1] != 'planner':
        raise ValueError('missing planner report')
    root, _, body, _ = messages[0]
    saved = json.loads(body)
    spec = saved['input']
    if expected_input is not None and encoded(spec) != encoded(expected_input):
        raise ValueError('unexpected review input')
    strategy = saved.get('strategy', 'basic')
    rows, rules, plan, explanations = prepare(spec, saved['mode'], saved['review_limit'], strategy)
    if messages[0] != (root, 'planner', encoded(plan), 1):
        raise ValueError('planner evidence differs from the ranked repair')
    route = plan['route']
    links = db.execute('SELECT parent, member, child, budget, spent FROM delegations').fetchall()
    if len(links) != int(route == 'delegated'):
        raise ValueError('unexpected delegation count')
    child = links[0][2] if links else None
    topic = child or root
    members = {(root, 'planner', 'expert', None)}
    votes = set()
    reviewing = route in ('direct', 'delegated')
    search = None
    if reviewing:
        members.update((topic, name, 'expert', None) for name in ('searcher', 'reviewer'))
        initial = [item['start'] for item in plan['schedule']]
        search = search_priorities(rows, rules, initial, plan['review_limit'],
                                   tight_first=strategy in ('tight-first', 'combined'))
        if len(messages) < 3 or messages[1] != (topic, 'searcher', encoded(search), 1):
            raise ValueError('search evidence differs from replay')
    result = proposal(plan, rows, search)
    inspection = inspect_witness(plan, rows, rules, result)
    if reviewing and messages[2] != (topic, 'reviewer', encoded(inspection), 1):
        raise ValueError('hourly review differs from saved evidence')
    complete = result['status'] != 'unknown'
    if complete:
        if reviewing:
            votes.update((topic, name, 1) for name in ('reviewer', 'searcher'))
        else:
            votes.add((root, 'planner', 1))
    proposals = {(topic, 1, encoded(result))}
    state = 'RESOLVED' if complete else 'PAUSED'
    topics = {(root, state, 0 if reviewing else 2)}
    if child:
        if links != [(root, 'panel', child, 2, 2 if complete else None)]:
            raise ValueError('unexpected child funding or settlement')
        members.add((root, 'panel', 'roundtable', child))
        topics.add((child, state, 0))
        if complete:
            proposals.add((root, 1, encoded(result)))
            votes.update((root, name, 1) for name in ('planner', 'panel'))
    if len(messages) != 1 + 2 * reviewing + int(bool(child) and complete):
        raise ValueError('unexpected number of work messages or deliveries')
    if set(db.execute('SELECT topic,id,kind,source FROM members')) != members:
        raise ValueError('unexpected review roster')
    if set(db.execute('SELECT topic,version,body FROM proposals')) != proposals:
        raise ValueError('proposal differs from replay')
    if set(db.execute('SELECT topic,member,agree FROM votes')) != votes or db.execute('SELECT 1 FROM prior_votes').fetchone():
        raise ValueError('unexpected priority ballots')
    if set(db.execute('SELECT id,state,credits FROM topics')) != topics:
        raise ValueError('incorrect review states or balances')
    summary = report(db, root, child, plan, result, explanations)
    if summary['account']['funding']['top_ups']:
        raise ValueError('unexpected funding change during priority review')
    return summary, spec
