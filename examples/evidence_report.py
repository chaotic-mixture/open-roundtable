"""Recompute Phase 3 source and preference comparisons. Never contact a provider."""
import argparse
from collections import Counter
from hashlib import sha256
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from examples.civic_audit import csv_text, export_turns, prefix, read_turns, replay, validate
from examples.civic_compare import work
from examples.civic_report import checks, costs, table
from examples.evidence_compare import (
    CONTRASTS, conditional_reviews, metrics, split_checkpoint, summary, trials,
)
from examples.evidence_run import ARMS, LIMIT, PROBE, SEATS, STUDY, canonical, digest, messages

HERE = Path(__file__).resolve().parent
PUBLIC_FILES = ('evidence_turns.csv', 'evidence_probe.csv', 'evidence_metrics.csv',
                'evidence_comparisons.csv', 'evidence_usage.json', 'summary.md',
                'summary.json', 'index.html')


def bundle(path, outputs):
    """A reproducible offline export. Do not traverse the journal or the destination directory."""
    table = json.loads(outputs['evidence_usage.json'])
    checkpoint = table.get('checkpoint')
    n = checkpoint['trials'] if checkpoint else 12
    title = 'Checkpoint' if checkpoint else 'Full study'
    items = {name: outputs[name] for name in PUBLIC_FILES}
    items['verify.py'] = (HERE/'evidence_checkpoint'/'verify.py').read_text(encoding='utf8')
    items['README.md'] = f"""# Open Roundtable · Phase 3 · {title}

{n} of 12 trials finished. Each trial keeps six seats and requires four votes.
Extract the archive, open `index.html` offline and select English or 中文.
See `summary.md` for the results and limitations. The separate format test
and any unfinished trials are excluded from all paired comparisons.

Run `python -I -B verify.py` in this folder with Python 3.11 or later.
The verifier needs only the standard library. It checks four CSV hashes and
independently recomputes the schedule, matched factual scores, decisions,
differences and work from the public tables. A match establishes internal
consistency. Service identities, dispatch and final billing cannot be verified
from these exports. Do not add private journals or credentials.

已跑完 {n}/12 组。解压后打开 `index.html`，右上角可切换中文。
在同一目录用 Python 3.11 或更新版本运行 `python -I -B verify.py`，无需联网。
脚本重算事实得分、四票门槛、逐组差值和用量。样题和未跑完的组均不计入配对得分。
公开数据只能核对内部一致性，不能证明上游模型身份或最终账单。
"""
    data = io.BytesIO()
    with ZipFile(data, 'w') as archive:
        for name, body in items.items():
            # Fixed metadata makes two exports of the same data byte-identical on one runtime.
            entry = ZipInfo('phase3-evidence/' + name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, body.encode('utf8'), compress_type=ZIP_DEFLATED)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data.getvalue())
    return sha256(data.getvalue()).hexdigest()


def input_source(folder=None, *, checkpoint=False):
    """Keep the frozen checkpoint separate from any subsequent completed data."""
    if folder is not None:
        return folder, checkpoint
    if checkpoint or not (HERE/'evidence_turns.csv').is_file():
        return HERE/'evidence_checkpoint', True
    return HERE, False


def progress(folder):
    """Expose neither partial scores nor provider text while monitoring an unfinished run."""
    rows, reserved, total = prefix(folder, STUDY)
    last = rows[-1] if rows else None
    return dict(scheduled=total, recorded=len(rows), completed_trials=len(rows)//(len(ARMS)*len(SEATS)),
                statuses=dict(Counter(r['status'] for r in rows)), reserved=reserved,
                last_recorded=({k: last[k] for k in ('repeat', 'issue', 'arm', 'member', 'status',
                                                      'attempted', 'input', 'output', 'ms') if k in last}
                               if last else None),
                physical=work(rows), ledger_saved=(folder/'ledger.sqlite3').is_file())


def prompt(panels, case, repeat, arm, member):
    """Rebuild exactly what one seat could see using only the closed public codes."""
    p = next((p for p in panels if (p.issue.name, p.repeat) == (case, repeat)), None)
    if p is None or arm not in ARMS or member not in SEATS:
        raise ValueError('unknown trial, path or member')
    row = next(r for r in p.rows if r['member'] == member and r['arm'] == arm)
    if not row['attempted']:
        raise ValueError('no inference attempt recorded')
    return messages(p.issue, repeat, arm, member, p.answers['first'])


def request_digests(panels):
    """Include even reservations for skipped slots. A digest is not a provider signature."""
    requests = []
    for p in panels:
        for r in p.rows:
            msg = None if r['status'] == 'skipped' else messages(
                p.issue, p.repeat, r['arm'], r['member'], p.answers['first'])
            requests.append([r['member'], msg, LIMIT])
    return digest(requests)


def contrasts(panels):
    for p in panels:
        for arm, base in CONTRASTS:
            yield dict(issue=p.issue.name, repeat=p.repeat, arm=arm, base=base,
                       signal=p.signal(arm, base), **p.comparison(arm, base))


def compact(data):
    return table('Path|Matched|C/W/U|Vote diff.|Priority diff.|Pending|Calls|Credits|Tokens|Seconds',
                 ((a, row['matched'], checks(row), row['vote_differences'], row['priority_differences'],
                   f"{row['pending']}/{row['panels']}", row['calls'], row['credits'],
                   row['tokens'], f"{row['ms']/1000:.3f}") for a, row in data['paths'].items()))


def differences(data):
    return table('Treatment - reference|Correct|Wrong|U|Pending|Missing|Calls|Tokens|Gains / equal / worse / partial',
                 ((k, *(f"{v['delta_'+field]:+d}" for field in
                         ('correct', 'wrong', 'unknown', 'pending', 'missing', 'calls', 'tokens')),
                   '/'.join(str(n) for n in v['signals'].values())) for k, v in data['comparisons'].items()))


def review_table(data):
    lines = ['## Exploratory replay of conditional reviews',
             'These rules were added during collection after inspecting the checkpoint. They were '
             'outside the fixed design. Pending means no option received four first votes. '
             'Conflict means at least one claim received both T and F. U alone cannot trigger it. '
             'Both rules require at least two first voters. A triggered trial uses the selected '
             'review even if it fails. Other trials stop at the first poll. Pooled cannot be chosen '
             'after a first vote. No additional calls were made.']
    rows = []
    for name, info in data['exploratory_reviews'].items():
        selected = ', '.join(f"{x['issue']} {x['repeat']}" for x in info['selected'])
        lines.append(f"**{name.title()}** selected {len(info['selected'])} trials ({selected or 'none'}).")
        for branch, v in info['paths'].items():
            always = data['paths'][branch]
            forgone = f"{always['WC']-v['WC']} / {always['CW']-v['CW']}"
            rows.append((name, branch, checks(v), forgone, v['vote_differences'], v['pending'],
                         v['resolved'], v['lost'], v['reversed'], v['missing'], v['calls'],
                         v['credits'], v['tokens'], f"{v['ms']/1000:.3f}"))
    lines.append(table('Trigger|Review|C/W/U|Skipped W to C / C to W|Changed votes|Pending|Resolved|Newly pending|'
                       'Reversed|Missing|Calls|Credits|Known tokens|Seconds', rows))
    lines.append('Use the same matched factual population as the six paths. Skipped counts are the '
                 'corrections missed and regressions avoided relative to always reviewing. Resolved, newly pending '
                 'and reversed refer to changes from the first decision. Costs include the original '
                 'poll in every trial. The replay assumes stopping early would leave later trials unchanged.')
    return lines


def markdown(data, panels, probe):
    paths, physical = data['paths'], data['physical']
    first = paths['first']
    header = 'Path|Calls|Credits|Input|Output|Tokens|Seconds|Usage missing|Above request|USD delta|CNY est.'
    lines = [
        '# Source reports and anonymous priorities',
        f"Trials with six seats each · {first['panels']}. Trials with all 36 valid ballots · {first['complete']}. "
        f"{first['matched']} of {first['panels']*len(SEATS)} member-trials are valid on every path. "
        'Only those members enter the paired scores below. C, W and U mean correct, wrong and unknown '
        'against the full records. Policy choices have no answer key.',
        '## Comparing paths',
        compact(data),
        'Differences use the initial split-information poll. Only private, facts, views and both are revotes. '
        'Pooled is a fresh one-round poll with both reports. Pending counts include every trial at a '
        'fixed threshold of four, using each path’s own valid ballots. Each review path pays for its first poll.',
        differences(data),
        'Positive deltas indicate a higher count. A gain requires a complete trial with improvement in '
        'correct, wrong or pending counts and no deterioration in the other two. The final column counts '
        'trial signals. The two branches of a fork are parallel samples.',
        '### Do the contributions of sources and preferences add up?',
        table('Case|Correct|Wrong|Unknown|Pending|Tokens',
              ((case, *(f"{s['interaction'][k]:+d}" for k in
                        ('correct', 'wrong', 'unknown', 'pending', 'tokens')))
               for case, s in {'all': data, **data['topics']}.items())),
        'These are differences of differences. Subtract the gain from adding a report privately '
        'from the gain when peer priorities are visible. An overlap in the gaps each input can fill '
        'can produce a negative interaction. The sign alone cannot identify persuasion.',
        '## Where did correct answers come from?',
        table('Path|A to B / B to A|W to C / C to W|U to C / U to W|C to U / W to U|'
              'Without required evidence C/W/U|With required evidence C/W/U',
              ((a, f"{s['AB']}/{s['BA']}", f"{s['WC']}/{s['CW']}", f"{s['UC']}/{s['UW']}",
                f"{s['CU']}/{s['WU']}",
                f"{s['unsupported_correct']}/{s['unsupported_wrong']}/{s['appropriate_unknown']}",
                f"{s['supported_correct']}/{s['supported_wrong']}/{s['supported_unknown']}")
               for a, s in paths.items())),
        'W to C is a correction. U to C fills a gap. U is appropriate where the required report is absent. '
        'Availability does not show that a voter actually used a source.',
        table('Required source|'+'|'.join(ARMS),
              ((source, *(checks(v[a]) for a in ARMS)) for source, v in data['by_source'].items())),
        'Own needs the local report, other needs only the second report and joint needs both. '
        'Each cell gives C/W/U. For pooled, own still identifies the first of the two reports.',
        '## Missing ballots and sensitivity',
        table('Path|All valid|Missing|All C/W/U|Tied|Incomplete|Pending on matched voters|'
              'Within request C/W/U',
              ((a, v['A']+v['B'], v['missing'], f"{v['all_correct']}/{v['all_wrong']}/{v['all_unknown']}",
                v['ties'], v['incomplete'], v['pending_on_common'], checks(data['within_limit'][a]))
               for a, v in paths.items())),
        f"Within request retains {data['within_limit']['first']['matched']} matched member-trials "
        'whose six output counts each fit 512 tokens. A matched-voter retally keeps the threshold '
        'of four. Neither sensitivity measure changes charged work or earlier exposure.',
        '### Complete trials only',
        compact(data['complete']) if data['complete'] else 'No trial had every ballot.',
        '### How much can missing rows alone change the difference?',
        table('Treatment - reference|Correct range|Wrong range|Unknown range|Pending range',
              ((k, *(f"{low:+d} to {high:+d}" for low, high in values.values()))
               for k, values in data['bounds'].items())),
        'This supplementary check uses all recorded answers. Allow each missing ballot to contribute '
        'zero to three of each kind of check and an incomplete decision to finish tied or resolved. '
        'Each interval varies one count at a time and keeps observed answers fixed. These are arithmetic '
        'bounds, not confidence intervals. An unobserved first vote could also have changed later answers.',
        '## Per case',
    ]
    for case, topic in data['topics'].items():
        repeated = [name for name, c in topic['comparisons'].items() if c['repeatable']]
        pooled = topic['comparisons']['pooled-facts']
        lines.extend([f'### {case.title()}', compact(topic), differences(topic),
                      'Repeatable gains within this case include ' + (', '.join(repeated) or 'none') +
                      f". Pooled met or improved all three outcomes with fewer calls than facts in "
                      f"{pooled['cheaper_noninferior']} of {pooled['panels']} trials."])
    def ballot(p, arm):
        v = p.tally(arm)
        return f"{p.decisions[arm]} ({v['A']}/{v['B']}/{v['missing']})"
    lines.extend([
        '### Decisions with A votes, B votes and missing seats',
        table('Issue|Repeat|'+'|'.join(ARMS),
              ((p.issue.name, p.repeat, *(ballot(p, a) for a in ARMS)) for p in panels)),
        '## Individual results and concentration',
        table('Member|Matched|'+'|'.join(ARMS),
              ((s, v['paired']['first']['matched'], *(checks(v['paired'][a]) for a in ARMS))
               for s, v in data['members'].items())),
        '### Excluding one seat from individual scores',
        table('Excluded|Matched|'+'|'.join(ARMS),
              ((s, v['first']['matched'], *(checks(v[a]) for a in ARMS)) for s, v in data['without'].items())),
        'All entries give C/W/U. This deletion leaves the original preferences visible to the other '
        'members. It cannot predict what would happen in a smaller panel.',
        '## Recorded work',
        table(header, [costs(a, s) for a, s in paths.items()] +
              [costs('Physical study', physical), costs('Separate format exercise', probe)]),
        '### Physical work by seat, excluding the format exercise',
        table(header, [costs(name, info['work']) for name, info in data['members'].items()]),
        '### Physical work by poll',
        table(header, [costs(a, s) for a, s in data['phases'].items()]),
        f"The physical study includes {physical['local_calls']} local calls. "
        f"Cache figures were available on {physical['cache_readings']} receipts. "
        f"{physical['wallet_readings']} relay windows exposed wallet movements, which may include unrelated "
        f"activity. {physical['direct_readings']} direct receipts support a cost estimate at "
        '[DeepSeek off-peak rates](https://api-docs.deepseek.com/zh-cn/quick_start/pricing/). '
        'A blank reading is unknown. Credits are local work units. Summed request time includes '
        'route checks and excludes downtime between invocations.',
        '## Limits',
        'This is one small, repeated panel of service labels. A gateway label does not establish model '
        'identity or independent operators. The preference treatment shares a vote and one priority only. '
        'The reports come from a fixed catalog with permission to share them. This exercise does not '
        'measure acquisition cost, upstream verification, free debate or the social value of a policy.',
    ])
    if 'exploratory_reviews' in data:
        lines.extend(review_table(data))
    return '\n\n'.join(lines) + '\n'


def files(rows, probe, *, checkpoint=False):
    validate(probe, PROBE)
    scoring, tail = split_checkpoint(rows) if checkpoint else (rows, [])
    data = summary(scoring, checkpoint=checkpoint)
    panels = trials(scoring, checkpoint=checkpoint)
    if not checkpoint:
        data['exploratory_reviews'] = conditional_reviews(panels)
    probe_cost = work(probe)
    items, comparisons = list(metrics(panels)), list(contrasts(panels))
    outputs = {'evidence_turns.csv': export_turns(rows, STUDY, allow_prefix=checkpoint),
               'evidence_probe.csv': export_turns(probe, PROBE),
               'evidence_metrics.csv': csv_text(items, list(items[0])),
               'evidence_comparisons.csv': csv_text(comparisons, list(comparisons[0]))}
    protocol = (HERE.parent / 'docs' / 'EVIDENCE_PROTOCOL.md').read_text(encoding='utf8')
    usage = dict(design_sha256=digest(STUDY.design()), probe_design_sha256=digest(PROBE.design()),
                 protocol_sha256_lf=sha256(protocol.encode()).hexdigest(),
                 prompts_sha256=request_digests(panels),
                 files_sha256_lf={k: sha256(v.encode()).hexdigest() for k, v in outputs.items()},
                 physical=data['physical'], statuses=data['statuses'], phases=data['phases'],
                 per_member={s: m['work'] for s, m in data['members'].items()},
                 probe=dict(work=probe_cost, statuses=dict(Counter(r['status'] for r in probe))))
    notice = ''
    if checkpoint:
        total = sum(len(ss)*len(aa) for _, _, ss, aa in STUDY.plan())
        actual = work(rows)
        info = dict(recorded=len(rows), scored_slots=len(scoring), without_receipts=total-len(rows),
                    trials=len(panels), unfinished_work=work(tail), total_recorded_work=actual,
                    statuses=dict(Counter(r['status'] for r in rows)))
        usage['checkpoint'] = data['checkpoint'] = info
        notice = (f"> **Checkpoint.** {len(panels)}/12 trials finished. The tables and prompt fingerprint "
                  f"below cover {len(scoring)} slots. Additional rows from an unfinished trial · {len(tail)}. "
                  f"Across all recorded slots there were {actual['calls']} "
                  f"attempts, {actual['credits']} credits and {actual['tokens']:,} known tokens. "
                  f"{total-len(rows)} slots have no recorded result. No missing results were imputed. "
                  "The study has no final ledger audit in checkpoint mode.\n\n")
    outputs['evidence_usage.json'] = json.dumps(usage, indent=2) + '\n'
    outputs['summary.json'] = json.dumps(data, indent=2) + '\n'
    outputs['summary.md'] = notice + markdown(data, panels, probe_cost)
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--journal', type=Path, help='verify both private SQLite files for the study')
    parser.add_argument('--progress', type=Path, help='inspect reservations and receipts only, read-only')
    parser.add_argument('--checkpoint', action='store_true',
                        help='allow a validated prefix and score only finished trials')
    parser.add_argument('--from-export', type=Path, help='read both CSVs from this directory')
    parser.add_argument('--probe-journal', type=Path, help='separate format exercise directory')
    parser.add_argument('--prompt', nargs=4, metavar=('ISSUE', 'REPEAT', 'ARM', 'MEMBER'),
                        help='show the exact messages reconstructed for one inference')
    parser.add_argument('--out', type=Path, help='write the offline report into a new directory')
    parser.add_argument('--bundle', type=Path, help='create a new offline ZIP with a standalone verifier')
    parser.add_argument('--language', choices=('en', 'zh'), default='en')
    args = parser.parse_args()
    if args.progress:
        if any((args.journal, args.probe_journal, args.prompt, args.out, args.bundle,
                args.checkpoint, args.from_export)):
            parser.error('use --progress separately from a final export')
        print(json.dumps(progress(args.progress), indent=2))
        return
    if bool(args.journal) != bool(args.probe_journal):
        parser.error('specify both study and format journals, or neither for the public data')
    if args.from_export and args.journal:
        parser.error('choose one input source')
    try:
        if args.journal:
            if args.checkpoint:
                rows, reserved, _ = prefix(args.journal, STUDY)
                if reserved:
                    print('In-flight or uncertain request excluded:', reserved)
            else:
                rows = replay(args.journal, STUDY)
            probe = replay(args.probe_journal, PROBE)
        else:
            root, args.checkpoint = input_source(args.from_export, checkpoint=args.checkpoint)
            rows = read_turns(root/'evidence_turns.csv', STUDY, allow_prefix=args.checkpoint)
            probe = read_turns(root/'evidence_probe.csv', PROBE)
        scoring = split_checkpoint(rows)[0] if args.checkpoint else rows
        if args.prompt:
            issue, repeat, arm, seat = args.prompt
            print(canonical(prompt(trials(scoring, checkpoint=args.checkpoint), issue, int(repeat), arm, seat)))
        if args.out or args.bundle:
            from examples.evidence_view import render
            outputs = files(rows, probe, checkpoint=args.checkpoint)
            outputs['index.html'] = render(rows, args.language, checkpoint=args.checkpoint)
        if args.out:
            args.out.mkdir(parents=True, exist_ok=False)
            for name, data in outputs.items():
                (args.out/name).write_text(data, encoding='utf8', newline='')
        if args.bundle:
            print('ZIP SHA-256', bundle(args.bundle, outputs))
        if not args.prompt:
            if args.checkpoint:
                print(f'CHECKPOINT: {len(scoring)} of {len(rows)} recorded slots in finished trials')
            print(compact(summary(scoring, checkpoint=args.checkpoint)))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
