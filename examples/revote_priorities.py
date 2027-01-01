"""Conditional four-trial check. Reuse the primary expert sources in a read-only ledger snapshot."""
import argparse
from contextlib import closing
from dataclasses import replace
from functools import partial
import json
from pathlib import Path
import sqlite3

from examples import civic_audit as audit, civic_run as run, evidence_run, revote_run as primary
from examples.civic_cases import SEATS, _unique, canonical, digest
from examples.revote_compare import Trial, trials
from examples import revote_design as base
from open_roundtable.core import Kernel


HERE = Path(__file__).resolve().parent
REGISTRATION = HERE / 'revote_priority_registration.json'
PROTOCOL = HERE.parent / 'docs' / 'REVOTE_PRIORITIES.md'
CASES = tuple(case for case in base.CASES if case.name in ('languages', 'swimming'))
EMPHASIS = {
    'reach': 'Give particular weight to how many distinct participants the service reaches overall.',
    'equity': 'Give particular weight to how many distinct priority participants the service reaches.',
}
REMINDER = (' You may also weigh other considerations and choose either option. '
            'This emphasis concerns service goals only. Check facts independently.')
MAX_TRIGGERS = 3


def plan():
    for rep in (1, 2):
        for case in CASES if rep == 1 else CASES[::-1]:
            i = CASES.index(case)
            first = i*2 + rep - 1
            order = base.REVIEWS if (i+rep) % 2 else base.REVIEWS[::-1]
            yield rep, base.Block(case, 'ready'), SEATS[first:]+SEATS[:first], ('first', *order)


def emphasis(case, rep, seat):
    return ('reach', 'equity')[(SEATS.index(seat)+CASES.index(case)+rep-1) % 2]


def messages(block, rep, arm, seat, first, *, note=None):
    if block.case not in CASES or rep not in (1, 2) or block.condition != 'ready':
        raise ValueError('unexpected priority case')
    prompt = base.messages(block, rep, arm, seat, first, note=note)
    data = json.loads(prompt[1]['content'])
    data['service_priority'] = EMPHASIS[emphasis(block.case, rep, seat)]+REMINDER
    prompt[1]['content'] = canonical(data)
    return prompt


def design():
    return dict(parent_design=digest(base.design()), version='conflicting-service-priorities-1',
                trigger=base.TRIGGER, maximum_main_triggers=MAX_TRIGGERS, maximum_calls=72,
                order=[(r, b.name, seats, arms, [emphasis(b.case, r, s) for s in seats])
                       for r, b, seats, arms in plan()], instructions=EMPHASIS, reminder=REMINDER)


STUDY = replace(base.STUDY, design=design, plan=plan, messages=messages)


def registration(parent):
    return dict(parent=digest(parent), design_sha256=digest(design()),
                protocol_sha256_lf=primary.fingerprint(PROTOCOL),
                runner_sha256_lf=primary.fingerprint(Path(__file__)))


def freeze(path, parent):
    record = dict(frozen_utc=run.now(), **registration(parent))
    with path.open('x', encoding='utf8', newline='') as file:
        file.write(json.dumps(record, indent=2)+'\n')
    return record


def registered(parent, path=REGISTRATION):
    record = json.loads(path.read_text(encoding='utf8'), object_pairs_hook=_unique)
    stamp = record['frozen_utc']
    if (record != dict(frozen_utc=stamp, **registration(parent)) or not isinstance(stamp, str)
            or not stamp.endswith('+00:00') or not parent['frozen_utc'] <= stamp <= run.now()):
        raise ValueError('supplement registration differs')
    return record


def qualify(panels):
    """Reject excess work before any provider, including the local model, can be contacted."""
    attempts = [r for p in panels for r in p.rows if r['attempted']]
    external = sum(r['member'] != primary.transport.LOCAL for r in attempts)
    if (len(panels) != 24 or sum(p.trigger['selective'] for p in panels) > MAX_TRIGGERS
            or len(attempts)+72 > 378 or external+60 > 315):
        raise ValueError('primary results do not qualify for extra requests')


def parent_snapshot(folder, parent, kernel):
    rows, _ = primary.replay(folder, parent)
    qualify(trials(rows))
    with (closing(audit.read_only(folder/'ledger.sqlite3')) as ledger,
          closing(audit.read_only(folder/'receipts.sqlite3')) as db):
        local = primary.verify_design(db, parent)
        ledger.backup(kernel.db)
        notes = dict(db.execute('SELECT id,body FROM sources'))
    refs = {}
    for case in CASES:
        key = base.source_id(case)
        body = notes[key]
        base.check_note(case, json.loads(body, object_pairs_hook=_unique))
        (topic,), = kernel.db.execute('SELECT id FROM topics WHERE title=?', ('Calculation / '+key,)).fetchall()
        refs[case] = (topic, body)
    return local, refs, digest(rows)


def initialize(db, local, record, parent_hash):
    run.initialize(db, local, STUDY)
    with db:
        db.execute('CREATE TABLE registration (record TEXT NOT NULL, parent_hash TEXT NOT NULL)')
        db.execute('INSERT INTO registration VALUES (?,?)', (canonical(record), parent_hash))
        db.execute('CREATE TABLE gates (block TEXT PRIMARY KEY, snapshot TEXT, created TEXT, cutoff INTEGER)')


def inspect(db, record, *, parent_hash=None):
    """Validate the saved prefix, including persisted gates and any in-flight reservation."""
    audit._check(db)
    (body, saved_hash), = db.execute('SELECT * FROM registration').fetchall()
    created, = db.execute('SELECT created FROM study').fetchone()
    if (body != canonical(record) or created < record['frozen_utc']
            or (parent_hash is not None and saved_hash != parent_hash)):
        raise ValueError('changed priority registration or primary cohort')
    rows, reserved, expected = audit.prefix_from_db(db, STUDY)
    starts = [r[0] for r in db.execute('SELECT started FROM turns ORDER BY rowid')]
    if len(starts) > 72 or expected != 72 or any(s < created for s in starts):
        raise ValueError('unexpected priority slots')
    gates = {k: (s, t, n) for k, s, t, n in db.execute('SELECT * FROM gates')}
    for i, (rep, block, _, _) in enumerate(plan()):
        title = f'{rep}/{block.name}'
        cutoff = 18*i+6
        if cutoff > len(rows) or (len(starts) == cutoff and title not in gates):
            break
        first = {r['member']: r['answer'] for r in rows[cutoff-6:cutoff] if 'answer' in r}
        body, at, n = gates.pop(title, (None, '', 0))
        if (n != cutoff or body != canonical(primary.snapshot(first)) or max(starts[cutoff-6:cutoff]) > at
                or any(s < at for s in starts[cutoff:cutoff+12])):
            raise ValueError('missing or late priority trigger')
    if gates:
        raise ValueError('unexpected priority gates')
    return rows, reserved


def collect(db, kernel, refs, dispatch=None, *, study=STUDY):
    local = run.read_design(db, STUDY)
    rows = []
    for rep, block, seats, arms in plan():
        title = f'{rep}/{block.name}'
        initial, decision = {}, None
        for arm in arms:
            active = arm == 'first' or decision[arm]
            if active:
                topic, note = primary.open_poll(kernel, 'Priority / '+title+'/'+arm, block.case, refs[block.case])
            answers = {}
            for seat in seats:
                allowed = study.eligible(arm, seat, initial)
                prompt = messages(block, rep, arm, seat, initial, note=note) if allowed else None
                if allowed and (not active or kernel.get(topic)['credits'] < 1):
                    raise ValueError('unfunded priority request')
                slot = run.slot_id(rep, block, arm, seat)
                receipt = run.turn(db, slot, seat, prompt, local, dispatch, study)
                if run.charged(receipt) and (not allowed or not kernel.post(topic, seat, canonical(receipt))):
                    raise ValueError('unfunded priority response')
                if 'answer' in receipt:
                    answers[seat] = receipt['answer']
                rows.append(dict(repeat=rep, issue=block.name, member=seat, arm=arm, **receipt))
            if active:
                state = run.ratify(kernel, topic, block, answers)
                if (len(state['citations']) != 1 or len(state['members']) != 6
                        or state['credits'] + sum(map(run.charged, rows[-6:])) != 6):
                    raise ValueError('priority poll imbalance')
            if arm == 'first':
                initial = answers
                decision = primary.commit_gate(db, title, initial, len(rows), writable=dispatch is not None)
    audit.validate(rows, STUDY)
    return rows


def panels(rows):
    audit.validate(rows, STUDY)
    return [Trial(rep, block, rows[18*i:18*i+18], rows[18*i:18*i+6])
            for i, (rep, block, _, _) in enumerate(plan())]


def execute(folder, source, parent, record, *, live=False, resume=False):
    """Read the primary ledger as input. Only a different new folder may receive writes."""
    path, ledger = folder/'receipts.sqlite3', folder/'ledger.sqlite3'
    if live and (ledger.exists() or (not resume and folder.exists()) or (resume and not path.is_file())):
        raise ValueError('need a fresh trial or a stopped, unfinalized run')
    with closing(Kernel(':memory:')) as kernel:
        local, refs, binding = parent_snapshot(source, parent, kernel)
        dispatch = None
        if live:
            if resume:
                with closing(audit.read_only(path)) as db:
                    if inspect(db, record, parent_hash=binding)[1] is not None:
                        raise ValueError('uncertain dispatch, no replay')
            evidence_run.check_window(primary.transport.DS)
            try:
                active = run.preflight(STUDY.preflight_checks)
            except Exception:
                raise ValueError('priority preflight failed') from None
            if active != local:
                raise ValueError('local model changed')
            if not resume:
                folder.mkdir(parents=True, exist_ok=False)
            dispatch = partial(primary.transport.request, price_checks=2, directory_checks=2,
                               local_format=evidence_run.SCHEMA, inference_timeout=evidence_run.TIMEOUT)
        with (closing(sqlite3.connect(folder/'writer.lock.sqlite3', timeout=0) if live
                      else sqlite3.connect(':memory:')) as lock,
              closing(sqlite3.connect(path) if live else audit.read_only(path)) as db):
            lock.execute('BEGIN IMMEDIATE')
            if live and ledger.exists():
                raise ValueError('completed priority run')
            if live and not resume:
                initialize(db, local, record, binding)
            if run.read_design(db, STUDY) != local or inspect(db, record, parent_hash=binding)[1] is not None:
                raise ValueError('identity changed or uncertain dispatch')
            rows = collect(db, kernel, refs, dispatch)
            if inspect(db, record, parent_hash=binding) != (rows, None):
                raise ValueError('inconsistent priority journal')
            if live:
                with ledger.open('xb'):
                    pass
                with closing(sqlite3.connect(ledger)) as dest:
                    kernel.db.backup(dest)
            with closing(audit.read_only(ledger)) as actual:
                if audit.accounts(actual, include_citations=True) != audit.accounts(kernel.db, include_citations=True):
                    raise ValueError('priority ledger mismatch')
            t0, = db.execute('SELECT created FROM study').fetchone()
            last, = db.execute('SELECT started FROM turns ORDER BY rowid DESC LIMIT 1').fetchone()
            return rows, t0, last


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--freeze', type=Path)
    mode.add_argument('--progress', type=Path)
    mode.add_argument('--authorize-paid-relays-and-direct', action='store_true')
    parser.add_argument('--registration', type=Path, default=REGISTRATION)
    parser.add_argument('--parent-registration', type=Path, default=primary.REGISTRATION)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('folder', type=Path, nargs='?')
    args = parser.parse_args()
    paid = args.authorize_paid_relays_and_direct
    if (paid != bool(args.folder) or paid != bool(args.source) or (args.resume and not paid)):
        parser.error('provide both folders and explicit authorization for live work')
    try:
        parent = primary.read_registration(args.parent_registration, live=paid or bool(args.freeze))
        if args.freeze:
            print(json.dumps(freeze(args.freeze, parent), indent=2))
        elif paid:
            record = registered(parent, args.registration)
            execute(args.folder, args.source, parent, record, live=True, resume=args.resume)
        elif args.progress:
            with closing(audit.read_only(args.progress/'receipts.sqlite3')) as db:
                db.execute('BEGIN')
                rows, reserved = inspect(db, registered(parent, args.registration))
                print(json.dumps(dict(completed=len(rows), reserved=reserved, calls=sum(r['attempted'] for r in rows),
                                      credits=sum(map(run.charged, rows)), last=rows[-1]['status'] if rows else None)))
        else:
            print(json.dumps(design(), indent=2))
    except (KeyError, ValueError, OSError, TypeError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
