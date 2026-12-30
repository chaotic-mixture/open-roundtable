"""Endpoint presence, pricing and account permissions are separate observations."""
import json
import unittest
from unittest.mock import patch

from examples import cr01_relay as relay
from examples.cr01b_transport import Stop


class RelayChecks(unittest.TestCase):
    def test_config_check_reports_only_flags_and_never_dials_a_supplied_url(self):
        v = dict(enabled=False,model='',base_url='',free_only=True,allow_key_rotation=False,
                 api_keys=['local-value'])
        with patch.object(relay,'HTTPSConnection',side_effect=AssertionError('unexpected request')):
            status = relay.configured(dict(relays={'private-name':v}))
            self.assertEqual(status,[['disabled','endpoint_missing','model_missing']])
            v.update(enabled=True,model='example-model',base_url='https://example.invalid')
            status = relay.configured(dict(relays={'private-name':v}))
            self.assertEqual(status,[['requires_separate_route_review']])
            v.update(free_only=False,allow_key_rotation=True)
            self.assertEqual(relay.configured(dict(relays={'private-name':v})),
                             [['free_only_not_set','rotation_not_disabled']])

    def test_free_label_or_fallback_cannot_count_as_an_available_free_route(self):
        price = dict(prompt='0',completion='0')
        model = dict(id=relay.MODEL,pricing=price)
        with patch.object(relay,'_fetch',side_effect=[[dict(model,id=relay.MODEL.split(':')[0])],None]):
            result = relay.catalog()
            self.assertFalse(result['exact_listing'])
            self.assertIsNone(result['listing_zero_prices'])
            self.assertEqual(result['endpoint_status'],'http_404')
        for entries,zero in (([],0),([dict(pricing=price)],1),([dict(pricing=dict(price,request='0.01'))],0),
                             ([dict(pricing={'prompt':'0'})],0),([dict(pricing=dict(price,prompt='nan'))],0)):
            with patch.object(relay,'_fetch',side_effect=[[model],dict(id=relay.MODEL,endpoints=entries)]):
                result = relay.catalog()
                self.assertTrue(result['listing_zero_prices'])
                self.assertEqual(result['endpoints_with_zero_prices'],zero)
                self.assertFalse(result['account_verified'])
                self.assertFalse(result['inference_enabled'])
        for bad in (([model,model],None),([model],dict(id='changed',endpoints=[])),([],None)):
            with patch.object(relay,'_fetch',side_effect=bad), self.assertRaises(Stop):
                relay.catalog()

    def test_public_gets_have_fixed_destinations_and_no_credentials(self):
        with patch.object(relay,'_read',side_effect=AssertionError('no configuration expected')), \
                patch.object(relay,'HTTPSConnection') as connection:
            client = connection.return_value
            reply = client.getresponse.return_value.__enter__.return_value
            reply.status = 200
            reply.read.return_value = json.dumps(dict(data=[dict(id='safe')])).encode()
            self.assertEqual(relay._fetch(relay.CATALOG),[dict(id='safe')])
            connection.assert_called_once_with('openrouter.ai',timeout=25)
            client.request.assert_called_once_with('GET','/api/v1/models',headers={'Accept':'application/json'})
            reply.status = 302
            with self.assertRaises(Stop):
                relay._fetch(relay.CATALOG)
            with self.assertRaises(Stop):
                relay._fetch('/other')
            self.assertEqual(client.request.call_count,2)
            reply.status = 404
            self.assertIsNone(relay._fetch(relay.ENDPOINTS))
            with self.assertRaises(Stop):
                relay._fetch(relay.CATALOG)
