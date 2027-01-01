"""Rebuild the v0.0.10 comparisons offline and check the separate first-vote ledger."""
import argparse
from collections import Counter
from contextlib import closing
import csv
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

from examples import evidence_route as evidence, revote_priorities as priority
from examples import revote_report as votes, revote_verify, revote_view, yi_report as yi


def join_first(gates, replay):
    """Join on the trial identity and check the first ballots before comparing advice."""
    def key(r):
        return r['issue'], r['condition'], r['repeat']

    indexed = {key(g): g for g in gates}
    polls = replay['polls']
    if (len(indexed) != len(gates) or len(indexed) != len(polls)
            or set(indexed) != {key(r) for r in polls}):
        raise ValueError('unpaired or duplicate first polls')
    result = Counter(polls=len(polls), triggers=0, informed_errors_in_settled=0,
                     informed_errors_in_ties=0, split_guesses=0)
    for row in polls:
        gate = indexed[key(row)]
        if (any(row[k] != gate[k] for k in ('source', 'first_sha256', 'A', 'B'))
                or gate['valid'] != row['A']+row['B'] or gate['selective'] != int(row['original_review'])):
            raise ValueError('the ballot or source behind a recommendation changed')
        result['triggers'] += gate['selective']
        if row['condition'] == 'ready':
            target = 'informed_errors_in_settled' if row['majority'] else 'informed_errors_in_ties'
            result[target] += row['counts']['supported_wrong']
        else:
            result['split_guesses'] += row['counts']['unsupported_definite']
    return dict(result)


def _ledger(path):
    """Compare semantic rows across independent replays, excluding generated topic IDs."""
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        if (db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]
                or db.execute('PRAGMA foreign_key_check').fetchall()):
            raise ValueError('invalid replay database')
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        columns = dict(funding_entries='r.kind, r.amount, r.request_id',
                       members='r.id, r.kind, r.source', messages='r.member, r.body, r.cost',
                       votes='r.member, r.agree', proposals='r.version, r.body',
                       evidence_advice='r.first_sha256, r.source, r.body')
        empty = {'feedback', 'tags', 'prior_votes', 'delegations', 'ballot_advice'}
        if tables != set(columns) | empty | {'topics', 'citations'} or any(
                db.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone() for table in empty):
            raise ValueError('unexpected tables or additional work in replay')
        result = dict(topics=Counter(db.execute('SELECT title,state,credits,kind,priority FROM topics')))
        if db.execute('SELECT count(*) != count(DISTINCT title) FROM topics').fetchone()[0]:
            raise ValueError('ambiguous topic names')
        for table, fields in columns.items():
            result[table] = Counter(db.execute(
                f'SELECT t.title, {fields} FROM {table} r LEFT JOIN topics t ON t.id=r.topic'))
        result['citations'] = Counter(db.execute(
            'SELECT t.title,s.title,r.version FROM citations r '
            'LEFT JOIN topics t ON t.id=r.topic LEFT JOIN topics s ON s.id=r.source'))
        return result


def verify_ledger(path):
    """Check votes, totals, calculation reuse and advice without writing to the supplied database."""
    observed = _ledger(path)
    with TemporaryDirectory() as tmp:
        expected = Path(tmp)/'reference.sqlite3'
        record = evidence.replay(expected)
        for name, rows in _ledger(expected).items():
            if rows != observed[name]:
                raise ValueError('first-vote replay differs in '+name)
    return {k: v for k, v in record.items() if k not in ('polls', 'conditions')}


def _six_seats():
    pin = votes.run.read_registration(live=True)
    panels, outputs = votes.read_public(votes.HERE, pin)
    report = votes.results(panels, outputs)
    totals, work, opened = revote_verify.verify(votes.HERE)
    for key, counts in totals.items():
        mode, arm = key.split('/')
        path = report['conditions'][mode]['paths'][arm]
        if any(path[k] != value for k, value in counts.items()):
            raise ValueError('independent path calculation differs for '+key)
    usage = report['usage']
    if (opened != usage['citations'] or work['calls'] != usage['physical']['calls']
            or work['credits']+usage['expert_credits'] != usage['ledger_credits']):
        raise ValueError('independent work totals differ')
    # The supplementary plan never qualified. Validate the archived plan without consulting a clock.
    supplement = yi.b._load(priority.REGISTRATION)
    if (supplement != dict(frozen_utc=supplement['frozen_utc'], **priority.registration(pin))
            or supplement['frozen_utc'] < pin['frozen_utc']
            or sum(p.trigger['selective'] for p in panels) <= priority.MAX_TRIGGERS
            or (votes.HERE/'revote_priority_usage.json').exists()):
        raise ValueError('unexpected supplement in this release')
    return panels, outputs, report, pin


def _paths(report):
    columns = ('correct', 'wrong', 'unknown', 'pending', 'missing', 'calls', 'credits', 'tokens')
    return {mode: {k: {col: path[col] for col in columns} for k, path in r['paths'].items()}
            for mode, r in report['conditions'].items()}


def _timing(data):
    packed = {}
    for row in data['packing']:
        sums = packed.setdefault(str(row['budget']), Counter())
        sums.update({k: row[k] for k in ('traces', 'correct', 'wrong', 'justified', 'unsupported')})
    return dict(usage=data['usage'], pilot_passed=data['pilot_passed'], guard_vs_table13=data['eligible'],
                posthoc={k: dict(v) for k, v in packed.items()})


def _write_votes(out, panels, report, exports, pin):
    target = out/'revote'
    target.mkdir()
    files = dict(exports)
    files['revote_registration.json'] = json.dumps(pin, indent=2)+'\n'
    files['summary.json'] = json.dumps(report, indent=2)+'\n'
    for lang, suffix in (('en', ''), ('zh', '.zh')):
        files[f'summary{suffix}.md'] = votes.markdown(report, lang)
        files[f'index{suffix}.html'] = revote_view.render(panels, report['usage'], lang)
    for name, text in files.items():
        (target/name).write_text(text, encoding='utf8', newline='')
    revote_view.bundle(out/'revote.zip', files)


def markdown(result, zh=False):
    def tr(en, cn):
        return cn if zh else en

    suffix = '.zh' if zh else ''
    y = result['yi']
    usage, summary, replay = result['six_seats'], result['joined'], result['first_vote_replay']
    bill, local = usage['physical'], y['usage']['all']
    lines = [tr('# v0.0.10 · Evidence before another vote', '# v0.0.10 · 先核验证据，再决定是否复投'), '',
             f"[{tr('Six seats', '六席复投')}](revote/index{suffix}.html) · "
             f"[{tr('Evidence and Yi', '证据与意')}](yi/index{suffix}.html)", '',
             tr('Each row covers 12 trials. The same initial votes support multiple paths. '
                'Compare factual counts only on the same matched seats within each condition.',
                '每行 12 组，共用首投。事实统计在同一材料条件内配对比较。路径之间不能相加。'), '',
             tr('| Reports | Path | Right / Wrong / U | Pending | Missing | Calls | Credits | Known tokens |',
                '| 首轮材料 | 路径 | 对 / 错 / 未知 | 未决 | 缺票 | 调用 | Credits | 已知 tokens |'),
             '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for condition, paths in result['paths'].items():
        for arm, r in paths.items():
            label = {'pooled': '给齐一次', 'first': '首投参考', 'full': '全面复投', 'selective': '按需复投'}[arm]
            mode = tr(condition, '分散' if condition == 'split' else '齐全')
            lines.append(f"| {mode} | {tr(arm, label)} | {r['correct']} / {r['wrong']} / {r['unknown']} | "
                         f"{r['pending']} | {r['missing']} | {r['calls']} | {r['credits']} | {r['tokens']:,} |")
    lines += ['', tr('Pooled always supplies both reports. Its split row is the informed control. '
                     'A preference has no answer key. A second vote can settle a tie while introducing a factual error.',
                     '给齐一次始终提供两份报告，在分散条件下作为完整信息对照。偏好无标准答案。复投可以解开平票，也可能引入事实错误。'),
              '', tr('The panel triggered {triggers} reviews in {polls} first polls. '
                     '{informed_errors_in_settled} informed errors occurred in settled polls. '
                     'Split voters made {split_guesses} definite claims without enough evidence.',
                     '{polls} 组首投触发 {triggers} 次按需复投。材料齐全时已有多数的组出现 '
                     '{informed_errors_in_settled} 项错判。材料分散时有 {split_guesses} 项缺证断言。').format(**summary),
              '', tr('The original run used {calls} calls and {tokens:,} known tokens. '
                     '{missing_usage} attempts lack usage records. Actual provider charges remain unverified.',
                     '原实验 {calls} 次调用，{tokens:,} 个已知 tokens。{missing_usage} 次缺用量回执，最终外部扣费无法核清。')
              .format(**bill),
              '', tr('Original ledger including experts = {} credits. The separate {}-credit first-vote replay '
                     'incurred no new calls or charges.',
                     '原账本含专家共 {} credits。另建的首投回放账本为 {} credits，未新增调用或收费。')
              .format(usage['ledger_credits'], replay['replay_credits']),
              '', tr('Yi used {} local calls and {:,} tokens on synthetic observations. '
                     'The post hoc 11-byte header recovered {:,} answerable checks at each of 148 and 152 bytes. '
                     'The receivers saw decoded numbers. No hidden states were exchanged.',
                     'Yi 使用合成观测，本机 {} 次调用，{:,} tokens。事后将报头压到 11 字节后，'
                     '普通表在 148 和 152 字节两档各答对全部 {:,} 道可答题。模型仅接收解码数字，未交换隐藏状态。')
              .format(local['slots'], local['input_tokens']+local['output_tokens'], y['posthoc']['148']['correct'])]
    return '\n'.join(lines)+'\n'


def replay(out=None):
    if out is not None and out.exists():
        raise FileExistsError('choose a new report directory')
    panels, exports, report, pin = _six_seats()
    record = evidence.replay()
    joined = join_first(list(votes.gate_rows(panels)), record)
    data = yi.results(regenerate=True)
    if record['conditions'] != data['advice']:
        raise ValueError('inconsistent evidence advice')
    result = dict(six_seats=report['usage'], paths=_paths(report), priority_check='ineligible',
                  joined=joined, first_vote_replay=data['ledger'], evidence=record['conditions'], yi=_timing(data))
    if out is not None:
        out.mkdir(parents=True, exist_ok=False)
        _write_votes(out, panels, report, exports, pin)
        yi.write(out/'yi', data)
        if verify_ledger(out/'yi'/'replay.sqlite3') != data['ledger']:
            raise ValueError('first-vote ledger totals differ')
        yi.b._save(out/'summary.json', result)
        for suffix in ('', '.zh'):
            (out/f'summary{suffix}.md').write_text(markdown(result, bool(suffix)), encoding='utf8', newline='')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--out', type=Path, help='new directory for bilingual reports and the SQLite replay')
    group.add_argument('--verify-ledger', type=Path, help='read back an existing first-vote replay without writing')
    args = parser.parse_args()
    try:
        if args.verify_ledger:
            print(json.dumps(verify_ledger(args.verify_ledger), indent=2))
        else:
            print(markdown(replay(args.out)), end='')
    except (OSError, ValueError, TypeError, KeyError, IndexError, ArithmeticError, sqlite3.Error, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
