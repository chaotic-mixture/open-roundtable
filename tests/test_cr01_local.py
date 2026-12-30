"""Offline contract tests for the optional low-memory chooser."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from contextlib import contextmanager

from examples.cr01_catalog import Catalog, tasks
from examples.cr01_local import _body, _receipt, _weights, cycling, MemoryPressure
from examples.cr01_search import build_request, parse_choice
from examples.discussion_turns import parse_turn


class LocalChooserTests(unittest.TestCase):
    def test_memory_recovery_precedes_dispatch_and_never_retries_a_live_call(self):
        log = []
        class Session:
            engine = {'identity':'fixture'}
            def ready(self):
                if len(log)==1:
                    raise MemoryPressure('transient')
            def __call__(self,path,payload=None):
                log.append('dispatched')
                raise OSError('unknown outcome')
        @contextmanager
        def loader():
            log.append('start')
            try:
                yield Session()
            finally:
                log.append('stop')
        with cycling(loader) as active:
            active.ready()
            with self.assertRaises(OSError):
                active('/api/chat',{})
        self.assertEqual(log,['start','stop','start','dispatched','stop'])

    def test_reloading_different_engine_is_rejected(self):
        logs = []
        class Changed:
            def ready(self):
                raise MemoryPressure('transient')
        @contextmanager
        def loader():
            logs.append('load')
            value = Changed()
            value.engine = {'identity':len(logs)}
            yield value
        with cycling(loader) as active:
            with self.assertRaisesRegex(ValueError,'changed'):
                active.ready()

    def test_shared_controls_examples_and_actual_token_receipts(self):
        task = tasks(True)[1]
        profile = dict(model='a:b',capabilities=['completion','thinking'],controls=[True,False],context=16384)
        cards = Catalog(100,0).allowed(task)
        plain,count = build_request(task,cards,profile,seed=41)
        request,n = build_request(task,cards,dict(profile,illustrated=True),seed=41)
        self.assertGreater(n,count)
        self.assertEqual(request['messages'][-1],plain['messages'][-1])
        body = _body(request)
        self.assertEqual(body['max_tokens'],64)
        self.assertEqual(body['temperature'],0)
        self.assertEqual(body['seed'],41)
        self.assertFalse(body['cache_prompt'] or body['chat_template_kwargs']['enable_thinking'])
        self.assertEqual(body['response_format']['json_schema']['schema'],request['format'])
        msg = dict(content='{"rank":[2,1],"use":2}')
        reply = dict(model='a:b',choices=[dict(finish_reason='stop',message=msg)],
                     usage=dict(prompt_tokens=372,completion_tokens=14,total_tokens=386),
                     timings=dict(cache_n=0))
        turn = parse_turn(request,_receipt(reply),validator=parse_choice)
        self.assertEqual(turn['opinion'],dict(rank=[2,1],use=2))
        self.assertEqual((turn['prompt'],turn['generated'],turn['cached']),(372,14,0))
        for change in (dict(truncated=True),dict(usage=dict(reply['usage'],total_tokens=12)),
                       dict(choices=[]),dict(choices=[dict(finish_reason='stop',
                                                          message=dict(msg,reasoning_content='hidden'))])):
            with self.assertRaises(ValueError):
                _receipt(dict(reply,**change))
        with self.assertRaises(ValueError):
            _body(dict(request,think=True))

    def test_local_weights_must_match_installed_manifest_and_blob(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = b'local model'
            blob = sha256(data).hexdigest()
            w = root/'blobs'/('sha256-'+blob)
            w.parent.mkdir()
            w.write_bytes(data)
            m = root/'manifests'/'registry.ollama.ai'/'library'/'a'/'b'
            m.parent.mkdir(parents=True)
            m.write_text(json.dumps(dict(layers=[dict(mediaType='application/vnd.ollama.image.model',
                                                     digest='sha256:'+blob)])),encoding='utf8')
            profile = dict(model='a:b',digest=sha256(m.read_bytes()).hexdigest())
            self.assertEqual(_weights(root,profile),(w.resolve(),'sha256:'+blob))
            for changed in (dict(model='../a:b'),dict(digest='c'*64)):
                with self.assertRaises(ValueError):
                    _weights(root,dict(profile,**changed))
            # Newer multi-runner tags include the actual, content-addressed
            # distribution manifest as a layer of the installed wrapper.
            original = m.read_bytes()
            nested = root/'blobs'/('sha256-'+profile['digest'])
            nested.write_bytes(original)
            wrapper = json.loads(original)
            wrapper['layers'].append(dict(mediaType='application/vnd.docker.distribution.manifest.v2+json',
                                          digest='sha256:'+profile['digest']))
            m.write_text(json.dumps(wrapper),encoding='utf8')
            self.assertEqual(_weights(root,profile),(w.resolve(),'sha256:'+blob))
            nested.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                _weights(root,profile)
            nested.write_bytes(original)
            w.write_bytes(b'wrong')
            with self.assertRaises(ValueError):
                _weights(root,profile)
