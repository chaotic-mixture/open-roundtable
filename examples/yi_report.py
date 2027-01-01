"""Build a bilingual, self-contained report from public numeric records, entirely offline."""
import argparse
from collections import Counter
import csv
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from examples import evidence_route as e
from examples import yi_benchmark as b, yi_cases as c, yi_followup as h
from examples import yi_local as l, yi_questions as q, yi_packing as p


FILES = ('calibration.json', 'scores.csv', 'local.csv', 'frames.csv', 'questions.csv')
TEMPLATE = b.HERE/'yi_view.html.in'


def public_times(rows):
    """Keep only the UTC minute of each local reservation. Do not change measured durations."""
    result = []
    for row in rows:
        raw = row['started_utc']
        if not isinstance(raw, str) or not raw.endswith('+00:00'):
            raise ValueError('a UTC reservation time is required')
        result.append(dict(row, started_utc=datetime.fromisoformat(raw).isoformat(timespec='minutes')))
    return result


def receipt(folder=b.ARCHIVE):
    record = b._load(folder/'receipt.json')
    observed = {name: sha256((folder/name).read_text(encoding='utf8').encode()).hexdigest()
                for name in FILES}
    if record['sha256_lf'] != observed:
        raise ValueError('published data changed relative to the recorded checksums')
    return record


def aggregate(rows, dimensions, columns):
    sums = {}
    for r in rows:
        key = tuple(r[k] for k in dimensions)
        values = sums.setdefault(key, Counter())
        values.update({k: r[k] if r[k] is not None else 0 for k in columns})
        if 'status' in r:
            values.update(slots=1, valid=int(r['status'] == 'ok'),
                          missing_usage=int(any(r[k] is None for k in l.USAGE)))
    return [dict(zip(dimensions, key), **vals) for key, vals in sums.items()]


def _examples(rows, batch):
    by_trace = {}
    for job in batch:
        if job.layout != 'packed':
            continue
        lines = [s for s in job.prompt.splitlines() if s.startswith('#')]
        cells = {model: {k: ['-']*12 for k in ('packed', 'keyed', 'single')} for model in l.MODELS}
        by_trace[job.trace, job.arm] = dict(seed=job.seed, regime=job.regime, trace=job.trace,
                                            arm=job.arm, lines=lines, expected=job.expected, **cells)
    for i, r in enumerate(rows):
        job = batch[i % len(batch)]
        sample = by_trace[job.trace, job.arm]
        if r['status'] == 'ok':
            for n, answer in zip(job.indices, r['answers'], strict=True):
                sample[r['model']][job.layout][n] = answer
    for sample in by_trace.values():
        for model in l.MODELS:
            sample[model] = {k: ''.join(v) for k, v in sample[model].items()}
    return sorted(by_trace.values(), key=lambda x: (x['trace'], x['arm']))


def results(*, regenerate=False):
    pin, second, stamp = b.registration(), h.registration(), receipt()
    pilot, meta = b.read()
    frames = h.read()
    if meta['started_utc'] < pin['frozen_utc']:
        raise ValueError('check first registration time')
    if regenerate:
        b.verify(pilot, meta)
        h.verify(frames)
    receivers = l.audit(l.read(), l.jobs(), since=pin['frozen_utc'])
    batch = q.jobs()
    questions = q.audit(q.read(h.QUESTIONS), batch, since=second['frozen_utc'])
    replay = e.replay()
    polls = [dict(**{k: r[k] for k in ('issue', 'condition', 'repeat', 'A', 'B', 'evidence',
                                      'preference', 'calls_proposed', 'missing_votes')}, **r['counts'])
             for r in replay['polls']]
    common = ('correct', 'wrong', 'abstain', 'justified', 'unsupported', 'rise_correct')
    costs = ('traces', 'sent', 'headers', 'payload', 'padding', 'encode_ns', 'decode_ns', 'solve_ns')
    first = aggregate(pilot, ('method', 'regime', 'budget', 'streaming', 'arm'),
                      common+costs+('received', 'fixed', 'lost', 'introduced', 'table_gain', 'table_loss'))
    follow = aggregate(frames, ('method', 'regime', 'budget', 'arm'),
                       common+costs+('cert_correct', 'cert_unknown', 'cert_wrong', 'cert_unsupported',
                                     'cert_rise', 'cert_gain', 'cert_lost', 'certify_ns', 'residual_frames',
                                     'table_frames', 'exact_frames', 'fixed', 'changed_wrong'))
    # Fresh construction timings are deliberately excluded from the archived viewer.
    packing = [{k: v for k, v in r.items() if not k.endswith('_ns')} for r in p.check()]
    local = aggregate(receivers, ('model', 'regime', 'arm'),
                      l.USAGE+common+('missing', 'guessed', 'correct_visible', 'incomplete_inputs', 'follows'))
    layouts = aggregate(questions, ('model', 'evidence', 'layout'),
                        l.USAGE+common+('supported', 'unknown', 'answered', 'missing'))
    usage = {key: aggregate(data, (), l.USAGE)[0] for key, data in (
        ('pilot', receivers), ('follow', questions), ('all', receivers+questions))}
    passed = [[n, int(s)] for n in c.BUDGETS for s in (False, True) if b.prefer(pilot, n, s)]
    return dict(study='Phase 3 / Yi', receipt=stamp, calibration=meta, pilot=first, frames=follow,
                packing=packing, pilot_passed=passed, eligible=[list(x) for x in h.eligible(frames)],
                receivers=local, layouts=layouts, usage=usage, examples=_examples(questions, batch),
                advice=replay['conditions'], polls=polls,
                ledger={k: v for k, v in replay.items() if k not in ('conditions', 'polls')})


def render(data, language):
    if language not in ('en', 'zh'):
        raise ValueError('unsupported language')
    payload = json.dumps(data, ensure_ascii=True, separators=(',', ':')).replace('<', '\\u003c')
    return TEMPLATE.read_text(encoding='utf8').replace('@@LANG@@', language).replace('@@DATA@@', payload)


def write(out, data):
    out.mkdir(parents=True, exist_ok=False)
    replay = e.replay(out/'replay.sqlite3')
    if replay['conditions'] != data['advice']:
        raise ValueError('advice changed between report and ledger')
    b._save(out/'advice.json', replay)
    b._save(out/'summary.json', data)
    for filename, lang in (('index.html', 'en'), ('index.zh.html', 'zh')):
        with (out/filename).open('x', encoding='utf8', newline='') as file:
            file.write(render(data, lang))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='new directory for the viewers, JSON and replay database')
    args = parser.parse_args()
    try:
        data = results(regenerate=True)
        if args.out:
            write(args.out, data)
        usage = data['usage']['all']
        print(f"Verified 24 polls and {data['calibration']['traces']} pilot traces plus "
              f"{sum(r['traces'] for r in data['packing'] if r['budget'] == 148)} follow-up traces.")
        print(usage['valid'], 'valid local replies in', usage['slots'], 'slots,',
              usage['input_tokens']+usage['output_tokens'], 'reported tokens.')
        print('Pilot passes', data['pilot_passed'])
        print('Guard opportunities vs 13-byte headers', data['eligible'])
        print('Post hoc ordinary table with 11-byte headers',
              sum(r['wrong']+r['abstain'] for r in data['packing']), 'missed answerable checks.')
        if args.out:
            print(args.out/'index.html', args.out/'index.zh.html')
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
