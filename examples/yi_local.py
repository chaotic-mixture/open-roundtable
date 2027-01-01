"""Optional local receiver replacement. Defaults to offline verification and never pulls models."""
import argparse
from contextlib import closing
import csv
from dataclasses import dataclass
from datetime import datetime
from itertools import product
import json
from pathlib import Path
from random import Random
import re
import sqlite3
from time import perf_counter_ns

from examples import yi_benchmark as b
from examples import yi_cases as c
from examples.auto_consult import api as local_api
from open_roundtable.local_model import installed_profile, thinking_options


MODELS = ('qwen3.5:4b', 'qwen3.5:9b')
ARMS = tuple(a for a in c.ARMS if a != 'drop')
ARCHIVE = b.ARCHIVE/'local.csv'
FIELDS = ('model', 'seed', 'regime', 'trace', 'arm', 'prompt_sha256', 'started_utc', 'status',
          'answers', 'input_tokens', 'output_tokens', 'service_ns', 'wall_ns')
USAGE = FIELDS[-4:]
FORMAT = dict(type='object', properties=dict(answers=dict(type='string', pattern='^[TFU]{12}$')),
              required=['answers'], additionalProperties=False)


@dataclass(frozen=True)
class Job:
    seed: int
    regime: str
    trace: int
    arm: str
    prompt: str
    queries: tuple
    gold: str
    decoded: str

    def identity(self, model):
        return dict(model=model, seed=self.seed, regime=self.regime, trace=self.trace, arm=self.arm,
                    prompt_sha256=b.digest(self.prompt))


def prompt(pulses, marks, queries):
    def pair(i):
        return '(' + ','.join('?' if x is None else str(x) for x in (pulses[i], marks[i])) + ')'
    content = [
        'Judge 12 separate timing checks. Each pair is (pulse,mark) in integer ticks.',
        'Write U whenever ANY value on that line is ?. Otherwise write T if true, F if false.',
        'before means pulse < mark. Equal times are false.',
        'near means the absolute difference is at most 2. Exactly 2 is true.',
        'rise means (mark - pulse) in the second pair is strictly greater than in the first pair.',
        'Return JSON with key "answers" and a single string of 12 uppercase letters in line order.'
    ]
    for i, q in enumerate(queries, 1):
        content.append(f'#{i} {q.kind} ' + ' '.join(map(pair, q.indices)))
    return '\n'.join(content)


def jobs(seeds=c.SEEDS, repeats=2):
    fitted, _ = b.profiles()
    configs = [c.Setting('position', 176, True, a) for a in ARMS]
    out = []
    for seed, regime, i in product(seeds, c.REGIMES, range(repeats)):
        trial = c.prepare(c.scene(seed, regime, i), fitted, configs)
        order = configs[:]
        Random(f'yi-002/order/{trial.trace}').shuffle(order)
        for k in order:
            args = trial.records[k].values, trial.marks, trial.queries
            out.append(Job(seed, regime, trial.trace, k.arm, prompt(*args), trial.queries,
                           trial.gold, c.solve(*args)))
    return out


def _payload(model, message, profile):
    return dict(model=model, stream=False, messages=[dict(role='user', content=message)],
                format=FORMAT, options=dict(num_ctx=4096, num_predict=96, temperature=0, seed=1307),
                **thinking_options(profile, 'off'))


def _valid_n(value):
    return type(value) is int and value >= 0


def _parse(reply, model):
    usage = dict.fromkeys(USAGE[:-1])
    if isinstance(reply, dict):
        for field, key in zip(usage, ('prompt_eval_count', 'eval_count', 'total_duration')):
            if _valid_n(reply.get(key)):
                usage[field] = reply[key]
        if (reply.get('model') == model and reply.get('done') is True
                and isinstance(reply.get('message'), dict) and isinstance(reply['message'].get('content'), str)
                and reply.get('done_reason') in (None, 'stop')):
            try:
                data = json.loads(reply['message']['content'], object_pairs_hook=b._unique)
                if (isinstance(data, dict) and set(data) == {'answers'}
                        and re.fullmatch('[TFU]{12}', data['answers'])):
                    return dict(status='ok', answers=data['answers'], **usage)
            except (KeyError, TypeError, ValueError):
                pass
    return dict(status='invalid', answers='', **usage)


def _bind(db, key, record):
    body = json.dumps(record, sort_keys=True)
    with db:
        db.execute('INSERT OR IGNORE INTO bindings VALUES (?, ?)', (key, body))
        if db.execute('SELECT body FROM bindings WHERE id=?', (key,)).fetchone() != (body,):
            raise ValueError('plan or local model metadata changed')


def _stored(db):
    slots = db.execute('SELECT id, body FROM slots ORDER BY id').fetchall()
    if (db.execute('SELECT next FROM progress').fetchall() != [(len(slots),)]
            or any(n != i for i, (n, _) in enumerate(slots))):
        raise ValueError('journal positions changed')
    return [json.loads(s, object_pairs_hook=b._unique) for _, s in slots]


def _reserve(db, slot, identity):
    row = dict(**identity, started_utc=b.now(), status='reserved', answers='', **dict.fromkeys(USAGE))
    with db:
        if db.execute('UPDATE progress SET next=next+1 WHERE next=?', (slot,)).rowcount != 1:
            raise ValueError('journal advanced concurrently')
        db.execute('INSERT INTO slots VALUES (?, ?)', (slot, json.dumps(row)))
    return row


def run(path, pin, batch, *, api=local_api, models=MODELS, verbose=False):
    if models != MODELS or not batch:
        raise ValueError('the two installed receivers and a nonempty batch are required')
    plan = [j.identity(m) for m in models for j in batch]
    if len({(r['model'], r['trace'], r['arm']) for r in plan}) != len(plan):
        raise ValueError('duplicate request')
    with closing(sqlite3.connect(path)) as db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS bindings(id TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS slots(id INTEGER PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS progress(id INTEGER PRIMARY KEY, next INTEGER NOT NULL);
            INSERT OR IGNORE INTO progress VALUES(1, 0);
        ''')
        _bind(db, 'plan', dict(pin=pin, order=b.digest(plan)))
        saved = _stored(db)
        audit(saved, batch, partial=True, since=pin['frozen_utc'])
        profiles = {}
        for model in models:
            profile = profiles[model] = installed_profile(api, model)
            if profile['context'] is not None and profile['context'] < 4096:
                raise ValueError('insufficient model context')
            thinking_options(profile, 'off')
            _bind(db, model, profile)
        for pos, (model, j) in enumerate(product(models, batch)):
            if pos < len(saved):
                continue
            payload = _payload(model, j.prompt, profiles[model])
            if pos % len(batch) == 0:
                _bind(db, model, installed_profile(api, model))
            row = _reserve(db, pos, plan[pos])
            start = perf_counter_ns()
            try:
                reply = api('/api/chat', payload, timeout=120)
            except (OSError, ValueError, TimeoutError):
                row['status'] = 'transport'
            else:
                row.update(_parse(reply, model))
            row['wall_ns'] = perf_counter_ns()-start
            with db:
                db.execute('UPDATE slots SET body=? WHERE id=?', (json.dumps(row), pos))
            if verbose and ((pos+1) % 8 == 0 or row['status'] != 'ok'):
                print(f"{pos+1}/{len(plan)} {model} {row['status']}", flush=True)
            if row['status'] == 'transport':
                raise RuntimeError('uncertain local request. The recorded slot will not be resent.')
            if (pos+1) % len(batch) == 0:
                _bind(db, model, installed_profile(api, model))
        rows = _stored(db)
        audit(rows, batch, since=pin['frozen_utc'])
        return rows


def write(path, rows):
    with path.open('x', encoding='utf8', newline='') as file:
        writer = csv.DictWriter(file, FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def read(path=ARCHIVE):
    with path.open(encoding='utf8', newline='') as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != list(FIELDS):
            raise ValueError('invalid local columns')
        rows = list(reader)
        for r in rows:
            for k in ('seed', 'trace')+USAGE:
                r[k] = int(r[k]) if r[k] != '' else None
        return rows


def _validate(row, identity, since):
    if (set(row) != set(FIELDS) or any(row[k] != v for k, v in identity.items())
            or row['status'] not in ('ok', 'invalid', 'transport', 'reserved')
            or not isinstance(row['started_utc'], str) or not row['started_utc'].endswith('+00:00')
            or row['started_utc'] < since):
        raise ValueError('local request identity or state mismatch')
    datetime.fromisoformat(row['started_utc'])
    if (any(row[k] is not None and not _valid_n(row[k]) for k in USAGE)
            or (row['wall_ns'] is None) != (row['status'] == 'reserved')
            or (row['status'] in ('reserved', 'transport') and any(row[k] is not None for k in USAGE[:-1]))):
        raise ValueError('invalid measured usage')
    if not isinstance(row['answers'], str) or (
            not re.fullmatch('[TFU]{12}', row['answers']) if row['status'] == 'ok' else row['answers'] != ''):
        raise ValueError('invalid local answer')


def audit(rows, batch, *, partial=False, since=''):
    plan = list(product(MODELS, batch))
    if len(rows) > len(plan) or (len(rows) < len(plan) and not partial):
        raise ValueError('incomplete local batch')
    valid = {}
    for row, (model, job) in zip(rows, plan):
        _validate(row, job.identity(model), since)
        if row['status'] == 'ok':
            valid[model, job.trace, job.arm] = row['answers']
    out = []
    for row, (model, job) in zip(rows, plan):
        a = row['answers']
        base = valid.get((model, job.trace, 'base'))
        table = valid.get((model, job.trace, 'table'))
        # A missing partner contributes no paired change. Report its absence separately.
        m = c.measure(job.gold, a or job.gold, job.queries, base or a or job.gold, table or a or job.gold)
        if not a:
            m = dict.fromkeys(m, 0)
        m.update(missing=0 if a else len(job.gold), paired_base=int(bool(a and base)),
                 paired_table=int(bool(a and table)),
                 follows=sum(x == y for x, y in zip(a, job.decoded)),
                 incomplete_inputs=sum(y == 'U' for y in job.decoded),
                 guessed=sum(x != 'U' and y == 'U' for x, y in zip(a, job.decoded)),
                 correct_visible=sum(x == g != 'U' and y != 'U'
                                     for x, y, g in zip(a, job.decoded, job.gold)))
        out.append(dict(**row, **m))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--run-local', type=Path, help='explicit local generation, private SQLite journal')
    group.add_argument('--export', type=Path, help='read a completed local journal offline')
    group.add_argument('--verify', type=Path, nargs='?', const=ARCHIVE, default=ARCHIVE)
    parser.add_argument('--out', type=Path, help='new CSV for --export only')
    args = parser.parse_args()
    if bool(args.export) != bool(args.out):
        parser.error('provide --export and --out together')
    try:
        pin, batch = b.registration(), jobs()
        if args.run_local:
            rows = run(args.run_local, pin, batch, verbose=True)
        elif args.export:
            with closing(sqlite3.connect(args.export.resolve().as_uri()+'?mode=ro', uri=True)) as db:
                plan = [j.identity(m) for m in MODELS for j in batch]
                expected = json.dumps(dict(pin=pin, order=b.digest(plan)), sort_keys=True)
                if db.execute("SELECT body FROM bindings WHERE id='plan'").fetchone() != (expected,):
                    raise ValueError('journal plan changed')
                rows = _stored(db)
        else:
            rows = read(args.verify)
        scores = audit(rows, batch, since=pin['frozen_utc'])
        if args.export:
            write(args.out, rows)
        for model in MODELS:
            subset = [r for r in scores if r['model'] == model]
            print(model, len(subset), 'slots,', sum(r['status']=='ok' for r in subset), 'valid,',
                  sum(r['missing'] for r in subset), 'missing checks,',
                  sum((r['input_tokens'] or 0)+(r['output_tokens'] or 0) for r in subset),
                  'reported tokens')
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, sqlite3.Error, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
