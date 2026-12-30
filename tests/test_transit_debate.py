import json
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from examples import transit_debate as debate


class TransitTests(unittest.TestCase):
    def test_public_example_cannot_authorize_a_real_connection(self):
        cfg = dict(policy=debate.POLICY, relays={'panel': dict(
            dashboard='https://relay.example', allow_key_rotation=False, api_keys=['fixture']*6)})
        with (patch.object(debate, '_read', return_value=cfg),
              patch.object(debate, 'lookup') as catalog, patch.object(debate, '_https') as wire):
            with self.assertRaisesRegex(debate.Stop, 'route_mismatch'):
                debate.request(debate.RELAY[0], [], {})
            catalog.assert_not_called()
            wire.assert_not_called()

    @patch.object(debate, 'RELAY_HOST_SHA256', sha256(b'relay.example').hexdigest())
    @patch.object(debate, 'LEGACY_LABEL_SHA256', sha256(b'local').hexdigest())
    def test_relay_binding_rejects_unknown_ambiguous_or_insecure_entries(self):
        service = dict(dashboard='https://relay.example', allow_key_rotation=False,
                       api_keys=['fixture']*6)
        for label in ('local', 'panel'):
            self.assertEqual(debate.relay_settings(dict(relays={label:service})),
                             ('relay.example', service['api_keys']))
        invalid = [dict(panel=service, local=service), dict(unknown=service),
                   dict(panel=dict(service, api_keys=['fixture']*5)),
                   dict(panel=dict(service, allow_key_rotation=True))]
        for address in ('https://other.example','https://name@relay.example','http://relay.example',
                        'https://relay.example:8443','https://relay.example?q=1',
                        'https://relay.example#anchor','https://relay.example\n', 'https://[bad'):
            invalid.append(dict(panel=dict(service, dashboard=address)))
        for relays in invalid:
            with self.assertRaisesRegex(debate.Stop, 'route_mismatch'):
                debate.relay_settings(dict(relays=relays))
        for value in ('', 'two words', 'a\nb', None):
            with self.assertRaisesRegex(debate.Stop, 'route_disabled'):
                debate.relay_key([value] + ['fixture']*5, debate.RELAY[0])

    def test_reject_external_links_and_surplus_fields(self):
        for reason in ('https://invalid.example','sk-placeholder'):
            with self.assertRaises(ValueError):
                debate.parse(json.dumps(dict(vote='yes',reason=reason)))
        with self.assertRaises(ValueError):
            debate.parse('{"vote":"no","reason":"wait times","name":"A"}')

    @patch.object(debate,'catalog',return_value={})
    def test_isolation_quorum_and_failure(self,_):
        calls=[]
        def fake(name,msg,row):
            text=msg[-1]['content']
            self.assertEqual('Anonymous peers' in text,row['stage']==2)
            self.assertNotIn(debate.RELAY[0],text)
            calls.append(name)
            if name==debate.LOCAL:
                raise RuntimeError('secret')
            row.update(input=10,output=5)
            return json.dumps(dict(vote='no' if row['stage']==2 else 'yes',reason='Long waits'))
        with tempfile.TemporaryDirectory() as tmp, patch.object(debate,'request',fake):
            dest=Path(tmp)/'example'
            debate.run(dest)
            data=json.loads((dest/'result.json').read_text())
            self.assertEqual(calls.count(debate.LOCAL),1)
            self.assertEqual(data['credits'],16)
            self.assertEqual(data['state'],'RESOLVED')
            self.assertEqual(len(data['changed']),8)
            self.assertNotIn('secret',str(data))
            with self.assertRaises(FileExistsError):
                debate.run(dest)
