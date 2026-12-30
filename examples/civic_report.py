"""Recompute the mixed-panel comparison offline from the public CSV or the original journal."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from examples.civic_audit import csv_text, export_turns, read_turns, replay
from examples.civic_cases import ARMS, ISSUES, LIMIT, SEATS, digest
from examples.civic_compare import metrics, summary, trials, work
from examples.civic_run import design

DEFAULT = Path(__file__).with_name('civic_turns.csv')


def table(head, data):
    columns = head.split('|')
    return '\n'.join(['| ' + ' | '.join(columns) + ' |', '| ' + ' | '.join(['---']*len(columns)) + ' |']
                     + ['| ' + ' | '.join(map(str, row)) + ' |' for row in data])


def rate(n, total):
    return f'{n}/{total} ({100*n/total:.1f}%)' if total else '—'


def checks(row):
    return f"{row['correct']}/{row['wrong']}/{row['unknown']}"


def transition(name, s):
    return (name, rate(s['changes'], s['matched']), f"{s['AB']}/{s['BA']}",
            checks(s), f"{s['WC']}/{s['CW']}", f"{s['UC']}/{s['UW']}",
            f"{s['CU']}/{s['WU']}", rate(s['pending'], s['panels']),
            f"{s['ties']}/{s['incomplete']}", f"{s['resolved_now']}/{s['newly_pending']}/{s['reversed']}")


def costs(name, s):
    return (name, s['calls'], s['credits'], s['input'], s['output'], s['tokens'],
            f"{s['ms']/1000:.3f}", s['missing_usage'], s['over_limit'],
            s['wallet_delta_usd'] or '—', s['direct_estimate_cny'] or '—')


def ballot(panel, arm):
    c = panel.counts(arm)
    return f"{c['A']}:{c['B']}:{c['missing']}"


def markdown(rows):
    panels = trials(rows)
    report = summary(rows)
    paths, physical = report['paths'], report['physical']
    topics, groups = report['topics'], report['groups']
    complete = paths['first']['panels'] - sum(s['signals'].get('partial', 0) for s in topics.values())
    path_header = ('Strategy|Changed|A→B / B→A|C/W/U|W→C / C→W|U→C / U→W|C→U / W→U|'
                   'Pending|Tie / incomplete|Resolved / lost / reversed')
    cost_header = ('Path|Calls|Credits|Input|Output|Tokens|Seconds|Usage missing|'
                   'Above cap|Observed USD Δ|Direct CNY est.')
    def breakdown(sets):
        return table('Group|Trials|Matched seats|First C/W/U|Private C/W/U|Peers C/W/U|'
                     'Pending F/P/H|Changes P/H|Additional tokens H vs P',
                     ((key, part['first']['panels'], part['first']['matched'],
                       *(checks(part[a]) for a in ARMS),
                       '/'.join(str(part[a]['pending']) for a in ARMS),
                       f"{part['private']['changes']}/{part['peers']['changes']}",
                       part['peers']['tokens'] - part['private']['tokens'])
                      for key, part in sets.items()))

    lines = [
        '# Mixed-model vote and revote comparison',
        f"{len(panels)} fictional panels, {len(SEATS)} seats and three factual checks per valid vote. "
        f"Panels with all 18 valid ballots numbered {complete} out of {len(panels)}. "
        f"Across the batch, {paths['first']['matched']} of {len(panels)*len(SEATS)} seat-trials "
        "have all three ballots. Preferences have no answer key.",
        '## Matched outcomes',
        'F = first vote, P = private revote, H = revote after hearing peers. '
        'C = correct check, W = false assertion, U = insufficient evidence. Only W→C is a correction. '
        'The first three rows use the same initial ballot as reference. The last compares parallel reviews. '
        'An issue needs four matching ballots. Pending includes 3–3 ties and failures to reach four with missing votes. '
        'Resolved, lost and reversed count full-panel outcome changes relative to the reference.',
        table(path_header, [transition(a, paths[a]) for a in ARMS]
              + [transition('private → peers', report['private_to_peers'])]),
        '### All submitted ballots',
        'The following counts include voters missing from another arm. Compare paired changes above to avoid confusing attrition with improvement.',
        table('Strategy|Valid|Missing|Correct|Wrong|Unknown|Pending|Pending with common voters',
              ((a, s['A']+s['B'], s['missing'], s['all_correct'], s['all_wrong'], s['all_unknown'],
                s['pending'], s['pending_on_common'])
               for a, s in paths.items())),
        'The last column removes ballots from voters missing in another arm and retains the original '
        'four-vote threshold. This tests sensitivity to uneven coverage. It cannot undo exposure to '
        'an initial opinion from a member who later failed to submit a valid ballot.',
        '### Each review paired with its own initial ballots',
        'These counts include every observed transition, even when the third ballot is missing. '
        'The two reviews can have different voters here.',
        table('Review|Changed|A→B / B→A|W→C / C→W|U→C / U→W|C→U / W→U',
              ((a, rate(s['pair_changes'], s['pair_matched']), f"{s['pair_AB']}/{s['pair_BA']}",
                f"{s['pair_WC']}/{s['pair_CW']}", f"{s['pair_UC']}/{s['pair_UW']}",
                f"{s['pair_CU']}/{s['pair_WU']}") for a, s in paths.items() if a != 'first')),
        '### Only complete six-seat trials',
        (table(path_header, [transition(a, report['complete'][a]) for a in ARMS])
         if report['complete'] else 'No trial had all 18 valid ballots.'),
        '### Output limit sensitivity',
        f"Restrict individual transitions to matched seat-trials with all three reported outputs "
        f"at or below {LIMIT}. This changes neither credits nor decisions. Other voters may still "
        "have heard an answer that exceeded the limit. The requests cannot enforce upstream billing.",
        table('Path|Matched|Changed|C/W/U|W→C / C→W|U→C / U→W',
              ((arm, s['matched'], s['changes'], checks(s), f"{s['WC']}/{s['CW']}",
                f"{s['UC']}/{s['UW']}") for arm, s in report['within_request_limit'].items())),
        '## Conditions',
        breakdown(groups),
        breakdown(report['splits']),
        breakdown({key: item['paths'] for key, item in topics.items()}),
        '### Distributed survey evidence',
        'Exploratory breakdown by the evidence needed. Own uses the survey the voter received, '
        'other uses the opposite survey and both requires combining the two. '
        'A correct response may be a guess. Only peer-authored ballots are added on review.',
        table('Source|F C/W/U|P C/W/U|H C/W/U|H fixes / regressions|H unknown to correct / wrong',
              ((key, *(checks(v[a]) for a in ARMS), f"{v['peers']['WC']}/{v['peers']['CW']}",
                f"{v['peers']['UC']}/{v['peers']['UW']}")
               for key, v in report['survey_checks'].items())),
        '### Which claims did the other voters make?',
        'Exploratory. For each matched check, look at all other valid first ballots. Ignore U '
        'when classifying the testimony. Silent means no assertion. These labels require the answer '
        'key and cannot be used as a live trigger. Agreement does not establish who influenced whom.',
        table('Other assertions|First C/W/U|Private C/W/U|Peers C/W/U|P fixes / regressions|H fixes / regressions',
              ((key, *(checks(v[a]) for a in ARMS),
                *(f"{v[a]['WC']}/{v[a]['CW']}" for a in ARMS[1:]))
               for key, v in report['testimony'].items())),
        '### Per trial',
        'Each ballot cell gives A votes, B votes and missing seats. C/W/U counts use the common seats within that trial. '
        'A loss means at least one predeclared condition worsened against one or both alternatives. '
        'Partial trials do not meet the six-seat completeness requirement.',
        table('Issue|Repeat|F votes|P votes|H votes|Matched|F C/W/U|P C/W/U|H C/W/U|Signal',
              ((t.issue.name, t.repeat, *(ballot(t, a) for a in ARMS), len(t.common),
                *(checks(t.score(a)) for a in ARMS), t.outcome()) for t in panels)),
        '### Same members across all repeats of each issue',
        'Restrict individual measurements to members with all nine ballots for this issue. '
        'Decisions still use the six-seat rule. The signal column follows the original complete-panel test.',
        table('Issue|Members|F C/W/U|P C/W/U|H C/W/U|Complete trials|Repeated signal',
              ((name, len(s['fixed_seats']), *(checks(s['fixed'][a]) for a in ARMS),
                s['paths']['first']['panels'] - s['signals'].get('partial', 0),
                s['repeatable'] or '—') for name, s in topics.items())),
        '## Consumption',
        'The shared initial poll is counted once in the study total and once on each evaluated path. '
        'Do not add path costs together. Each additional row excludes the first poll. '
        f'The requested output cap was {LIMIT} tokens. Overruns use reported values. '
        'Seconds sum individual turn times including in-turn route checks. Missing usage is excluded from token totals.',
        table(cost_header, [costs(a, paths[a]) for a in ARMS]
              + [costs('additional '+a, report['phases'][a]) for a in ARMS[1:]]
              + [costs('physical study', physical)]),
        f"Of {physical['calls']} attempts, {physical['local_calls']} used local inference. "
        f"Cache counters covered {physical['cache_readings']} calls and {physical['cached']} cached tokens. "
        f"Wallet changes were available on {physical['wallet_readings']} relay windows. "
        f"Estimated direct fees cover {physical['direct_readings']} receipts at "
        "[DeepSeek off-peak rates](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/) "
        "of CNY 0.02, 1 and 4 per million cached input, uncached input and output tokens respectively. "
        "Wallet deltas can include other activity or settlement delays. Unknown charges stay unknown.",
        '### Physical work by seat',
        table(cost_header, [costs(name, s['work']) for name, s in report['members'].items()]),
        table('Seat|Valid|Skipped|Other|Paired trials|Changes P/H|F C/W/U|P C/W/U|H C/W/U',
              ((name, s['statuses'].get('ok', 0), s['statuses'].get('skipped', 0),
                sum(n for k, n in s['statuses'].items() if k not in ('ok', 'skipped')),
                s['paired']['first']['matched'],
                f"{s['paired']['private']['changes']}/{s['paired']['peers']['changes']}",
                *(checks(s['paired'][a]) for a in ARMS)) for name, s in report['members'].items())),
        '## Exploratory selective review',
        'Use the peer branch on triggered trials and stop after the initial vote otherwise. '
        'These are replays, with no additional calls. Only the common seat-trials enter the fact counts.',
        table('Strategy|Reviews|C/W/U|Pending|Calls|Credits|Tokens|Seconds',
              ((a, s['reviews'], checks(s), s['pending'], s['calls'], s['credits'], s['tokens'],
                f"{s['ms']/1000:.3f}") for a, s in {**paths, **report['routes']}.items())),
        '## Options',
        table('Issue|A|B', ((i.name, *i.options) for i in ISSUES)),
        'Six model labels do not establish independent operators or underlying models. '
        'These are paired observations of a small set of constructed issues. '
        'Factual checks score the three explicit answers only. The argument may contradict them.',
        'Study design digest ' + digest(design()),
    ]
    return '\n\n'.join(lines) + '\n'


def evidence(rows, outputs):
    """Hash the portable records and protocol using LF endings on every platform."""
    report = summary(rows)
    protocol_path = Path(__file__).resolve().parents[1] / 'docs' / 'CIVIC_PROTOCOL.md'
    protocol = protocol_path.read_text(encoding='utf8')
    fingerprints = {k: sha256(v.encode()).hexdigest() for k, v in outputs.items()}
    return dict(design_sha256=digest(design()), protocol_sha256_lf=sha256(protocol.encode()).hexdigest(),
                files_sha256_lf=fingerprints, statuses=report['statuses'],
                physical=report['physical'], phases=report['phases'],
                per_member={s: report['members'][s]['work'] for s in SEATS})


def files(rows):
    items = list(metrics(trials(rows)))
    outputs = {'civic_turns.csv': export_turns(rows),
               'civic_metrics.csv': csv_text(items, list(items[0]))}
    outputs['civic_usage.json'] = json.dumps(evidence(rows, outputs), indent=2) + '\n'
    outputs['summary.json'] = json.dumps(summary(rows), indent=2, ensure_ascii=False) + '\n'
    outputs['summary.md'] = markdown(rows)
    return outputs


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group()
    source.add_argument('--run', type=Path, help='verify receipts and the original kernel database')
    source.add_argument('--turns', type=Path, default=DEFAULT, help='recompute from normalized records')
    p.add_argument('--out', type=Path, help='create a fresh directory for local exports')
    p.add_argument('--language', choices=('en', 'zh'), default='en', help='initial viewer language')
    args = p.parse_args()
    rows = replay(args.run) if args.run else read_turns(args.turns)
    if args.out:
        from examples.civic_view import render
        outputs = files(rows)
        outputs['index.html'] = render(rows, include_arguments=bool(args.run), language=args.language)
        args.out.mkdir(parents=True, exist_ok=False)
        for name, data in outputs.items():
            (args.out / name).write_text(data, encoding='utf8', newline='')
    else:
        print(markdown(rows))


if __name__ == '__main__':
    main()
