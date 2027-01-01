"""Paired local prompts. Reuse the Yi journal schema without changing the registered pilot."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from itertools import product
import json
from random import Random
import re
import sqlite3
from time import perf_counter_ns

from examples import yi_benchmark as b, yi_cases as c, yi_framing as f, yi_local as l
from examples.yi_local import MODELS, read
from open_roundtable.local_model import installed_profile


@dataclass(frozen=True)
class Question:
    seed: int
    regime: str
    trace: int
    arm: str
    layout: str
    indices: tuple
    prompt: str
    schema: dict
    expected: str
    kinds: tuple

    def identity(self, model):
        slot = self.arm+'/'+self.layout
        if self.layout == 'single':
            slot += f'/{self.indices[0]+1}'
        return dict(model=model, seed=self.seed, regime=self.regime, trace=self.trace, arm=slot,
                    prompt_sha256=b.digest([self.prompt, self.schema]))


def _keyed(original, indices):
    labels = [f'q{i+1:02d}' for i in indices]
    spec = dict(type='object', additionalProperties=False, required=labels,
                properties={label: dict(type='string', enum=list('TFU')) for label in labels})
    lines = original.splitlines()
    if len(indices) == 1:
        lines[0] = lines[0].replace('12 separate timing checks', 'one timing check')
    instruction = 'Return JSON. Use the key for each line number and a single letter T, F or U per key. '
    instruction += 'Required keys are '+', '.join(labels)+'.'
    return '\n'.join(lines[:5]+[instruction]+[lines[6+i] for i in indices]), spec


def jobs(seeds=f.SEEDS):
    batch = []
    for seed, regime in product(seeds, c.REGIMES):
        world = f.scene(seed, regime, 0)
        full, _, _ = f.stream('table13', world.pulses, None, world.trace, 176)
        if full != world.pulses:
            raise ValueError('need an exact record for this control')
        delivered = {'none': (None,)*c.SIZE, 'table13': full}
        qs = c.questions(world)
        gold = c.oracle(world, qs)
        group = []
        for arm, values in delivered.items():
            expected = gold if arm == 'table13' else 'U'*len(qs)
            original = l.prompt(values, world.marks, qs)
            for layout in ('packed', 'keyed', 'single'):
                for idx in range(12 if layout == 'single' else 1):
                    indices = (idx,) if layout == 'single' else tuple(range(12))
                    text, schema = ((original, l.FORMAT) if layout == 'packed'
                                    else _keyed(original, indices))
                    group.append(Question(seed, regime, world.trace, arm, layout, indices, text, schema,
                                          ''.join(expected[i] for i in indices),
                                          tuple(qs[i].kind for i in indices)))
        Random(f'yi-003/questions/{world.trace}').shuffle(group)
        batch.extend(group)
    return batch


def extract(job, raw):
    if not isinstance(raw, str):
        raise ValueError('invalid content')
    obj = json.loads(raw, object_pairs_hook=b._unique)
    keys = job.schema['required']
    if (not isinstance(obj, dict) or set(obj) != set(keys)
            or any(type(v) is not str for v in obj.values())
            or (job.layout != 'packed' and any(v not in ('T', 'F', 'U') for v in obj.values()))):
        raise ValueError('wrong answer shape')
    result = ''.join(obj[k] for k in keys)
    if not re.fullmatch('[TFU]+', result) or len(result) != len(job.indices):
        raise ValueError('wrong answer length or alphabet')
    return result


def _plan(batch, pin):
    return dict(pin=pin, order=b.digest([j.identity(m) for m in MODELS for j in batch]))


def audit(rows, batch, *, since='', partial=False):
    plan = list(product(MODELS, batch))
    if len(rows) > len(plan) or (len(rows) < len(plan) and not partial):
        raise ValueError('missing or extra scheduled requests')
    out = []
    for row, (model, job) in zip(rows, plan):
        identity = job.identity(model)
        if (set(row) != set(l.FIELDS) or any(row[k] != v for k, v in identity.items())
                or row['status'] not in ('ok', 'invalid', 'transport', 'reserved')
                or not isinstance(row['started_utc'], str) or not row['started_utc'].endswith('+00:00')
                or row['started_utc'] < since):
            raise ValueError('request identity or status mismatch')
        datetime.fromisoformat(row['started_utc'])
        if (any(row[k] is not None and not l._valid_n(row[k]) for k in l.USAGE)
                or (row['wall_ns'] is None) != (row['status'] == 'reserved')
                or (row['status'] in ('reserved', 'transport')
                    and any(row[k] is not None for k in l.USAGE[:-1]))):
            raise ValueError('invalid usage record')
        valid = row.get('status') == 'ok'
        a = row.get('answers')
        if not isinstance(a, str) or len(a) != (len(job.indices) if valid else 0) or set(a)-set('TFU'):
            raise ValueError('invalid response')
        supported = sum(g != 'U' for g in job.expected)
        correct = wrong = abstain = justified = unsupported = 0
        for x, g in zip(a, job.expected):
            if g == 'U':
                justified += x == 'U'
                unsupported += x != 'U'
            elif x == g:
                correct += 1
            elif x == 'U':
                abstain += 1
            else:
                wrong += 1
        out.append(dict(**row, evidence=job.arm, layout=job.layout,
                        supported=supported, unknown=len(job.indices)-supported,
                        answered=len(a), missing=len(job.indices)-len(a), correct=correct,
                        wrong=wrong, abstain=abstain, justified=justified, unsupported=unsupported,
                        rise_correct=sum(x == g != 'U' and k == 'rise'
                                         for x, g, k in zip(a, job.expected, job.kinds))))
    return out


def _reference(path):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        return {m: json.loads(db.execute('SELECT body FROM bindings WHERE id=?', (m,)).fetchone()[0])['digest']
                for m in MODELS}


def _answer(reply, model, job):
    result = l._parse(reply, model)
    result.update(status='invalid', answers='')
    if (isinstance(reply, dict) and reply.get('model') == model and reply.get('done') is True
            and reply.get('done_reason') in (None, 'stop')):
        try:
            result.update(status='ok', answers=extract(job, reply['message']['content']))
        except (KeyError, ValueError, TypeError):
            pass
    return result


def run(path, pin, batch, *, api=l.local_api, reference=None, verbose=False):
    if not batch or len({b.digest(j.identity(MODELS[0])) for j in batch}) != len(batch):
        raise ValueError('invalid batch')
    expected = _reference(reference) if reference else None
    with closing(sqlite3.connect(path)) as db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS bindings(id TEXT PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS slots(id INTEGER PRIMARY KEY, body TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS progress(id INTEGER PRIMARY KEY, next INTEGER NOT NULL);
            INSERT OR IGNORE INTO progress VALUES(1, 0);
        ''')
        l._bind(db, 'plan', _plan(batch, pin))
        saved = l._stored(db)
        audit(saved, batch, partial=True, since=pin['frozen_utc'])
        profiles = {m: installed_profile(api, m) for m in MODELS}
        for m, profile in profiles.items():
            if (expected and expected[m] != profile['digest']) or (profile['context'] or 4096) < 4096:
                raise ValueError('local reference model changed or context too small')
            l._bind(db, m, profile)
        for pos, (model, job) in enumerate(product(MODELS, batch)):
            if pos < len(saved):
                continue
            if pos % len(batch) == 0:
                l._bind(db, model, installed_profile(api, model))
            payload = l._payload(model, job.prompt, profiles[model])
            payload['format'] = job.schema
            payload['options']['num_predict'] = 192
            row = l._reserve(db, pos, job.identity(model))
            start = perf_counter_ns()
            try:
                reply = api('/api/chat', payload, timeout=120)
            except (OSError, ValueError, TimeoutError):
                row['status'] = 'transport'
            else:
                row.update(_answer(reply, model, job))
            row['wall_ns'] = perf_counter_ns()-start
            with db:
                db.execute('UPDATE slots SET body=? WHERE id=?', (json.dumps(row), pos))
            if verbose and ((pos+1) % 16 == 0 or row['status'] != 'ok'):
                print(f"{pos+1}/{len(MODELS)*len(batch)} {model} {row['status']}", flush=True)
            if row['status'] == 'transport':
                raise RuntimeError('local transport stopped. Resume with the same journal.')
            if (pos+1) % len(batch) == 0:
                l._bind(db, model, installed_profile(api, model))
        rows = l._stored(db)
        audit(rows, batch, since=pin['frozen_utc'])
        return rows


def export(path, pin, batch, out):
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        expected = json.dumps(_plan(batch, pin), sort_keys=True)
        if db.execute("SELECT body FROM bindings WHERE id='plan'").fetchone() != (expected,):
            raise ValueError('journal plan changed')
        rows = l._stored(db)
        audit(rows, batch, since=pin['frozen_utc'])
    l.write(out, rows)
    return rows
