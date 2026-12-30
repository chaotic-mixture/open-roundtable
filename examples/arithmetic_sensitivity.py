"""Offline seed and model sensitivity. Recombination never makes a new inference."""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path

from examples import arithmetic_advice as trial, arithmetic_report as report
from examples.civic_audit import csv_text, export_turns, read_only, read_turns
from examples.civic_cases import digest
from examples.civic_report import table

HERE = Path(__file__).resolve().parent
BATCHES = tuple((m, s) for m in trial.MODELS for s in (0, 1))
FILENAMES = dict(zip(BATCHES, ('arithmetic_turns.csv', 'arithmetic_4b_71000.csv',
                               'arithmetic_9b_61000.csv', 'arithmetic_9b_71000.csv'), strict=True))


def direct(case):
    """Answer only the typed comparison. This script has no policy vote."""
    figures = trial.supplement('counts', case.records, trial.TEXT[case.theme][2])['records']
    left, right = 'BA' if case.theme == 'internet' else 'AB'
    return 'T' if figures[left]['target_count'] > figures[right]['target_count'] else 'F'


def rule_control():
    cases = list(trial.plan())
    records = [direct(c) == c.key[2] for _, c, _, _ in cases]
    return dict(correct=sum(records), checks=len(cases),
                successes=sum(a and b for a, b in zip(records[::2], records[1::2])),
                pairs=len(cases)//2)


def assignment(samples):
    """For each pair the identifier records the same truth orientation on both assignments."""
    out = Counter(dict(success=0, reverse=0, identical=0, unknown=0, right=0, wrong=0, abstain=0))
    for x, y, key_x, key_y in samples:
        if {key_x, key_y} != {'T', 'F'}:
            raise ValueError('expected opposite target comparisons')
        correct = int(x == key_x) + int(y == key_y)
        unknown = (x == 'U') + (y == 'U')
        out.update(success=int(correct == 2), reverse=int(correct == 0 and unknown == 0),
                   identical=int(x == y), unknown=int(unknown > 0), right=correct,
                   wrong=2-correct-unknown, abstain=unknown)
    return dict(pairs=len(samples), **out)


def recombine(first, second, arm):
    straight, cross = [], []
    changed = 0
    for a, b in zip(first, second, strict=True):
        if (a['seed']+10000 != b['seed'] or any(a[k] != b[k]
                for k in ('issue', 'pair', 'boundary', 'x_key', 'y_key'))):
            raise ValueError('unpaired series')
        if not a['complete'] or not b['complete']:
            continue
        x0, y0 = a[arm+'_x'][2], a[arm+'_y'][2]
        x1, y1 = b[arm+'_x'][2], b[arm+'_y'][2]
        keys = (a['x_key'][2], a['y_key'][2])
        straight.extend(((x0, y0, *keys), (x1, y1, *keys)))
        cross.extend(((x0, y1, *keys), (x1, y0, *keys)))
        changed += int(x0 != x1) + int(y0 != y1)
    within, swapped = assignment(straight), assignment(cross)
    if any(within[key] != swapped[key] for key in ('right', 'wrong', 'abstain')):
        raise ValueError('a marginal count changed')
    return dict(changed=changed, same=within, cross=swapped)


def analyze(batches):
    if batches.keys() != FILENAMES.keys():
        raise ValueError('all four batches required')
    results, items = {}, {}
    for m, s in BATCHES:
        study = trial.settings(m, s)
        rows = batches[m, s]
        items[m, s] = report.pairs(rows, study)
        outcome = report.summary(rows, study)
        results[FILENAMES[m, s]] = dict(model=m, seed_start=61000 + s*10000,
                                           design_sha256=digest(study.design()), **outcome)
    diagnostic = {m: {arm: recombine(items[m, 0], items[m, 1], arm) for arm in trial.ARMS}
                  for m in trial.MODELS}
    return dict(batches=results, rule=rule_control(), combinations=diagnostic,
                physical=report.usage([r for k in BATCHES for r in batches[k]]))


def from_journals(folders):
    rows = {}
    pinned = {}
    for (model, s), folder in zip(BATCHES, folders, strict=True):
        study = trial.settings(model, s)
        with closing(read_only(folder/'receipts.sqlite3')) as db:
            current = trial.journal.read_design(db, study)
        if pinned.setdefault(model, current) != current:
            raise ValueError('local digest changed within model')
        rows[model, s] = trial.replay(folder, study)
    return rows


def public(folder=HERE):
    return {k: read_turns(folder/name, trial.settings(*k)) for k, name in FILENAMES.items()}


def diagnostic_table(data):
    return table('Model|Path|Pairs|Same right / reversed|Cross right / reversed|'
                 'Identical same / cross|Third answers changed by seed',
                 ((model, a, s['same']['pairs'], f"{s['same']['success']}/{s['same']['reverse']}",
                   f"{s['cross']['success']}/{s['cross']['reverse']}",
                   f"{s['same']['identical']}/{s['cross']['identical']}", s['changed'])
                  for model, arms in data['combinations'].items() for a, s in arms.items()))


def files(batches):
    outputs = {name: export_turns(batches[k], trial.settings(*k)) for k, name in FILENAMES.items()}
    details = []
    for k in BATCHES:
        pairs = report.pairs(batches[k], trial.settings(*k))
        details.extend(dict(model=k[0], series=k[1], **pair) for pair in pairs)
    outputs['arithmetic_sensitivity_pairs.csv'] = csv_text(details, list(dict.fromkeys(
        key for row in details for key in row)))
    data = analyze(batches)
    protocol = (HERE.parent/'docs'/'ARITHMETIC_SENSITIVITY.md').read_text(encoding='utf8')
    evidence = dict(protocol_sha256_lf=sha256(protocol.encode()).hexdigest(),
                    files_sha256_lf={k: sha256(v.encode()).hexdigest() for k, v in outputs.items()},
                    **data)
    outputs['arithmetic_sensitivity.json'] = json.dumps(evidence, indent=2) + '\n'
    parts = ['# Local sensitivity to model and sampling seed', diagnostic_table(data),
             'Right requires both opposite third comparisons to be correct. Reversed requires both to be '
             'wrong with neither unknown. The two assignments reuse the same responses. Each original '
             'pair contributes two comparisons per assignment. Only pairs complete in both series enter.',
             f"The typed rule got {data['rule']['successes']}/{data['rule']['pairs']} original pairs right. "
             'It compares two computed counts and has no vote. This checks fixed arithmetic only.']
    for item in data['batches'].values():
        parts.extend([f"## {item['model']} starting at seed {item['seed_start']}", report.compact(item)])
    outputs['summary.md'] = '\n\n'.join(parts) + '\n'
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--journals', type=Path, nargs=4,
                        metavar=('4B_BASE', '4B_SECOND', '9B_BASE', '9B_SECOND'))
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    batches = from_journals(args.journals) if args.journals else public()
    data = analyze(batches)
    if args.out:
        outputs = files(batches)
        args.out.mkdir(parents=True, exist_ok=False)
        for name, text in outputs.items():
            (args.out/name).write_text(text, encoding='utf8', newline='')
    print(diagnostic_table(data))


if __name__ == '__main__':
    main()
