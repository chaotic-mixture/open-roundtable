"""Tests never require a running model or model weights."""
import json
import unittest

from open_roundtable.local_model import installed_profile, thinking_options
from examples.discussion_cases import SEATS, issues
from examples.discussion_turns import request_for, parse_turn


def fake_api(path, payload=None):
    return {'/api/tags': {'models': [{'name': 'test:1', 'digest': 'a'*64}]},
            '/api/show': {'capabilities': ['completion', 'thinking'],
                          'thinking': {'values': [False, True], 'default': True},
                          'model_info': {'test.context_length': 8192}},
            '/api/version': {'version': 'fixture'}}[path]


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.profile = installed_profile(fake_api, 'test:1')
        self.case = issues()[1]

    def test_local_only_and_no_guessing_named_reasoning_levels(self):
        with self.assertRaises(ValueError):
            installed_profile(fake_api, 'test:other')
        def remote(path, payload=None):
            return dict(fake_api(path, payload), remote_host='elsewhere')
        with self.assertRaises(ValueError):
            installed_profile(remote, 'test:1')
        self.assertEqual(thinking_options(self.profile, 'off'), {'think': False})
        self.assertEqual(thinking_options(self.profile, 'on'), {'think': True})
        levels = dict(self.profile, controls=['low','high'])
        self.assertEqual(thinking_options(levels, 'high'), {'think':'high'})
        with self.assertRaises(ValueError):
            thinking_options(levels, 'off')
        self.assertEqual(thinking_options(levels, 'default'), {})
        plain = dict(self.profile, controls=[], capabilities=['completion'])
        self.assertEqual(thinking_options(plain, 'off'), {})
        with self.assertRaises(ValueError):
            thinking_options(plain, 'on')

    def test_information_barrier_and_paired_requests(self):
        case = self.case
        a = request_for(case, 'direct', 'A', self.profile)
        self.assertEqual(a, request_for(case, 'delegated', 'A', self.profile))
        self.assertFalse(a['think'])
        self.assertEqual(a['options']['num_predict'], 128)
        body = json.loads(a['messages'][-1]['content'])
        self.assertNotIn('answer', body)
        self.assertNotIn('peers', body)
        self.assertNotIn('case', body)
        self.assertEqual(len(body['shifts']), len(case['common'])+1)
        first = {name: {'decision':'release', 'reason':'opinion-'+name} for name in SEATS}
        def again(mode):
            return request_for(case, mode, 'A', self.profile, first)
        with self.assertRaises(ValueError):
            request_for(case, 'direct', 'A', self.profile, {'A':first['A']})
        self.assertEqual(again('advisory'), again('delegated'))
        for mode in ['private','evidence','direct','delegated','advisory']:
            turn = again(mode)
            data = json.loads(turn['messages'][-1]['content'])
            self.assertEqual(data['own'], first['A'])
            self.assertEqual(len(data['shifts'])-len(case['common']), 1 if mode=='private' else 5)
            if mode in ('private','evidence'):
                self.assertNotIn('peers', data)
                self.assertNotIn('opinion-B', str(turn))
            else:
                self.assertEqual(set(data['peers']), set('BCDE'))
            self.assertEqual('first_poll' in data, mode in ('advisory','delegated'))

    def test_malformed_profiles_fail_before_dispatch(self):
        for endpoint, value in [
                ('/api/tags', {}), ('/api/tags', {'models':[{'name':'test:1','digest':None}]}),
                ('/api/show', {'capabilities':'completion'}),
                ('/api/show', {'capabilities':['completion'],'thinking':{'values':[0,1]}}),
                ('/api/show', {'capabilities':['completion'],'model_info':{'x.context_length':0}}),
                ('/api/version', {})]:
            with self.subTest(value=value, path=endpoint):
                def service(path, payload=None):
                    return value if path==endpoint else fake_api(path,payload)
                with self.assertRaises(ValueError):
                    installed_profile(service, 'test:1')

    def test_structured_answer_and_hidden_tokens(self):
        request = request_for(self.case, 'solo', 'E', self.profile)
        valid = json.dumps({'decision':'revise','reason':'two shifts overlap'})
        reply = dict(model='test:1',done=True,done_reason='stop',prompt_eval_count=90,eval_count=37,
                     message={'content':valid,'thinking':'do not retain this'})
        receipt = parse_turn(request,reply)
        self.assertEqual(receipt['opinion']['decision'], 'revise')
        self.assertEqual(receipt['generated'],37)
        self.assertTrue(receipt['thinking_observed'])
        self.assertNotIn('do not retain',str(receipt))
        for change in [{'message':{'content':'bad'}}, {'message':['malformed']}, {'done_reason':'length'},
                       {'message':{'content':valid.replace('revise','skip')}},
                       {'message':{'content':valid.replace('two shifts overlap',' ')}}]:
            bad = parse_turn(request,dict(reply,**change))
            self.assertIsNone(bad['opinion'])
            self.assertEqual(bad['generated'],37)
        for change in [{'model':'different'}, {'eval_count':False}, {'eval_count':129},
                       {'prompt_eval_count':None}, {'prompt_eval_count':5000}]:
            with self.assertRaises(ValueError):
                parse_turn(request,dict(reply,**change))
