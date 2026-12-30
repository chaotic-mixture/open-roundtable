"""No network access, account credentials or installed model is needed for these tests."""
from copy import deepcopy
import json
import unittest
from unittest.mock import patch

from examples.cr01_local import FLAGS, _flags
from examples.cr01b_cases import cases
from examples.cr01b_transport import (
    FreeBigModel, GLM, POLICY, Stop, _body, _credential, _https, _receipt, _refusal, choice_request,
    free_price, inspect,
)


def settings():
    return dict(policy=POLICY.copy(),providers={'bigmodel':dict(api_key='example-only',model=GLM,free_only=True)})


def reply():
    return dict(model=GLM,usage=dict(prompt_tokens=122,completion_tokens=14,total_tokens=136),
                choices=[dict(message=dict(content='{"rank":[2,1],"use":2}'),finish_reason='stop')])


class TransportTests(unittest.TestCase):
    def test_rejects_model_changes_paid_fallback_and_unapproved_configuration(self):
        for name in POLICY:
            fixture = settings()
            fixture['policy'][name] = not POLICY[name]
            with self.assertRaises(Stop):
                _credential(fixture)
        for change in (dict(model='glm-4.7-flashx'),dict(free_only=False),dict(api_key=''),
                       dict(api_key='invalid\nvalue'),dict(base_url='https://example.org')):
            fixture = settings()
            fixture['providers']['bigmodel'].update(change)
            with self.assertRaises(Stop):
                _credential(fixture)
        fixture = settings()
        fixture['providers']['deepseek'] = dict(api_key='private-test')
        fixture['relays'] = dict(panel=dict(enabled=True,api_keys=['fake-a','fake-b']))
        status = inspect(fixture)
        self.assertEqual(status['deepseek'],'paid_disabled')
        self.assertEqual(status['relay'],'no_verified_free_route')
        self.assertEqual(status['bigmodel'],'needs_live_price_check')
        for text in ('private-test','fake-a','fake-b','example-only'):
            self.assertNotIn(text,json.dumps(status))

    def test_price_row_must_be_exact_and_unambiguous(self):
        row = '> | GLM-4.7-Flash | 200K | 免费 | 免费 | 限时免费 | 免费 |'
        self.assertTrue(free_price(row))
        for line in (row.replace('Flash','FlashX'),row.replace('免费','0.1',1),row.replace('200K','unknown'),
                     row.replace('免费','试用'),row+'\n'+row,'',row+' text'):
            self.assertFalse(free_price(line))

    def test_no_authorization_for_unlisted_message_or_unverified_price(self):
        request = choice_request(cases()[0],False,GLM)
        provider = FreeBigModel()
        with patch('examples.cr01b_transport._read',return_value=settings()), \
                patch('examples.cr01b_transport._https',return_value='unknown') as wire:
            with self.assertRaisesRegex(Stop,'price_expired'):
                provider(request)
            with self.assertRaisesRegex(Stop,'free_price_unconfirmed'):
                provider.ready(request)
            self.assertEqual(len(wire.call_args.args),2)
            for change in ('model','text','temperature'):
                changed = deepcopy(request)
                if change=='model':
                    changed['model'] = 'unknown'
                elif change=='text':
                    changed['messages'][1]['content'] += ' new private record'
                else:
                    changed['options']['temperature'] = 1
                with self.assertRaisesRegex(Stop,'unapproved_messages'):
                    provider.ready(changed)
                with self.assertRaisesRegex(Stop,'unapproved_messages'):
                    provider(changed)
            self.assertEqual(wire.call_count,1)

    def test_official_route_only_and_zero_tools(self):
        p = FreeBigModel()
        req = choice_request(cases()[0],True,GLM)
        with patch('examples.cr01b_transport._read',return_value=settings()), \
                patch('examples.cr01b_transport._check_price'), \
                patch('examples.cr01b_transport._https',return_value=json.dumps(reply())) as wire:
            p.ready(req)
            result = p(req)
            self.assertEqual(result['opinion'],dict(rank=[2,1],use=2))
            self.assertIsNone(result['cached'])
            host,target,body,credential = wire.call_args.args
            self.assertEqual((host,target),('open.bigmodel.cn','/api/paas/v4/chat/completions'))
            self.assertEqual(credential,'example-only')
            self.assertNotIn(credential,body.decode())
            self.assertEqual(body,_body(req))
            data = json.loads(body)
            self.assertEqual((data['model'],data['temperature'],data['max_tokens']),(GLM,0,64))
            self.assertEqual(data['thinking'],{'type':'disabled'})
            self.assertEqual(data['messages'],req['messages'])
            self.assertNotIn('tools',data)
            self.assertNotIn('shifts',data)

    def test_errors_are_reduced_to_safe_categories_and_never_follow_redirects(self):
        for code,category in ((1302,'1302'),('1305','1305'),(1113,'denied'),(1308,'denied'),
                              (1313,'denied'),('arbitrary','unknown')):
            data = json.dumps(dict(error=dict(code=code,message='do not retain')))
            self.assertEqual(_refusal(data),'http_429_'+category)
        with patch('examples.cr01b_transport.HTTPSConnection') as cls:
            conn = cls.return_value
            conn.getresponse.return_value.__enter__.return_value.status = 302
            with self.assertRaisesRegex(Stop,'http_302'):
                _https('example.org','/mock',b'{}','test-only')
            self.assertEqual(conn.request.call_count,1)
            conn.request.side_effect = OSError('do not retain')
            with self.assertRaisesRegex(Stop,'^transport_error$'):
                _https('example.org','/mock',b'{}','test-only')

    def test_rejects_wrong_route_invalid_usage_and_thinking(self):
        for k in ('route','usage','reasoning','tool'):
            v = reply()
            if k=='route':
                v['model'] = 'changed'
            if k=='usage':
                v['usage']['total_tokens'] += 1
            if k=='reasoning':
                v['choices'][0]['message']['reasoning_content'] = 'omit'
            if k=='tool':
                v['choices'][0]['message']['tool_calls'] = ['omit']
            with self.assertRaises(Stop):
                _receipt(v)
        for content in ('not json','{"rank":[],"use":0,"use":0}',''):
            v = reply()
            v['choices'][0]['message']['content'] = content
            self.assertIsNone(_receipt(v)['opinion'])
        v = reply()
        v['choices'][0]['finish_reason'] = 'length'
        self.assertIsNone(_receipt(v)['opinion'])

    def test_optional_cpu_mode_leaves_original_flags_alone(self):
        normal = _flags(False)
        flags = _flags(True)
        self.assertEqual(normal,FLAGS)
        self.assertEqual(normal[normal.index('-ngl')+1],'34')
        self.assertEqual(flags[flags.index('-ngl')+1],'0')
        self.assertEqual(flags[flags.index('--device')+1],'none')
        self.assertEqual(flags[flags.index('-c')+1],'16384')
        self.assertIn('--no-cache-prompt',flags)
