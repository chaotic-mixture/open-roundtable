"""Independent numerical examples for the prospective policies. No live requests."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from examples import revote_compare as score, revote_design as design, revote_report as report, revote_run
from examples import revote_verify, revote_view
from examples.civic_cases import SEATS

TIMING = dict(source_ns={case.name: 40 for case in design.CASES}, span_ms=5000)


def synthetic():
    rows = []
    for repeat, block, seats, arms in design.plan():
        for arm in arms:
            for name in seats:
                item = dict(repeat=repeat, issue=block.name, arm=arm, member=name)
                # Tied in split. Settled in ready. Full reviews deliberately lose a ready majority.
                if block.condition == 'ready' and arm == 'selective':
                    item.update(attempted=False, status='skipped', ms=0)
                else:
                    split = block.condition == 'split'
                    vote = 'A' if SEATS.index(name) < 3 else 'B'
                    if (arm == 'first' and not split) or (arm == 'full' and split):
                        vote = 'A'
                    if arm == 'selective':
                        vote = 'B'
                    facts = design.KEYS[block.case.name]
                    if arm == 'first' and split:
                        facts = ('T' if facts[0] == 'F' else 'F') + 'UU'
                    item.update(attempted=True, status='ok', input=7, output=4, total=11, ms=5,
                                answer=dict(vote=vote, facts=facts, reason='quality'))
                rows.append(item)
    return rows


class Comparison(TestCase):
    def test_displays_are_independent_of_receipt_key_order(self):
        rows = synthetic()
        panels = score.trials(rows)
        usage = report.measurement(panels, TIMING)
        archived = json.loads(json.dumps(rows, sort_keys=True))
        self.assertEqual(revote_view.render(panels, usage),
                         revote_view.render(score.trials(archived), usage))

    def test_portable_report_uses_closed_data_and_runs_without_the_repository(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = revote_run.read_registration()
            panels = score.trials(synthetic())
            exports = report.published(panels, TIMING, plan)
            data = report.results(panels, exports)
            exports.update({'summary.md': report.markdown(data), 'summary.json': json.dumps(data),
                            'revote_registration.json': json.dumps(plan),
                            'index.html': revote_view.render(panels, data['usage'], 'zh'),
                            'ledger.sqlite3': 'not for publication'})
            self.assertIn('<html lang="zh">', exports['index.html'])
            self.assertNotIn('__DATA__', exports['index.html'])
            self.assertNotIn('https://', exports['index.html'])
            first, second = root/'first.zip', root/'second.zip'
            self.assertEqual(revote_view.bundle(first, exports), revote_view.bundle(second, exports))
            with self.assertRaises(FileExistsError):
                revote_view.bundle(first, exports)
            with ZipFile(first) as zipped:
                self.assertEqual(len(zipped.namelist()), 11)
                self.assertIn('phase3-revote/revote_plan.json', zipped.namelist())
                self.assertNotIn('phase3-revote/ledger.sqlite3', zipped.namelist())
                zipped.extractall(root)
            run = subprocess.run([sys.executable, '-I', '-B', 'verify.py'], cwd=root/'phase3-revote',
                                 capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn('24 decisions', run.stdout)

    def test_independent_verifier_checks_gate_even_with_updated_digest(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = revote_run.freeze(root/'revote_registration.json')
            exports = report.published(score.trials(synthetic()), TIMING, plan)
            gate = 'revote_gates.csv'
            rows = exports[gate].splitlines()
            values = rows[1].split(',')
            self.assertEqual(values[rows[0].split(',').index('selective')], '1')
            values[rows[0].split(',').index('selective')] = '0'
            rows[1] = ','.join(values)
            exports[gate] = '\n'.join(rows)+'\n'
            manifest = json.loads(exports['revote_usage.json'])
            manifest['files_sha256_lf'][gate] = sha256(exports[gate].encode()).hexdigest()
            exports['revote_usage.json'] = json.dumps(manifest)
            for k, value in exports.items():
                (root/k).write_text(value, encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'trigger differs'):
                revote_verify.verify(root)

    def test_independent_verifier_reconstructs_inputs_for_missing_and_skipped_seats(self):
        rows = synthetic()
        # One usable initial speaker. Neither branch may review, even with a majority absent.
        for r in rows[:18]:
            if r['arm'] == 'first' and r['member'] == SEATS[0]:
                continue
            r.pop('answer')
            if r['arm'] == 'first':
                r['status'] = 'invalid'
            else:
                for key in ('input', 'output', 'total'):
                    r.pop(key)
                r.update(status='skipped', ms=0, attempted=False)
        # A metered answer above the requested limit, and an attempt with no usage record.
        rows[18].update(output=513, total=520, wallet_delta_usd='0.00031')
        rows[22]['cached'] = 3
        lost = next(r for r in rows[36:] if r['arm'] == 'full')
        for key in ('answer', 'input', 'output', 'total'):
            lost.pop(key)
        lost['status'] = 'transport_error'
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = revote_run.freeze(root/'revote_registration.json')
            panels = score.trials(rows)
            self.assertEqual(panels[0].metrics['selective']['missing'], 5)
            self.assertEqual(panels[0].work['selective']['credits'], 6)
            self.assertEqual(panels[0].metrics['pooled']['within_matched'], 0)
            exports = report.published(panels, TIMING, plan)
            for name, body in exports.items():
                (root/name).write_text(body, encoding='utf8')
            _, physical, polls = revote_verify.verify(root)
            self.assertEqual((physical['calls'], physical['credits'], polls), (348, 347, 58))
            self.assertEqual((physical['over_limit'], physical['missing_usage']), (1, 1))
            usage = json.loads(exports['revote_usage.json'])
            usage['requests_sha256'] = '0'*64
            (root/'revote_usage.json').write_text(json.dumps(usage), encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'request fingerprint'):
                revote_verify.verify(root)

    def test_independent_verifier_rejects_rewritten_case_even_with_rehashed_file(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = revote_run.freeze(root/'revote_registration.json')
            exports = report.published(score.trials(synthetic()), TIMING, plan)
            inputs = json.loads(exports['revote_plan.json'])
            usage = json.loads(exports['revote_usage.json'])
            inputs['cases'][0]['figures'][0][0] += 4
            exports['revote_plan.json'] = json.dumps(inputs)
            usage['files_sha256_lf']['revote_plan.json'] = sha256(exports['revote_plan.json'].encode()).hexdigest()
            exports['revote_usage.json'] = json.dumps(usage)
            for name, value in exports.items():
                (root/name).write_text(value, encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'registered inputs'):
                revote_verify.verify(root)

    def test_decisions_actual_cost_and_separate_review_samples(self):
        panels = score.trials(synthetic())
        result = score.summary(panels)
        split, ready = result['split']['paths'], result['ready']['paths']
        self.assertEqual(split['first']['pending'], 12)
        self.assertEqual(split['first']['wrong'], 72)
        self.assertEqual(split['first']['unknown'], 144)
        self.assertEqual(split['first']['unsupported_wrong']+split['first']['unsupported_unknown'], 144)
        self.assertEqual(split['full']['WC'], 72)
        self.assertEqual(split['full']['UC'], 144)
        self.assertEqual(split['selective']['settled'], 12)
        self.assertEqual(split['full']['A'], 72)
        self.assertEqual(split['selective']['B'], 72)
        self.assertEqual(ready['full']['lost'], 12)
        self.assertEqual(ready['selective']['pending'], 0)
        self.assertEqual(ready['selective']['missing'], 0)
        self.assertEqual(ready['selective']['calls'], 72)
        self.assertEqual(ready['selective']['credits'], 72)
        self.assertEqual(ready['full']['calls'], 144)
        self.assertEqual(ready['pooled'], ready['first'])
        self.assertTrue(result['ready']['cases']['repairs']['contrasts']['selective_vs_full']['repeatable'])
        self.assertFalse(result['split']['cases']['languages']['contrasts']['full_vs_pooled']['repeatable'])
        self.assertIsNone(result['ready']['by_gate']['review'])
        stopped, fired = report.decompose(result['ready']), report.decompose(result['split'])
        self.assertEqual(stopped['stop'], stopped['total'])
        self.assertEqual(stopped['total']['calls'], -72)
        self.assertEqual(stopped['total']['pending'], -12)
        self.assertEqual(fired['review'], fired['total'])
        self.assertEqual(fired['stop']['trials'], 0)
        self.assertEqual(fired['total']['calls'], 0)
        self.assertEqual(fired['total']['matched'], 72)
        result['ready']['paths']['full']['calls'] -= 1
        with self.assertRaisesRegex(ValueError, 'policy differences'):
            report.decompose(result['ready'])
        bill = report.measurement(panels, TIMING)
        self.assertEqual(bill['physical']['calls'], 360)
        self.assertEqual(bill['physical']['tokens'], 3960)
        self.assertEqual(bill['physical']['ms'], 1800)
        self.assertEqual(bill['ledger_credits'], 363)
        self.assertEqual(bill['citations'], 60)
        self.assertEqual(bill['avoided_repeat_posts'], 57)
        self.assertEqual(bill['unfunded_slots'], 72)
        self.assertEqual(report.parallel_reviews(panels), dict(
            trials=12, matched=72, different_votes=72, different_priorities=0, different_checks=0,
            opposite_decisions=12, pending_difference=0))
        strata = report.by_availability([t for t in panels if t.block.condition == 'split'], 'full')
        self.assertEqual([strata[k]['checks'] for k in ('visible', 'other', 'joint')], [72, 72, 72])
        self.assertEqual([strata[k]['WC'] for k in ('visible', 'other', 'joint')], [36, 36, 0])
        self.assertEqual(strata['joint']['UC'], 72)

    def test_missing_review_retains_cost_and_denominator_and_blocks_a_gain(self):
        rows = synthetic()
        lost = next(r for r in rows if r['arm'] == 'selective')
        lost.pop('answer')
        lost['status'] = 'invalid'
        trial = score.trials(rows)[0]
        result = trial.metrics['selective']
        self.assertEqual(result['missing'], 1)
        self.assertEqual(result['A'] + result['B'], 5)
        self.assertEqual(result['matched'], 5)
        self.assertEqual(trial.metrics['pooled']['matched'], 5)
        self.assertEqual(trial.work['selective']['credits'], 12)
        self.assertEqual(trial.compare('selective', 'first'), 'partial')
        self.assertEqual(score.totals([trial], 'selective')['possible_correct'], [15, 18])
        self.assertNotIn(lost['member'], trial.answers['selective'])

    def test_invalid_or_extra_trigger_record_fails_closed(self):
        rows = synthetic()
        first = next(r for r in rows if r['issue'].endswith('ready') and r['arm'] == 'selective')
        first.update(attempted=True, status='ok', input=1, output=4,
                     answer=dict(vote='B', reason='reach', facts='FFF'))
        with self.assertRaisesRegex(ValueError, 'review'):
            score.trials(rows)
        missing = synthetic()
        missing[12] = {k: missing[12][k] for k in ('repeat', 'issue', 'arm', 'member')}
        missing[12].update(status='skipped', ms=0, attempted=False)
        with self.assertRaisesRegex(ValueError, 'review'):
            score.trials(missing)

    def test_metered_invalid_missing_usage_and_within_limit(self):
        rows = synthetic()
        item = next(r for r in rows if r['arm'] == 'full')
        item.update(output=513, total=520)
        failure = next(r for r in rows if r['arm'] == 'selective' and r['member'] != item['member'])
        for key in ('input', 'output', 'total', 'answer'):
            failure.pop(key)
        failure['status'] = 'transport_error'
        group = score.trials(rows)
        t = group[0]
        self.assertEqual((len(t.common), len(t.within)), (5, 4))
        self.assertEqual(t.work['selective']['calls'], 12)
        self.assertEqual(t.work['selective']['credits'], 11)
        self.assertEqual(t.work['selective']['missing_usage'], 1)
        self.assertEqual(t.metrics['selective']['within_matched'], 4)
        self.assertEqual(report.measurement(group, TIMING)['model_credits_left'], 1)

    def test_public_file_roundtrip_and_tamper_detection(self):
        with TemporaryDirectory() as tmp, patch('socket.socket.connect', side_effect=AssertionError):
            root = Path(tmp)
            record = revote_run.freeze(root/'plan.json')
            result = report.published(score.trials(synthetic()), TIMING, record)
            for name, body in result.items():
                (root/name).write_text(body, encoding='utf8')
            data = report.results(*report.read_public(root, record))
            self.assertEqual(data['usage']['physical']['credits'], 360)
            self.assertIn('Prospective', report.markdown(data))
            self.assertIn('按需复投', report.markdown(data, 'zh'))
            for name in ('revote_gates.csv', 'revote_metrics.csv'):
                p = root/name
                p.write_text(result[name] + '0\n', encoding='utf8')
                with self.assertRaisesRegex(ValueError, 'evidence mismatch'):
                    report.read_public(root, record)
                p.write_text(result[name], encoding='utf8')
            p = root/'revote_usage.json'
            p.write_text(result[p.name].replace('"calls": 360', '"calls": 359'), encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'evidence mismatch'):
                report.read_public(root, record)

    def test_incomplete_and_full_majority_counted_separately(self):
        rows = synthetic()
        split = rows[:18]
        x = split[0]['member']
        for row in split:
            if row['member'] != x:
                continue
            if row['arm'] == 'first':
                row['status'] = 'invalid'
                row.pop('answer')
            else:
                for k in ('input', 'output', 'total', 'answer'):
                    row.pop(k)
                row.update(attempted=False, status='skipped', ms=0)
        p = score.trials(rows)[0]
        self.assertEqual(p.initial_result, 'incomplete')
        self.assertTrue(p.trigger['selective'])
        self.assertEqual(p.metrics['first']['ties'], 0)
        self.assertEqual(p.metrics['full']['settled'], 1)
        self.assertEqual(p.metrics['selective']['missing'], 1)
        self.assertEqual(p.work['selective']['calls'], 11)
