"""Replay first votes offline, separating missing reports, numerical checks and preferences."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from examples import civic_run, revote_design as design, revote_report, revote_run
from examples.civic_cases import BUDGET, SEATS, canonical, digest
from open_roundtable.core import Kernel
from open_roundtable.evidence import Comparison, advise


# Fixed predicates for the three public briefs. The router never receives the grading keys.
CLAIMS = {
    'languages': (Comparison('A', '>=', 1320), Comparison('B', '>', 1300), Comparison('B', '>', 'A')),
    'repairs': (Comparison('A', '>=', 1080), Comparison('B', '>', 1080), Comparison('A', '>', 'B')),
    'swimming': (Comparison('A', '>', 1250), Comparison('B', '<', 1050), Comparison('A', '>', 'B')),
}


def checked(case, note):
    design.check_note(case, note)
    values = {k: record['target_count'] for k, record in note['records'].items()}
    return ''.join(c.check(values) for c in CLAIMS[case.name])


def _source(kernel, case):
    note = design.calculate(case)
    design.check_note(case, note)
    body = canonical(note)
    src = kernel.create('Replay calculation / '+note['source'], credits=1)
    kernel.join(src, revote_run.EXPERT, kind='expert')
    kernel.start(src)
    if not kernel.post(src, revote_run.EXPERT, body):
        raise ValueError('calculation unavailable')
    version = kernel.propose(src, body, previous_version=0)
    kernel.vote(src, revote_run.EXPERT, True, version=version)
    return src, body


def _one(kernel, source, repeat, block, rows):
    """The only input records allowed here are the original six first-request positions."""
    if (len(rows) != len(SEATS) or {r['member'] for r in rows} != set(SEATS)
            or any((r['arm'], r['repeat'], r['issue']) != ('first', repeat, block.name) for r in rows)):
        raise ValueError('unexpected first poll')
    case = block.case
    title = f'{repeat}/{block.name}/first'
    topic, note = revote_run.open_poll(kernel, title, case, source)
    ballots = {}
    for r in rows:
        seat = r['member']
        if civic_run.charged(r) and not kernel.post(topic, seat, canonical(r)):
            raise ValueError('unfunded recorded response')
        if r['status'] == 'ok':
            ballots[seat] = r['answer']
    state = civic_run.ratify(kernel, topic, block, ballots)
    visible = {s: tuple('AB') if block.condition == 'ready' else (design.side(case, repeat, s),)
               for s in SEATS}
    calls = sum(r['attempted'] for r in rows)
    credits = sum(map(civic_run.charged, rows))
    counts = {k: record['target_count'] for k, record in note['records'].items()}
    advice = advise(roster=SEATS, claims=CLAIMS[case.name], counts=counts, visible=visible,
                    ballots=ballots, calls_left=BUDGET-calls, credits_left=BUDGET-credits)
    original = design.gate(ballots)
    if (advice['majority'] or ('tie' if len(ballots) == len(SEATS) else 'incomplete')) != original['decision']:
        raise ValueError('decision changed')
    row = dict(issue=case.name, condition=block.condition, repeat=repeat, source=note['source'],
               first_sha256=digest(ballots), original_review=original['selective'],
               original_calls=calls, original_credits=credits, expert_checks=checked(case, note), **advice)
    with kernel.db:
        kernel.db.execute('INSERT INTO evidence_advice VALUES (?, ?, ?, ?)',
                          (topic, row['first_sha256'], row['source'], canonical(row)))
    if state != kernel.get(topic):
        raise ValueError('advice changed the recorded poll')
    return row


def summarize(rows):
    total = Counter({k: 0 for k in ('ready', 'request', 'share', 'await_evidence', 'await_voters',
                                     'budget', 'review', 'settled', 'settled_with_gaps')})
    for r in rows:
        total[r['evidence']] += 1
        total[r['preference']] += 1
        total.update(r['counts'])
        total['settled_with_gaps'] += bool(r['majority'] and r['missing_by_member'])
        total['voters_missing_inputs'] += len(r['missing_by_member'])
        total['original_review'] += int(r['original_review'])
        total['calls_proposed'] += r['calls_proposed']
        total['polls'] += 1
    return dict(total)


def replay(path=None):
    # Verify the public export first. Route only the original first rows, never a later answer.
    panels, _ = revote_report.read_public(revote_report.HERE, revote_run.read_registration())
    with closing(Kernel(':memory:')) as kernel:
        kernel.db.execute('''CREATE TABLE evidence_advice (
            topic TEXT PRIMARY KEY REFERENCES topics(id), first_sha256 TEXT NOT NULL,
            source TEXT NOT NULL, body TEXT NOT NULL)''')
        refs = {c: _source(kernel, c) for c in design.CASES}
        rows = [_one(kernel, refs[t.block.case], t.repeat, t.block, t.polls['first']) for t in panels]
        credits, = kernel.db.execute('SELECT sum(cost) FROM messages').fetchone()
        citations, = kernel.db.execute('SELECT count(*) FROM citations').fetchone()
        if (credits != sum(r['original_credits'] for r in rows)+len(refs)
                or citations != len(rows) or kernel.db.execute('PRAGMA foreign_key_check').fetchall()):
            raise ValueError('replay ledger mismatch')
        if path is not None:
            with Path(path).open('xb'):
                pass
            with closing(sqlite3.connect(path)) as destination:
                kernel.db.backup(destination)
    return dict(study='first-vote-evidence-v1', new_model_calls=0, new_provider_debits=0,
                original_first_calls=sum(r['original_calls'] for r in rows), replay_credits=credits,
                expert_posts=len(refs), citations=citations, polls=rows,
                conditions={k: summarize([r for r in rows if r['condition'] == k]) for k in design.CONDITIONS})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='new directory for an isolated ledger and per-poll advice')
    args = parser.parse_args()
    try:
        if args.out:
            args.out.mkdir(parents=True, exist_ok=False)
        result = replay(args.out/'replay.sqlite3' if args.out else None)
        if args.out:
            (args.out/'advice.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf8', newline='')
        print(json.dumps({k: v for k, v in result.items() if k != 'polls'}, indent=2))
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
