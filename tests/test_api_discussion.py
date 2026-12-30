import tempfile
from pathlib import Path
import unittest

from examples.api_discussion import ballot, discuss, expert, messages, response, Stop


class DiscussionTests(unittest.TestCase):
    def test_closed_choices(self):
        for raw in ['[]','null','{"vote":"no","reason":"budget","extra":"secret"}',
                    '{"vote":"yes","reason":"arbitrary text"}']:
            self.assertIsNone(ballot(raw))
        self.assertRaises(Stop,response,'{"model":"other"}','requested')

    def test_anonymous_revote(self):
        seen = []
        def model(peers):
            seen.append(peers)
            return expert(peers)
        def failed(peers):
            raise RuntimeError('secret')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'run'
            seats = dict(expert=expert,private_name=model,failed=failed)
            result = discuss(path,seats,{})
            self.assertEqual(seen,[None,[('no','budget')]])
            self.assertNotIn('private_name',str(messages(seen[1])))
            self.assertEqual(len(result['turns']),5)
            self.assertEqual(result['credits'],4)
            self.assertEqual(result['kernel_state'],'RESOLVED')
            for name in ('events.jsonl','result.json'):
                self.assertNotIn('secret',(path/name).read_text())
            self.assertRaises(FileExistsError,discuss,path,seats,{})
