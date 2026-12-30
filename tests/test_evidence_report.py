"""Verify the two receipt projections, sanitized exports, prompt reconstruction and viewer."""
from contextlib import closing, redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from examples import civic_audit as audit, civic_run as run
from examples import evidence_report as report, evidence_run as exp, evidence_view as view
from examples.civic_cases import digest
from examples.evidence_compare import trials
from open_roundtable.core import Kernel
from tests.test_evidence_compare import fixture, lookup
from tests.test_evidence_run import response


def simulated(study, folder):
    folder.mkdir()
    with (closing(sqlite3.connect(':memory:')) as db,
          closing(Kernel(':memory:')) as kernel, redirect_stdout(io.StringIO())):
        run.initialize(db, 'fixed', study)
        rows = run.collect(db, kernel, response, study)
        for name, src in (('receipts', db), ('ledger', kernel.db)):
            with closing(sqlite3.connect(folder/(name+'.sqlite3'))) as target:
                src.backup(target)
        return rows


class EvidenceReport(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.probe = simulated(exp.PROBE, self.root/'probe')

    def test_roundtrip_local_and_public_with_all_prompt_hashes(self):
        folder = self.root/'study'
        rows = simulated(exp.STUDY, folder)
        with patch.object(exp.transit_debate, '_read', side_effect=AssertionError('live config')):
            self.assertEqual(audit.replay(folder, exp.STUDY), rows)
            self.assertEqual(audit.replay(self.root/'probe', exp.PROBE), self.probe)
        with self.assertRaisesRegex(ValueError, 'protocol mismatch'):
            audit.replay(self.root/'probe', exp.STUDY)
        outputs = report.files(rows, self.probe)
        path = self.root/'turns.csv'
        path.write_text(outputs['evidence_turns.csv'], encoding='utf8', newline='')
        public = audit.read_turns(path, exp.STUDY)
        self.assertEqual(rows, public)
        self.assertEqual(report.files(public, self.probe), outputs)
        panels = trials(public)
        with closing(audit.read_only(folder/'receipts.sqlite3')) as db:
            hashes = {r[0]: r[1] for r in db.execute('SELECT slot,request_hash FROM turns')}
        for row in rows:
            key = '{repeat}/{issue}/{arm}/{member}'.format(**row)
            msg = report.prompt(panels, row['issue'], row['repeat'], row['arm'], row['member'])
            self.assertEqual(hashes[key], digest([row['member'], msg, exp.LIMIT]))
        usage = json.loads(outputs['evidence_usage.json'])
        for name, fp in usage['files_sha256_lf'].items():
            self.assertEqual(sha256(outputs[name].encode()).hexdigest(), fp)
        with closing(sqlite3.connect(folder/'ledger.sqlite3')) as ledger, ledger:
            ledger.execute("UPDATE messages SET body='tampered' WHERE rowid=1")
        with self.assertRaisesRegex(ValueError, 'ledger mismatch'):
            audit.replay(folder, exp.STUDY)

    def test_cannot_export_unknown_reason_or_private_receipt_fields(self):
        rows = fixture()
        rows[1]['answer']['reason'] = 'unapproved'
        with self.assertRaisesRegex(ValueError, 'priority'):
            view.render(rows)
        rows[1]['answer']['reason'] = 'equity'
        rows[1]['config'] = 'local settings'
        with self.assertRaisesRegex(ValueError, 'receipt data'):
            report.files(rows, self.probe)
        del rows[1]['config']
        exported = audit.export_turns(rows, exp.STUDY)
        path = self.root/'turns.csv'
        for data in (exported.replace(',reach\n', ',\n', 1),
                     exported.replace(',reach\n', ',unsupported\n', 1),
                     exported.replace('member,', 'member,alt,', 1)):
            path.write_text(data, encoding='utf8', newline='')
            with self.assertRaises(ValueError):
                audit.read_turns(path, exp.STUDY)

    def test_incomplete_trials_displayed_without_invented_pairs(self):
        rows = fixture()
        for row in rows:
            if row['arm'] == 'pooled' and row['member'] == exp.SEATS[0]:
                row.pop('answer')
                row.update(status='invalid')
        self.assertIn('No trial had every ballot', report.files(rows, self.probe)['summary.md'])
        data = view.view_data(rows)
        self.assertEqual(data['overview']['all']['paths']['first']['matched'], 60)
        voter = data['panels'][0]['votes'][exp.SEATS[0]]
        self.assertFalse(voter['matched'])
        self.assertNotIn('vote', voter['turns']['pooled'])
        failed = lookup(rows, 'pooled')
        for k in ('input', 'output', 'total'):
            del failed[k]
        failed.update(status='not_listed', attempted=False)
        with self.assertRaisesRegex(ValueError, 'no inference'):
            report.prompt(trials(rows), 'shade', 1, 'pooled', exp.SEATS[0])
        with self.assertRaisesRegex(ValueError, 'unknown trial'):
            report.prompt(trials(rows), 'bogus', 5, 'pooled', exp.SEATS[0])

    def test_self_contained_bilingual_view(self):
        rows = fixture()
        data = view.view_data(rows)
        self.assertEqual(len(data['panels']), 12)
        self.assertEqual(set(data['overview']), {'all', 'meals', 'internet', 'shade'})
        self.assertEqual(data['overview']['all']['physical']['calls'], 432)
        reviews = data['overview']['all']['exploratory_reviews']
        self.assertEqual(reviews['pending']['selected'], [])
        self.assertEqual(reviews['conflict']['paths']['both']['calls'], 72)
        member = exp.SEATS[2]
        sent = report.prompt(trials(rows), 'shade', 1, 'both', member)
        preferences = data['panels'][0]['votes'][member]['peers']
        self.assertEqual(preferences, json.loads(sent[1]['content'])['anonymous_initial_preferences'])
        self.assertTrue(all(set(p) == {'vote', 'reason'} for p in preferences))
        self.assertEqual(len(data['contrasts']), 7)
        for lang in ('en', 'zh'):
            html = view.render(rows, lang)
            self.assertIn(f'<html lang="{lang}">', html)
            self.assertNotIn('__EVIDENCE_DATA__', html)
            self.assertIn("default-src 'none'", html)
            self.assertNotIn('<script src=', html)
            self.assertNotIn('fetch(', html)
            self.assertEqual(html.count('</script>'), 1)
        with self.assertRaises(ValueError):
            view.render(rows, 'unsupported')

    def test_portable_archive_is_reproducible_and_checks_arithmetic_after_rehash(self):
        rows = fixture()
        exports = report.files(rows, self.probe)
        exports['index.html'] = view.render(rows)
        exports['receipts.sqlite3'] = 'exclude unlisted inputs'
        path = self.root/'fresh'/'one.zip'
        digest = report.bundle(path, exports)
        self.assertEqual(digest, sha256(path.read_bytes()).hexdigest())
        self.assertEqual(digest, report.bundle(self.root/'two.zip', exports))
        with self.assertRaises(FileExistsError):
            report.bundle(path, exports)
        with ZipFile(path) as zipfile:
            self.assertEqual(zipfile.namelist(),
                             ['phase3-evidence/'+name for name in (*report.PUBLIC_FILES, 'verify.py', 'README.md')])
            self.assertIsNone(zipfile.testzip())
            zipfile.extractall(self.root)
        folder = self.root/'phase3-evidence'
        command = [sys.executable, '-I', '-B', 'verify.py']
        result = subprocess.run(command, cwd=folder, check=True, capture_output=True)
        self.assertIn(b'Verified 12 finished trials', result.stdout)
        wrong = folder/'evidence_comparisons.csv'
        wrong.write_bytes(wrong.read_bytes().replace(b',gain,', b',equal,', 1))
        manifest = folder/'evidence_usage.json'
        data = json.loads(manifest.read_text(encoding='utf8'))
        data['files_sha256_lf'][wrong.name] = sha256(wrong.read_bytes()).hexdigest()
        manifest.write_text(json.dumps(data), encoding='utf8')
        bad = subprocess.run(command, cwd=folder, capture_output=True)
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn(b'failed for trial signal', bad.stderr)

    def test_dry_run_never_calls_provider_and_live_requires_authorization(self):
        for mode in ([], ['--probe']):
            buf = io.StringIO()
            with (patch('sys.argv', ['runner', *mode]), patch.object(run, 'live') as live,
                  redirect_stdout(buf)):
                exp.main()
                live.assert_not_called()
            self.assertEqual(len(json.loads(buf.getvalue())['order']), 1 if mode else 12)
        with (patch('sys.argv', ['runner', 'unused']), patch.object(run, 'live') as live,
              patch('sys.stderr', io.StringIO()), self.assertRaises(SystemExit)):
            exp.main()
        live.assert_not_called()

    def test_read_only_progress_rejects_tampering_and_never_counts_unfinished_turns(self):
        folder = self.root/'progress'
        folder.mkdir()
        journal = folder/'receipts.sqlite3'
        n = 0

        def pause(*args, **kwargs):
            nonlocal n
            n += 1
            if n == 41:
                raise KeyboardInterrupt()
            return response(*args, **kwargs)

        with (closing(sqlite3.connect(journal)) as db, closing(Kernel(':memory:')) as kernel,
              redirect_stdout(io.StringIO())):
            run.initialize(db, 'fixed', exp.STUDY)
            self.assertEqual(report.progress(folder)['recorded'], 0)
            with self.assertRaises(KeyboardInterrupt):
                run.collect(db, kernel, pause, exp.STUDY)
        before = journal.read_bytes()
        with patch.object(exp.transit_debate, '_read', side_effect=AssertionError('credentials')):
            info = report.progress(folder)
        self.assertEqual(before, journal.read_bytes())
        self.assertEqual((info['recorded'], info['scheduled'], info['completed_trials']), (40,432,1))
        self.assertEqual(info['physical']['calls'], 40)
        self.assertTrue(info['reserved'])
        self.assertNotIn('answer', info['last_recorded'])
        with closing(sqlite3.connect(journal)) as db, db:
            db.execute("UPDATE turns SET request_hash='changed' WHERE rowid=21")
        with self.assertRaisesRegex(ValueError, 'changed prompt'):
            report.progress(folder)
