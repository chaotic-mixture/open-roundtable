"""Offline paired evaluation of local arithmetic advice."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from examples import arithmetic_advice as trial
from examples.arithmetic_advice import ARMS, STUDY
from examples.civic_audit import csv_text, export_turns, read_turns, validate
from examples.civic_cases import digest
from examples.civic_compare import grades, work
from examples.civic_report import checks, table

HERE = Path(__file__).resolve().parent


def pairs(rows, study=STUDY):
    validate(rows, study)
    if any(any(name in r for name in ('wallet_delta_usd', 'returned_model', 'cached', 'total')) for r in rows):
        raise ValueError('unexpected local receipt')
    schedule = list(study.plan())
    output = []
    for start in range(0, len(schedule), 2):
        index, x, _, _ = schedule[start]
        _, y, _, _ = schedule[start+1]
        subset = rows[3*start:3*start+6]
        answers = {(r['issue'], r['arm']): r['answer'] for r in subset if 'answer' in r}
        complete = len(answers) == 6
        record = dict(issue=x.theme, pair=index, boundary=x.boundary, seed=x.seed,
                      x_key=x.key, y_key=y.key, complete=complete)
        for arm in ARMS:
            a, b = (answers.get((c.name, arm)) for c in (x, y))
            record[arm+'_x'] = a['facts'] if a else None
            record[arm+'_y'] = b['facts'] if b else None
            record[arm+'_success'] = int(a['facts'][2] == x.key[2] and b['facts'][2] == y.key[2]) if complete else None
            record[arm+'_vote_diff'] = int(a['vote'] != b['vote']) if complete else None
            if complete:
                for case in (x, y):
                    other = answers[(case.name, 'raw')]
                    v = answers[(case.name, arm)]
                    record[arm+'_vs_raw_'+case.name[-1]] = int(other['vote'] != v['vote'])
        output.append(record)
    return output


def comparison(items):
    complete = [p for p in items if p['complete']]
    paths = {}
    for arm in ARMS:
        codes = [grades(p[arm+'_'+tag], p[tag+'_key']) for p in complete for tag in ('x', 'y')]
        counts = Counter(''.join(codes))
        third = Counter(s[2] for s in codes)
        paths[arm] = dict(success=sum(p[arm+'_success'] for p in complete),
                          correct=counts['C'], wrong=counts['W'], unknown=counts['U'],
                          third_correct=third['C'], third_wrong=third['W'], third_unknown=third['U'],
                          vote_differences=sum(p[arm+'_vote_diff'] for p in complete),
                          vs_raw=sum(p[arm+'_vs_raw_'+tag] for p in complete for tag in ('x', 'y')))
    vs = {}
    for base in ('raw', 'extract'):
        results = Counter(p['counts_success'] - p[base+'_success'] for p in complete)
        vs[base] = dict(wins=results[1], losses=results[-1], ties=results[0])
    return dict(pairs=len(items), complete=len(complete), paths=paths, counts_vs=vs)


def usage(rows):
    info = work(rows)
    info['local_calls'] = info['calls']
    info['model_credits'] = info['credits']
    info['advisor_credits'] = sum(r['arm'] != 'raw' for r in rows)
    info['credits'] += info['advisor_credits']
    return info


def summary(rows, study=STUDY):
    items = pairs(rows, study)
    result = comparison(items)
    groups = {}
    for field in ('issue', 'boundary'):
        for value in sorted({p[field] for p in items}):
            groups[value] = comparison([p for p in items if p[field] == value])
    all_complete = result['pairs'] == result['complete']
    ahead = all(v['wins'] > v['losses'] for v in result['counts_vs'].values())
    never_behind = all(v['wins'] >= v['losses'] for x in groups.values() for v in x['counts_vs'].values())
    return dict(**result, groups=groups, consistent=all_complete and ahead and never_behind,
                statuses=dict(Counter(r['status'] for r in rows)),
                work={a: usage([r for r in rows if r['arm'] == a]) for a in ARMS},
                physical=usage(rows))


def compact(data):
    return table('Path|Both right|Third C/W/U|All C/W/U|Choice varied|Choices differing from raw|'
                 'Calls|Model + advisor credits|Tokens|Seconds',
                 ((a, f"{v['success']}/{data['complete']}",
                   '/'.join(str(v['third_'+k]) for k in ('correct', 'wrong', 'unknown')),
                   checks(v), v['vote_differences'], v['vs_raw'], w['calls'],
                   f"{w['model_credits']} + {w['advisor_credits']}", w['tokens'], f"{w['ms']/1000:.3f}")
                  for a, v in data['paths'].items() for w in [data['work'][a]]))


def report(data):
    def ratio(x):
        return '/'.join(str(x[k]) for k in ('wins', 'losses', 'ties'))
    return '\n\n'.join([
        '# Arithmetic advice for a local voter',
        f"{data['complete']} complete pairs in {data['pairs']} planned pairs. Each pair requires both "
        'comparative claims to be correct. C/W/U are correct, wrong and unknown. The voter sees both reports. '
        'Extract repeats their figures. Counts also calculates how many people are in the target group.',
        compact(data),
        'Choice varied counts pairs in which changing a percentage produced different policy choices. '
        'Choices differing from raw compares each path with the unassisted ballot for the same figures. '
        'Neither is a policy quality measure. Seconds measure calls to the local service, including '
        'profile checks. Table preparation and SQLite writes are outside this timer.',
        table('Group|Complete|Raw|Extract|Counts|Counts vs raw W/L/T|Counts vs extract W/L/T',
              ((k, g['complete'], *(g['paths'][a]['success'] for a in ARMS),
                ratio(g['counts_vs']['raw']), ratio(g['counts_vs']['extract']))
               for k, g in {'all': data, **data['groups']}.items())),
        'A win means that counts alone of the compared paths got both twins right. '
        'The issue and boundary breakdowns are two views of the same pairs. '
        f"The prespecified consistency criterion was {'met' if data['consistent'] else 'not met'}.",
        'One model, three fixed templates and small changes around equality limit generalization. '
        'The script receives typed numbers. This does not validate extraction from arbitrary source text. '
        'Each supplement uses its own one-credit expert table without a vote on the policy.',
    ]) + '\n'


def files(rows):
    data = summary(rows)
    items = pairs(rows)
    fields = list(dict.fromkeys(k for item in items for k in item))
    outputs = {'arithmetic_turns.csv': export_turns(rows, STUDY),
               'arithmetic_pairs.csv': csv_text(items, fields)}
    protocol = (HERE.parent/'docs'/'ARITHMETIC_ADVICE_PROTOCOL.md').read_text(encoding='utf8')
    evidence = dict(design_sha256=digest(STUDY.design()), protocol_sha256_lf=sha256(protocol.encode()).hexdigest(),
                    files_sha256_lf={k: sha256(v.encode()).hexdigest() for k, v in outputs.items()},
                    **data)
    outputs['arithmetic_usage.json'] = json.dumps(evidence, indent=2) + '\n'
    outputs['summary.md'] = report(data)
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--journal', type=Path, help='verify the private journal and kernel accounts')
    parser.add_argument('--out', type=Path, help='write public tables to a new directory')
    args = parser.parse_args()
    rows = trial.replay(args.journal) if args.journal else read_turns(HERE/'arithmetic_turns.csv', STUDY)
    if args.out:
        outputs = files(rows)
        args.out.mkdir(parents=True, exist_ok=False)
        for name, text in outputs.items():
            (args.out/name).write_text(text, encoding='utf8', newline='')
    print(compact(summary(rows)))


if __name__ == '__main__':
    main()
