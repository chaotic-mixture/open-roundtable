"""Create a self-contained decision explorer from validated, closed-field ballots."""
from hashlib import sha256
import io
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from examples.civic_cases import SEATS
from examples.revote_compare import CONTRASTS, PATHS
from examples.revote_design import CASES, KEYS, calculate, side

HERE = Path(__file__).resolve().parent
FIELDS = ('matched', 'correct', 'wrong', 'unknown', 'changes', 'WC', 'CW', 'UC', 'UW', 'missing',
          'pending', 'ties', 'incomplete', 'settled', 'lost', 'reviews')
USAGE = ('calls', 'credits', 'tokens', 'ms', 'missing_usage')


def view_data(panels, usage):
    cases = {case.name: dict(options=case.options, brief=case.brief, note=calculate(case),
                             claims=case.claims, key=KEYS[case.name]) for case in CASES}
    groups = []
    for t in panels:
        paths = {}
        for arm in PATHS:
            ballots = []
            for s in SEATS:
                source = next(r for r in t.polls[arm] if r['member'] == s)
                answer = t.answers[arm].get(s)
                # SQLite returns canonical keys. CSV uses column order. Render identical bytes for both.
                ballot = {k: answer[k] for k in ('vote', 'facts', 'reason')} if answer else None
                ballots.append(dict(status=source['status'], ballot=ballot))
            paths[arm] = dict(decision=t.decisions[arm], ballots=ballots,
                              **{k: t.metrics[arm][k] for k in FIELDS},
                              **{k: t.work[arm][k] for k in USAGE})
        labels = {a+'_'+b: t.compare(a, b) for a, b in CONTRASTS}
        groups.append(dict(issue=t.block.case.name, repeat=t.repeat, mode=t.block.condition, comparisons=labels,
                           complete=t.complete, gate=t.trigger, paths=paths,
                           sides=[side(t.block.case, t.repeat, name) for name in SEATS]))
    return dict(cases=cases, trials=groups, members=SEATS, usage=usage)


def render(panels, usage, language='en', *, extra=None, check=None):
    if language not in ('en', 'zh'):
        raise ValueError('unsupported language')
    root = view_data(panels, usage)
    if extra is not None:
        from examples.revote_priorities import emphasis
        additional = view_data(extra, check['usage'])
        additional['cases'] = {t.block.case.name: additional['cases'][t.block.case.name] for t in extra}
        for t, row in zip(extra, additional['trials'], strict=True):
            row['roles'] = [emphasis(t.block.case, t.repeat, seat) for seat in SEATS]
        root.update(priority=additional, combined=check['combined_physical'])
    data = json.dumps(root, ensure_ascii=True, separators=(',', ':'))
    template = (HERE/'revote_view.html.in').read_text(encoding='utf8')
    return template.replace('__LANG__', language).replace('__DATA__', data.replace('<', r'\u003c'))


README = """# Open Roundtable · Prospective six-seat reviews

Extract this directory. Open index.html locally and select English or 中文.
Python 3.11+ can check the exported decisions, paired scores, prompts and costs offline.

    python -I -B verify.py

The paired report reuses first votes. Never add path totals. The expert is a
non-voting calculator. It receives one internal credit per distinct input.
revote_plan.json holds the public cases, keys, dispatch order and instructions.
The verifier rebuilds the closed prompts from these inputs and accepted votes.
No account access or installation is required. Public exports cannot prove
real-time dispatch, provider identity, elapsed time or final billing.

解压后打开 index.html，选择中文。运行上方命令可独立核对触发规则、
提示词、事实统计和内部扣记。revote_plan.json 包含原题、答案、次序和指令。
路径共用首投，消耗不能相加。服务方最终扣费仍需账单核对。
"""


def bundle(path, outputs):
    names = ('revote_registration.json', 'revote_plan.json', 'revote_turns.csv', 'revote_gates.csv', 'revote_metrics.csv',
             'revote_usage.json', 'summary.md', 'summary.json', 'index.html')
    contents = {name: outputs[name] for name in names}
    if 'revote_priority_usage.json' in outputs:
        for name in names[:6]:
            if name.startswith('revote_'):
                key = name.replace('revote_', 'revote_priority_', 1)
                contents[key] = outputs[key]
    contents['verify.py'] = (HERE/'revote_verify.py').read_text(encoding='utf8')
    contents['README.md'] = README
    data = io.BytesIO()
    with ZipFile(data, 'w') as z:
        for name, text in contents.items():
            info = ZipInfo('phase3-revote/'+name)
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            info.create_system = 3
            z.writestr(info, text.encode())
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as f:
        f.write(data.getvalue())
    return sha256(data.getvalue()).hexdigest()
