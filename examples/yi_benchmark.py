"""Run or verify the registered synthetic Yi timing experiment, entirely offline."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from examples import yi_cases as c
from examples.yi_channel import calibrate


HERE = Path(__file__).resolve().parent
PIN = HERE/'yi_registration.json'
ARCHIVE = HERE/'yi_data'
PINNED = {name: HERE.parent / name for name in (
    'docs/YI-002-2027-01-01.md', 'examples/yi_channel.py', 'examples/yi_cases.py',
    'examples/yi_benchmark.py', 'examples/yi_local.py', 'open_roundtable/local_model.py',
    'examples/auto_consult.py')}
TIMES = ('encode_ns', 'decode_ns', 'solve_ns')
LABELS = ('regime', 'method', 'arm', 'result_sha256')


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def _fingerprint():
    return {k: sha256(f.read_text(encoding='utf8').encode()).hexdigest() for k, f in PINNED.items()}


def _save(path, obj):
    with path.open('x', encoding='utf8', newline='') as file:
        file.write(json.dumps(obj, indent=2)+'\n')


def _unique(pairs):
    if len(pairs) != len(dict(pairs)):
        raise ValueError('duplicate field')
    return dict(pairs)


def _load(path):
    return json.loads(path.read_text(encoding='utf8'), object_pairs_hook=_unique)


def freeze(path):
    record = dict(study='YI-002', frozen_utc=now(), sha256_lf=_fingerprint())
    _save(path, record)
    return record


def registration(path=PIN):
    record = _load(path)
    if (set(record) != {'study', 'frozen_utc', 'sha256_lf'} or record['study'] != 'YI-002'
            or not isinstance(record['frozen_utc'], str) or not record['frozen_utc'].endswith('+00:00')
            or record['sha256_lf'] != _fingerprint()):
        raise ValueError('registration or registered inputs changed')
    datetime.fromisoformat(record['frozen_utc'])
    return record


def profiles():
    refs, validation = c.references(), c.references(32, validation=True)
    fitted, info = {}, {}
    for name in c.METHODS:
        start = perf_counter_ns()
        model = fitted[name] = calibrate(name, refs)
        fit_ns = perf_counter_ns()-start
        errors = []
        for row in validation:
            present = [v for v in row if v is not None]
            center = round(sum(present)/len(present))
            errors += [abs(x-model.predict(center, i)) for i, x in enumerate(row)
                       if x is not None and model.offsets[i] is not None]
        info[name] = dict(card=json.loads(model.card()), card_bytes=len(model.card()),
                          fit_ns=fit_ns, covered=len(errors), error_sum=sum(errors),
                          worst=max(errors), exact=errors.count(0), outside_7=sum(x > 7 for x in errors))
    # The reference representation uses one unsigned byte per window including gaps.
    return fitted, dict(fit_blocks=len(refs), check_blocks=len(validation),
                        fit_bytes=len(refs)*32, check_bytes=len(validation)*32,
                        fit_sha256=digest(refs), check_sha256=digest(validation), calibration=info)


def _cell(seed, regime, repeats, fitted, configs):
    counters = {k: Counter() for k in configs}
    hashes = {k: sha256() for k in configs}
    for i in range(repeats):
        trial = c.prepare(c.scene(seed, regime, i), fitted, configs)
        answers = {}
        for k, rec in trial.records.items():
            start = perf_counter_ns()
            answers[k] = c.solve(rec.values, trial.marks, trial.queries)
            counters[k]['solve_ns'] += perf_counter_ns()-start
            counters[k].update({field: getattr(rec, field) for field in (
                'sent', 'received', 'headers', 'payload', 'padding', 'encode_ns', 'decode_ns')})
            hashes[k].update(bytes.fromhex(digest([trial.trace, rec.values, trial.gold, answers[k]])))
        for k, a in answers.items():
            base = answers[c.Setting(k.method, k.budget, k.streaming, 'base')]
            table = answers[c.Setting(k.method, k.budget, k.streaming, 'table')]
            counters[k].update(c.measure(trial.gold, a, trial.queries, base, table))
    return [dict(seed=seed, regime=regime, method=k.method, budget=k.budget, streaming=int(k.streaming),
                 arm=k.arm, traces=repeats, **counters[k], result_sha256=hashes[k].hexdigest())
            for k in configs]


def collect(*, seeds=c.SEEDS, repeats=c.REPEATS, budgets=c.BUDGETS):
    started = now()
    wall, cpu = perf_counter_ns(), process_time_ns()
    fitted, meta = profiles()
    configs = [k for k in c.settings() if k.budget in budgets]
    rows = []
    for seed, regime in product(seeds, c.REGIMES):
        rows += _cell(seed, regime, repeats, fitted, configs)
    meta.update(started_utc=started, wall_ns=perf_counter_ns()-wall, cpu_ns=process_time_ns()-cpu,
                traces=len(seeds)*len(c.REGIMES)*repeats, groups=len(rows))
    return rows, meta


def write(folder, rows, meta):
    folder.mkdir(parents=True, exist_ok=False)
    _save(folder/'calibration.json', meta)
    with (folder/'scores.csv').open('x', encoding='utf8', newline='') as file:
        writer = csv.DictWriter(file, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def read(folder=ARCHIVE):
    with (folder/'scores.csv').open(encoding='utf8', newline='') as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
            raise ValueError('invalid score columns')
        rows = [{k: v if k in LABELS else int(v) for k, v in row.items()} for row in reader]
    return rows, _load(folder/'calibration.json')


def _stable(value):
    if isinstance(value, list):
        return [_stable(v) for v in value]
    if not isinstance(value, dict):
        return value
    stable = {}
    for k, v in value.items():
        if k in TIMES + ('fit_ns', 'wall_ns', 'cpu_ns'):
            if type(v) is not int or v < 0:
                raise ValueError('invalid measured duration')
            stable[k] = 'measured'
        elif k == 'started_utc':
            if not isinstance(v, str) or not v.endswith('+00:00'):
                raise ValueError('invalid timestamp')
            datetime.fromisoformat(v)
            stable[k] = 'observed'
        else:
            stable[k] = _stable(v)
    return stable


def verify(rows, meta, **options):
    expected, expected_meta = collect(**options)
    if digest(_stable([rows, meta])) != digest(_stable([expected, expected_meta])):
        raise ValueError('the synthetic measurements did not reproduce')


def prefer(rows, budget, streaming):
    """Predeclared conservative recommendation, evaluated independently at each setting."""
    selected = [r for r in rows if r['budget'] == budget and r['streaming'] == int(streaming)]
    by_key = {(r['method'], r['regime'], r['seed'], r['arm']): r for r in selected}
    if (len(selected) != len(by_key)
            or set(by_key) != set(product(c.METHODS, c.REGIMES, c.SEEDS, c.ARMS))):
        raise ValueError('incomplete or duplicate cells')
    for method, regime in product(c.METHODS, c.REGIMES):
        wins = Counter()
        for seed in c.SEEDS:
            arm = {a: by_key[method, regime, seed, a] for a in c.ARMS}
            r, table = arm['residual'], arm['table']
            if (r['wrong'] > table['wrong'] or r['unsupported'] > table['unsupported']
                    or r['rise_correct'] < table['rise_correct']):
                return False
            for name in ('base', 'swapped', 'table'):
                if r['correct'] < arm[name]['correct']:
                    return False
                wins[name] += r['correct'] > arm[name]['correct']
        if min(wins.values(), default=0) < 3:
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--freeze', type=Path, help='write a new, exclusive design record')
    group.add_argument('--out', type=Path, help='run offline once into a new directory')
    group.add_argument('--verify', type=Path, nargs='?', const=ARCHIVE, default=ARCHIVE,
                       help='regenerate scores and compare with the supplied or published archive')
    try:
        args = parser.parse_args()
        if args.freeze:
            print(json.dumps(freeze(args.freeze), indent=2))
            return
        pin = registration()
        if args.out:
            rows, meta = collect()
            write(args.out, rows, meta)
        else:
            rows, meta = read(args.verify)
            verify(rows, meta)
        if meta['started_utc'] < pin['frozen_utc']:
            raise ValueError('measurement preceded the design')
        print(f"{meta['traces']} traces, {len(rows)} cells, {meta['wall_ns']/1e9:.3f}s original wall")
        print('Residual passes:', [(b, s) for b, s in product(c.BUDGETS, (False, True))
                                   if prefer(rows, b, s)])
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
