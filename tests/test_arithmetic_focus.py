"""Guard the evidence, scope and score of the local focus diagnostic."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from examples import arithmetic_focus as focus
from examples.arithmetic_advice import MODELS, plan
from examples.civic_cases import canonical


class Focus(unittest.TestCase):
    def test_same_inputs_and_strict_comparison(self):
        samples = list(focus.schedule())
        self.assertEqual(len({t['request_hash'] for t, _, _ in samples}), 216)
        self.assertEqual(Counter(t['model'] for t, _, _ in samples), {m:108 for m in MODELS})
        for i, case, _, _ in plan():
            auth, one, numbers = (focus.request(case, i, arm, MODELS[0])[0] for arm in focus.ARMS)
            self.assertEqual(auth[1], one[1])
            self.assertIn(focus.PERMISSION, auth[0]['content'])
            self.assertIn(focus.PERMISSION, one[0]['content'])
            source = json.loads(numbers[1]['content'])
            self.assertEqual(source.keys(), {'q3'})
            words = source['q3'].strip('.').split()
            self.assertEqual(words[1:-1], ['is', 'strictly', 'greater', 'than'])
            self.assertEqual(int(words[0]) > int(words[-1]), case.key[-1] == 'T')
            self.assertNotIn(case.source.brief, str(numbers))

    def test_no_answers_fabricated(self):
        for text in ('{"q3":"TF"}', '{"q3":"T","q3":"T"}', '[]', '{"vote":"B","q3":"F"}'):
            with self.assertRaises(ValueError):
                focus.answer(text, 'one')
        self.assertEqual(focus.answer('{"q3":"u"}', 'numbers'), 'U')
        obj = dict(vote='A', reason='equity', q1='T', q2='U', q3='F')
        self.assertEqual(focus.answer(canonical(obj), 'authorized'), 'F')

    def test_public_focus_records_and_exact_prompts(self):
        self.assertEqual(sha256(focus.PATH.read_text(encoding='utf8').encode()).hexdigest(),
                         '87fdff1148874aff61015a252f7ca9b8ae5413e138c1b0083b4e0afd28e39388')
        with patch.object(focus.study.transit_debate, 'api', side_effect=AssertionError('network')):
            rows = focus.read(focus.PATH)
            data = focus.compare(rows, focus.seeds.public())
        self.assertEqual(focus.stats(rows), dict(calls=216, invalid=0, input=61896, output=3111,
                                                 tokens=65007, ms=67172))
        for model, scores in data.items():
            self.assertIn(model, MODELS)
            self.assertEqual(scores['baseline']['success'], 0)
            self.assertEqual(scores['one']['success'], 3)
            self.assertEqual(scores['numbers']['success'], 17 if model == MODELS[0] else 18)
            for score in scores.values():
                self.assertEqual(score['pairs'], 18)
                self.assertEqual(score['right'] + score['wrong'] + score['abstain'], 36)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'changed.csv'
            text = focus.PATH.read_text(encoding='utf8')
            path.write_text(text.replace(rows[0]['request_hash'], 'changed', 1), encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'unexpected focus'):
                focus.read(path)
