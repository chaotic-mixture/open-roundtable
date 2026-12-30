"""Paid, bounded Phase 3 comparison. The default command only prints the plan."""
import argparse
from contextlib import closing
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from functools import partial
import json
from pathlib import Path
import re
import sqlite3
import time
from typing import Callable

from examples.civic_cases import (
    ARMS, BUDGET, ISSUES, LIMIT, MAJORITY, REPEATS, SEATS, RULE,
    canonical, digest, messages, parse, plan, truth,
)
from examples import transit_debate as transport
from open_roundtable.core import Kernel

ERROR_CODES = frozenset(('unfinished', 'model_mismatch', 'unexpected_message', 'transport_error',
                         'local_model_changed', 'price_unconfirmed', 'directory_unavailable',
                         'not_listed', 'oversized_reply', 'route_disabled', 'policy_mismatch',
                         'route_mismatch', 'unavailable', 'blocked'))


def known_error(code):
    return code in ERROR_CODES or bool(re.fullmatch(r'http_\d{3}(_(unknown|denied|\d{4}))?', code))


def design():
    return dict(issues=[asdict(i) for i in ISSUES], keys=[truth(i) for i in ISSUES],
                seats=SEATS, rule=RULE, budget=BUDGET, limit=LIMIT, majority=MAJORITY,
                order=[(rep, issue.name, seats, order) for rep, issue, seats, order in plan()],
                repeats=REPEATS, arms=ARMS, version=1)


@dataclass(frozen=True)
class Study:
    """Variations share seats, ceilings, ratification and the no-retry journal."""
    design: Callable = design
    plan: Callable = plan
    messages: Callable = messages
    parse: Callable = parse
    independent: tuple = ('first',)
    reasons: tuple = ()
    preflight_checks: int = 1
    before_reservation: Callable | None = None

    def eligible(self, arm, name, first):
        return arm in self.independent or (name in first and len(first) >= 2)


ORIGINAL = Study()


def majority(answers):
    counts = {v: sum(a['vote'] == v for a in answers.values()) for v in 'AB'}
    winner = next((v for v in counts if counts[v] >= MAJORITY), None)
    return winner or ('tie' if len(answers) == len(SEATS) else 'incomplete')


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def preflight(checks=1):
    local = transport.installed_profile(transport.api, transport.LOCAL)
    cfg = transport._read()
    if cfg['policy'] != transport.POLICY:
        raise ValueError('configuration mismatch')
    host, keys = transport.relay_settings(cfg)
    for name in SEATS:
        if name in transport.RELAY:
            key = transport.relay_key(keys, name)
            transport.check_listing(key, name, checks, host=host)
    ds = cfg['providers']['deepseek']
    if not ds['api_key']:
        raise ValueError('missing direct authorization')
    transport.check_flash_price(ds, checks)
    return local['digest']


def initialize(db, model_digest, study=ORIGINAL):
    with db:
        db.execute('CREATE TABLE study (protocol TEXT, local_digest TEXT, created TEXT)')
        db.execute('INSERT INTO study VALUES (?,?,?)', (canonical(study.design()), model_digest, now()))
        db.execute('''CREATE TABLE turns (
            slot TEXT PRIMARY KEY, request_hash TEXT NOT NULL, started TEXT NOT NULL, receipt TEXT)''')
    return model_digest


def read_design(db, study=ORIGINAL):
    (protocol, local, _), = db.execute('SELECT * FROM study').fetchall()
    if protocol != canonical(study.design()):
        raise ValueError('protocol mismatch')
    return local


def slot_id(rep, issue, arm, name):
    return f'{rep}/{issue.name}/{arm}/{name}'


def measure(name, prompt, local_digest, dispatch, study=ORIGINAL):
    row = dict(attempted=False)
    start = time.monotonic()
    try:
        raw = dispatch(name, prompt, row, limit=LIMIT, local_digest=local_digest)
        row['status'] = 'invalid'
        row['answer'] = study.parse(raw)
        row['status'] = 'ok'
    except transport.Stop as exc:
        code = str(exc)
        row['status'] = code if known_error(code) else 'blocked'
    except Exception:
        row.setdefault('status', 'unavailable')
    row['ms'] = round(1000 * (time.monotonic() - start))
    return row


def charged(row):
    return int('input' in row or 'output' in row or 'answer' in row)


def verify_row(row, study=ORIGINAL):
    if not {'ms', 'status', 'attempted'} <= row.keys() or type(row['status']) is not str:
        raise ValueError('missing receipt fields')
    if row['status'] == 'skipped':
        if row != dict(status='skipped', attempted=False, ms=0):
            raise ValueError('unexpected work')
        return
    if row['status'] not in ('ok', 'invalid') and not known_error(row['status']):
        raise ValueError('unknown receipt status')
    if (type(row['attempted']) is not bool or (not row['attempted'] and charged(row))
            or (row['status'] in ('ok', 'invalid', 'unfinished') and not row['attempted'])
            or (row['status'] == 'ok') != ('answer' in row)
            or ('answer' in row and parse(canonical(row['answer'])) != row['answer'])):
        raise ValueError('invalid receipt')
    if study.reasons and 'answer' in row and row['answer']['reason'] not in study.reasons:
        raise ValueError('unknown priority')
    for k in ('ms', 'input', 'output', 'total', 'cached'):
        if k in row and (type(row[k]) is not int or row[k] < 0):
            raise ValueError('bad usage')
    if 'total' in row and (not {'input', 'output'} <= row.keys()
                           or row['total'] != row['input'] + row['output']):
        raise ValueError('token mismatch')
    if 'cached' in row and row['cached'] > row.get('input', -1):
        raise ValueError('cache mismatch')


def turn(db, slot, name, prompt, local_digest, dispatch, study=ORIGINAL):
    key = digest([name, prompt, LIMIT])
    saved = db.execute('SELECT request_hash,receipt FROM turns WHERE slot=?', (slot,)).fetchone()
    if saved:
        if saved[0] != key or saved[1] is None:
            raise ValueError(f'changed prompt or uncertain dispatch at {slot}, no replay')
        row = json.loads(saved[1])
        verify_row(row, study)
        if (prompt is None) != (row['status'] == 'skipped'):
            raise ValueError('skip mismatch')
        return row
    if dispatch is None:
        raise ValueError(f'missing receipt for {slot}')
    if prompt is not None and study.before_reservation is not None:
        study.before_reservation(name)
    # Commit separately. A crash while a provider processes the call must not buy a duplicate.
    with db:
        db.execute('INSERT INTO turns VALUES (?,?,?,NULL)', (slot, key, now()))
    if prompt is None:
        row = dict(status='skipped', attempted=False, ms=0)
    else:
        row = measure(name, prompt, local_digest, dispatch, study)
    with db:
        db.execute('UPDATE turns SET receipt=? WHERE slot=?', (canonical(row), slot))
    print(slot, row['status'], flush=True)
    verify_row(row, study)
    if (row['status'] not in ('ok', 'skipped', 'invalid', 'unfinished', 'unexpected_message')
            or ('answer' in row and not {'input', 'output'} <= row.keys())):
        raise ValueError(f'inspect {slot} before continuing, no automatic retry')
    return row


def ratify(kernel, topic, issue, answers):
    decision = majority(answers)
    if decision in ('A', 'B'):
        text = issue.options['AB'.index(decision)]
        version = kernel.propose(topic, text, previous_version=0)
        for name in sorted(answers, key=lambda s: answers[s]['vote'] == decision):
            kernel.vote(topic, name, answers[name]['vote'] == decision, version=version)
            if kernel.get(topic)['state'] == 'RESOLVED':
                break
    state = kernel.get(topic)
    if (state['state'] == 'RESOLVED') != (decision in ('A', 'B')):
        raise ValueError('kernel disagrees with independent majority')
    return state


def collect(db, kernel, dispatch=None, study=ORIGINAL):
    """Rebuild the physical phase accounts from the committed journal on resume or replay."""
    local = read_design(db, study)
    rows = []
    for rep, issue, seats, arms in study.plan():
        first = {}
        for arm in arms:
            title = f'{rep}/{issue.name}/{arm}'
            topic = kernel.create(title, credits=len(SEATS))
            for name in SEATS:
                kernel.join(topic, name, kind='model')
            kernel.start(topic)
            answers = {}
            spent = 0
            for name in seats:
                slot = slot_id(rep, issue, arm, name)
                eligible = study.eligible(arm, name, first)
                msg = study.messages(issue, rep, arm, name, first) if eligible else None
                if kernel.get(topic)['credits'] < 1 or spent >= BUDGET // 2:
                    raise ValueError('turn budget exhausted')
                row = turn(db, slot, name, msg, local, dispatch, study)
                if charged(row):
                    if not kernel.post(topic, name, canonical(row)):
                        raise ValueError('unfunded turn')
                    spent += 1
                if 'answer' in row:
                    answers[name] = row['answer']
                rows.append(dict(repeat=rep, issue=issue.name, arm=arm, member=name, **row))
            state = ratify(kernel, topic, issue, answers)
            if len(SEATS) - state['credits'] != spent:
                raise ValueError('phase imbalance')
            if arm == 'first':
                first = answers
    if db.execute('SELECT count(*) FROM turns').fetchone()[0] != len(rows):
        raise ValueError('unexpected slot')
    return rows


def live(folder, resume, study=ORIGINAL, dispatch=None):
    if not resume:
        folder.mkdir(parents=True, exist_ok=False)
    elif not (folder / 'receipts.sqlite3').is_file():
        raise ValueError('no saved journal')
    try:
        local = preflight(study.preflight_checks)
    except transport.Stop as exc:
        status = str(exc) if known_error(str(exc)) else 'blocked'
        raise ValueError('route preflight failed ' + status) from None
    except Exception:
        raise ValueError('route or local model preflight failed') from None
    with closing(sqlite3.connect(folder / 'receipts.sqlite3')) as db:
        pinned = read_design(db, study) if resume else initialize(db, local, study)
        if pinned != local:
            raise ValueError('local model changed')
        with closing(Kernel(':memory:')) as kernel:
            collect(db, kernel, dispatch or partial(transport.request, price_checks=2), study)
            ledger_path = folder / 'ledger.sqlite3'
            with ledger_path.open('xb'):
                pass
            with closing(sqlite3.connect(ledger_path)) as target:
                kernel.db.backup(target)


def main(study=ORIGINAL, *, dispatch=None, probe=None, description=__doc__):
    p = argparse.ArgumentParser(description=description)
    p.add_argument('folder', type=Path, nargs='?')
    p.add_argument('--resume', action='store_true', help='inspect the existing run first, never resend a slot')
    p.add_argument('--authorize-paid-relays-and-direct', action='store_true',
                   help='enable the four paid relay seats despite disabled/free-only defaults, plus off-peak Flash')
    if probe is not None:
        p.add_argument('--probe', action='store_true', help='one separate format check per seat only')
    args = p.parse_args()
    if probe is not None and args.probe:
        study = probe
    if not args.authorize_paid_relays_and_direct:
        if args.folder or args.resume:
            p.error('live mode requires explicit paid authorization')
        print(json.dumps(study.design(), indent=2))
        return
    if args.folder is None or (args.folder / 'ledger.sqlite3').exists():
        p.error('choose an output folder with no completed ledger')
    try:
        live(args.folder, args.resume, study, dispatch)
    except ValueError as exc:
        p.error(str(exc))


if __name__ == '__main__':
    main()
