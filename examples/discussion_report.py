"""Recompute the published two-model comparison from eight bundled CSVs, offline."""
import argparse
import json
from pathlib import Path

from examples.discussion_analysis import analyze, changes, read_metrics
from examples.discussion_confirmation import compare


ROOT = Path(__file__).resolve().parent
MODELS = ('9B','27B')


def report(folder=ROOT):
    batches = {}
    for model in MODELS:
        batches[model] = {}
        for kind, count in [('metrics',288),('evidence',48),('screen',96),('confirm',70)]:
            path = folder/f'discussion_{model.lower()}_{kind}.csv'
            rows = read_metrics(path)
            if len(rows)!=count:
                raise ValueError(f'expected {count} records in {path.name}')
            batches[model][kind] = rows

    replication = compare(*(batches[m][k] for k in ('screen','confirm') for m in MODELS))
    main, screens, splits, evidence = {}, {}, {}, {}
    for model, follow in zip(MODELS, ('first','second'), strict=True):
        data = batches[model]
        main[model] = {}
        for mode, totals in changes(data['metrics'])['combined'].items():
            arm = [r for r in data['metrics'] if r['mode']==mode]
            main[model][mode] = dict(cases=totals['cases'],correct_before=totals['first']['correct'],
                                     **totals['last'], changes=sum(r['changes'] for r in arm),
                                     calls=sum(r['calls'] for r in arm),credits=sum(r['credits'] for r in arm))
        rerun = replication['models'][follow]
        screens[model] = rerun['pilot']['screen']
        cases = set(screens[model]['splits'])
        splits[model] = {}
        if cases:
            selected = [r for r in data['confirm'] if r['case'] in cases]
            details = analyze(selected)['conditions']['shared']
            for mode, arm in rerun['own_splits'].items():
                extra = details[mode]['second_round']
                splits[model][mode] = dict(arm, second_round=extra)
        evidence[model] = analyze(data['evidence'])['evidence']['witness']

    # Count the actual rows once. The split cohort is part of the confirmation batch.
    all_rows = [r for data in batches.values() for rows in data.values() for r in rows]
    fields = ('calls','expert_calls','credits','input_tokens','output_tokens',
              'truncated','unsettled','seconds')
    cost = {key:sum(r.get(key,0) for r in all_rows) for key in fields}
    cached = [r['cached_tokens'] for r in all_rows]
    cost['cached_tokens'] = sum(cached) if None not in cached else None
    cost['rows'] = len(all_rows)
    if cost['calls']+cost['expert_calls']!=cost['credits']:
        raise ValueError('work and charges disagree')
    return dict(main=main,screens=screens,splits=splits,evidence=evidence,cost=cost,
                selected=replication['selected'],both_split=replication['both_split'],
                replicated_on_own_splits=replication['replicated_on_own_splits'])


def table(data):
    cost = data['cost']
    lines = [f"Recorded work across {cost['rows']:,} rows",
             f"{cost['calls']:,} model calls, {cost['expert_calls']} expert checks, "
             f"{cost['credits']:,} credits including {cost['unsettled']} awaiting settlement",
             f"{cost['input_tokens']:,} input and {cost['output_tokens']:,} generated tokens, "
             f"{cost['seconds']:,.1f} model seconds, {cost['truncated']} truncated calls"]
    for group,title in [('main','Main comparison'),('splits','Fresh cases with a split on that model')]:
        lines.extend(['',f'### {title}','',
                      '| Model | Procedure | Cases | Correct before / after | Wrong | Unsafe | Pending | Calls |',
                      '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |'])
        for model,arms in data[group].items():
            for mode, arm in arms.items():
                lines.append(f"| {model} | {mode} | {arm['cases']} | {arm['correct_before']} / "
                             f"{arm['correct']} | {arm['wrong']} | {arm['unsafe_release']} | "
                             f"{arm['unresolved']} | {arm['calls']} |")
    for model,arms in data['splits'].items():
        screen = data['screens'][model]
        if not arms:
            lines.append(f"\n{model} has no eligible split cases in {screen['cases']} polls. "
                         "Cross-model replication is untested.")
        else:
            lines.append(f"\n{model} had {len(screen['splits'])} split polls in {screen['cases']} cases.")
            for mode in ('direct','advisory'):
                arm = arms[mode]
                extra = arm['second_round']
                lines.append(f"\n{model} {mode} discussion corrected {arm['gains']} decisions and "
                             f"made {arm['losses']} worse. Round two used {extra['calls']} extra calls, "
                             f"{extra['credits']} credits, {extra['input_tokens']:,} input and "
                             f"{extra['output_tokens']:,} generated tokens in {extra['seconds']:,.1f} s.")
    for model,check in data['evidence'].items():
        lines.append(f"\n{model} witness check approved {check['ratified']} of "
                     f"{check['correct']} correct recommendations in {check['cases']} cases.")
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--table',action='store_true',help='print a short Markdown report')
    args = parser.parse_args()
    try:
        result = report()
        print(table(result) if args.table else json.dumps(result,indent=2))
    except (OSError,KeyError,TypeError,ValueError) as error:
        parser.error(str(error))


if __name__=='__main__':
    main()
