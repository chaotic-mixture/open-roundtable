"""Exhaust five-seat positions on one motion under six SQLite voting layouts."""
import argparse
from contextlib import closing
from itertools import product
import json
from pathlib import Path
import sqlite3

from open_roundtable.core import Kernel
from open_roundtable.decisions import decision_report


MOTION = 'Adopt the synthetic proposal.'
LAYOUTS = {
    'flat': ('A', 'B', 'C', 'D', 'E'),
    'pair': (('A', 'B'), 'C', 'D', 'E'),
    'trio': (('A', 'B', 'C'), 'D', 'E'),
    'quartet': (('A', 'B', 'C', 'D'), 'E'),
    'two_pairs': (('A', 'B'), ('C', 'D'), 'E'),
    'nested': ((('A', 'B'), 'C'), 'D', 'E'),
}


def predicted(layout, bits):
    """Independent arithmetic from the thresholds, without inspecting the tree."""
    a, b, c, d, e = map(int, bits)
    ready, enough = {
        'flat': (True, a + b + c + d + e >= 3),
        'pair': (a and b, c + d + e >= 2),
        'trio': (a + b + c >= 2, d or e),
        'quartet': (a + b + c + d >= 3, e),
        'two_pairs': (a and b and c and d, True),
        'nested': (a and b and c, d or e),
    }[layout]
    if not ready:
        return 'awaiting_settlement'
    return 'accepted' if enough else 'insufficient_support'


def _people(group):
    return group if isinstance(group, str) else ''.join(_people(item) for item in group)


def _local_work(group):
    return sum(isinstance(seat, str) for seat in group)


def _prepare(kernel, topic, group, positions, advisory):
    children = {}
    votes = {}
    for index, seat in enumerate(group):
        if isinstance(seat, str):
            kernel.join(topic, seat, kind='expert')
            votes[seat] = positions[seat]
        else:
            panel = f'panel-{index}'
            if advisory:
                child = kernel.create('Synthetic advisory group', credits=_local_work(seat))
            else:
                child = kernel.delegate(topic, panel, 'Synthetic child', len(_people(seat)))
            children[panel] = _prepare(kernel, child, seat, positions, advisory)
    if advisory:
        for person in _people(group):
            if person not in votes:
                kernel.join(topic, person, kind='expert')
    kernel.start(topic)
    for seat, supports in votes.items():
        body = json.dumps(dict(synthetic=True, supports=supports))
        if not kernel.post(topic, seat, body):
            raise ValueError('missing synthetic position')
    if advisory:
        votes = {person: positions[person] for person in _people(group)}
    version = kernel.propose(topic, MOTION, previous_version=0)
    return topic, version, votes, children


def _vote(kernel, table, advisory):
    topic, version, votes, children = table
    for panel, child in children.items():
        approved = _vote(kernel, child, advisory)
        if advisory:
            note = kernel.observe(topic, child[0], target_version=version, source_version=child[1])
            if note['approved'] != approved:
                raise ValueError('advisory tally differs from child ballot')
        elif approved:
            kernel.settle(child[0])
            votes[panel] = True
    if not advisory and children.keys() - votes.keys():
        return False
    # Dissent is recorded first. Closure can leave later supporters uncast.
    for seat, supports in sorted(votes.items(), key=lambda item: item[1]):
        kernel.vote(topic, seat, supports, version=version)
        if kernel.get(topic)['state'] == 'RESOLVED':
            return True
    return False


def _measure(kernel, report, positions, advisory):
    messages = kernel.db.execute("""SELECT m.member,m.body,m.cost FROM messages m
                  JOIN members s ON s.topic=m.topic AND s.id=m.member WHERE s.kind='expert'""").fetchall()
    if len(messages) != 5 or {(seat, json.loads(body)['supports'], cost) for seat, body, cost in messages} != {
            (seat, bit, 1) for seat, bit in positions.items()}:
        raise ValueError('each participant must post exactly one charged position')
    ballots = kernel.db.execute('SELECT count(*) FROM votes').fetchone()[0]
    work = report['account']['work_credits']
    notes = []
    if advisory:
        topics = kernel.list_topics()
        work = 0
        funded = 0
        for topic in topics:
            item = decision_report(kernel.db, topic['id'])
            work += item['account']['work_credits']
            funded += item['account']['accounted_credits']
            notes.extend(item['advice'])
        sources = {n['source'] for n in notes}
        electorate = {i['id'] for i in kernel.get(report['root']['topic'])['members']}
        expected = {topic['id'] for topic in topics} - {report['root']['topic']}
        if (funded != 5 or sources != expected or len(sources) != len(notes)
                or electorate != set(positions) or any(not n['matches_current_ballot'] for n in notes)):
            raise ValueError('unexpected budget, advisory observations or electorate')
    return dict(work_credits=work, ballots=ballots, observations=len(notes),
                unresolved_observations=sum(not n['approved'] for n in notes))


def trial(layout, bits, database=None, *, advisory=False):
    if layout not in LAYOUTS or len(bits) != 5 or set(bits) - set('01'):
        raise ValueError('choose a layout and five binary positions in order A through E')
    positions = {name: bit == '1' for name, bit in zip('ABCDE', bits, strict=True)}
    if database is not None:
        database.touch(exist_ok=False)
    with closing(Kernel(database if database is not None else ':memory:')) as kernel:
        group = LAYOUTS[layout]
        root = kernel.create('Synthetic ballot experiment', credits=_local_work(group) if advisory else 5)
        table = _prepare(kernel, root, group, positions, advisory)
        _vote(kernel, table, advisory)
        report = decision_report(kernel.db, root)
        report['experiment'] = _measure(kernel, report, positions, advisory)
    status = report['root']['status']
    account = report['account']
    leaves = report['leaf_ballots']
    if (status != predicted('flat' if advisory else layout, bits) or leaves is None or leaves['seats'] != 5
            or leaves['yes'] > bits.count('1') or leaves['no'] > bits.count('0')
            or report['experiment']['work_credits'] != 5
            or (not advisory and any(account[k] != 5 for k in ('work_messages', 'work_credits', 'accounted_credits')))
            or (status == 'accepted' and (leaves['yes'] < 3 or bits.count('1') < 3))):
        raise ValueError(f'ballot experiment mismatch for {layout}/{bits}')
    return report


def enumerate_votes(*, advisory=False):
    results = {}
    for layout in LAYOUTS:
        approvals = set()
        counts = dict(accepted=0, awaiting_settlement=0, insufficient_support=0,
                      flat_pass_blocked=0, flat_pass_short=0, work_credits=0, ballots=0, observations=0,
                      unresolved_observations=0, approved_with_unresolved_advice=0)
        for values in product('01', repeat=5):
            bits = ''.join(values)
            report = trial(layout, bits, advisory=advisory)
            status = report['root']['status']
            if status == 'accepted':
                approvals.add(bits)
            counts[status] += 1
            for key, value in report['experiment'].items():
                counts[key] += value
            if status == 'accepted' and report['experiment']['unresolved_observations']:
                counts['approved_with_unresolved_advice'] += 1
            if bits.count('1') >= 3 and status != 'accepted':
                counts['flat_pass_blocked' if status == 'awaiting_settlement' else 'flat_pass_short'] += 1
        # Each seat has 16 assignments of the other four positions. Count
        # those where switching just this position changes the root outcome.
        counts['pivotal_assignments'] = {}
        for i, seat in enumerate('ABCDE'):
            changes = 0
            for rest in product('01', repeat=4):
                prefix, suffix = ''.join(rest[:i]), ''.join(rest[i:])
                changes += ((prefix + '0' + suffix in approvals) != (prefix + '1' + suffix in approvals))
            counts['pivotal_assignments'][seat] = changes
        results[layout] = counts
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--layout', choices=LAYOUTS)
    parser.add_argument('--positions', help='five binary positions A through E, e.g. 11100')
    parser.add_argument('--db', type=Path, help='new database for a single case')
    parser.add_argument('--advisory', action='store_true', help='keep all five votes at the final table')
    args = parser.parse_args()
    try:
        if args.layout is None and args.positions is None and args.db is None:
            result = enumerate_votes(advisory=args.advisory)
        elif args.layout is not None and args.positions is not None:
            result = trial(args.layout, args.positions, args.db, advisory=args.advisory)
        else:
            parser.error('supply both --layout and --positions for a single case')
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))
