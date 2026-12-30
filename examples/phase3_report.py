"""Reproduce both six-seat studies, conditional reviews and citation accounting offline."""
import argparse
import json
from pathlib import Path

from examples import civic_audit, civic_report, civic_view
from examples import evidence_citations, evidence_report, evidence_run, evidence_view

HERE = Path(__file__).resolve().parent


def checked(root, exports):
    """Compare normalized results, including the prompt and protocol fingerprints."""
    for name, body in exports.items():
        if name.startswith(('civic_', 'evidence_')):
            if (root / name).read_text(encoding='utf8') != body:
                raise ValueError(f'public export differs from replay: {name}')
    return json.loads(exports['summary.json'])


def comparison(report, *, civic, zh):
    paths = report['paths']
    first = paths['first']
    gates = report['routes'] if civic else report['exploratory_reviews']
    panels = first['panels']
    complete = report['complete']['first']['panels'] if civic else first['complete']
    rows = []

    def add(label, v, reviews):
        changes = v['changes' if civic else 'vote_differences']
        rows.append([label, reviews, f"{changes}/{v['matched']}",
                     f"{v['correct']}/{v['wrong']}/{v['unknown']}",
                     f"{v['WC']}/{v['CW']}/{v['UC']}", v['missing'],
                     f"{v['pending']}/{panels}", f"{v['ties']}/{v['incomplete']}",
                     v['calls'], v['credits'], f"{v['tokens']:,}", f"{v['ms']/1000:.3f}"])

    for arm, values in paths.items():
        add(arm, values, 0 if arm in ('first', 'pooled') else panels)
    for trigger, result in gates.items():
        if civic:
            add(f'{trigger} → peers', result, result['reviews'])
        else:
            for arm, values in result['paths'].items():
                add(f'{trigger} → {arm}', values, len(result['selected']))

    head = ('路径|复投组|票差/配对|对/错/未知|错转对/对转错/未知转对|缺票|未决|平票/缺票未决|调用|credits|已知 tokens|秒'
            if zh else 'Path|Reviews|Vote diff./matched|C/W/U|W→C/C→W/U→C|Missing|Pending|Tie/incomplete|Calls|Credits|Known tokens|Seconds')
    count = f'{complete}/{panels}'
    note = f'各路径均收齐有效票的组数为 {count}。' if zh else f'All paths returned valid votes in {count} trials.'
    table = civic_report.table(head, rows)
    return note + '\n\n' + (table if zh else table.replace('→', '->'))


def markdown(data, zh=False):
    lines = [
        '# 六席圆桌离线复算' if zh else '# Six-seat deliberation replay',
        ('事实分数使用每条路径都有效的相同成员，每人三项。政策无标准答案，六席仍需四票。'
         '缺票与有效票中的未知分开统计。票差以首轮为参照，pooled 是独立新样本。'
         '带箭头的路径只在触发时复投，来自事后重算。各路径共用首轮，消耗不能相加。'
         if zh else
         'Each matched voter supplied three fact checks on every path. C/W/U means correct, wrong or unknown. '
         'Policy has no answer key. Four votes out of six are required even with missing ballots. '
         'Differences use the first vote as reference. Pooled is an independent sample. '
         'Arrows mark retrospective triggers. Path costs share first votes and cannot be added.'),
        '## 混合议题' if zh else '## Mixed issues',
        comparison(data['civic'], civic=True, zh=zh),
        '## 分片材料' if zh else '## Split reports',
        comparison(data['evidence'], civic=False, zh=zh),
        '## 原实验实际消耗' if zh else '## Recorded work',
    ]
    rows = []
    for name in ('civic', 'evidence'):
        w = data[name]['physical']
        rows.append([name, w['calls'], w['credits'], f"{w['tokens']:,}", w['missing_usage'],
                     f"{w['ms']/1000:.3f}", w['wallet_delta_usd'], w['direct_estimate_cny']])
    lines.append(civic_report.table(
        '实验|调用|credits|已知 tokens|缺用量|秒|钱包变动 USD|直连估算 CNY' if zh else
        'Study|Calls|Credits|Known tokens|Missing usage|Seconds|Wallet delta USD|Direct estimate CNY', rows))
    lines.append('表中排除格式预试。请求耗时为累加值。credits 是内部记账单位，钱包差额和直连估算不能证明最终扣费。'
                 if zh else 'Format probes excluded. Seconds sum request times. Credits are internal units. '
                 'Wallet movements and direct estimates cannot establish final provider charges.')
    c = data['citations']
    lines.append('## 非投票专家核算' if zh else '## Non-voting calculation sources')
    lines.append(('新账本回放 {replayed_credits} credits，另记 {expert_credits} 次核算，合计 '
                  '{replay_ledger_credits} credits。{references} 次引用避免了 {avoided_duplicate_posts} '
                  '次重复发布。新增模型调用 {new_model_calls} 次。原始选票保持不变。' if zh else
                  'The new ledger replays {replayed_credits} credits and adds {expert_credits} calculations '
                  'for {replay_ledger_credits} credits in total. {references} references avoid '
                  '{avoided_duplicate_posts} duplicate posts. New model calls = {new_model_calls}. '
                  'Original votes stay intact.').format(**c))
    return '\n\n'.join(lines) + '\n'


def replay(out=None, language='en', *, root=HERE):
    first = civic_audit.read_turns(root / 'civic_turns.csv')
    second = civic_audit.read_turns(root / 'evidence_turns.csv', evidence_run.STUDY)
    probe = civic_audit.read_turns(root / 'evidence_probe.csv', evidence_run.PROBE)
    one, two = civic_report.files(first), evidence_report.files(second, probe)
    data = {'civic': checked(root, one), 'evidence': checked(root, two)}
    if out is not None:
        out.mkdir(parents=True, exist_ok=False)
    data['citations'] = evidence_citations.run(second, save=out / 'citations.sqlite3' if out is not None else None)
    if out is not None:
        one['index.html'] = civic_view.render(first, include_arguments=False, language=language)
        two['index.html'] = evidence_view.render(second, language)
        for name, outputs in (('civic', one), ('evidence', two)):
            folder = out / name
            folder.mkdir()
            for filename, body in outputs.items():
                (folder / filename).write_text(body, encoding='utf8', newline='')
        evidence_report.bundle(out / 'evidence.zip', two)
        (out / 'summary.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                          encoding='utf8', newline='')
        (out / 'summary.md').write_text(markdown(data, language == 'zh'), encoding='utf8', newline='')
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, help='new directory for the reports, viewers, ZIP and SQLite replay')
    parser.add_argument('--language', choices=('en', 'zh'), default='en')
    args = parser.parse_args()
    try:
        data = replay(args.out, args.language)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(markdown(data, args.language == 'zh'), end='')


if __name__ == '__main__':
    main()
