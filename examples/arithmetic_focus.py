"""Explore how the scope of the question affects use of typed arithmetic advice."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from itertools import permutations
import json
from pathlib import Path
import re
import time

from examples import arithmetic_advice as study, arithmetic_sensitivity as seeds
from examples.civic_audit import read_only
from examples.civic_cases import LIMIT, _unique, canonical, digest
from examples.civic_report import table
from examples.evidence_run import RULE, SCHEMA, parse

PATH = Path(__file__).with_suffix('.csv')
ARMS = ('authorized', 'one', 'numbers')
ORDER = tuple(permutations(ARMS))
SINGLE = dict(type='object', additionalProperties=False, required=['q3'],
              properties=dict(q3=dict(type='string', enum=list('TFU'))))
FIELDS = ('model', 'issue', 'pair', 'arm', 'seed', 'request_hash', 'status', 'q3', 'input', 'output', 'ms')
PERMISSION = ('Use the brief, reports and supplement as authorized evidence. '
              'The two target_count fields are exact counts for the specified group.')
ONE = ('Check only claim q3. Return only a JSON object with one string field "q3". '
       'Use "T" for true, "F" for false, or "U" for insufficient evidence.')


def request(case, pair, arm, model):
    msg = study.messages(case, pair, 'counts', model, {})
    if arm == 'authorized':
        msg[0]['content'] = RULE.replace('Use only the source reports and brief.', PERMISSION)
        return msg, SCHEMA
    if arm == 'one':
        msg[0]['content'] = PERMISSION + ' ' + ONE
    elif arm == 'numbers':
        records = json.loads(msg[1]['content'])['supplement']['records']
        left, right = 'BA' if case.theme == 'internet' else 'AB'
        x, y = records[left]['target_count'], records[right]['target_count']
        msg[0]['content'] = ONE
        msg[1]['content'] = canonical(dict(q3=f'{x} is strictly greater than {y}.'))
    else:
        raise ValueError('unexpected format')
    return msg, SINGLE


def schedule():
    for model in study.MODELS:
        for pair, case, _, _ in study.plan(model):
            order = ORDER[pair-1]
            for arm in order if case.name.endswith('-x') else order[::-1]:
                msg, schema = request(case, pair, arm, model)
                key = digest([model, msg, schema, case.seed, LIMIT, 4096, 0.5, False])
                yield (dict(model=model, issue=case.name, pair=pair, arm=arm,
                            seed=case.seed, request_hash=key), msg, schema)


def answer(raw, arm):
    if arm == 'authorized':
        return parse(raw)['facts'][2]
    if not isinstance(raw, str) or len(raw) > 512:
        raise ValueError('invalid reply')
    data = json.loads(raw, object_pairs_hook=_unique)
    if type(data) is not dict or set(data) != {'q3'} or type(data['q3']) is not str:
        raise ValueError('invalid response')
    value = data['q3'].strip().upper()
    if value not in ('T', 'F', 'U'):
        raise ValueError('invalid answer')
    return value


def live(path, folders):
    pins = {}
    for model, folder in zip(study.MODELS, folders, strict=True):
        with closing(read_only(folder/'receipts.sqlite3')) as db:
            pins[model] = study.journal.read_design(db, study.settings(model, 0))
    with path.open('x', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        for tag, msg, schema in schedule():
            name = tag['model']
            usage = {}
            start = time.monotonic()
            raw = study.transit_debate.request(name, msg, usage, local_digest=pins[name], limit=LIMIT,
                                              local_seed=tag['seed'], local_format=schema)
            elapsed = round(1000*(time.monotonic()-start))
            try:
                code, status = answer(raw, tag['arm']), 'ok'
            except (ValueError, TypeError):
                code, status = '', 'invalid'
            writer.writerow(dict(tag, status=status, q3=code, input=usage['input'],
                                 output=usage['output'], ms=elapsed))
            f.flush()
            if tag['issue'].endswith('-y') and tag['arm'] == ORDER[tag['pair']-1][0]:
                print(name, tag['issue'][:-2], tag['pair'], flush=True)


def read(path):
    rows = []
    with path.open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != list(FIELDS):
            raise ValueError('unexpected fields')
        for row, (tag, _, _) in zip(reader, schedule(), strict=True):
            if (None in row or None in row.values() or any(row[k] != str(v) for k, v in tag.items())
                    or row['status'] not in ('ok', 'invalid')
                    or row['q3'] not in (('T', 'F', 'U') if row['status'] == 'ok' else ('',))):
                raise ValueError('unexpected focus record')
            for k in ('pair', 'seed', 'input', 'output', 'ms'):
                if not re.fullmatch(r'\d{1,12}', row[k]):
                    raise ValueError('unexpected count')
                row[k] = int(row[k])
            rows.append(row)
    return rows


def compare(rows, original):
    output = {}
    for model in study.MODELS:
        scores = {(r['issue'], r['pair'], r['arm']): r['q3'] for r in rows if r['model'] == model}
        for row in original[model, 0]:
            if row['arm'] == 'counts':
                scores[row['issue'], row['repeat'], 'baseline'] = row.get('answer', {}).get('facts', '---')[2]
        data = {a: [] for a in ('baseline', *ARMS)}
        cases = list(study.plan(model))
        for (number, x, _, _), (_, y, _, _) in zip(cases[::2], cases[1::2]):
            recorded = {a: (scores[x.name, number, a], scores[y.name, number, a]) for a in data}
            if any(code not in ('T', 'F', 'U') for pair in recorded.values() for code in pair):
                continue
            for a, pair in recorded.items():
                data[a].append((*pair, x.key[2], y.key[2]))
        output[model] = {a: seeds.assignment(values) for a, values in data.items()}
    return output


def stats(rows):
    totals = Counter(calls=len(rows), invalid=0, input=0, output=0, ms=0)
    for r in rows:
        totals.update(invalid=int(r['status'] != 'ok'), input=r['input'], output=r['output'], ms=r['ms'])
    return dict(totals, tokens=totals['input']+totals['output'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live-local', type=Path, help='new file for 216 separate local diagnostics')
    parser.add_argument('--journals', nargs=2, type=Path, metavar=('4B_BASE', '9B_BASE'))
    args = parser.parse_args()
    if bool(args.live_local) != bool(args.journals):
        parser.error('use --live-local with both original journals')
    if args.journals:
        original = {(m, 0): study.replay(folder, study.settings(m, 0))
                    for m, folder in zip(study.MODELS, args.journals, strict=True)}
        live(args.live_local, args.journals)
    else:
        original = seeds.public()
    rows = read(args.live_local or PATH)
    results = compare(rows, original)
    print(table('Model|Format|Pairs|Both right|Both reversed|Same answer|C/W/U',
                ((m, a, v['pairs'], v['success'], v['reverse'], v['identical'],
                  f"{v['right']}/{v['wrong']}/{v['abstain']}")
                 for m, arms in results.items() for a, v in arms.items())))
    print(canonical(stats(rows)))


if __name__ == '__main__':
    main()
