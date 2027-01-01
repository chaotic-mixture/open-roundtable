"""Validate the archived measurements and portable viewer without any inference."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import shutil

from examples import yi_report as r


class ArchiveChecks(TestCase):
    def test_local_totals_and_schedules_from_normalized_answers(self):
        with patch('socket.socket.connect', side_effect=AssertionError):
            data = r.results()
        totals = data['usage']['all']
        self.assertEqual((totals['slots'], totals['valid'], totals['missing_usage']), (672, 672, 0))
        self.assertEqual(totals['input_tokens']+totals['output_tokens'], 150917)
        self.assertEqual(totals['wall_ns'], 180312977600)
        self.assertEqual(data['eligible'], [['position', regime, n]
                                           for regime in ('regular', 'mixed') for n in (148, 152)])
        self.assertEqual(data['advice']['split']['settled_with_gaps'], 11)
        self.assertEqual(len(data['polls']), 24)
        self.assertEqual(len(data['examples']), 16)
        self.assertEqual(len(data['pilot']), 2*2*4*2*8)
        self.assertEqual(len(data['frames']), 2*3*8*6)
        self.assertEqual(len(data['packing']), 6)
        self.assertEqual(len(data['receivers']), 2*2*7)
        self.assertEqual(len(data['layouts']), 2*2*3)
        for sample in data['examples']:
            self.assertEqual(len(sample['lines']), 12)
            self.assertEqual(len(sample['expected']), 12)
            for model in r.l.MODELS:
                for layout in ('packed', 'keyed', 'single'):
                    self.assertEqual(len(sample[model][layout]), 12)
        for row in data['layouts']:
            answers = [s[row['model']][row['layout']] for s in data['examples']
                       if s['arm'] == row['evidence']]
            expected = [s['expected'] for s in data['examples'] if s['arm'] == row['evidence']]
            pairs = list(zip(''.join(answers), ''.join(expected), strict=True))
            self.assertEqual(row['justified'], pairs.count(('U','U')))
            self.assertEqual(row['correct'], sum(a == e != 'U' for a, e in pairs))

    def test_fingerprints_cover_changed_usage_and_valid_looking_answers(self):
        with TemporaryDirectory() as temp:
            target = Path(temp)/'data'
            shutil.copytree(r.b.ARCHIVE, target)
            r.receipt(target)
            path = target/'questions.csv'
            lines = path.read_text(encoding='utf8').splitlines()
            parts = lines[1].split(',')
            offset = lines[0].split(',').index('answers')
            parts[offset] = ('T' if parts[offset][0] != 'T' else 'F')+parts[offset][1:]
            path.write_text('\n'.join([lines[0], ','.join(parts), *lines[2:]])+'\n', encoding='utf8')
            with self.assertRaises(ValueError):
                r.receipt(target)

    def test_self_contained_report_and_no_overwrite(self):
        with TemporaryDirectory() as temp, patch('socket.socket.connect', side_effect=AssertionError):
            out = Path(temp)/'offline'
            data = r.results()
            r.write(out, data)
            with self.assertRaises(FileExistsError):
                r.write(out, data)
            self.assertEqual(json.loads((out/'summary.json').read_text(encoding='utf8')), data)
            self.assertTrue((out/'replay.sqlite3').is_file())
            for lang, name in (('en', 'index.html'), ('zh', 'index.zh.html')):
                page = (out/name).read_text(encoding='utf8')
                self.assertIn(f'<html lang="{lang}"', page)
                self.assertIn("default-src 'none'", page)
                self.assertNotIn('http://', page)
                self.assertNotIn('https://', page)
                self.assertNotIn('private/', page)
                self.assertNotIn('@@', page)
            self.assertNotIn('</script><svg', r.render({'id':'</script><svg'}, 'zh'))
            with self.assertRaises(ValueError):
                r.render(data, 'unknown')
