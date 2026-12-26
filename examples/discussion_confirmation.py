"""Check a two-model replication using the splits observed before the reruns."""
import argparse
import json
from pathlib import Path
import sqlite3

from examples.discussion_analysis import analyze, changes, read_metrics
from examples.discussion_cases import follow_up_issues
from examples.discussion_experiment import verify
from examples.discussion_turns import PANELS


PROCEDURES = ('direct','delegated','advisory')


def _group(rows, cases):
    if not cases:
        return {}
    subset = [r for r in rows if r['case'] in cases]
    arms = analyze(subset)['conditions']['shared']
    return {mode:dict(cases=r['cases'], correct_before=r['first']['correct'],
                      correct=r['correct'], wrong=r['wrong'], unresolved=r['unresolved'],
                      unsafe_release=r['unsafe_release'], gains=r['vs_first']['gains'],
                      losses=r['vs_first']['losses'], beats_first=r['vs_first']['quality_gain'],
                      beats_private=r['vs_private']['quality_gain'],
                      beats_facts=r['vs_evidence']['quality_gain'], peer_gain=r['peer_gain'],
                      calls=r['calls'],credits=r['credits'])
            for mode,r in arms.items()}


def compare(screen_a, screen_b, rerun_a, rerun_b):
    """Freeze each cohort from the original polls, even when the new votes differ."""
    screens = (screen_a,screen_b)
    pilots = [analyze(rows) for rows in screens]
    if any('screen' not in p for p in pilots):
        raise ValueError('two complete screens are required')
    splits = [set(p['screen']['splits']) for p in pilots]
    union = splits[0] | splits[1]
    shared = splits[0] & splits[1]
    chosen = {r['case'] for r in follow_up_issues(union)}
    if not chosen:
        raise ValueError('neither screen produced a split')
    expected = {(key,mode) for key in chosen for mode in PANELS}
    result = dict(selected=sorted(chosen),both_split=sorted(shared),models={})
    for index, (label, rows) in enumerate([('first',rerun_a),('second',rerun_b)]):
        if (len(rows)!=len(expected) or {(r['case'],r['mode']) for r in rows}!=expected
                or any(r['calls']!=10 or r['credits']!=10 for r in rows)):
            raise ValueError('incomplete or unpaired confirmation')
        initial = {r['case']:r['initial'] for r in screens[index]}
        mismatches = {m:sum(r['initial']!=initial[r['case']] for r in rows if r['mode']==m)
                      for m in PANELS}
        matched = changes(rows)['shared']
        result['models'][label] = dict(
            pilot=pilots[index], comparison_cost=analyze(rows)['cost'], initial_mismatches=mismatches,
            own_splits=_group(rows,splits[index]), both_split=_group(rows,shared),
            all_selected=_group(rows,chosen),
            boundary_pairs={m:r['final_boundaries'] for m,r in matched.items()})
    def replicated(cohort):
        models = result['models'].values()
        if any(not m[cohort] for m in models):
            return None
        return [mode for mode in PROCEDURES if all(m[cohort][mode]['peer_gain'] for m in models)]
    result['replicated_on_own_splits'] = replicated('own_splits')
    result['replicated_on_common_splits'] = replicated('both_split')
    return result


def table(result):
    lines = [f"{len(result['selected'])} selected rosters, {len(result['both_split'])} split on both screens"]
    for name, model in result['models'].items():
        split_count = len(model['pilot']['screen']['splits'])
        lines.extend(['',f'### {name.capitalize()} model',
                      f"Screen calls {model['pilot']['cost']['calls']}, "
                      f"split polls {split_count}, comparison calls {model['comparison_cost']['calls']}",'',
                      '| Group | Procedure | Cases | Correct before / after | Wrong | Unsafe | Pending | Peer gain |',
                      '|---|---|---:|---:|---:|---:|---:|---|'])
        for group in ('own_splits','both_split','all_selected'):
            for mode,r in model[group].items():
                gain = ('yes' if r['peer_gain'] else 'no') if mode in PROCEDURES else '-'
                lines.append(f"| {group} | {mode} | {r['cases']} | {r['correct_before']} / "
                             f"{r['correct']} | {r['wrong']} | {r['unsafe_release']} | "
                             f"{r['unresolved']} | {gain} |")
    for key in ('replicated_on_own_splits','replicated_on_common_splits'):
        modes = result[key]
        answer = 'no eligible cases for at least one model' if modes is None else ', '.join(modes) or 'none'
        lines.append(f"\n{key.replace('_',' ')} = {answer}")
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('screen_a','screen_b','rerun_a','rerun_b'):
        parser.add_argument(name,type=Path,help='exported CSV or complete local batch directory')
    parser.add_argument('--table',action='store_true',help='render as Markdown')
    args = parser.parse_args()
    try:
        sources = (args.screen_a,args.screen_b,args.rerun_a,args.rerun_b)
        if len({p.resolve() for p in sources})!=4:
            raise ValueError('choose distinct inputs in the same model order')
        result = compare(*(read_metrics(p) if p.is_file() else verify(p) for p in sources))
        print(table(result) if args.table else json.dumps(result,indent=2))
    except (OSError,sqlite3.Error,KeyError,ValueError,TypeError) as error:
        parser.error(str(error))


if __name__=='__main__':
    main()
