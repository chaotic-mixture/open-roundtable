"""Reproduce the independent Yi frame and local question controls. Offline by default."""
import argparse
import csv
from hashlib import sha256
from itertools import product
from pathlib import Path
import sqlite3

from examples import yi_benchmark as b, yi_cases as c, yi_framing as f, yi_questions as q

FILES = {name: b.HERE.parent/name for name in (
    'docs/YI-003-2027-01-01.md', 'examples/yi_followup.py', 'examples/yi_framing.py',
    'examples/yi_questions.py')}
PIN = b.HERE/'yi_followup_registration.json'
FRAMES = b.ARCHIVE/'frames.csv'
QUESTIONS = b.ARCHIVE/'questions.csv'


def _design():
    return dict(study='YI-003', parent_sha256=b.digest(b.registration()),
                sha256_lf={k: sha256(p.read_text(encoding='utf8').encode()).hexdigest()
                           for k, p in FILES.items()})


def freeze(path):
    pin = dict(frozen_utc=b.now(), **_design())
    b._save(path, pin)
    return pin


def registration(path=PIN):
    pin = b._load(path)
    stamp = pin.get('frozen_utc')
    if (not isinstance(stamp, str) or not stamp.endswith('+00:00')
            or pin != dict(frozen_utc=stamp, **_design())):
        raise ValueError('follow-up registration changed')
    b.datetime.fromisoformat(stamp)
    return pin


def write(path, rows):
    with path.open('x', encoding='utf8', newline='') as file:
        writer = csv.DictWriter(file, list(rows[0]), lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows)


def read(path=FRAMES):
    with path.open(encoding='utf8', newline='') as file:
        reader = csv.DictReader(file)
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError('invalid frame columns')
        return [{k: v if k in ('method', 'regime', 'arm') else int(v) for k, v in r.items()}
                for r in reader]


def verify(rows, **opts):
    def stable(data):
        for row in data:
            if any(type(row[k]) is not int or row[k] < 0 for k in row if k.endswith('_ns')):
                raise ValueError('invalid measured duration')
        return b.digest([{k: 0 if k.endswith('_ns') else v for k, v in row.items()} for row in data])
    if stable(rows) != stable(f.collect(**opts)):
        raise ValueError('frames did not reproduce')


def useful(cells):
    if (len(cells) != len(f.SEEDS) or {r['seed'] for r in cells} != set(f.SEEDS)
            or len({(r['method'], r['regime'], r['budget']) for r in cells}) != 1
            or any(r['arm'] != 'guard' for r in cells)):
        raise ValueError('expected four paired guard cells')
    return (not any(r['cert_lost'] or r['cert_wrong'] or r['cert_unsupported'] for r in cells)
            and sum(r['cert_gain'] > 0 for r in cells) >= 3)


def eligible(rows):
    return [(m, regime, n) for m, regime, n in product(c.METHODS, f.REGIMES, f.BUDGETS)
            if useful([r for r in rows if (r['method'], r['regime'], r['budget'], r['arm'])
                       == (m, regime, n, 'guard')])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--freeze', type=Path, help='exclusive design record')
    group.add_argument('--frames', type=Path, help='write new frame results offline')
    group.add_argument('--run-local', type=Path, help='explicit local inference with a SQLite journal')
    group.add_argument('--export', type=Path, help='export an existing local journal offline')
    group.add_argument('--verify', type=Path, nargs='?', const=b.ARCHIVE, default=b.ARCHIVE,
                       help='directory with frames.csv and questions.csv')
    parser.add_argument('--out', type=Path, help='new CSV path for --export only')
    parser.add_argument('--reference', type=Path, help='optional YI-002 journal to match model digests')
    args = parser.parse_args()
    if bool(args.out) != bool(args.export) or (args.reference and not args.run_local):
        parser.error('use --out with --export and --reference with --run-local')
    try:
        if args.freeze:
            print(freeze(args.freeze))
            return
        pin = registration()
        if args.frames:
            data = f.collect()
            write(args.frames, data)
            print(len(data), 'cells. Qualified guard settings', eligible(data))
            return
        batch = q.jobs()
        if args.run_local:
            rows = q.run(args.run_local, pin, batch, reference=args.reference, verbose=True)
        elif args.export:
            rows = q.export(args.export, pin, batch, args.out)
        else:
            data = read(args.verify/FRAMES.name)
            verify(data)
            print(len(data), 'reproduced cells. Qualified guard settings', eligible(data))
            rows = q.read(args.verify/QUESTIONS.name)
        scores = q.audit(rows, batch, since=pin['frozen_utc'])
        for m in q.MODELS:
            group = [r for r in scores if r['model'] == m]
            print(m, len(group), 'slots,', sum(r['status'] == 'ok' for r in group), 'valid,',
                  sum(r['missing'] for r in group), 'missing checks')
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, sqlite3.Error, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
