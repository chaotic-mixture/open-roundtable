"""Exercise discovery, lost receipt recovery and private-data boundaries over HTTP."""
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import closing, ExitStack
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

from examples.audit_peer_traffic import audit as audit_local_traffic
from examples.peer_node import confirms_public_record, deliver, discover, digest, ledger, resume, send, set_permission, validate_receipt
from examples.two_node_demo import SOURCE, audit, cli, run, start
from examples.rule_discovery import reconcile_dispatch
from examples.user_consult import NoFeasibleCandidate
from examples.peer_node import import_registration, partner_statement, reconcile, reconcile_online, service_account
from open_roundtable.data import connect, ingest, initialize, share_public


class PeerRecoveryTests(unittest.TestCase):
    def test_dispatch_reconciliation_rescores_stored_findings(self):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            body = dict(sender='A', recipient='B', source='roster', offer=['audit', 'reference'],
                        spec=dict(operation='schedule-audit-v1', rules=['P'], shifts=['Aaa:1-3', 'Bab:2-4']))
            job_id = digest(body)
            outcome = dict(state='AUDITED', findings={'P': ['AB']})
            receipt = dict(id=job_id, sender='B', recipient='A', credits=0, outcome=outcome)
            db.execute('INSERT INTO jobs(id,request,result) VALUES (?,?,?)',
                       (job_id, json.dumps(dict(body, id=job_id)), json.dumps(receipt)))
            self.assertEqual(reconcile_dispatch(db, 'roster', ['B']), 0)
            for findings in ([], ['AB', 'AC']):
                outcome['findings']['P'] = findings
                db.execute('UPDATE jobs SET result=? WHERE id=?', (json.dumps(receipt), job_id))
                with self.assertRaisesRegex(ValueError, 'stored audit findings'):
                    reconcile_dispatch(db, 'roster', ['B'])
            outcome['findings']['P'] = ['AB']
            body['spec']['shifts'] = ['Aaa:0-3', 'Bab:2-4']
            db.execute('UPDATE jobs SET request=?,result=? WHERE id=?',
                       (json.dumps(dict(body, id=job_id)), json.dumps(receipt), job_id))
            with self.assertRaisesRegex(ValueError, 'job identity mismatch'):
                reconcile_dispatch(db, 'roster', ['B'])

    def test_dispatch_reconciliation_rejects_swapped_receipts_from_same_provider(self):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            receipts = []
            for source in ('first', 'second'):
                body = dict(sender='A', recipient='B', source=source, offer=['audit', 'reference'],
                            spec=dict(operation='schedule-audit-v1', rules=['P'], shifts=['Aaa:1-2']))
                job_id = digest(body)
                receipt = json.dumps(dict(id=job_id, sender='B', recipient='A', credits=0,
                                          outcome=dict(state='AUDITED', findings={'P': []})))
                receipts.append(receipt)
                db.execute('INSERT INTO jobs(id,request,result) VALUES (?,?,?)',
                           (job_id, json.dumps(dict(body, id=job_id)), receipt))
                self.assertEqual(reconcile_dispatch(db, source, ['B']), 0)
            for source, swapped in zip(('first', 'second'), reversed(receipts)):
                db.execute("UPDATE jobs SET result=? WHERE json_extract(request,'$.source')=?", (swapped, source))
                with self.assertRaisesRegex(ValueError, 'receipt identity mismatch'):
                    reconcile_dispatch(db, source, ['B'])

    def test_draft_repair_rejects_audit_operation_before_replacing_shared_topic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'A'
            initialize(root)
            fixture = Path(__file__).resolve().parents[1]/'examples'/'consult_input.en.json'
            spec = json.loads(fixture.read_bytes())
            draft = json.loads(cli(root, 'draft-repair', SOURCE, str(fixture)).stdout)
            share_public(root, SOURCE, True, draft['sha256'])
            mixed = Path(tmp)/'mixed.json'
            mixed.write_text(json.dumps(dict(spec, operation='schedule-audit-v1')))
            rejected = cli(root, 'draft-repair', SOURCE, str(mixed), ok=False)
            self.assertEqual(rejected.returncode, 2)
            self.assertIn(b'schedule-audit-v1 selects an audit', rejected.stderr)
            with closing(connect(root, 'public')) as public:
                body, shared = public.execute('SELECT body,shared FROM records WHERE source=?', (SOURCE,)).fetchone()
            self.assertEqual((json.loads(body), shared), (spec, 1))

    def test_rejected_import_preserves_reviewed_registration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)/'A'
            initialize(root)
            (root/'node.json').write_text('{"name":"A"}')
            source, url = 'https://b.example/node', 'http://127.0.0.1:8123'
            record = dict(source=source, body=json.dumps(dict(name='B', url=url)))
            ingest(root, 'public', [record])
            share_public(root, source, True)
            with closing(ledger(root)) as db, patch('examples.peer_node.transfer') as fetch:
                with self.assertRaises(ValueError):
                    import_registration(root, db, 'B', 'relative/node', url)
                fetch.assert_not_called()
                for snapshot in ([record, record], [{}], [dict(record, body='null')]):
                    fetch.return_value = snapshot
                    with self.assertRaises(ValueError):
                        import_registration(root, db, 'B', source, url)
            with closing(connect(root, 'public')) as public:
                self.assertEqual(public.execute('SELECT source,body,shared FROM records').fetchall(),
                                 [(source, record['body'], 1)])

    def test_shared_record_confirmation_in_a_mixed_catalog(self):
        record = dict(source='topic', body='{"hours":1}')
        mixed = [None, {}, dict(source='other', body='plain text'), record]
        self.assertTrue(confirms_public_record(mixed, 'topic', {'hours': 1}))
        self.assertFalse(confirms_public_record(mixed, 'topic', {'hours': True}))
        self.assertFalse(confirms_public_record(mixed + [dict(record, body='{}')], 'topic', {'hours': 1}))
        self.assertFalse(confirms_public_record(mixed, 'other', {}))

    def test_receiver_preserves_charge_changed_while_consulting(self):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            root = Path(tmp)
            (root/'node.json').write_text('{"name":"B","model":"fixture"}')
            spec = json.loads((Path(__file__).resolve().parents[1]/'examples'/'consult_input.json').read_bytes())
            spec['search_nodes'] = 1
            body = dict(sender='A', recipient='B', source='public', spec=spec)
            request = dict(body, id=digest(body))
            db.execute("INSERT INTO peers VALUES ('A','http://127.0.0.1:8001')")
            set_permission(db,'A',True,1)

            def finish_search(*args):
                with closing(sqlite3.connect(root/'network.sqlite3')) as other, other:
                    other.execute('UPDATE jobs SET credits=1 WHERE id=?',(request['id'],))
                raise NoFeasibleCandidate(dict(status='unknown',nodes=1))

            published = [dict(source='public',body=json.dumps(spec))]
            with patch('examples.peer_node.transfer',return_value=published), patch('examples.peer_node.consult',finish_search):
                with self.assertRaisesRegex(ValueError,'changed job record'):
                    deliver(root,db,request)
                self.assertEqual(db.execute('SELECT result,credits FROM jobs').fetchone(),(None,1))

    def test_invalid_kernel_receipt_leaves_network_job_pending(self):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            root = Path(tmp)
            (root/'node.json').write_text('{"name":"B"}')
            body = dict(sender='A',recipient='B',source='public',spec={})
            request = dict(body,id=digest(body))
            db.execute("INSERT INTO peers VALUES ('A','http://127.0.0.1:8001')")
            set_permission(db,'A',True,0)
            db.execute('INSERT INTO jobs(id,request) VALUES (?,?)',(request['id'],json.dumps(request)))
            db.commit()
            receipt = dict(id=request['id'],sender='B',recipient='A',credits=2,outcome=dict(state='RESOLVED'))
            with closing(sqlite3.connect(root/(request['id']+'.sqlite3'))) as kernel:
                kernel.execute('CREATE TABLE peer_receipt (id TEXT PRIMARY KEY,result TEXT)')
                kernel.execute('CREATE TABLE messages (cost INTEGER)')
                kernel.executemany('INSERT INTO messages VALUES (?)',[(1,),(1,)])
                with patch('examples.peer_node.transfer',return_value=[dict(source='public',body='{}')]):
                    for changes in [dict(recipient='C'),dict(credits=1)]:
                        kernel.execute('INSERT OR REPLACE INTO peer_receipt VALUES (?,?)',
                                       (request['id'],json.dumps(receipt | changes)))
                        kernel.commit()
                        with self.assertRaises(ValueError):
                            deliver(root,db,request)
                        self.assertEqual(db.execute('SELECT result,credits FROM jobs').fetchone(),(None,0))
                    with kernel:
                        kernel.execute('UPDATE peer_receipt SET result=?',(json.dumps(receipt),))
                    with db:
                        db.execute('UPDATE jobs SET credits=1')
                    with self.assertRaisesRegex(ValueError, 'pending job has a posted charge'):
                        deliver(root,db,request)
                    self.assertEqual(db.execute('SELECT result,credits FROM jobs').fetchone(),(None,1))
                    with db:
                        db.execute('UPDATE jobs SET credits=0')
                    self.assertEqual(deliver(root,db,request), (receipt,False))
                    self.assertEqual(db.execute('SELECT credits FROM jobs').fetchone(),(2,))

    def test_restart_after_model_dispatch_without_receipt_keeps_job_pending(self):
        started = threading.Event()
        release = threading.Event()
        calls = []

        live_model = os.environ.get('ROUNDTABLE_INTERRUPTION_TEST_MODEL')
        observed_usage = Future()

        class Model(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers['Content-Length']))
                calls.append((self.path, digest(json.loads(body))))
                if live_model:
                    try:
                        with closing(HTTPConnection('127.0.0.1', 11434, timeout=300)) as upstream:
                            upstream.request('POST', self.path, body, {'Content-Type': 'application/json'})
                            started.set()
                            response = upstream.getresponse()
                            if response.status != 200:
                                raise RuntimeError(f'Ollama returned HTTP {response.status}: {response.reason}')
                            result = json.load(response)
                            observed_usage.set_result((result['prompt_eval_count'], result['eval_count']))
                    except Exception as error:
                        observed_usage.set_exception(error)
                        started.set()
                    return
                started.set()
                release.wait(15)

        with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(1) as pool, ExitStack() as stack:
            model = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), Model))
            threading.Thread(target=model.serve_forever, daemon=True).start()
            stack.callback(model.shutdown)
            stack.callback(release.set)
            a, b = Path(tmp)/'A', Path(tmp)/'B'
            for root in (a,b):
                initialize(root)
                (root/'node.json').write_text(json.dumps(dict(name=root.name,model=live_model or 'fixture')))
            spec = Path(__file__).resolve().parents[1]/'examples'/'consult_input.json'
            ingest(a,'public',[dict(source=SOURCE,body=spec.read_text(encoding='utf8'))])
            share_public(a,SOURCE,True)
            _, port_a = start(stack,a,0)
            with patch.dict(os.environ, ROUNDTABLE_OLLAMA_PORT=str(model.server_port)):
                receiver, port_b = start(stack,b,0)
                for root, peer, port in [(a,'B',port_b),(b,'A',port_a)]:
                    with closing(ledger(root)) as db, db:
                        db.execute('INSERT INTO peers VALUES (?,?)',(peer,f'http://127.0.0.1:{port}'))
                        set_permission(db,peer,True,1)
                sent = pool.submit(cli,a,'send','B',SOURCE,ok=False)
                self.assertTrue(started.wait(10))
                if live_model and observed_usage.done():
                    observed_usage.result()
                receiver.terminate()
                receiver.wait(timeout=10)
                self.assertNotEqual(sent.result(timeout=10).returncode,0)
                release.set()
                start(stack,b,port_b)
                self.assertNotEqual(cli(a,'send','B',SOURCE,ok=False).returncode,0)
            for root in (a,b):
                with closing(ledger(root)) as db:
                    [(key, receipt, credits)] = db.execute('SELECT id,result,credits FROM jobs').fetchall()
                    self.assertEqual((receipt,credits),(None,0))
                account = json.loads(cli(root,'account').stdout)
                self.assertEqual(account['pending_jobs'], [dict(job=key, provider='B', consumer='A')])
                self.assertEqual((account['pending'], account['entries']), (1, []))
            statement = Path(tmp)/'statement.json'
            cli(b,'statement','A',str(statement))
            outcome = cli(a,'reconcile','B',str(statement),ok=False)
            self.assertNotEqual(outcome.returncode,0)
            self.assertEqual(json.loads(outcome.stdout), dict(matched=0,
                differences=[dict(job=key, reason='pending at both nodes')]))
            journal_uri = (b / f'{key}.sqlite3').resolve().as_uri() + '?mode=ro'
            self.assertEqual(json.loads(cli(b, 'dispatch-status', key).stdout),
                             dict(job=key, attempts=[dict(status='dispatching', has_response=False)]))
            self.assertFalse(json.loads(cli(b, 'dispatch-status', key, '--checkpoint').stdout)['has_consultation_receipt'])
            usage = json.loads(cli(b, 'dispatch-status', key, '--usage').stdout)
            self.assertEqual(usage['attempts'], [dict(status='dispatching', has_response=False,
                                                       input_tokens=None, output_tokens=None)])
            with closing(sqlite3.connect(journal_uri, uri=True)) as journal:
                self.assertEqual(journal.execute('SELECT status,response IS NOT NULL FROM attempts').fetchall(),
                                 [('dispatching', 0)])
            inspected = json.loads(cli(b, 'dispatch-status', key, '--request-hash').stdout)
            self.assertEqual(calls, [('/api/chat', inspected['attempts'][0]['request_sha256'])])
            if live_model:
                input_tokens, output_tokens = observed_usage.result(timeout=300)
                self.assertGreater(input_tokens, 0)
                self.assertGreater(output_tokens, 0)
                print(json.dumps(dict(model=live_model, job=key, request_sha256=calls[0][1],
                                      input_tokens=input_tokens, output_tokens=output_tokens)))

    def test_statement_readers_preserve_utf8_node_names_with_bom(self):
        from examples.statement_benchmark import scan_statement
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            root = Path(tmp)
            (root/'node.json').write_text('{"name":"圆桌"}', encoding='utf-8-sig')
            expected = dict(format=1, node='圆桌', partner='B', entries=[])
            self.assertEqual(scan_statement(root, db, 'B'), expected)
            self.assertEqual(partner_statement(root, db, 'B'), expected)

    def test_invalid_archived_statement_reports_input_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'node.json').write_text('{"name":"A"}')
            database = root/'network.sqlite3'
            output = root/'statement.json'
            for contents in (b'', b'invalid database'):
                database.write_bytes(contents)
                for action in ('statement', 'reconcile'):
                    result = cli(root, action, 'B', str(output), '--read-only', ok=False)
                    self.assertEqual((result.returncode, result.stdout), (2, b''))
                    self.assertIn(b'Cannot read local statement', result.stderr)
                    self.assertFalse(output.exists())
                    self.assertEqual(database.read_bytes(), contents)

    def test_offline_statement_cli_matches_non_ascii_nodes_and_bom(self):
        request = dict(sender='圆桌', recipient='Council', source='synthetic', spec={})
        key = digest(request)
        receipt = dict(id=key, sender='Council', recipient='圆桌', credits=2, outcome=dict(state='RESOLVED'))
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for name in ('圆桌', 'Council'):
                root = base/name
                root.mkdir()
                (root/'node.json').write_text(json.dumps(dict(name=name), ensure_ascii=False), encoding='utf-8-sig')
                with closing(ledger(root)) as db:
                    db.execute('INSERT INTO jobs VALUES (?,?,?,?)',
                               (key, json.dumps(dict(request, id=key)), json.dumps(receipt), 2))
                    db.commit()
            statement = base/'statement.json'
            before = {name: (base/name/'network.sqlite3').read_bytes() for name in ('圆桌', 'Council')}
            cli(base/'Council', 'statement', '圆桌', str(statement), '--read-only')
            exported = json.loads(statement.read_bytes())
            self.assertEqual(exported['partner'], '圆桌')
            self.assertEqual(exported['entries'][0]['credits'], 2)
            statement.write_text(json.dumps(exported, ensure_ascii=False), encoding='utf-8-sig')
            result = cli(base/'圆桌', 'reconcile', 'Council', str(statement), '--list-matched', '--read-only')
            self.assertEqual(json.loads(result.stdout), dict(matched=1, differences=[], matched_jobs=[key]))
            for name, contents in before.items():
                account = json.loads(cli(base/name, 'account', '--read-only').stdout)
                expected = (2, 0) if name == 'Council' else (0, 2)
                self.assertEqual((account['contributed'], account['consumed']), expected)
                self.assertEqual((base/name/'network.sqlite3').read_bytes(), contents)

    def test_settled_statement_differences_name_changed_fields(self):
        entry = dict(job='1'*64, provider='B', credits=1, receipt='a'*64)
        local = dict(format=1, node='A', partner='B', entries=[entry])
        for update in [dict(provider='A'), dict(receipt='b'*64), dict(credits=2, receipt='b'*64)]:
            with self.subTest(update=update):
                remote = dict(format=1, node='B', partner='A', entries=[dict(entry, **update)])
                report = reconcile(local, remote)
                self.assertEqual(report['matched'], 0)
                self.assertEqual(report['differences'], [dict(job=entry['job'], reason='receipt or charge differs',
                    changes={field: dict(local=entry[field], partner=value) for field, value in update.items()})])

    def test_last_statement_page_requires_cursor_order_and_explicit_end(self):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            root = Path(tmp)
            (root/'node.json').write_text('{"name":"A","transport":"mtls"}')
            db.execute("INSERT INTO peers VALUES ('B','https://b.example')")
            entry = dict(job='2'*64, provider='B', credits=0, receipt=None)
            first = dict(format=1, node='B', partner='A', entries=[entry], revision='r', next=entry['job'])
            for last, error in [(dict(first, entries=[dict(entry, job='1'*64)], next=None), 'cursor order'),
                                ({k:v for k,v in first.items() if k != 'next'}, 'incomplete statement pagination')]:
                with self.subTest(error=error), patch('examples.peer_node.transfer', side_effect=[first,last]):
                    with self.assertRaisesRegex(ValueError, error):
                        reconcile_online(root, db, 'B')

    def test_malformed_statement_is_rejected_before_matching(self):
        local = dict(node='A', partner='B', entries=[])
        entry = dict(job='1'*64, provider='B', credits=0, receipt=None)
        for entries in (None, [{}], [dict(entry, credits=True)], [dict(entry, credits=1)],
                        [dict(entry, provider='C')], [dict(entry, receipt=[])], [dict(entry, receipt='short')]):
            with self.subTest(entries=entries), self.assertRaisesRegex(ValueError, 'invalid statement'):
                reconcile(local, dict(format=1, node='B', partner='A', entries=entries))

    def test_local_pair_changes_invalidate_online_comparison(self):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            root = Path(tmp)
            (root/'node.json').write_text('{"name":"A","transport":"mtls"}')
            with db:
                db.execute("INSERT INTO peers VALUES ('B','https://b.example')")
            page = dict(format=1, node='B', partner='A', entries=[], next=None, revision='r')

            def change_account(partner):
                with closing(sqlite3.connect(root/'network.sqlite3')) as other, other:
                    request = json.dumps(dict(sender='A',recipient=partner))
                    other.execute('INSERT INTO jobs(id,request) VALUES (?,?)',(partner,request))
                    other.execute('DELETE FROM jobs WHERE id=?',(partner,))
                return page

            for partner in ('C','B'):
                with patch('examples.peer_node.transfer',side_effect=lambda *a, **kw: change_account(partner)):
                    if partner == 'C':
                        self.assertEqual(reconcile_online(root,db,'B'),dict(matched=0,differences=[]))
                    else:
                        with self.assertRaisesRegex(ValueError,'local statement changed'):
                            reconcile_online(root,db,'B')

    def test_search_limit_returns_replayable_zero_charge(self):
        self.check_no_plan_receipt(11, 'unknown', 1, start=8)

    def test_worker_rest_capacity_returns_replayable_zero_charge(self):
        self.check_no_plan_receipt(14, 'infeasible', 0, duration=5)

    def test_provider_search_ceiling_preserves_unused_grant(self):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            root = Path(tmp)
            (root/'node.json').write_text(json.dumps(dict(name='B', model='fixture', max_search_nodes=10)))
            db.execute("INSERT INTO peers VALUES ('A','http://127.0.0.1:8001')")
            set_permission(db, 'A', True, 1)
            spec = dict(title='Shift', preference='Keep start', shifts=[
                dict(id='one', worker='Alex', room='East', start=0, end=4)])
            for override in ({}, {'search_nodes': 11}):
                item = spec | override
                body = dict(sender='A', recipient='B', source='public', spec=item)
                with patch('examples.peer_node.transfer', return_value=[dict(source='public', body=json.dumps(item))]):
                    with self.assertRaisesRegex(ValueError, 'exceeds provider limit'):
                        deliver(root, db, dict(body, id=digest(body)))
                self.assertEqual(db.execute('SELECT remaining FROM grant_limits').fetchone(), (1,))
                self.assertEqual(db.execute('SELECT count(*) FROM jobs').fetchone(), (0,))

    def test_room_capacity_returns_replayable_zero_charge(self):
        with patch('examples.user_consult.candidates') as generate:
            self.check_no_plan_receipt(22, 'infeasible', 0, separate_workers=True)
            generate.assert_not_called()

    def check_no_plan_receipt(self, count, status, nodes, separate_workers=False, duration=8, start=0):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            root = Path(tmp)
            budget = 10 if separate_workers else 1
            config = dict(name='B', model='fixture', max_search_nodes=budget)
            (root/'node.json').write_text(json.dumps(config))
            spec = dict(title='crowded week', preference='keep starts', search_nodes=budget,
                        shifts=[dict(id=str(i), worker=str(i) if separate_workers else 'w',
                                     room='r', start=start, end=start+duration) for i in range(count)])
            body = dict(sender='A', recipient='B', source='public', spec=spec)
            request = dict(body, id=digest(body))
            db.execute("INSERT INTO peers VALUES ('A','http://127.0.0.1:8001')")
            set_permission(db, 'A', True, 1)
            with patch('examples.peer_node.transfer', return_value=[dict(source='public', body=json.dumps(spec))]), patch('examples.user_consult.api') as model:
                receipt, fresh = deliver(root, db, request)
                self.assertTrue(fresh)
                validate_receipt(request, receipt)
                self.assertEqual(receipt['outcome'], dict(state='NO_PLAN', feasibility=status, nodes=nodes))
                for bad_status, visits in [('infeasible', budget + 1), ('unknown', budget - 1)]:
                    changed = receipt['outcome'] | dict(feasibility=bad_status, nodes=visits)
                    with self.assertRaisesRegex(ValueError, 'invalid feasibility receipt'):
                        validate_receipt(request, receipt | dict(outcome=changed))
                self.assertEqual(json.loads(cli(root, 'dispatch-status', request['id'], '--checkpoint').stdout),
                                 dict(job=request['id'], attempts=[], has_consultation_receipt=True,
                                      no_plan=dict(feasibility=status, nodes=nodes, posted_to_network_ledger=True)))
                self.assertEqual(receipt['credits'], 0)
                with db:
                    db.execute('UPDATE jobs SET credits=1 WHERE id=?', (request['id'],))
                inspected = cli(root, 'dispatch-status', request['id'], '--checkpoint', ok=False)
                self.assertIn(b'checkpoint differs from network ledger', inspected.stderr)
                with db:
                    db.execute('UPDATE jobs SET credits=0 WHERE id=?', (request['id'],))
                checkpoint_path = root / (request['id'] + '.sqlite3')
                with closing(sqlite3.connect(checkpoint_path)) as checkpoint:
                    bad = receipt | dict(outcome=receipt['outcome'] | dict(nodes=budget + 1))
                    with checkpoint:
                        checkpoint.execute('UPDATE peer_receipt SET result=?', (json.dumps(bad),))
                    inspected = cli(root, 'dispatch-status', request['id'], '--checkpoint', ok=False)
                    self.assertEqual(inspected.returncode, 2)
                    with checkpoint:
                        checkpoint.execute('UPDATE peer_receipt SET result=?', (json.dumps(receipt),))
                if budget > 1:
                    (root/'node.json').write_text(json.dumps(config | {'max_search_nodes': budget - 1}))
                # Recreate the durable state between checkpointing and posting the network result.
                with db:
                    db.execute('UPDATE jobs SET result=NULL WHERE id=?', (request['id'],))
                pending = json.loads(cli(root, 'dispatch-status', request['id'], '--checkpoint').stdout)
                self.assertIs(pending['no_plan']['posted_to_network_ledger'], False)
                with patch('examples.peer_node.consult') as consult:
                    self.assertEqual(deliver(root, db, request), (receipt, False))
                    consult.assert_not_called()
                restored, charge = db.execute('SELECT result,credits FROM jobs WHERE id=?', (request['id'],)).fetchone()
                self.assertEqual((json.loads(restored), charge), (receipt, 0))
                self.assertEqual(db.execute('SELECT remaining FROM grant_limits').fetchone(), (0,))
                model.assert_not_called()
            provider = partner_statement(root, db, 'A')
            set_permission(db, 'A', False)
            with patch('examples.peer_node.transfer') as fetch, patch('examples.user_consult.api') as model:
                with self.assertRaisesRegex(ValueError, 'no consultation grant'):
                    deliver(root, db, request)
                fetch.assert_not_called()
                model.assert_not_called()
            self.assertEqual(partner_statement(root, db, 'A'), provider)
            set_permission(db, 'A', True, 1)
            with patch('examples.peer_node.transfer', return_value=[dict(source='public', body=json.dumps(spec))]), patch('examples.user_consult.api') as model:
                self.assertEqual(deliver(root, db, request), (receipt, False))
                model.assert_not_called()
            self.assertEqual(db.execute("SELECT remaining FROM grant_limits WHERE name='A'").fetchone(), (1,))
            self.assertEqual(partner_statement(root, db, 'A'), provider)
            sender = root/'A'
            sender.mkdir()
            (sender/'node.json').write_text('{"name":"A"}')
            with closing(ledger(sender)) as consumer, patch('examples.peer_node.envelope', return_value=request):
                consumer.execute("INSERT INTO peers VALUES ('B','http://127.0.0.1:8002')")
                with patch('examples.peer_node.transfer', side_effect=ConnectionError), self.assertRaises(ConnectionError):
                    send(sender, consumer, 'B', 'public')
                pending = partner_statement(sender, consumer, 'B')
                self.assertEqual(reconcile(pending, provider)['differences'][0]['reason'], 'pending locally, settled at partner')
                self.assertEqual(reconcile(provider, pending)['differences'][0]['reason'], 'settled locally, pending at partner')
                with patch('examples.peer_node.transfer', return_value=receipt):
                    send(sender, consumer, 'B', 'public')
                self.assertEqual(reconcile(partner_statement(sender, consumer, 'B'), provider), dict(matched=1, differences=[]))
                self.assertEqual(reconcile(partner_statement(sender, consumer, 'B'), provider, list_matched=True),
                                 dict(matched=1, matched_jobs=[request['id']], differences=[]))
                self.assertEqual(reconcile(pending, provider, list_matched=True)['matched_jobs'], [])
                account = service_account(sender, consumer)
                self.assertEqual((account['pending'], account['consumed'], account['entries'][0]['state']), (0, 0, 'NO_PLAN'))

    def test_simultaneous_consultations_and_duplicate(self):
        both_started = threading.Event()
        release = threading.Event()
        calls = []
        lock = threading.Lock()

        class Model(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers['Content-Length']))
                with lock:
                    calls.append(self.path)
                    if len(calls) == 2:
                        both_started.set()
                release.wait(15)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(dict(model='fixture', done=True, done_reason='stop',
                    prompt_eval_count=19, eval_count=7,
                    message=dict(role='assistant', content='{"plan":0}'))).encode())

        with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(3) as pool, ExitStack() as stack:
            server = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), Model))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            stack.callback(server.shutdown)
            addresses = {}
            spec = Path(__file__).resolve().parents[1] / 'examples' / 'consult_input.json'
            roots = {name: Path(tmp) / name for name in ('A', 'B')}
            for name, root in roots.items():
                initialize(root)
                (root / 'node.json').write_text(json.dumps(dict(name=name, model='fixture')))
                ingest(root, 'public', [dict(source=SOURCE, body=spec.read_text(encoding='utf8'))])
                with closing(connect(root, 'public')) as db, db:
                    db.execute('UPDATE records SET shared=1')
                with patch.dict(os.environ, ROUNDTABLE_OLLAMA_PORT=str(server.server_port)):
                    _, port = start(stack, root, 0)
                addresses[name] = f'http://127.0.0.1:{port}'
            for name, other in [('A','B'), ('B','A')]:
                with closing(ledger(roots[name])) as db:
                    db.execute('INSERT INTO peers VALUES (?,?)', (other, addresses[other]))
                    set_permission(db, other, True)
            stack.callback(release.set)
            pending = [pool.submit(cli, roots[name], 'send', other, SOURCE)
                       for name, other in [('A','B'), ('B','A')]]
            self.assertTrue(both_started.wait(10), 'both consultations should reach the model')
            duplicate = pool.submit(cli, roots['A'], 'send', 'B', SOURCE, ok=False)
            self.assertNotEqual(duplicate.result(timeout=5).returncode, 0)
            release.set()
            receipts = [json.loads(task.result(timeout=10).stdout) for task in pending]
            cli(roots['B'], 'permission', 'A', 'revoke')
            denied = cli(roots['A'], 'send', 'B', SOURCE, ok=False)
            self.assertNotEqual(denied.returncode, 0)
            cli(roots['B'], 'permission', 'A', 'allow', '--remaining', '1')
            replay = json.loads(cli(roots['A'], 'send', 'B', SOURCE).stdout)
            self.assertEqual(replay, receipts[0])
            status = json.loads(cli(roots['B'], 'permission-status', 'A').stdout)
            self.assertEqual(status, dict(peer='A', discovered=True, granted=True, remaining=1, can_submit=True))
            self.assertEqual([r['credits'] for r in receipts], [2, 2])
            self.assertEqual(calls, ['/api/chat', '/api/chat'])
            for root in roots.values():
                with closing(ledger(root)) as db:
                    self.assertEqual(db.execute('SELECT count(result),sum(credits) FROM jobs').fetchone(), (2,4))

    def test_exhausted_grant_does_not_claim_new_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'node.json').write_text('{"name":"B"}')
            body = dict(sender='A', recipient='B', source='public', spec={})
            request = dict(body, id=digest(body))
            published = [dict(source='public', body='{}')]
            with closing(ledger(root)) as db, patch('examples.peer_node.transfer', return_value=published):
                db.execute("INSERT INTO peers VALUES ('A','http://127.0.0.1:8001')")
                set_permission(db, 'A', True, 0)
                with self.assertRaisesRegex(ValueError, 'allowance exhausted'):
                    deliver(root, db, request)
                self.assertEqual(db.execute('SELECT count(*) FROM jobs').fetchone(), (0,))
                set_permission(db, 'A', True, 1)
                with self.assertRaisesRegex(ValueError, 'provide title'):
                    deliver(root, db, request)
                self.assertEqual(db.execute('SELECT count(*) FROM jobs').fetchone(), (0,))
                self.assertEqual(db.execute('SELECT remaining FROM grant_limits').fetchone(), (1,))

    def test_sender_preserves_first_valid_receipt(self):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            db.execute("INSERT INTO peers VALUES ('B','http://127.0.0.1:8001')")
            request = dict(id='job', sender='A', recipient='B', source='source', spec={})
            receipt = dict(id='job', sender='B', recipient='A', credits=2, outcome=dict(state='RESOLVED'))
            with patch('examples.peer_node.envelope', return_value=request), patch('examples.peer_node.transfer') as call:
                for fields in [dict(credits=True),dict(credits=-1),dict(credits=3),dict(outcome={}),dict(sender='C')]:
                    call.return_value = dict(receipt, **fields)
                    with self.assertRaises(ValueError):
                        send(Path(tmp), db, 'B', 'source')
                    self.assertEqual(db.execute('SELECT result,credits FROM jobs').fetchone(), (None,0))
                call.return_value = receipt
                for _ in range(2):
                    self.assertEqual(send(Path(tmp), db, 'B', 'source'), receipt)
                call.return_value = dict(receipt, credits=1)
                with self.assertRaisesRegex(ValueError, 'conflicting receipt'):
                    send(Path(tmp), db, 'B', 'source')
                saved, cost = db.execute('SELECT result,credits FROM jobs').fetchone()
                self.assertEqual((json.loads(saved),cost), (receipt,2))
                for raw, result, charge in [(json.dumps(request), saved, 1),
                                            (json.dumps(request), None, 1),
                                            (json.dumps(dict(request, source='other')), None, 0)]:
                    with db:
                        db.execute('UPDATE jobs SET request=?,result=?,credits=?',(raw,result,charge))
                    call.reset_mock()
                    with self.assertRaises(ValueError):
                        send(Path(tmp), db, 'B', 'source')
                    call.assert_not_called()
                    self.assertEqual(db.execute('SELECT request,result,credits FROM jobs').fetchone(),
                                     (raw,result,charge))

    def test_directory_withdrawal_and_reregistration(self):
        with tempfile.TemporaryDirectory() as tmp, closing(ledger(Path(tmp))) as db:
            (Path(tmp)/'node.json').write_text('{"name":"B"}')
            feed = [dict(source='https://a.example/node', body=json.dumps(dict(name='A',url='http://127.0.0.1:8001')))]
            with patch('examples.peer_node.transfer', side_effect=[feed,feed]):
                discover(db, 'directory')
            set_permission(db, 'A', True, 1)
            other_source = [dict(feed[0], source='https://other.example/node')]
            same_source = dict(feed[0], body=json.dumps(dict(name='B', url='http://127.0.0.1:8002')))
            path_endpoint = dict(name='A', url='http://127.0.0.1:8001/subpath')
            for malformed in ([None], [dict(feed[0], body='null')], [feed[0], same_source],
                              [dict(feed[0], source='relative/node')], [dict(feed[0], body=json.dumps(path_endpoint))]):
                with patch('examples.peer_node.transfer', return_value=malformed) as fetch:
                    with self.assertRaises(ValueError):
                        discover(db, 'directory')
                    self.assertEqual(fetch.call_count, 1)
                    self.assertEqual(db.execute('SELECT name,url FROM peers').fetchall(), [('A','http://127.0.0.1:8001')])
                    self.assertEqual(db.execute('SELECT remaining FROM grant_limits').fetchone(), (1,))
            with patch('examples.peer_node.transfer', side_effect=[feed,other_source]), self.assertRaises(ValueError):
                discover(db, 'directory')
            with patch('examples.peer_node.transfer', side_effect=[feed,[]]), self.assertRaises(ValueError):
                discover(db, 'directory')
            self.assertEqual(db.execute('SELECT remaining FROM grant_limits').fetchone(), (1,))
            with patch('examples.peer_node.transfer', return_value=[]):
                self.assertEqual(discover(db, 'directory'), [])
            for table in ('peers','consult_grants','grant_limits'):
                self.assertEqual(db.execute('SELECT count(*) FROM '+table).fetchone(), (0,))
            with patch('examples.peer_node.transfer', side_effect=[feed,feed]):
                discover(db, 'directory')
            self.assertEqual(db.execute('SELECT count(*) FROM consult_grants').fetchone(), (0,))

    def test_receiver_permission(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'node.json').write_text('{"name":"B"}')
            body = dict(sender='A', recipient='B', source='public', spec={})
            request = dict(body, id=digest(body))
            with closing(ledger(root)) as db, patch('examples.peer_node.transfer') as transfer:
                db.execute("INSERT INTO peers VALUES ('A','http://127.0.0.1:8001')")
                for state in ('default', 'moved', 'revoked'):
                    if state == 'moved':
                        set_permission(db, 'A', True)
                        db.execute("UPDATE peers SET url='http://127.0.0.1:8002'")
                    if state == 'revoked':
                        set_permission(db, 'A', True)
                        set_permission(db, 'A', False)
                    with self.subTest(state=state), self.assertRaisesRegex(ValueError, 'no consultation grant'):
                        deliver(root, db, request)
                transfer.assert_not_called()
                self.assertEqual(db.execute('SELECT count(*) FROM jobs').fetchone(), (0,))

    def test_replay_and_privacy(self):
        requests = []

        class Model(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = self.rfile.read(int(self.headers['Content-Length']))
                requests.append((self.path, payload))
                body = dict(model='fixture', done=True, done_reason='stop',
                            prompt_eval_count=19, eval_count=7,
                            message=dict(role='assistant', content='{"plan":0}'))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

        with tempfile.TemporaryDirectory() as tmp, HTTPServer(('127.0.0.1', 0), Model) as server:
            folder = Path(tmp) / 'pair'
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
            try:
                with patch.dict(os.environ, ROUNDTABLE_OLLAMA_PORT=str(server.server_port)):
                    early = run(Path(tmp) / 'early', 'fixture', 'before-receipt')
                    self.assertEqual((early['credits'], len(requests)), (2, 1))
                    requests.clear()
                    result = run(folder, 'fixture')
            finally:
                server.shutdown()
                thread.join()
            self.assertEqual(result['discovered'], ['A', 'B'])
            self.assertEqual((result['deliveries'], result['credits']), (2, 2))
            status = json.loads(cli(folder/'B', 'permission-status', 'A').stdout)
            self.assertEqual(status, dict(peer='A', discovered=True, granted=True, remaining=0, can_submit=False))
            self.assertEqual([path for path, _ in requests], ['/api/chat'])
            self.assertEqual(result, audit(folder))
            statement = folder/'statement.json'
            cli(folder/'B','statement','A',str(statement))
            exported = json.loads(statement.read_bytes())
            self.assertEqual(set(exported['entries'][0]), {'job','provider','credits','receipt'})
            self.assertEqual(json.loads(cli(folder/'A','reconcile','B',str(statement)).stdout),
                             dict(matched=1,differences=[]))
            for entries in ([], [dict(exported['entries'][0],credits=1)],
                            [dict(exported['entries'][0],receipt='0'*64)]):
                statement.write_text(json.dumps(dict(exported,entries=entries)))
                checked = cli(folder/'A','reconcile','B',str(statement),ok=False)
                self.assertNotEqual(checked.returncode,0)
                self.assertEqual(len(json.loads(checked.stdout)['differences']),1)
            accounts = [json.loads(cli(folder / node, 'account').stdout) for node in ('A','B')]
            self.assertEqual(accounts[0]['entries'], accounts[1]['entries'])
            self.assertEqual([(a['contributed'],a['consumed'],a['pending']) for a in accounts],
                             [(0,2,0),(2,0,0)])
            with closing(ledger(folder/'B')) as db:
                self.assertEqual(db.execute("SELECT remaining FROM grant_limits WHERE name='A'").fetchone(), (0,))
            key = result['request_id']
            dispatch = json.loads(cli(folder/'B', 'dispatch-status', key).stdout)
            self.assertEqual(dispatch, dict(job=key, attempts=[dict(status='returned', has_response=True)]))
            self.assertTrue(json.loads(cli(folder/'B', 'dispatch-status', key, '--checkpoint').stdout)['has_consultation_receipt'])
            missing = '0' * 64
            unknown = cli(folder/'B', 'dispatch-status', missing, ok=False)
            self.assertEqual(unknown.returncode, 2)
            self.assertFalse((folder/'B'/f'{missing}.sqlite3').exists())
            note = folder / 'note.txt'
            note.write_text('private-practice-observation')
            self.assertIsNone(json.loads(cli(folder/'A','quality','B').stdout)['useful_fraction'])
            for _ in range(2):
                rating = json.loads(cli(folder/'A','feedback',key,'useful',str(note)).stdout)
                self.assertEqual((rating['received'],rating['reviewed'],rating['useful']), (1,1,1))
                self.assertNotIn(note.read_text(), str(rating))
            for node, outcome in [('A','not-useful'), ('B','useful')]:
                self.assertNotEqual(cli(folder/node,'feedback',key,outcome,str(note),ok=False).returncode, 0)
            self.assertEqual(json.loads(cli(folder/'A','quality','B').stdout), rating)
            with closing(sqlite3.connect(folder/'A'/'private.sqlite3')) as private:
                self.assertEqual(private.execute('SELECT observation FROM practice_feedback').fetchone(),
                                 (note.read_text(),))
            label = 'personal-revisit-label'
            for _ in range(2):
                cli(folder / 'A', 'mark', key, label)
            receipts = json.loads(cli(folder / 'A', 'revisit', label).stdout)
            self.assertEqual([receipt['id'] for receipt in receipts], [key])
            self.assertEqual(json.loads(cli(folder / 'B', 'revisit', label).stdout), [])
            self.assertNotEqual(cli(folder / 'A', 'mark', 'missing', label, ok=False).returncode, 0)
            self.assertEqual(result, audit(folder))
            for node in ('A', 'B', 'directory'):
                with closing(sqlite3.connect(folder / node / 'private.sqlite3')) as private:
                    source, body = private.execute('SELECT source,body FROM records').fetchone()
                for value in (source, body):
                    self.assertNotIn(value.encode(), requests[0][1])
            with closing(sqlite3.connect(folder/'directory'/'network.sqlite3')) as directory:
                body = 'private "夜班" marker'
                with closing(sqlite3.connect(folder/'directory'/'private.sqlite3')) as private, private:
                    private.execute('UPDATE records SET body=? WHERE source=?', (body, source))
                with directory:
                    nested = json.dumps({'record': json.dumps({'note': body})})
                    injected = directory.execute("INSERT INTO traffic(direction,route,body) VALUES('send','/check',?)", (nested,)).lastrowid
                with self.assertRaisesRegex(ValueError, 'private marker'):
                    audit(folder)
                with directory:
                    route = '/record?' + urlencode({'source': body})
                    directory.execute("UPDATE traffic SET route=?, body='{}' WHERE rowid=?", (route, injected))
                self.assertEqual(audit_local_traffic(folder/'directory')['matching_rows'], 1)
                with self.assertRaisesRegex(ValueError, 'private marker'):
                    audit(folder)
                with directory:
                    directory.execute('DELETE FROM traffic WHERE rowid=?', (injected,))
                with directory:
                    directory.execute("UPDATE traffic SET route='/missing' WHERE route='/nodes'")
                with self.assertRaisesRegex(ValueError, 'directory discovery responses'):
                    audit(folder)
                with directory:
                    directory.execute("UPDATE traffic SET route='/nodes' WHERE route='/missing'")
            with closing(sqlite3.connect(folder/'directory'/'private.sqlite3')) as private:
                with private:
                    private.execute("UPDATE metadata SET scope='public'")
                with self.assertRaisesRegex(ValueError, 'store identity mismatch'):
                    audit_local_traffic(folder/'directory')
                with self.assertRaisesRegex(ValueError, 'store identity mismatch'):
                    audit(folder)
                with private:
                    private.execute("UPDATE metadata SET scope='private'")
            self.assertEqual(result, audit(folder))
            with closing(sqlite3.connect(folder / 'A' / 'network.sqlite3')) as network, network:
                resend, route = network.execute("SELECT rowid,route FROM traffic WHERE direction='send' AND route LIKE '%/consult' ORDER BY rowid DESC LIMIT 1").fetchone()
                with network:
                    network.execute("UPDATE traffic SET route=? WHERE rowid=?", ('https://other.example/consult', resend))
                with self.assertRaisesRegex(ValueError, 'sender replay sequence'):
                    audit(folder)
                with network:
                    network.execute("UPDATE traffic SET route=? WHERE rowid=?", (route, resend))
                with network:
                    network.execute("UPDATE traffic SET direction='hidden' WHERE direction='receive' AND route LIKE '%/nodes'")
                with self.assertRaisesRegex(ValueError, 'A directory receipt mismatch'):
                    audit(folder)
                with network:
                    network.execute("UPDATE traffic SET direction='receive' WHERE direction='hidden'")
                network.execute("UPDATE jobs SET credits=3")
                with self.assertRaisesRegex(ValueError, 'endpoints disagree'):
                    network.commit()
                    audit(folder)
                self.assertNotEqual(cli(folder / 'A', 'account', ok=False).returncode, 0)
                network.execute("UPDATE jobs SET credits=2")
                network.execute("INSERT INTO traffic(direction,route,body) VALUES('send','/check',?)", (body,))
            with self.assertRaisesRegex(ValueError, 'private marker'):
                audit(folder)

            sender = folder / 'A'
            with closing(sqlite3.connect(sender / 'network.sqlite3')) as network, network:
                network.execute('UPDATE jobs SET result=NULL')
                key = result['request_id']
                with closing(sqlite3.connect(sender / 'public.sqlite3')) as public, public:
                    public.execute('UPDATE records SET body=? WHERE source=?', ('{}', SOURCE))
                    public.commit()
                    with patch('examples.peer_node.transfer') as transfer:
                        self.assertEqual(resume(sender, network), {key: 'published topic changed'})
                        public.execute('UPDATE records SET shared=0 WHERE source=?', (SOURCE,))
                        public.commit()
                        self.assertEqual(resume(sender, network), {key: 'topic must be explicitly shared'})
                        transfer.assert_not_called()
                self.assertEqual(network.execute('SELECT result FROM jobs').fetchone(), (None,))
