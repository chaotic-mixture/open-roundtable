"""Prospective selective reviews. Offline by default. Never resend an uncertain inference."""
import argparse
from collections import Counter
from contextlib import closing
from dataclasses import replace
from datetime import datetime
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from time import perf_counter_ns

from examples import civic_audit as audit, civic_run as run, evidence_run, transit_debate as transport
from examples.civic_cases import BUDGET, SEATS, _unique, canonical, digest
from examples.revote_design import (
    CASES, N, STUDY, calculate, check_note, design, gate, messages, plan, source_id,
)
from open_roundtable.core import Kernel

HERE = Path(__file__).resolve().parent
PROTOCOL = HERE.parent / 'docs' / 'REVOTE_PROTOCOL.md'
REGISTRATION = HERE / 'revote_registration.json'
EXPERT = 'public-arithmetic'
LIVE_FILES = ('revote_design', 'revote_run', 'revote_compare', 'civic_compare', 'civic_run', 'civic_audit', 'civic_cases',
              'evidence_run', 'arithmetic_advice', 'transit_debate', 'api_discussion', 'cr01b_transport')


def fingerprint(path):
    return sha256(path.read_text(encoding='utf8').encode()).hexdigest()


def registration():
    """Identify a prospective design independently of responses or local credentials."""
    return dict(design_sha256=digest(design()), protocol_sha256_lf=fingerprint(PROTOCOL),
                modules_sha256_lf={name: fingerprint(HERE / (name + '.py')) for name in LIVE_FILES})


def freeze(path):
    record = dict(frozen_utc=run.now(), **registration())
    with path.open('x', encoding='utf8', newline='') as file:
        file.write(json.dumps(record, indent=2) + '\n')
    return record


def read_registration(path=REGISTRATION, *, live=False):
    record = json.loads(path.read_text(encoding='utf8'), object_pairs_hook=_unique)
    expected = registration()
    if (set(record) != {'frozen_utc', *expected}
            or record['design_sha256'] != expected['design_sha256']
            or record['protocol_sha256_lf'] != expected['protocol_sha256_lf']
            or (live and record['modules_sha256_lf'] != expected['modules_sha256_lf'])):
        raise ValueError('design, protocol or live source changed since registration')
    if not isinstance(record['frozen_utc'], str) or not record['frozen_utc'].endswith('+00:00'):
        raise ValueError('invalid registration time')
    datetime.fromisoformat(record['frozen_utc'])
    return record


def initialize(db, local, record):
    if record['frozen_utc'] > run.now():
        raise ValueError('registration must precede the study')
    run.initialize(db, local, STUDY)
    with db:
        db.execute('CREATE TABLE registration (record TEXT NOT NULL)')
        db.execute('INSERT INTO registration VALUES (?)', (canonical(record),))
        db.execute('''CREATE TABLE sources (
            id TEXT PRIMARY KEY, body TEXT NOT NULL, created TEXT NOT NULL, elapsed_ns INTEGER NOT NULL)''')
        db.execute('''CREATE TABLE gates (
            block TEXT PRIMARY KEY, snapshot TEXT NOT NULL, created TEXT NOT NULL, cutoff INTEGER NOT NULL)''')


def verify_design(db, record):
    local = run.read_design(db, STUDY)
    rows = db.execute('SELECT record FROM registration').fetchall()
    if len(rows) != 1 or rows[0][0] != canonical(record):
        raise ValueError('registration mismatch')
    if db.execute('SELECT created FROM study').fetchone()[0] < record['frozen_utc']:
        raise ValueError('registration followed dispatch')
    return local


def source(db, kernel, case, cache, *, writable):
    """One durable computation and one paid kernel post, even across process restarts."""
    identity = source_id(case)
    if identity in cache:
        return cache[identity]
    entry = db.execute('SELECT body,elapsed_ns FROM sources WHERE id=?', (identity,)).fetchone()
    if entry is None:
        if not writable or db.execute('SELECT 1 FROM turns WHERE slot LIKE ?',
                                      ('%/' + case.name + '-%/%',)).fetchone():
            raise ValueError('missing calculation')
        start = perf_counter_ns()
        note = calculate(case)
        elapsed = perf_counter_ns() - start
        body = canonical(note)
        with db:
            db.execute('INSERT INTO sources VALUES (?,?,?,?)', (identity, body, run.now(), elapsed))
    else:
        body, elapsed = entry
        note = json.loads(body, object_pairs_hook=_unique)
    check_note(case, note)
    if canonical(note) != body or type(elapsed) is not int or elapsed < 0:
        raise ValueError('invalid calculation record')
    topic = kernel.create('Calculation / ' + identity, credits=1)
    kernel.join(topic, EXPERT, kind='expert')
    kernel.start(topic)
    if not kernel.post(topic, EXPERT, body):
        raise ValueError('unfunded calculation')
    version = kernel.propose(topic, body, previous_version=0)
    kernel.vote(topic, EXPERT, True, version=version)
    state = kernel.get(topic)
    if state['state'] != 'RESOLVED' or state['credits'] != 0 or version != 1:
        raise ValueError('unresolved calculation')
    cache[identity] = (topic, body)
    return cache[identity]


def open_poll(kernel, title, case, ref):
    """Read the exact version back before projecting its visible fields into any prompt."""
    topic = kernel.create(title, credits=N)
    for member in SEATS:
        kernel.join(topic, member, kind='model')
    kernel.start(topic)
    source_topic, expected = ref
    if kernel.cite(topic, source_topic) != 1:
        raise ValueError('changed calculation version')
    links = kernel.get(topic)['citations']
    if (len(links) != 1 or links[0]['source'] != source_topic or links[0]['body'] != expected
            or links[0]['version'] != 1):
        raise ValueError('citation mismatch')
    note = json.loads(links[0]['body'], object_pairs_hook=_unique)
    check_note(case, note)
    return topic, note


def snapshot(first):
    return dict(first_sha256=digest(first), **gate(first))


def commit_gate(db, title, first, cutoff, *, writable):
    """Seal the first choices and both decisions before either branch can reserve a slot."""
    expected = snapshot(first)
    body = canonical(expected)
    saved = db.execute('SELECT snapshot,cutoff FROM gates WHERE block=?', (title,)).fetchone()
    if saved is None:
        if not writable or db.execute('SELECT count(*) FROM turns').fetchone()[0] != cutoff:
            raise ValueError('gate absent before review')
        with db:
            db.execute('INSERT INTO gates VALUES (?,?,?,?)', (title, body, run.now(), cutoff))
        print(title, 'decision', expected['decision'], 'selective', expected['selective'], flush=True)
    elif tuple(saved) != (body, cutoff):
        raise ValueError('changed trigger decision')
    return expected


def collect(db, kernel, record, dispatch=None, *, study=STUDY):
    local = verify_design(db, record)
    rows, cache = [], {}
    writable = dispatch is not None
    old = [s[0] for s in db.execute('SELECT slot FROM turns ORDER BY rowid')]
    expected = [run.slot_id(r, b, arm, name) for r, b, seats, arms in plan() for arm in arms for name in seats]
    if old != expected[:len(old)]:
        raise ValueError('unexpected receipt sequence')
    for repeat, block, seats, arms in plan():
        ref = source(db, kernel, block.case, cache, writable=writable)
        title = f'{repeat}/{block.name}'
        first, decision = {}, None
        for arm in arms:
            active = arm == 'first' or decision[arm]
            if active:
                topic, note = open_poll(kernel, title + '/' + arm, block.case, ref)
            answers, spent = {}, 0
            for name in seats:
                eligible = active and (arm == 'first' or name in first)
                prompt = messages(block, repeat, arm, name, first, note=note) if eligible else None
                if eligible and (spent >= BUDGET // 2 or kernel.get(topic)['credits'] < 1):
                    raise ValueError('poll budget exhausted')
                slot = run.slot_id(repeat, block, arm, name)
                receipt = run.turn(db, slot, name, prompt, local, dispatch, study)
                if run.charged(receipt):
                    if not eligible or not kernel.post(topic, name, canonical(receipt)):
                        raise ValueError('unfunded reply')
                    spent += 1
                if 'answer' in receipt:
                    answers[name] = receipt['answer']
                rows.append(dict(repeat=repeat, issue=block.name, arm=arm, member=name, **receipt))
            if active:
                state = run.ratify(kernel, topic, block, answers)
                if (N - state['credits'] != spent or {m['id'] for m in state['members']} != set(SEATS)
                        or len(state['citations']) != 1):
                    raise ValueError('policy poll imbalance')
            if arm == 'first':
                first = answers
                decision = commit_gate(db, title, first, len(rows), writable=writable)
    audit.validate(rows, STUDY)
    total = kernel.db.execute('SELECT sum(cost) FROM messages').fetchone()[0]
    if total != sum(map(run.charged, rows)) + len(CASES):
        raise ValueError('study imbalance')
    return rows


def records(db, rows, *, partial=False):
    """Verify that a saved prefix never got ahead of its source or trigger."""
    saved = list(db.execute('SELECT slot,started,receipt FROM turns ORDER BY rowid'))
    sources = {key: (body, created, elapsed) for key, body, created, elapsed in db.execute('SELECT * FROM sources')}
    gates = {title: (body, created, cutoff) for title, body, created, cutoff in db.execute('SELECT * FROM gates')}
    dangling = int(partial and bool(saved) and saved[-1][2] is None)
    if len(saved) != len(rows) + dangling or any(t[2] is None for t in saved[:len(rows)]):
        raise ValueError('missing or unfinished receipt')
    started, = db.execute('SELECT created FROM study').fetchone()
    if any(t[1] < started for t in saved):
        raise ValueError('receipt predates the study')
    timing, used, decisions = {}, set(), set()
    for j, (repeat, block, seats, arms) in enumerate(plan()):
        start = N*len(arms)*j
        idx = start + N
        key = source_id(block.case)
        if start > len(saved) or (start == len(saved) and key not in sources):
            break
        if key not in sources:
            raise ValueError('missing calculation')
        used.add(key)
        source_body, published, elapsed = sources[key]
        check_note(block.case, json.loads(source_body, object_pairs_hook=_unique))
        if type(elapsed) is not int or elapsed < 0 or published < started:
            raise ValueError('invalid calculation record')
        if any(t[1] < published for t in saved[start:idx]):
            raise ValueError('late calculation')
        timing[block.case.name] = elapsed
        title = f'{repeat}/{block.name}'
        if idx > len(rows) or (idx == len(saved) and title not in gates):
            break
        if title not in gates:
            raise ValueError('missing trigger')
        decisions.add(title)
        body, created, cutoff = gates[title]
        first = {r['member']: r['answer'] for r in rows[start:idx] if 'answer' in r}
        if (cutoff != idx or body != canonical(snapshot(first))
                or any(t[1] > created for t in saved[start:idx])
                or any(t[1] < created for t in saved[idx:start+N*len(arms)])):
            raise ValueError('late or changed trigger')
    if used != set(sources) or decisions != set(gates):
        raise ValueError('unexpected sources or decisions')
    if not partial and len(rows) != design()['maximum_model_calls']:
        raise ValueError('incomplete study')
    return timing


def replay(folder, record):
    """Reconstruct charged work, every request, citation and decision without provider access."""
    with (closing(audit.read_only(folder/'receipts.sqlite3')) as db,
          closing(audit.read_only(folder/'ledger.sqlite3')) as actual,
          closing(Kernel(':memory:')) as expected):
        audit._check(db)
        rows = collect(db, expected, record)
        timing = records(db, rows)
        if audit.accounts(actual, include_citations=True) != audit.accounts(expected.db, include_citations=True):
            raise ValueError('ledger differs from reconstructed polls')
    return rows, timing


def progress(folder, record):
    with closing(audit.read_only(folder/'receipts.sqlite3')) as db:
        db.execute('BEGIN')
        audit._check(db)
        verify_design(db, record)
        notes = {k: json.loads(body, object_pairs_hook=_unique) for k, body in db.execute('SELECT id,body FROM sources')}
        gates = [json.loads(g[0]) for g in db.execute('SELECT snapshot FROM gates')]

        def recorded(block, repeat, arm, name, first):
            key = source_id(block.case)
            if key not in notes:
                raise ValueError('missing calculation')
            return messages(block, repeat, arm, name, first, note=notes[key])

        rows, reserved, expected = audit.prefix_from_db(db, replace(STUDY, messages=recorded))
        records(db, rows, partial=True)
    return dict(recorded=len(rows), maximum_slots=expected, gates=len(gates),
                triggered=sum(item['selective'] for item in gates), sources=len(notes),
                statuses=dict(Counter(r['status'] for r in rows)), reserved=reserved,
                calls=sum(r['attempted'] for r in rows), credits=sum(map(run.charged, rows)),
                tokens=sum(r.get('input', 0)+r.get('output', 0) for r in rows),
                ms=sum(r['ms'] for r in rows),
                last=rows[-1]['status'] if rows else None)


def live(folder, resume, record):
    receipts, ledger = folder/'receipts.sqlite3', folder/'ledger.sqlite3'
    if resume:
        if not receipts.is_file() or ledger.exists():
            raise ValueError('expected a stopped run without a final ledger')
    elif folder.exists():
        raise ValueError('use a fresh folder')
    if resume and progress(folder, record)['reserved'] is not None:
        raise ValueError('uncertain dispatch, no replay')
    evidence_run.check_window(transport.DS)
    try:
        local = run.preflight(STUDY.preflight_checks)
    except transport.Stop as exc:
        code = str(exc) if run.known_error(str(exc)) else 'blocked'
        raise ValueError('preflight failed ' + code) from None
    except Exception:
        raise ValueError('route or model preflight failed') from None
    if not resume:
        folder.mkdir(parents=True, exist_ok=False)
    dispatch = partial(transport.request, price_checks=2, directory_checks=2,
                       local_format=evidence_run.SCHEMA, inference_timeout=evidence_run.TIMEOUT)
    with (closing(sqlite3.connect(folder/'writer.lock.sqlite3', timeout=0)) as lock,
          closing(sqlite3.connect(receipts)) as db, closing(Kernel(':memory:')) as kernel):
        lock.execute('BEGIN IMMEDIATE')
        if ledger.exists():
            raise ValueError('completed run')
        if not resume:
            initialize(db, local, record)
        if verify_design(db, record) != local:
            raise ValueError('local model changed')
        rows = collect(db, kernel, record, dispatch)
        records(db, rows)
        with ledger.open('xb'):
            pass
        with closing(sqlite3.connect(ledger)) as target:
            kernel.db.backup(target)
    replay(folder, record)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path, nargs='?')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--freeze', type=Path, help='save the pre-dispatch protocol and code fingerprints')
    mode.add_argument('--progress', type=Path, help='inspect a stopped or running journal offline')
    mode.add_argument('--authorize-paid-relays-and-direct', action='store_true')
    p.add_argument('--registration', type=Path, default=REGISTRATION)
    p.add_argument('--resume', action='store_true')
    args = p.parse_args()
    paid = args.authorize_paid_relays_and_direct
    if paid != bool(args.folder) or (args.resume and not paid):
        p.error('a live folder and explicit paid authorization must be supplied together')
    try:
        if paid:
            live(args.folder, args.resume, read_registration(args.registration, live=True))
        elif args.freeze:
            print(json.dumps(freeze(args.freeze), indent=2))
        elif args.progress:
            print(json.dumps(progress(args.progress, read_registration(args.registration)), indent=2))
        else:
            print(json.dumps(design(), indent=2))
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError) as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
