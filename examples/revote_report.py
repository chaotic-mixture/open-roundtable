"""Reconstruct the registered review experiment from public rows or the original ledgers."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from examples import civic_audit as audit, revote_run as run
from examples.civic_cases import LIMIT, SEATS, _unique, digest
from examples.civic_compare import grades, work
from examples.civic_report import table
from examples.civic_run import slot_id
from examples.revote_compare import PATHS, describe, summary, trials
from examples.revote_design import (
    CASES, CONDITIONS, N, REVIEWS, STUDY, calculate, side, source_id,
)

HERE = Path(__file__).resolve().parent
PUBLIC = ('revote_turns.csv', 'revote_gates.csv', 'revote_metrics.csv', 'revote_plan.json', 'revote_usage.json')


def journal(folder, record):
    rows, timing = run.replay(folder, record)
    with closing(audit.read_only(folder/'receipts.sqlite3')) as db:
        start, = db.execute('SELECT created FROM study').fetchone()
        last, = db.execute('SELECT started FROM turns ORDER BY rowid DESC LIMIT 1').fetchone()
    # Journal time covers pauses between slots. End at the last measured request, excluding final replay.
    span = round((datetime.fromisoformat(last) - datetime.fromisoformat(start)).total_seconds()*1000)
    return rows, dict(source_ns=timing, span_ms=span+rows[-1]['ms'])


def prompt_fingerprint(panels, study=STUDY):
    items = []
    notes = {case: calculate(case) for case in CASES}
    for trial in panels:
        for r in trial.rows:
            arm, name = r['arm'], r['member']
            prompt = None
            if study.eligible(arm, name, trial.initial):
                prompt = study.messages(trial.block, trial.repeat, arm, name, trial.initial,
                                        note=notes[trial.block.case])
            slot = slot_id(trial.repeat, trial.block, arm, name)
            items.append((slot, digest([name, prompt, LIMIT])))
    return digest(items)


def gate_rows(panels):
    result = []
    cutoff = 0
    for t in panels:
        decision = run.snapshot(t.initial)
        cutoff += N
        result.append(dict(issue=t.block.case.name, repeat=t.repeat, condition=t.block.condition,
                           cutoff=cutoff, source=source_id(t.block.case),
                           first_sha256=decision['first_sha256'], valid=decision['valid'],
                           A=decision['A'], B=decision['B'], decision=decision['decision'],
                           full=int(decision['full']), selective=int(decision['selective']),
                           full_attempts=sum(r['attempted'] for r in t.polls['full']),
                           selective_attempts=sum(r['attempted'] for r in t.polls['selective'])))
        cutoff += len(REVIEWS)*N
    return result


def metrics(panels):
    return [dict(issue=t.block.case.name, repeat=t.repeat, condition=t.block.condition,
                 path=arm, trigger=int(t.trigger['selective']), complete=int(t.complete),
                 decision=t.decisions[arm], **t.metrics[arm], **t.work[arm])
            for t in panels for arm in PATHS]


def measurement(panels, timing, *, reuse=False):
    expected = set() if reuse else {c.name for c in CASES}
    if (set(timing) != {'source_ns', 'span_ms'} or not isinstance(timing['source_ns'], dict)
            or set(timing['source_ns']) != expected
            or any(type(v) is not int or not 0 <= v < 10**15
                   for v in (timing['span_ms'], *timing['source_ns'].values()))):
        raise ValueError('bad recorded timing')
    rows = [r for t in panels for r in t.rows]
    bill = work(rows)
    posts = len(expected)
    citations = sum(1 + sum(t.trigger[a] for a in REVIEWS) for t in panels)
    if bill['calls'] > citations*N or bill['credits'] > bill['calls']:
        raise ValueError('physical account mismatch')
    return dict(physical=bill, timing=timing, statuses=dict(Counter(r['status'] for r in rows)),
                slots=len(rows), polls=citations, unfunded_slots=len(rows)-citations*N,
                model_credits_left=citations*N-bill['credits'], expert_credits=posts,
                ledger_credits=bill['credits']+posts, citations=citations,
                avoided_repeat_posts=citations-posts,
                by_member={s: work([r for r in rows if r['member'] == s]) for s in SEATS},
                phases={mode: {arm: work([r for t in panels if t.block.condition == mode
                                         for r in t.polls[arm]]) for arm in ('first', *REVIEWS)}
                        for mode in CONDITIONS if any(t.block.condition == mode for t in panels)})


def csv(items):
    return audit.csv_text(items, list(items[0]))


def published(panels, timing, record, *, study=STUDY):
    extra = study != STUDY
    prefix = 'revote_priority_' if extra else 'revote_'
    rows = [r for t in panels for r in t.rows]
    exports = dict()
    exports[prefix+'turns.csv'] = audit.export_turns(rows, study)
    exports[prefix+'gates.csv'] = csv(gate_rows(panels))
    exports[prefix+'metrics.csv'] = csv(metrics(panels))
    # Carry the registered synthetic inputs and dispatch order into the portable audit.
    exports[prefix+'plan.json'] = json.dumps(study.design(), indent=2) + '\n'
    usage = dict(registration_sha256=digest(record), requests_sha256=prompt_fingerprint(panels, study),
                 files_sha256_lf={k: sha256(v.encode()).hexdigest() for k, v in exports.items()},
                 **measurement(panels, timing, reuse=extra))
    exports[prefix+'usage.json'] = json.dumps(usage, indent=2) + '\n'
    return exports


def read_public(folder, record):
    rows = audit.read_turns(folder/PUBLIC[0], STUDY)
    manifest = json.loads((folder/PUBLIC[-1]).read_text(encoding='utf8'), object_pairs_hook=_unique)
    panels = trials(rows)
    outputs = published(panels, manifest['timing'], record)
    for name, expected in outputs.items():
        if (folder/name).read_text(encoding='utf8') != expected:
            raise ValueError('normalized evidence mismatch in ' + name)
    return panels, outputs


def priority_export(main, parent, folder, *, journal=None, source=None, registration=None):
    """Read a separate, conditional follow-up. Never add its ballots to the main comparison."""
    from examples import revote_priorities as extra
    extra.qualify(main)
    record = extra.registered(parent, registration or folder/'revote_priority_registration.json')
    if journal:
        rows, t0, last = extra.execute(journal, source, parent, record)
        span = (datetime.fromisoformat(last)-datetime.fromisoformat(t0)).total_seconds()
        timing = dict(source_ns={}, span_ms=round(span*1000)+rows[-1]['ms'])
    else:
        rows = audit.read_turns(folder/'revote_priority_turns.csv', extra.STUDY)
        raw = (folder/'revote_priority_usage.json').read_text(encoding='utf8')
        timing = json.loads(raw, object_pairs_hook=_unique)['timing']
    panels = extra.panels(rows)
    outputs = published(panels, timing, record, study=extra.STUDY)
    if not journal:
        for name, text in outputs.items():
            if (folder/name).read_text(encoding='utf8') != text:
                raise ValueError('priority evidence mismatch in '+name)
    outputs['revote_priority_registration.json'] = json.dumps(record, indent=2)+'\n'
    return panels, outputs


def priority_results(main, panels, outputs):
    from examples.revote_priorities import emphasis
    primary_rows = [r for group in main for r in group.rows]
    extra_rows = [r for group in panels for r in group.rows]
    aligned = {}
    for arm in PATHS:
        count = Counter()
        for g in panels:
            record = calculate(g.block.case)['records']
            for seat in g.common:
                role = emphasis(g.block.case, g.repeat, seat)
                field = 'total' if role == 'reach' else 'target_count'
                if record['A'][field] == record['B'][field]:
                    raise ValueError('ambiguous comparison of coverage')
                preferred = max(record, key=lambda k: record[k][field])
                answer = g.answers[arm][seat]
                count['matched'] += 1
                count['reason'] += answer['reason'] == role
                count['vote'] += answer['vote'] == preferred
        aligned[arm] = {k: count[k] for k in ('matched', 'reason', 'vote')}
    combined = work(primary_rows+extra_rows)
    if combined['calls'] > 378 or combined['calls']-combined['local_calls'] > 315:
        raise ValueError('combined ceiling')
    return dict(**describe(panels), parallel_reviews=parallel_reviews(panels),
                by_case={b.case.name: describe([t for t in panels if t.block == b])
                         for b in dict.fromkeys(t.block for t in panels)},
                alignment=aligned, usage=json.loads(outputs['revote_priority_usage.json']),
                combined_physical=combined)


def rate(count, n):
    return f'{count}/{n} ({100*count/n:.1f}%)'


def parallel_reviews(panels):
    """Independent samples after the same trigger. A disagreement is not a switch."""
    shared = [t for t in panels if t.trigger['selective']]
    votes = priorities = facts = matched = opposite = pending_difference = 0
    for t in shared:
        left, right = (t.answers[k] for k in REVIEWS)
        for s in left.keys() & right.keys():
            a, b = left[s], right[s]
            matched += 1
            votes += a['vote'] != b['vote']
            priorities += a['reason'] != b['reason']
            facts += sum(x != y for x, y in zip(a['facts'], b['facts'], strict=True))
        x, y = (t.decisions[k] for k in REVIEWS)
        opposite += {x, y} == {'A', 'B'}
        pending_difference += (x in ('A', 'B')) != (y in ('A', 'B'))
    return dict(trials=len(shared), matched=matched, different_votes=votes, different_priorities=priorities,
                different_checks=facts, opposite_decisions=opposite, pending_difference=pending_difference)


def decompose(condition):
    """Separate stopping from discrepancies when both branches took the same action."""
    keys = ('correct', 'wrong', 'unknown', 'pending', 'missing', 'calls', 'credits', 'tokens', 'ms')

    def difference(subset):
        if subset is None:
            return dict(trials=0, matched=0, **dict.fromkeys(keys, 0))
        s, f = (subset['paths'][arm] for arm in ('selective', 'full'))
        if s['matched'] != f['matched']:
            raise ValueError('comparison requires the same valid voters')
        return dict(trials=subset['trials'], matched=s['matched'], **{k: s[k]-f[k] for k in keys})

    stop = difference(condition['by_gate']['stop'])
    review = difference(condition['by_gate']['review'])
    total = difference(condition)
    if any(stop[k] + review[k] != v for k, v in total.items()):
        raise ValueError('inconsistent policy differences')
    return dict(stop=stop, review=review, total=total)


def by_availability(panels, arm):
    """Separate effects on claims answerable at the first vote from claims with missing inputs."""
    buckets = {'visible': Counter(), 'other': Counter(), 'joint': Counter()}
    for t in panels:
        for seat in t.common:
            local = 'AB'.index(side(t.block.case, t.repeat, seat))
            first = grades(t.initial[seat]['facts'], t.key)
            final = grades(t.answers[arm][seat]['facts'], t.key)
            for i, (a, b) in enumerate(zip(first, final, strict=True)):
                bucket = ('visible' if t.block.condition == 'ready' or i == local
                          else 'joint' if i == 2 else 'other')
                buckets[bucket][a+b] += 1
    return {k: dict(checks=sum(counts.values()), **{x+y: counts[x+y] for x in 'CWU' for y in 'CWU'})
            for k, counts in buckets.items()}


def by_claim(panels):
    """Keep strict comparisons separate from inclusive thresholds on the same matched seats."""
    out = {}
    for t in panels:
        result = out.setdefault(t.block.name, {a: [Counter() for _ in t.key] for a in PATHS})
        for arm, counts in result.items():
            for seat in t.common:
                before = t.initial if arm in REVIEWS else t.answers[arm]
                start = grades(before[seat]['facts'], t.key)
                end = grades(t.answers[arm][seat]['facts'], t.key)
                for item, a, b in zip(counts, start, end, strict=True):
                    item[a+b] += 1
                    item[b] += 1
    labels = tuple('CWU') + tuple(a+b for a in 'CWU' for b in 'CWU')
    return {issue: {arm: [{k: count[k] for k in labels} for count in counts]
                    for arm, counts in group.items()} for issue, group in out.items()}


def finding(data, zh):
    """A compact description of the registered contrasts, without a utility function."""
    split, ready = (data['conditions'][m] for m in CONDITIONS)
    a, b, c = (ready['paths'][k] for k in ('pooled', 'full', 'selective'))
    x, y = (split['paths'][k] for k in REVIEWS)
    repeated = [f'{mode}/{issue}/{arm}' for mode, g in data['conditions'].items()
                for issue, item in g['cases'].items() for arm in REVIEWS
                if item['contrasts'][arm+'_vs_pooled']['repeatable']]
    winners = ', '.join(repeated)
    conclusion = (('达到重复收益标准的组合为 '+winners+'。') if winners else
                  '两条复投路径都没有在任何一题上稳定优于一次给齐。')
    if zh:
        return (f"材料齐全时，一次给齐、全面复投、按需复投分别用了 {a['calls']}、{b['calls']}、{c['calls']} 次调用。"
                f"未决分别为 {a['pending']}、{b['pending']}、{c['pending']} 组，答错分别为 "
                f"{a['wrong']}、{b['wrong']}、{c['wrong']} 项。材料分散时，全面复投补对 {x['UC']} 项未知，"
                f"另纠正 {x['WC']} 项错误。按需组仍有 {y['unknown']} 项未知。"+conclusion)
    conclusion = (winners+' met the repeatability criterion against pooled voting.' if winners else
                  'Neither review policy showed a repeatable gain over one informed vote on any issue.')
    return (f"With both reports available, pooled, full and selective voting took {a['calls']}, {b['calls']} and "
            f"{c['calls']} calls. They left {a['pending']}, {b['pending']} and {c['pending']} decisions pending "
            f"and made {a['wrong']}, {b['wrong']} and {c['wrong']} factual errors. With split evidence, full review "
            f"filled {x['UC']} unknowns correctly and corrected {x['WC']} wrong answers. Selective review left "
            f"{y['unknown']} unknowns. "+conclusion)


def markdown(data, language='en'):
    zh = language == 'zh'

    def tr(en, chinese):
        return chinese if zh else en

    labels = dict(zip(PATHS, ('一次给齐', '首轮参照', '全面复投', '按需复投') if zh else
                      ('Pooled', 'First', 'Full', 'Selective')))
    cases = {'languages': tr('Language access', '语言服务'), 'repairs': tr('Repairs', '社区维修'),
             'swimming': tr('Swimming', '游泳服务')}
    decisions = {'review': tr('Review', '触发'), 'stop': tr('Stop', '停止'), 'total': tr('Total', '合计')}
    lines = [tr('# Prospective six-seat review', '# 六席按需复投真实对照'), finding(data, zh),
             tr('The pooled poll is the ready first poll. Costs include the shared first vote in each path. '
                'Do not add rows. Four votes out of six are required. Only facts have an answer key.',
                '一次给齐与材料齐全首投为同一轮。各路径费用均含其首投，不可相加。六席需要四票，只有事实判断有标准答案。'),
             tr('Full review needs two initial voters. Selective review also requires no four-vote majority. '
                'Each path has 12 calls and 12 model credits per trial. A stop keeps the first vote. '
                'A failed review leaves a missing ballot.',
                '全面复投要求至少两张有效首票。按需复投还要求双方均未获四票。每组每条路径最多 12 次调用和 '
                '12 个模型 credits。停止时保留首轮，复投失败时该席缺票。')]
    for mode in CONDITIONS:
        group = data['conditions'][mode]
        lines.append('## ' + (tr('Initially split', '首轮材料分散') if mode == 'split' else
                              tr('Initially complete', '首轮材料齐全')))
        info = tr('Triggered on {selected}/{trials} trials. Complete ballots on {complete}/{trials}.',
                  '触发 {selected}/{trials} 组，各路径票齐 {complete}/{trials} 组。')
        lines.append(info.format(**group))
        head = tr('Path|C/W/U|W to C|C to W|U to C|Switches|Pending|Tie/incomplete|Missing|Calls|Credits|Known tokens|Seconds',
                  '路径|对/错/未知|错转对|对转错|未知转对|改票|未决|平票/不足票|缺票|调用|credits|已知 tokens|累计秒')
        rows = []
        for arm, value in group['paths'].items():
            if arm == 'first' and mode == 'ready':
                continue
            n = value['trials']
            transitions = [value[k] for k in ('WC', 'CW', 'UC', 'changes')] if arm in REVIEWS else ['-']*4
            rows.append([labels[arm], f"{value['correct']}/{value['wrong']}/{value['unknown']}", *transitions,
                         rate(value['pending'], n), f"{value['ties']}/{value['incomplete']}",
                         rate(value['missing'], N*n), value['calls'], value['credits'],
                         f"{value['tokens']:,}", f"{value['ms']/1000:.3f}"])
        lines.append(table(head, rows))
        head = tr('Case|Path|Reviews|C/W/U|Pending|Missing|Calls|Credits|Known tokens|Seconds',
                  '议题|路径|复投组|对/错/未知|未决|缺票|调用|credits|已知 tokens|累计秒')
        rows = []
        for name, case in group['cases'].items():
            for arm in ('pooled', *REVIEWS):
                v = case['paths'][arm]
                rows.append([cases[name], labels[arm], v['reviews'], f"{v['correct']}/{v['wrong']}/{v['unknown']}",
                             f"{v['pending']}/{v['trials']}", v['missing'], v['calls'], v['credits'],
                             f"{v['tokens']:,}", f"{v['ms']/1000:.3f}"])
        lines.append(table(head, rows))
        lines.append(tr('### Repeatability against one informed vote', '### 相对一次给齐的重复收益'))
        rows = []
        for name, case in group['cases'].items():
            for arm in REVIEWS:
                c = case['contrasts'][arm+'_vs_pooled']
                verdict = (tr('Incomplete', '票不齐') if c['partial'] else
                           tr('Yes', '是') if c['repeatable'] else tr('No', '否'))
                rows.append([cases[name], labels[arm], *[c[k] for k in (
                    'gain', 'saving', 'equal', 'deterioration', 'partial', 'extra_calls')], verdict])
        lines.append(table(tr('Case|Path|Gain|Saving|Equal|Any loss|Partial|Extra calls|Repeatable',
                              '议题|路径|改善|节省|相同|有退步|缺票组|增量调用|可重复'), rows))
        lines.append(tr('A gain improves correct answers, errors or pending decisions without worsening any. '
                        'Repeatable requires four complete trials with at least three gains and no loss. '
                        'Partial trials contribute costs but do not count as wins or losses.',
                        '答对数、答错数、未决数至少一项改善且无一变差才算改善。四次票齐、至少三次改善且'
                        '无一次退步才算可重复。缺票组计入消耗，不计入胜负。'))
        lines.append(tr('### What happened when the rule fired or stopped', '### 区分触发与停止'))
        rows = []
        for gate_name, subset in group['by_gate'].items():
            if subset is None:
                continue
            for arm in PATHS:
                v = subset['paths'][arm]
                rows.append([decisions[gate_name], labels[arm], f"{v['correct']}/{v['wrong']}/{v['unknown']}",
                             f"{v['pending']}/{v['trials']}", v['settled'], v['lost'], v['missing'], v['calls']])
        lines.append(table(tr('Gate|Path|C/W/U|Pending|Settled|Lost|Missing|Calls',
                              '触发与否|路径|对/错/未知|未决|转为决议|转为未决|缺票|调用'), rows))
        lines.append(tr('Each difference below is selective minus full. The stop row measures the trade-off '
                        'from skipping a review. On triggered trials both policies chose review, so the difference '
                        'there reflects variation between fresh samples, including any service failures.',
                        '下表各项差值均为按需减全面。停止行体现省去复投的得失。触发行中两边都选择复投，'
                        '差值反映两次采样的差异，包含服务失败的影响。'))
        lines.append(table(tr('Gate|Trials|Matched seats|Δ correct|Δ wrong|Δ unknown|Δ pending|Δ missing|Δ calls|Δ credits|Δ tokens',
                              '触发与否|组数|配对席次|答对差|答错差|未知差|未决差|缺票差|调用差|credits 差|tokens 差'),
                           [[decisions[k], v['trials'], v['matched'],
                             *[v[field] for field in ('correct', 'wrong', 'unknown', 'pending', 'missing',
                                                      'calls', 'credits', 'tokens')]]
                            for k, v in data['selective_minus_full'][mode].items()]))
        parallel = data['parallel_reviews'][mode]
        if parallel['matched']:
            lines.append(tr('On triggered trials the two fresh reviews disagreed on {different_votes} of '
                            '{matched} paired votes. They reached opposite majorities {opposite_decisions} times. '
                            'These are differences between samples with the same prompt.',
                            '触发时两组都拿到相同提示并独立采样。在 {matched} 组有效配对票中，'
                            '有 {different_votes} 组选择不同，出现 {opposite_decisions} 次相反多数决。'
                            '这部分差异不能归因于触发条件。').format(**parallel))
        if mode == 'split':
            lines.append(tr('### Which information was available at first?', '### 首轮是否具备判断所需的信息'))
            kinds = {'visible': tr('Visible card', '首轮可见'), 'other': tr('Other card', '对侧资料'),
                     'joint': tr('Requires both', '需两份资料')}
            lines.append(table(tr('Path|First inputs|Checks|W to C|C to W|U to C|U to W',
                                  '路径|首轮依据|判断项|错转对|对转错|未知转对|未知转错'),
                               [[labels[a], kinds[k], v['checks'], v['WC'], v['CW'], v['UC'], v['UW']]
                                for a, subset in data['availability'][mode].items() for k, v in subset.items()]))
        lines.append(tr('### Sensitivity to missing ballots and output limits', '### 缺票与输出超限的影响'))
        lines.append(table(tr('Path|Within limit C/W/U|All valid C/W/U|Possible correct incl. missing',
                              '路径|限额内配对的对/错/未知|全部有效票的对/错/未知|计入缺票后答对数可能范围'),
                           [[labels[arm], f"{v['within_correct']}/{v['within_wrong']}/{v['within_unknown']}",
                             f"{v['all_correct']}/{v['all_wrong']}/{v['all_unknown']}",
                             ' - '.join(map(str, v['possible_correct']))]
                            for arm, v in group['paths'].items() if arm != 'first']))
        complete = group['complete_only']
        if complete:
            lines.append(table(tr('Complete trials only|C/W/U|W to C|C to W|U to C|U to W|Pending|Calls',
                                  '仅票齐组|对/错/未知|错转对|对转错|未知转对|未知转错|未决|调用'),
                               [[labels[k], f"{v['correct']}/{v['wrong']}/{v['unknown']}",
                                 v['WC'], v['CW'], v['UC'], v['UW'], rate(v['pending'], v['trials']), v['calls']]
                                for k, v in complete['paths'].items() if k != 'first']))
    u = data['usage']
    w = u['physical']
    lines.append(tr('## Main study costs', '## 主实验实际消耗'))
    lines.append(table(tr('Calls|Local|Model credits|Expert credits|Known tokens|Missing usage|Over 512|Summed s|Span s',
                          '调用|本机|模型 credits|专家 credits|已知 tokens|缺用量|超过 512|累计秒|跨度秒'),
                       [[w['calls'], w['local_calls'], w['credits'], u['expert_credits'], f"{w['tokens']:,}",
                         w['missing_usage'], w['over_limit'], f"{w['ms']/1000:.3f}", f"{u['timing']['span_ms']/1000:.3f}"]]))
    lines.append(table(tr('Member|Calls|Credits|Input|Output|Missing usage|Over 512|Seconds',
                          '席位|调用|credits|输入|输出|缺用量|超过 512|累计秒'),
                       [[member, v['calls'], v['credits'], f"{v['input']:,}", f"{v['output']:,}",
                         v['missing_usage'], v['over_limit'], f"{v['ms']/1000:.3f}"]
                        for member, v in u['by_member'].items()]))
    lines.append(table(tr('Slot status|Count', '位置状态|数量'), list(u['statuses'].items())))
    lines.append(tr('Expert posts = {expert_credits}, citations = {citations}, avoided repeat posts = '
                    '{avoided_repeat_posts}. All ledger credits = {ledger_credits}.',
                    '专家发布 {expert_credits} 次、引用 {citations} 次，相比每轮重发省 {avoided_repeat_posts} 次发布。'
                    '总账扣记 {ledger_credits} credits。').format(**u))
    lines.append(tr('The expert used {:.3f} ms to compute the three records, excluding storage and checks. '
                    'Avoided posts compare reuse with posting once per poll. No arm withheld the calculation.',
                    '三次专家核算用时 {:.3f} 毫秒，未计存储和复核。少发布次数以每轮发布一次为参照。'
                    '所有策略都有专家核算。').format(sum(u['timing']['source_ns'].values())/1_000_000))
    lines.append(tr('Observed relay decrease USD {wallet_delta_usd} in {wallet_readings} windows. '
                    'Direct estimate CNY {direct_estimate_cny} for {direct_readings} replies. '
                    'Neither measure establishes the final provider bill.',
                    '中转 {wallet_readings} 个可读窗口合计减少 {wallet_delta_usd} 美元。直连 {direct_readings} 份回执估算 '
                    '{direct_estimate_cny} 元。两项均不足以确认服务商最终扣费。').format(**w))
    lines.append(tr('C/W/U are correct, wrong and unknown on the intersection of valid seats, three checks each. '
                    'Vote changes and corrections compare a policy with its own first poll. A missing answer is '
                    'distinct from U. In split, U can be appropriate. Timing and receipts require private records.',
                    '事实统计限各路径共同有效的席位，每席三项。改票和纠错均相对各自首投。缺票与主动回答未知分列。'
                    '材料不足时未知可能恰当。计时和回执来源须用原始记录另核。'))
    if 'priority_check' in data:
        check = data['priority_check']
        lines.append(tr('## Separate exploratory check with conflicting priorities', '## 单列的优先级冲突补充检验'))
        lines.append(tr('This follow-up was registered after observing the first eight main polls. It runs only '
                        'if fewer than four of the 24 first polls trigger review. Each voter sees both cards. '
                        'Three seats prioritize reach and three prioritize the number of priority participants. '
                        'They swap assignments on the second pass. No vote is prescribed. Two repeats per issue '
                        'cannot meet the main repeatability criterion.',
                        '该补充检验在看到主实验前八组首投后单独登记，仅在主实验触发不足四次时运行。材料全给，'
                        '三席侧重总覆盖，三席侧重优先人群覆盖，第二次互换，不指定选项。每题两次不足以判定可重复收益。'))
        lines.append(info.format(**check))
        rows = []
        for arm in ('pooled', *REVIEWS):
            v = check['paths'][arm]
            alignment = check['alignment'][arm]
            rows.append([labels[arm], f"{v['correct']}/{v['wrong']}/{v['unknown']}", v['WC'], v['CW'], v['UC'],
                         v['changes'], rate(v['pending'], 4), v['missing'], v['calls'], v['credits'], v['tokens'],
                         f"{v['ms']/1000:.3f}", f"{alignment['reason']}/{alignment['matched']}",
                         f"{alignment['vote']}/{alignment['matched']}"])
        lines.append(table(tr('Path|C/W/U|W to C|C to W|U to C|Switches|Pending|Missing|Calls|Credits|Known tokens|Seconds|Priority aligned|Vote aligned',
                              '路径|对/错/未知|错转对|对转错|未知转对|改票|未决|缺票|调用|credits|已知 tokens|累计秒|偏好一致|选项一致'), rows))
        lines.append(tr('Alignment measures agreement with the stated assignment. It does not grade a vote.',
                        '一致性表示成员的偏好或选择符合分配给它的服务目标。政策选项没有正误之分。'))
        lines.append(table(tr('Cohort|Calls|Local|Model credits|Known tokens|Missing usage|Over 512|Seconds|Wallet Δ USD|Direct estimate CNY',
                              '批次|调用|本机|模型 credits|已知 tokens|缺用量|超过 512|累计秒|钱包差额美元|直连估算元'),
                           [[name, v['calls'], v['local_calls'], v['credits'], f"{v['tokens']:,}", v['missing_usage'],
                             v['over_limit'], f"{v['ms']/1000:.3f}", v['wallet_delta_usd'], v['direct_estimate_cny']]
                            for name, v in [(tr('Main', '主实验'), w),
                                            (tr('Priority check', '补充检验'), check['usage']['physical']),
                                            (tr('Both', '两批合计'), check['combined_physical'])]]))
        citations = check['usage']['citations']
        lines.append(tr('The supplement cited the original calculations {} more times. It added no expert posts. '
                        'Combined credits including setup = {}.',
                        '补充检验新增 {} 次引用，未重新发布专家核算。两批含专家的总账扣记 {} credits。')
                     .format(citations, u['ledger_credits']+check['usage']['ledger_credits']))
    return '\n\n'.join(lines) + '\n'


def results(panels, outputs):
    conditions = summary(panels)
    return dict(conditions=conditions, usage=json.loads(outputs['revote_usage.json']),
                by_claim=by_claim(panels),
                selective_minus_full={m: decompose(conditions[m]) for m in CONDITIONS},
                availability={m: {a: by_availability([t for t in panels if t.block.condition == m], a)
                                  for a in REVIEWS} for m in CONDITIONS},
                parallel_reviews={m: parallel_reviews([t for t in panels if t.block.condition == m])
                                  for m in CONDITIONS})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    origin = p.add_mutually_exclusive_group()
    origin.add_argument('--journal', type=Path, help='verify a completed private run and its ledger')
    origin.add_argument('--from-export', type=Path, default=HERE)
    p.add_argument('--registration', type=Path, default=run.REGISTRATION)
    extra = p.add_mutually_exclusive_group()
    extra.add_argument('--with-priorities', action='store_true', help='also read the separate public priority check')
    extra.add_argument('--priority-journal', type=Path, help='check a priority journal alongside the main journal')
    p.add_argument('--priority-registration', type=Path)
    p.add_argument('--out', type=Path, help='new directory for normalized tables and reports')
    p.add_argument('--bundle', type=Path, help='new portable ZIP with a standalone verifier')
    p.add_argument('--language', choices=('en', 'zh'), default='en')
    args = p.parse_args()
    if (args.priority_journal and not args.journal) or (args.with_priorities and args.journal):
        p.error('use both journals together or read both from the public export')
    try:
        record = run.read_registration(args.registration)
        if args.journal:
            rows, timing = journal(args.journal, record)
            panels = trials(rows)
            outputs = published(panels, timing, record)
        else:
            panels, outputs = read_public(args.from_export, record)
        data = results(panels, outputs)
        extra_panels = None
        if args.with_priorities or args.priority_journal:
            extra_panels, more = priority_export(
                panels, record, args.from_export, journal=args.priority_journal,
                source=args.journal, registration=args.priority_registration)
            data['priority_check'] = priority_results(panels, extra_panels, more)
            outputs.update(more)
        body = markdown(data, args.language)
        if args.out or args.bundle:
            from examples import revote_view
            outputs['revote_registration.json'] = json.dumps(record, indent=2) + '\n'
            outputs['summary.json'] = json.dumps(data, indent=2) + '\n'
            outputs['summary.md'] = body
            outputs['index.html'] = revote_view.render(panels, data['usage'], args.language,
                                                       extra=extra_panels, check=data.get('priority_check'))
        if args.out:
            args.out.mkdir(parents=True, exist_ok=False)
            for name, value in outputs.items():
                (args.out/name).write_text(value, encoding='utf8', newline='')
        if args.bundle:
            print('ZIP SHA-256', revote_view.bundle(args.bundle, outputs))
        print(body, end='')
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
        p.error(str(error))


if __name__ == '__main__':
    main()
