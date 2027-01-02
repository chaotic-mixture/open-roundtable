"""End-to-end release replay from public files only."""
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from examples import evidence_citations, phase3_report, transit_debate


class OfflineReports(TestCase):
    def test_shared_rounds_and_expert_accounting_remain_separate(self):
        with patch.object(transit_debate, '_read', side_effect=AssertionError('read credentials')), \
                patch('socket.socket.connect', side_effect=AssertionError('connected')):
            report = phase3_report.replay()
        for study, calls, credits, tokens, missing in (
                ('civic', 312, 310, 381879, 2), ('evidence', 424, 417, 594905, 7)):
            data = report[study]
            w = data['physical']
            self.assertEqual((w['calls'], w['credits'], w['tokens'], w['missing_usage']),
                             (calls, credits, tokens, missing))
            self.assertLess(calls, sum(p['calls'] for p in data['paths'].values()))
        self.assertEqual(report['citations']['replay_ledger_credits'], 75)
        self.assertEqual(report['citations']['new_model_calls'], 0)
        table = phase3_report.markdown(report)
        self.assertIn('pending -> facts | 6 | 14/60 | 106/16/58 | 2/1/43 | 3 | 1/12 | 0/1 | 106 | 104', table)
        self.assertIn('distributed -> peers | 6 | 2/72 | 162/18/36', table)
        self.assertIn('pooled | 0 | 25/60 | 149/18/13', table)
        self.assertIn('1/18 trials', table)
        self.assertIn('3/12 trials', table)

    def test_fresh_directory_with_both_viewers_and_recheckable_ledger(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / 'results'
            data = phase3_report.replay(out, 'zh')
            for name in ('civic', 'evidence'):
                html = (out / name / 'index.html').read_text(encoding='utf8')
                self.assertIn('<html lang="zh">', html)
            with ZipFile(out / 'evidence.zip') as archive:
                self.assertIn('phase3-evidence/verify.py', archive.namelist())
                self.assertEqual(archive.read('phase3-evidence/index.html'), html.encode())
            rows = phase3_report.civic_audit.read_turns(out / 'evidence' / 'evidence_turns.csv',
                                                       phase3_report.evidence_run.STUDY)
            self.assertEqual(evidence_citations.run(rows, verify=out / 'citations.sqlite3'), data['citations'])
            self.assertEqual((out / 'summary.md').read_text(encoding='utf8'), phase3_report.markdown(data, True))
            summary = json.loads((out / 'summary.json').read_text(encoding='utf8'))
            self.assertEqual(summary['citations']['avoided_duplicate_posts'], 9)
            with self.assertRaises(FileExistsError):
                phase3_report.replay(out)

    def test_refuse_inconsistent_metrics_before_creating_output(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('civic_turns.csv', 'civic_usage.json', 'evidence_turns.csv', 'evidence_probe.csv'):
                copyfile(phase3_report.HERE / name, root / name)
            (root / 'civic_metrics.csv').write_text('invalid\n', encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'civic_metrics.csv'):
                phase3_report.replay(root / 'output', root=root)
            self.assertFalse((root / 'output').exists())

    def test_language_switch_changes_view_not_portable_evidence(self):
        with TemporaryDirectory() as tmp, patch(
                'socket.socket.connect', side_effect=AssertionError('connected')):
            en, zh = Path(tmp) / 'en', Path(tmp) / 'zh'
            self.assertEqual(phase3_report.replay(en, 'en'), phase3_report.replay(zh, 'zh'))
            with ZipFile(en / 'evidence.zip') as first, ZipFile(zh / 'evidence.zip') as second:
                self.assertEqual(first.namelist(), second.namelist())
                changed = {name for name in first.namelist()
                           if first.read(name) != second.read(name)}
                self.assertEqual(changed, {'phase3-evidence/index.html'})
                for archive, language in ((first, 'en'), (second, 'zh')):
                    page = archive.read('phase3-evidence/index.html').decode('utf8')
                    self.assertIn(f'<html lang="{language}">', page)

    def test_portable_bundle_contains_only_public_replay_files(self):
        expected = {
            'evidence_turns.csv', 'evidence_probe.csv', 'evidence_metrics.csv',
            'evidence_comparisons.csv', 'evidence_usage.json', 'summary.md',
            'summary.json', 'index.html', 'verify.py', 'README.md',
        }
        with TemporaryDirectory() as tmp, patch(
                'socket.socket.connect', side_effect=AssertionError('connected')):
            out = Path(tmp) / 'report'
            phase3_report.replay(out, 'en')
            self.assertTrue((out / 'citations.sqlite3').is_file())
            with ZipFile(out / 'evidence.zip') as archive:
                self.assertCountEqual(archive.namelist(),
                                      ['phase3-evidence/' + name for name in expected])
                for name in sorted(expected):
                    if name.startswith('evidence_'):
                        with self.subTest(name=name):
                            self.assertEqual(archive.read('phase3-evidence/' + name),
                                             (out / 'evidence' / name).read_bytes())

    def test_stale_probe_design_stops_before_accounting(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for pattern in ('civic_*.csv', 'evidence_*.csv', 'civic_usage.json', 'evidence_usage.json'):
                for source in phase3_report.HERE.glob(pattern):
                    copyfile(source, root / source.name)
            usage = root / 'evidence_usage.json'
            original = usage.read_text(encoding='utf8')
            data = json.loads(original)
            # A valid-looking digest from the other study, not a malformed file.
            probe = data['probe_design_sha256']
            self.assertNotEqual(probe, data['design_sha256'])
            self.assertEqual(original.count(probe), 1)
            usage.write_text(original.replace(probe, data['design_sha256']), encoding='utf8')
            with patch.object(evidence_citations, 'run') as accounting:
                with self.assertRaisesRegex(ValueError, 'evidence_usage.json'):
                    phase3_report.replay(root / 'out', root=root)
                accounting.assert_not_called()
            self.assertFalse((root / 'out').exists())

    def test_existing_replay_directory_is_never_reused(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / 'previous'
            out.mkdir()
            # A rerun must not mix a new ledger with an older evidence bundle.
            old = {'summary.json': b'{}\n', 'evidence.zip': b'prior bundle'}
            for name, contents in old.items():
                (out / name).write_bytes(contents)
            with patch.object(evidence_citations, 'run') as accounting:
                with self.assertRaises(FileExistsError):
                    phase3_report.replay(out)
                accounting.assert_not_called()
            self.assertEqual({p.name: p.read_bytes() for p in out.iterdir()}, old)

    def test_truncated_probe_is_not_an_abstention(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('civic_turns.csv', 'evidence_turns.csv'):
                copyfile(phase3_report.HERE / name, root / name)
            probe = 'evidence_probe.csv'
            lines = (phase3_report.HERE / probe).read_bytes().splitlines(keepends=True)
            self.assertTrue(lines[-1].strip())
            (root / probe).write_bytes(b''.join(lines[:-1]))
            with patch.object(evidence_citations, 'run') as accounting:
                with self.assertRaisesRegex(ValueError, 'incomplete export'):
                    phase3_report.replay(root / 'out', root=root)
                accounting.assert_not_called()
            self.assertFalse((root / 'out').exists())

    def test_same_count_duplicate_probe_cannot_replace_another_member(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('civic_turns.csv', 'evidence_turns.csv'):
                copyfile(phase3_report.HERE / name, root / name)
            probe = 'evidence_probe.csv'
            lines = (phase3_report.HERE / probe).read_bytes().splitlines(keepends=True)
            self.assertNotEqual(lines[1], lines[2])
            # Both members voted A. A count-only check would miss the substitution.
            lines[2] = lines[1]
            (root / probe).write_bytes(b''.join(lines))
            with patch.object(evidence_citations, 'run') as accounting:
                with self.assertRaisesRegex(ValueError, 'unexpected slot or order'):
                    phase3_report.replay(root / 'out', root=root)
                accounting.assert_not_called()
            self.assertFalse((root / 'out').exists())

    def test_replayed_final_receipt_stops_before_accounting(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('civic_turns.csv', 'evidence_turns.csv'):
                copyfile(phase3_report.HERE / name, root / name)
            probe = 'evidence_probe.csv'
            raw = (phase3_report.HERE / probe).read_bytes()
            # Every expected slot is present and in order. Only EOF differs.
            self.assertTrue(raw.endswith(bytes([10])))
            (root / probe).write_bytes(raw + raw.splitlines(keepends=True)[-1])
            with patch.object(evidence_citations, 'run') as accounting:
                with self.assertRaisesRegex(ValueError, 'extra receipt'):
                    phase3_report.replay(root / 'out', root=root)
                accounting.assert_not_called()
            self.assertFalse((root / 'out').exists())
