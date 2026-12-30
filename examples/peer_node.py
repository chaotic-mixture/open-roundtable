"""Two-node consultation transport with optional mutually authenticated remote endpoints."""
import argparse
from contextlib import closing
import hashlib
from ipaddress import IPv4Address
from functools import partial
from http.client import HTTPException, HTTPSConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
import sqlite3
import ssl
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener

from open_roundtable.data import catalog, connect, https_url, ingest, NoRedirect
from open_roundtable.schedule_expert import audit_rules, check
from examples.user_consult import NoFeasibleCandidate, consult, validate_roster


def packed(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode()


def digest(value):
    return hashlib.sha256(packed(value)).hexdigest()


PAIR_COLUMNS = """min(json_extract(request,'$.sender'),json_extract(request,'$.recipient')),
                  max(json_extract(request,'$.sender'),json_extract(request,'$.recipient'))"""


def ledger(root):
    db=sqlite3.connect(root/'network.sqlite3')
    db.execute('CREATE TABLE IF NOT EXISTS peers (name TEXT PRIMARY KEY, url TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS peer_publications (name TEXT PRIMARY KEY, token TEXT NOT NULL)')
    db.execute('''CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, request TEXT NOT NULL,
        result TEXT, credits INTEGER NOT NULL DEFAULT 0)''')
    db.execute(f'CREATE INDEX IF NOT EXISTS jobs_partner_page ON jobs ({PAIR_COLUMNS}, id)')
    db.execute('CREATE TABLE IF NOT EXISTS consult_grants (name TEXT PRIMARY KEY, url TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS grant_limits (name TEXT PRIMARY KEY, remaining INTEGER NOT NULL CHECK(remaining>=0))')
    db.execute('CREATE TABLE IF NOT EXISTS traffic (direction TEXT, route TEXT, body TEXT)')
    db.execute("""CREATE TABLE IF NOT EXISTS statement_revisions (
        first_node TEXT NOT NULL, second_node TEXT NOT NULL, token TEXT NOT NULL,
        PRIMARY KEY(first_node,second_node))""")
    for event, records in [('INSERT', ('NEW',)), ('UPDATE', ('OLD','NEW')), ('DELETE', ('OLD',))]:
        db.execute(f'DROP TRIGGER IF EXISTS jobs_revision_{event}')
        updates = []
        for record in records:
            sender = f"json_extract({record}.request,'$.sender')"
            recipient = f"json_extract({record}.request,'$.recipient')"
            updates.append(f"""INSERT INTO statement_revisions VALUES (
                min({sender},{recipient}),max({sender},{recipient}),hex(randomblob(16)))
                ON CONFLICT(first_node,second_node) DO UPDATE SET token=excluded.token;""")
        db.execute(f"CREATE TRIGGER IF NOT EXISTS pair_revision_{event} AFTER {event} ON jobs "
                   + "BEGIN " + " ".join(updates) + " END")
    db.commit()
    return db


def trace(db,direction,route,body):
    with db:
        db.execute('INSERT INTO traffic VALUES (?,?,?)',(direction,route,packed(body).decode()))


def read_node_config(root):
    config = json.loads((root/'node.json').read_text(encoding='utf-8-sig'))
    if not isinstance(config, dict):
        raise ValueError('node.json must contain a JSON object')
    return config


def tls_context(root, *, server=False, config=None):
    if config is None:
        config = read_node_config(root)
    if config.get('transport', 'http') == 'http':
        return None
    if config['transport'] != 'mtls':
        raise ValueError('unknown node transport')
    if 'credentials' in config:
        if not isinstance(config['credentials'], str) or not config['credentials'].strip():
            raise ValueError('credentials must be a nonempty directory path')
        root = Path(config['credentials'])
    purpose = ssl.Purpose.CLIENT_AUTH if server else ssl.Purpose.SERVER_AUTH
    context = ssl.create_default_context(purpose, cafile=str(root/'ca.pem'))
    context.verify_mode = ssl.CERT_REQUIRED
    context.load_cert_chain(root/'node.pem', root/'node.key')
    return context


def listen_address(config, context):
    if not isinstance(config.get('listen_address', '127.0.0.1'), str):
        raise ValueError('listen_address must be an IPv4 address string')
    address = IPv4Address(config.get('listen_address', '127.0.0.1'))
    if address.is_unspecified or address.is_multicast or (not context and str(address) != '127.0.0.1'):
        raise ValueError('an explicit interface and mutual TLS are required for remote service')
    return str(address)


def certificate_matches(certificate, peer):
    names = [value for kind,value in certificate.get('subjectAltName', ())
             if kind == 'URI' and value.startswith('urn:roundtable:peer:')]
    return names == ['urn:roundtable:peer:' + peer]


def check_local_identity(root, config, server_context, hostname):
    """Exercise both TLS roles in memory with the node's installed credentials."""
    name = config.get('name')
    if server_context is None or not isinstance(name, str) or not name.strip():
        raise ValueError('certificate checks require mutual TLS and a node name')
    client_context = tls_context(root, config=config)
    client_in, client_out = ssl.MemoryBIO(), ssl.MemoryBIO()
    server_in, server_out = ssl.MemoryBIO(), ssl.MemoryBIO()
    client = client_context.wrap_bio(client_in, client_out, server_hostname=hostname)
    server = server_context.wrap_bio(server_in, server_out, server_side=True)
    pending = [client, server]
    while pending:
        for endpoint in pending.copy():
            try:
                endpoint.do_handshake()
            except ssl.SSLWantReadError:
                continue
            pending.remove(endpoint)
        if pending and not (client_out.pending or server_out.pending):
            raise ValueError('local TLS handshake stalled')
        server_in.write(client_out.read())
        client_in.write(server_out.read())
    if not certificate_matches(client.getpeercert(), name):
        raise ValueError('local certificate identity differs from configured node name')


class PeerHTTPSConnection(HTTPSConnection):
    def __init__(self, *args, peer, **kwargs):
        super().__init__(*args, **kwargs)
        self.peer = peer

    def connect(self):
        super().connect()
        if not certificate_matches(self.sock.getpeercert(), self.peer):
            self.close()
            raise ssl.SSLCertVerificationError('recipient certificate identity mismatch')


class PeerHTTPSHandler(HTTPSHandler):
    def __init__(self, context, peer):
        super().__init__(context=context)
        self.connection = partial(PeerHTTPSConnection, context=context, peer=peer)

    def https_open(self, request):
        return self.do_open(self.connection, request)


def allowed_origins(config):
    origins = config.get('allowed_origins', [])
    if not isinstance(origins, list):
        raise ValueError('allowed_origins must be a list')
    for index, origin in enumerate(origins):
        try:
            if not isinstance(origin, str):
                raise ValueError
            endpoint = urlsplit(origin)
            if (endpoint.scheme != 'https' or not endpoint.hostname or not endpoint.port
                    or endpoint.username is not None or origin != f'https://{endpoint.netloc}'
                    or any(character.isspace() for character in origin)):
                raise ValueError
        except ValueError:
            raise ValueError(f'allowed_origins[{index}] must be an HTTPS origin with an explicit port') from None
    return origins


def transfer(db,url,data=None,*,peer_name=None):
    u=urlsplit(url)
    location = db.execute('PRAGMA database_list').fetchone()[2]
    root = Path(location).parent
    config = read_node_config(root)
    context = tls_context(root, config=config)
    scheme = 'https' if context else 'http'
    if u.scheme!=scheme or not u.hostname or u.username is not None or u.password is not None or not u.port:
        raise ValueError('invalid transport endpoint')
    if u.hostname != '127.0.0.1':
        if not context or f'https://{u.netloc}' not in allowed_origins(config):
            raise ValueError('remote origin is not authorized')
    trace(db,'send',url,data)
    request=Request(url,data=None if data is None else packed(data),headers={'Content-Type':'application/json'})
    handler = PeerHTTPSHandler(context,peer_name) if context and peer_name is not None else HTTPSHandler(context=context)
    with build_opener(ProxyHandler({}),NoRedirect(),handler).open(request,timeout=300) as response:
        raw=response.read(1_000_001)
    if len(raw)>1_000_000:
        raise ValueError('oversize response')
    result=json.loads(raw)
    trace(db,'receive',url,result)
    return result


def confirms_public_record(records, source, expected):
    if not isinstance(records, list):
        return False
    matches = [r for r in records if isinstance(r, dict) and r.get('source') == source]
    if len(matches) != 1 or not isinstance(matches[0].get('body'), str):
        return False
    try:
        return packed(json.loads(matches[0]['body'])) == packed(expected)
    except ValueError:
        return False


def discover(db,bootstrap, *, directory_name=None):
    root = Path(db.execute('PRAGMA database_list').fetchone()[2]).parent
    config = read_node_config(root)
    if directory_name is not None and (not directory_name.strip() or config.get('transport') != 'mtls'):
        raise ValueError('directory identity verification requires mutual TLS and a node name')
    feed = fetch_public_subset(db, bootstrap, directory_name, '/nodes')
    if not isinstance(feed, list):
        raise ValueError('invalid public directory snapshot')
    registrations = []
    sources = set()
    publications = {}
    for record in feed:
        if not isinstance(record, dict) or not isinstance(record.get('source'), str):
            raise ValueError('invalid public directory record')
        source = record['source']
        if not source.endswith('/node'):
            continue
        if source in sources or not isinstance(record.get('body'), str):
            raise ValueError('invalid public node registration')
        peer = json.loads(record['body'])
        if not isinstance(peer, dict) or not all(isinstance(peer.get(k), str) and peer[k].strip()
                                                 for k in ('name', 'url')):
            raise ValueError('invalid public node registration')
        validate_registration_origin(config, source, peer['url'])
        if 'publication' in record:
            token = record['publication']
            if not isinstance(token, str) or not re.fullmatch('[0-9a-f]{32}', token):
                raise ValueError('invalid directory publication token')
            publications[peer['name']] = token
        sources.add(source)
        registrations.append((source, peer))
    descriptors = [peer for source, peer in registrations]
    if len({p['name'] for p in descriptors})!=len(descriptors):
        raise ValueError('invalid public directory snapshot')
    for source, peer in registrations:
        route = '/record?' + urlencode({'source': source})
        published = fetch_public_subset(db, peer['url'], peer['name'], route)
        if not confirms_public_record(published, source, peer):
            raise ValueError('advertised node did not confirm registration')
    with db:
        db.execute('BEGIN IMMEDIATE')
        previous = dict(db.execute('SELECT name,token FROM peer_publications'))
        db.executemany('DELETE FROM consult_grants WHERE name=?',
                       [(name,) for name in previous.keys() | publications.keys()
                        if previous.get(name) != publications.get(name)])
        db.execute('DELETE FROM peer_publications')
        db.executemany('INSERT INTO peer_publications VALUES (?,?)', publications.items())
        db.execute('DELETE FROM peers')
        db.executemany('INSERT INTO peers VALUES (?,?)', [(p['name'], p['url']) for p in descriptors])
        db.execute('''DELETE FROM consult_grants WHERE NOT EXISTS (
            SELECT 1 FROM peers WHERE peers.name=consult_grants.name AND peers.url=consult_grants.url)''')
        db.execute('DELETE FROM grant_limits WHERE name NOT IN (SELECT name FROM consult_grants)')
    return descriptors


def permission_status(db, peer):
    row = db.execute('''SELECT consult_grants.name, remaining FROM peers
                        LEFT JOIN consult_grants USING(name,url)
                        LEFT JOIN grant_limits ON grant_limits.name=consult_grants.name
                        WHERE peers.name=?''', (peer,)).fetchone()
    granted = row is not None and row[0] is not None
    remaining = row[1] if granted else None
    return dict(peer=peer, discovered=row is not None, granted=granted, remaining=remaining,
                can_submit=granted and remaining != 0)


def set_permission(db, peer, allow, remaining=None):
    if remaining is not None and (not allow or type(remaining) is not int or not 0 <= remaining < 2**63):
        raise ValueError('remaining consultations must be a nonnegative integer on an active grant')
    with db:
        if allow:
            row = db.execute('SELECT url FROM peers WHERE name=?', (peer,)).fetchone()
            if row is None:
                raise ValueError('discover peer before granting consultations')
            db.execute('INSERT OR REPLACE INTO consult_grants VALUES (?,?)', (peer, row[0]))
        else:
            db.execute('DELETE FROM consult_grants WHERE name=?', (peer,))
        db.execute('DELETE FROM grant_limits WHERE name=?', (peer,))
        if remaining is not None:
            db.execute('INSERT INTO grant_limits VALUES (?,?)', (peer, remaining))
    return dict(peer=peer, allowed=allow, remaining=remaining)


def validate_registration_origin(config, source, url):
    https_url(source)
    endpoint = urlsplit(url)
    scheme = 'https' if config.get('transport') == 'mtls' else 'http'
    if (not source.endswith('/node') or endpoint.scheme != scheme or not endpoint.hostname
            or not endpoint.port or endpoint.username is not None or endpoint.password is not None
            or url != f'{scheme}://{endpoint.netloc}'
            or (scheme == 'http' and endpoint.hostname != '127.0.0.1')):
        raise ValueError('provide a /node registration source and a node origin with an explicit port')


def register(root, source, url):
    config = read_node_config(root)
    validate_registration_origin(config, source, url)
    body = packed(dict(name=config['name'], url=url)).decode()
    ingest(root,'public',[dict(source=source,body=body)])
    return dict(source=source,sha256=hashlib.sha256(body.encode()).hexdigest())


def import_registration(root, db, name, source, url):
    config = read_node_config(root)
    validate_registration_origin(config, source, url)
    records = transfer(db, url + '/record?' + urlencode({'source': source}), peer_name=name)
    if not isinstance(records, list) or len(records) != 1:
        raise ValueError('expected exactly one published registration')
    record = records[0]
    if not confirms_public_record(records, source, dict(name=name, url=url)):
        raise ValueError('published registration differs from requested identity or origin')
    ingest(root, 'public', records)
    return dict(source=source, sha256=hashlib.sha256(record['body'].encode()).hexdigest())


def offer(root, source, tag, description, *, rules=()):
    node = read_node_config(root)['name']
    if not tag.strip() or not description.strip():
        raise ValueError('provide a capability tag and description')
    item = dict(kind='capability', node=node, tag=tag.strip(), description=description.strip())
    if rules:
        if any(not isinstance(rule, str) or not rule.strip() for rule in rules):
            raise ValueError('provide nonempty rule names')
        item['rules'] = sorted({rule.strip() for rule in rules})
    body = packed(item).decode()
    ingest(root,'public',[dict(source=source,body=body)])
    return dict(source=source,sha256=hashlib.sha256(body.encode()).hexdigest())


def fetch_public_subset(db, url, peer, route):
    try:
        return transfer(db,url+route,peer_name=peer)
    except HTTPError as error:
        if error.code != 404:
            raise
        error.close()
    return transfer(db,url+'/catalog',peer_name=peer)


def valid_offer(item, node):
    return (isinstance(item, dict) and item.get('kind') == 'capability' and item.get('node') == node
            and all(isinstance(item.get(field), str) and item[field].strip() for field in ('tag', 'description'))
            and isinstance(item.get('rules', []), list)
            and all(isinstance(rule, str) and rule.strip() for rule in item.get('rules', [])))


def published_offers(root):
    name = read_node_config(root)['name']
    offers = []
    for record in catalog(root):
        try:
            body = json.loads(record['body'])
        except ValueError:
            continue
        if valid_offer(body, name):
            offers.append(record)
    return offers


def matches_scope(tag, rules, tags, required):
    """Apply the same declared tag and rule filter to network and local offers."""
    return (tags is None or tag in tags) and required.issubset(rules)


def find_capability(root, db, tag=None, *other_tags, accepting_only=False, required_rules=(), search_nodes=None):
    if search_nodes is not None and (type(search_nodes) is not int or search_nodes < 1):
        raise ValueError('search_nodes must be a positive integer')
    tags = {tag, *other_tags} if tag is not None else None
    required = set(required_rules)
    config = read_node_config(root)
    check_admission = accepting_only or search_nodes is not None
    if check_admission and config.get('transport') != 'mtls':
        raise ValueError('admission filtering requires mutual TLS')
    node = config['name']
    matches, unavailable = [], []
    for peer,url in db.execute('SELECT name,url FROM peers WHERE name<>? ORDER BY name',(node,)).fetchall():
        try:
            records = fetch_public_subset(db,url,peer,'/offers')
            if not isinstance(records,list):
                raise ValueError('expected a catalog list')
        except (HTTPException,OSError,ValueError):
            unavailable.append(peer)
            continue
        for record in records:
            if not isinstance(record,dict) or not isinstance(record.get('source'),str) or not record['source'].strip():
                continue
            try:
                item = json.loads(record['body'])
            except (KeyError,TypeError,ValueError):
                continue
            if valid_offer(item, peer) and matches_scope(item['tag'], item.get('rules', []), tags, required):
                match = dict(node=peer,source=record['source'],description=item['description'],
                             sha256=hashlib.sha256(record['body'].encode()).hexdigest())
                if tags is None or other_tags:
                    match['tag'] = item['tag']
                if 'rules' in item:
                    match['rules'] = item['rules']
                matches.append(match)
    if check_admission:
        accepting = set()
        declined = []
        for peer in sorted({match['node'] for match in matches}):
            try:
                status = admission(root,db,peer,search_nodes)
            except (HTTPException,OSError,ValueError):
                unavailable.append(peer)
                continue
            if status['accepting']:
                accepting.add(peer)
            else:
                declined.append(peer)
        return dict(matches=[m for m in matches if m['node'] in accepting],
                    unavailable=sorted(unavailable), declined=declined)
    return dict(matches=matches, unavailable=unavailable)


def match_offers(need, offers, model, *, allowed_tags=None):
    from examples.auto_consult import api
    if allowed_tags is not None:
        allowed = set(allowed_tags)
        offers = [offer for offer in offers if offer['tag'] in allowed]
    if not offers:
        return dict(matches=[], calls=0, input_tokens=0, output_tokens=0)
    menu = [dict(id=i, tag=o['tag'], description=o['description']) for i,o in enumerate(offers)]
    for entry, offer in zip(menu, offers):
        if 'rules' in offer:
            entry['rules'] = offer['rules']
    prompt = ('Select all offers explicitly able to fulfill the entire need. Match the requested action '
              'and respect constraints on changes. For a read-only request, choose services that inspect '
              'or report while leaving the input unchanged. Evaluate each offer independently and include '
              'every equivalent service even if its tag differs. Return {"ids": [integer IDs]}, empty if none.')
    reply = api('/api/chat',dict(model=model, stream=False, think=False, format='json',options={'temperature':0},
        messages=[dict(role='system',content=prompt),dict(role='user',content=json.dumps(dict(need=need,offers=menu),ensure_ascii=False))]))
    if not isinstance(reply, dict) or reply.get('done') is not True or reply.get('done_reason') != 'stop':
        raise ValueError('incomplete model selection')
    usage = (reply.get('prompt_eval_count'), reply.get('eval_count'))
    if any(type(count) is not int or count < 0 for count in usage):
        raise ValueError('invalid model token counts')
    try:
        ids = json.loads(reply['message']['content'])['ids']
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError('invalid model selection') from error
    if not isinstance(ids,list) or any(type(i) is not int or not 0<=i<len(menu) for i in ids):
        raise ValueError('invalid model selection')
    return dict(matches=[offers[i] for i in sorted(set(ids))], calls=1,
                input_tokens=usage[0], output_tokens=usage[1])


def verify_offer(records, node, reference, *, repair_only=False):
    if (not isinstance(reference, (list, tuple)) or len(reference) != 2
            or not all(isinstance(value, str) for value in reference)):
        raise ValueError('invalid offer reference')
    if not isinstance(records, list):
        raise ValueError('expected a catalog list')
    source, checksum = reference
    for record in records:
        if not isinstance(record, dict) or record.get('source') != source:
            continue
        body = record.get('body')
        if not isinstance(body, str) or hashlib.sha256(body.encode()).hexdigest() != checksum:
            continue
        try:
            item = json.loads(body)
        except ValueError:
            continue
        if valid_offer(item, node):
            if repair_only and item['tag'] not in ('repair', 'reschedule'):
                raise ValueError('selected offer does not declare schedule repair')
            return item
    raise ValueError('selected offer is no longer published at the requested revision')


def verify_dispatch(records, node, reference, rules):
    item = verify_offer(records, node, reference, repair_only=rules is None)
    if rules is not None and (item['tag'] != 'audit' or not set(rules).issubset(item.get('rules', []))):
        raise ValueError('selected offer does not cover the requested audit rules')


def envelope(root,recipient,source):
    config=read_node_config(root)
    record=next((r for r in catalog(root) if r['source']==source),None)
    if record is None:
        raise ValueError('topic must be explicitly shared')
    body=dict(sender=config['name'],recipient=recipient,source=source,spec=json.loads(record['body']))
    return dict(body,id=digest(body))


def deliver(root,db,request,*,interrupt_before_receipt=False):
    key=request['id']
    body={k:request[k] for k in ('sender','recipient','source','spec')}
    if 'offer' in request:
        body['offer'] = request['offer']
    if set(request)!=set(body)|{'id'} or key!=digest(body):
        raise ValueError('invalid envelope')
    config=read_node_config(root)
    if request['recipient']!=config['name']:
        raise ValueError('wrong recipient')
    row = db.execute('''SELECT peers.url FROM peers JOIN consult_grants USING(name,url)
                        WHERE name=?''', (request['sender'],)).fetchone()
    if not row:
        raise ValueError('sender has no consultation grant')
    route = '/record?' + urlencode({'source':request['source']})
    published = fetch_public_subset(db,row[0],request['sender'],route)
    if not confirms_public_record(published, request['source'], request['spec']):
        raise ValueError('topic differs from shared source')
    database=root/(key+'.sqlite3')
    with db:
        db.execute('BEGIN IMMEDIATE')
        still_allowed = db.execute('SELECT 1 FROM peers JOIN consult_grants USING(name,url) WHERE name=? AND url=?',
                                   (request['sender'], row[0])).fetchone()
        if not still_allowed:
            raise ValueError('consultation grant changed')
        claimed = db.execute('INSERT OR IGNORE INTO jobs(id,request) VALUES (?,?)',
                             (key, packed(request).decode())).rowcount
        if not claimed:
            saved, result, posted = db.execute('SELECT request,result,credits FROM jobs WHERE id=?', (key,)).fetchone()
            if json.loads(saved) != request:
                raise ValueError('stored request mismatch')
            if result is not None:
                receipt = json.loads(result)
                validate_receipt(request, receipt)
                if posted != receipt['credits']:
                    raise ValueError('invalid service charge')
                return receipt, False
            if posted != 0:
                raise ValueError('pending job has a posted charge')
            if not database.exists():
                raise ValueError('job in progress or awaiting local reconciliation')
            uri = database.resolve().as_uri() + '?mode=ro'
            with closing(sqlite3.connect(uri, uri=True)) as kernel:
                exists = kernel.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='peer_receipt'").fetchone()
                checkpoint = kernel.execute('SELECT result FROM peer_receipt WHERE id=?', (key,)).fetchone() if exists else None
                if checkpoint is None:
                    raise ValueError('job in progress or awaiting local reconciliation')
                result = json.loads(checkpoint[0])
                validate_receipt(request, result)
                has_messages = kernel.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='messages'").fetchone()
                if has_messages or result['outcome']['state'] != 'NO_PLAN':
                    recorded = kernel.execute('SELECT sum(cost) FROM messages').fetchone()[0]
                    if recorded != result['credits']:
                        raise ValueError('checkpoint charge differs from kernel ledger')
            db.execute('UPDATE jobs SET result=?,credits=? WHERE id=?', (checkpoint[0], result['credits'], key))
            return result, False
        rules = audit_rules(request['spec'])
        if rules and 'offer' not in request:
            raise ValueError('audits require a published offer')
        if 'offer' in request:
            verify_dispatch(catalog(root),config['name'],request['offer'],rules)
        limit = db.execute('SELECT remaining FROM grant_limits WHERE name=?', (request['sender'],)).fetchone()
        if limit is not None:
            if limit[0] == 0:
                raise ValueError('consultation allowance exhausted')
        if rules is None:
            validate_roster(request['spec'])
            if 'max_search_nodes' in config:
                ceiling = config['max_search_nodes']
                if type(ceiling) is not int or ceiling < 1:
                    raise ValueError('max_search_nodes must be a positive integer')
                if request['spec'].get('search_nodes', 10000) > ceiling:
                    raise ValueError('requested search budget exceeds provider limit')
        if limit is not None:
            db.execute('UPDATE grant_limits SET remaining=remaining-1 WHERE name=?', (request['sender'],))
        if rules:
            findings = check(request['spec']['shifts'], rules=rules)
            outcome = dict(state='AUDITED', findings={k: sorted(v) for k, v in findings.items()})
            result = dict(id=key, sender=config['name'], recipient=request['sender'], credits=0, outcome=outcome)
            db.execute('UPDATE jobs SET result=? WHERE id=?', (packed(result).decode(), key))
            return result, True
    source=root/(key+'.json')
    source.write_bytes(packed(request['spec']))
    try:
        outcome=consult(source,database,config['model'])
        credits = None
    except NoFeasibleCandidate as error:
        outcome = dict(state='NO_PLAN', feasibility=error.status, nodes=error.nodes)
        credits = 0
    with closing(sqlite3.connect(database)) as k, k:
        if credits is None:
            credits=k.execute('SELECT sum(cost) FROM messages').fetchone()[0]
        result=dict(id=key,sender=config['name'],recipient=request['sender'],outcome=outcome,credits=credits)
        validate_receipt(request, result)
        k.execute('CREATE TABLE peer_receipt (id TEXT PRIMARY KEY, result TEXT NOT NULL)')
        k.execute('INSERT INTO peer_receipt VALUES (?,?)', (key, packed(result).decode()))
    if interrupt_before_receipt:
        os._exit(76)  # Durable kernel checkpoint, network ledger still pending.
    settle_job(db, packed(request).decode(), result)
    return result,True


def validate_receipt(request, receipt):
    if not isinstance(receipt, dict) or (receipt.get('id'),receipt.get('sender'),receipt.get('recipient')) != (
            request['id'],request['recipient'],request['sender']):
        raise ValueError('service receipt identity mismatch')
    charge = receipt.get('credits')
    if type(charge) is not int or not 0 <= charge <= 2:
        raise ValueError('invalid service charge')
    outcome = receipt.get('outcome')
    rules = audit_rules(request.get('spec'))
    if rules:
        findings = outcome.get('findings') if isinstance(outcome, dict) else None
        if (charge or 'offer' not in request or not isinstance(findings, dict) or outcome.get('state') != 'AUDITED'
                or set(findings) != set(rules) or any(not isinstance(v, list) or
                not all(isinstance(x, str) for x in v) or v != sorted(set(v)) for v in findings.values())):
            raise ValueError('invalid audit receipt')
        return
    if isinstance(outcome, dict) and outcome.get('state') == 'NO_PLAN':
        spec = request.get('spec')
        if not isinstance(spec, dict):
            raise ValueError('missing feasibility request')
        budget = spec.get('search_nodes', 10000)
        if (charge != 0 or outcome.get('feasibility') not in ('infeasible', 'unknown')
                or type(budget) is not int or budget < 1 or type(outcome.get('nodes')) is not int
                or not 0 <= outcome['nodes'] <= budget
                or (outcome['feasibility'] == 'unknown' and outcome['nodes'] != budget)):
            raise ValueError('invalid feasibility receipt')
        return
    if not isinstance(outcome, dict) or outcome.get('state') not in ('ACTIVE','PAUSED','RESOLVED'):
        raise ValueError('invalid service outcome')


def send(root,db,recipient,source,*,original=None,offer_ref=None):
    request=envelope(root,recipient,source)
    if offer_ref is not None:
        request['offer'] = list(offer_ref)
        request['id'] = digest({k:v for k,v in request.items() if k!='id'})
    if original is not None and original != request:
        raise ValueError('published topic changed')
    peer=db.execute('SELECT url FROM peers WHERE name=?',(recipient,)).fetchone()
    if not peer:
        raise ValueError('discover recipient first')
    rules = audit_rules(request['spec'])
    if rules and offer_ref is None:
        raise ValueError('audits require a published offer')
    if offer_ref is not None and original is None:
        verify_dispatch(fetch_public_subset(db,peer[0],recipient,'/offers'),recipient,offer_ref,rules)
    with db:
        db.execute('INSERT OR IGNORE INTO jobs(id,request) VALUES (?,?)',(request['id'],packed(request).decode()))
        stored, saved, credits = db.execute('SELECT request,result,credits FROM jobs WHERE id=?',
                                           (request['id'],)).fetchone()
        if json.loads(stored) != request:
            raise ValueError('stored request mismatch')
        if saved is None:
            if credits != 0:
                raise ValueError('pending job has a posted charge')
        else:
            receipt = json.loads(saved)
            validate_receipt(request, receipt)
            if credits != receipt['credits']:
                raise ValueError('invalid service charge')
    result=transfer(db,peer[0]+'/consult',request,peer_name=recipient)
    validate_receipt(request, result)
    settle_job(db, stored, result)
    return result


def settle_job(db, stored, result):
    """Post a receipt once while preserving any intervening ledger discrepancy."""
    encoded = packed(result).decode()
    with db:
        posted = db.execute('UPDATE jobs SET result=?,credits=? WHERE id=? AND request=? AND result IS NULL AND credits=0',
                            (encoded,result['credits'],result['id'],stored)).rowcount
        if not posted:
            saved = db.execute('SELECT request,result,credits FROM jobs WHERE id=?',(result['id'],)).fetchone()
            if saved != (stored,encoded,result['credits']):
                raise ValueError('conflicting receipt or changed job record')


def validate_job_identity(key, request):
    if key != request['id'] or key != digest({k: v for k, v in request.items() if k != 'id'}):
        raise ValueError('job identity mismatch')


def service_account(root, db):
    """Summarize each durable service receipt once from this node's perspective."""
    node = read_node_config(root)['name']
    account = dict(node=node, contributed=0, consumed=0, pending=0, pending_jobs=[], entries=[])
    for key, raw, saved, credits in db.execute('SELECT id,request,result,credits FROM jobs ORDER BY id'):
        request = json.loads(raw)
        sender, provider = request['sender'], request['recipient']
        validate_job_identity(key, request)
        if node not in (sender, provider) or sender == provider:
            raise ValueError('service account requires two distinct participants')
        if saved is None:
            if credits != 0:
                raise ValueError('pending job has a posted charge')
            account['pending'] += 1
            account['pending_jobs'].append(dict(job=key, provider=provider, consumer=sender))
            continue
        receipt = json.loads(saved)
        validate_receipt(request, receipt)
        if credits != receipt['credits']:
            raise ValueError('invalid service charge')
        side = 'contributed' if node == provider else 'consumed'
        account[side] += credits
        account['entries'].append(dict(job=key, provider=provider, consumer=sender, credits=credits,
                                       state=receipt['outcome']['state']))
    return account


def partner_statement(root, db, partner, *, after='', limit=None):
    node = read_node_config(root)['name']
    if node == partner or not partner.strip():
        raise ValueError('choose a distinct partner')
    entries = []
    query = f'SELECT id,request,result,credits FROM jobs WHERE ({PAIR_COLUMNS})=(?,?) AND id>? ORDER BY id'
    for key, raw, saved, credits in db.execute(query, (*sorted((node,partner)), after)):
        request = json.loads(raw)
        if request['id'] != key or digest({k:v for k,v in request.items() if k!='id'}) != key:
            raise ValueError('job identity mismatch')
        receipt_hash = None
        if saved is not None:
            receipt = json.loads(saved)
            validate_receipt(request,receipt)
            if credits != receipt['credits']:
                raise ValueError('invalid service charge')
            receipt_hash = digest(receipt)
        elif credits:
            raise ValueError('pending job has a posted charge')
        entries.append(dict(job=key, provider=request['recipient'], credits=credits, receipt=receipt_hash))
        if limit is not None and len(entries) >= limit:
            break
    return dict(format=1, node=node, partner=partner, entries=entries)


def statement_entries(remote, provider, partner):
    if (not isinstance(remote, dict) or type(remote.get('format')) is not int
            or (remote['format'], remote.get('node'), remote.get('partner')) != (1, provider, partner)):
        raise ValueError('statement parties or format mismatch')
    entries = remote.get('entries')
    if not isinstance(entries, list):
        raise ValueError('invalid statement entries')
    for entry in entries:
        if (not isinstance(entry, dict) or set(entry) != {'job', 'provider', 'credits', 'receipt'}
                or not isinstance(entry['job'], str) or not re.fullmatch('[0-9a-f]{64}', entry['job'])
                or entry['provider'] not in (provider, partner)
                or type(entry['credits']) is not int or not 0 <= entry['credits'] <= 2
                or (entry['receipt'] is None and entry['credits'] != 0)
                or (entry['receipt'] is not None and (not isinstance(entry['receipt'], str)
                                                      or not re.fullmatch('[0-9a-f]{64}', entry['receipt'])))):
            raise ValueError('invalid statement entry')
    return entries


def reconcile(local, remote, *, list_matched=False):
    # A transport page is not a complete exported partner statement. In
    # particular, next=None only marks the end of a page sequence, and does
    # not prove that earlier pages were included in a supplied file.
    if any(isinstance(value, dict) and ('revision' in value or 'next' in value)
           for value in (local, remote)):
        raise ValueError('use complete exported statements, not transport pages')
    entries = statement_entries(remote, local['partner'], local['node'])
    expected = {entry['job']:entry for entry in local['entries']}
    reported = {entry['job']:entry for entry in entries}
    if len(reported) != len(entries):
        raise ValueError('duplicate statement job')
    differences = []
    matched_jobs = []
    for key in sorted(expected.keys() | reported.keys()):
        if key not in expected:
            reason = 'missing locally'
        elif key not in reported:
            reason = 'missing at partner'
        elif expected[key]['receipt'] is None and reported[key].get('receipt') is not None:
            reason = 'pending locally, settled at partner'
        elif expected[key]['receipt'] is not None and 'receipt' in reported[key] and reported[key]['receipt'] is None:
            reason = 'settled locally, pending at partner'
        elif packed(expected[key]) != packed(reported[key]):
            reason = 'receipt or charge differs'
            changes = {field: dict(local=expected[key][field], partner=reported[key][field])
                       for field in ('provider', 'credits', 'receipt')
                       if expected[key][field] != reported[key][field]}
            differences.append(dict(job=key, reason=reason, changes=changes))
            continue
        elif expected[key]['receipt'] is None:
            reason = 'pending at both nodes'
        else:
            if list_matched:
                matched_jobs.append(key)
            continue
        differences.append(dict(job=key, reason=reason))
    result = dict(matched=len(expected.keys() | reported.keys())-len(differences), differences=differences)
    if list_matched:
        result['matched_jobs'] = matched_jobs
    return result


def resume(root, db):
    """Retry pending outbound jobs whose original topic is still shared."""
    name = read_node_config(root)['name']
    rows = db.execute('SELECT id,request FROM jobs WHERE result IS NULL ORDER BY rowid').fetchall()
    outcomes = {}
    for key, raw in rows:
        request = json.loads(raw)
        if request['sender'] != name:
            continue
        try:
            send(root, db, request['recipient'], request['source'], original=request,offer_ref=request.get('offer'))
        except (ValueError, OSError, HTTPException) as error:
            outcomes[key] = str(error)
        else:
            outcomes[key] = 'received'
    return outcomes


def practice_feedback(root, network, *, job=None, useful=None, observation=None, provider=None):
    account = service_account(root, network)
    consumed = {e['job']: e for e in account['entries'] if e['consumer'] == account['node']}
    with closing(connect(root, 'private')) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS practice_feedback (
            job TEXT PRIMARY KEY, useful INTEGER NOT NULL CHECK(useful IN (0,1)), observation TEXT NOT NULL)""")
        if job is not None:
            if job not in consumed:
                raise ValueError('feedback requires a received consultation at its consumer')
            if type(useful) is not bool or not isinstance(observation, str) or not observation.strip():
                raise ValueError('record a practical observation and its outcome')
            db.execute('INSERT OR IGNORE INTO practice_feedback VALUES (?,?,?)', (job,useful,observation))
            saved = db.execute('SELECT useful,observation FROM practice_feedback WHERE job=?', (job,)).fetchone()
            if saved != (useful,observation):
                raise ValueError('different feedback already recorded for this receipt')
            provider = consumed[job]['provider']
        jobs = {key for key,entry in consumed.items() if entry['provider'] == provider}
        ratings = [value for key,value in db.execute('SELECT job,useful FROM practice_feedback') if key in jobs]
        return dict(provider=provider, received=len(jobs), reviewed=len(ratings), useful=sum(ratings),
                    useful_fraction=sum(ratings)/len(ratings) if ratings else None)


def local_history(root, network, label, job=None):
    label = label.strip()
    if not label:
        raise ValueError('provide a nonempty label')
    with closing(connect(root, 'private')) as history, history:
        history.execute("""CREATE TABLE IF NOT EXISTS job_labels (
            label TEXT NOT NULL, job TEXT NOT NULL, PRIMARY KEY(label,job))""")
        if job is not None:
            row = network.execute('SELECT result FROM jobs WHERE id=?', (job,)).fetchone()
            if not row or row[0] is None:
                raise ValueError('a completed local consultation is required')
            history.execute('INSERT OR IGNORE INTO job_labels VALUES (?,?)', (label, job))
            return dict(job=job, label=label)
        matches = []
        for key, in history.execute('SELECT job FROM job_labels WHERE label=? ORDER BY job', (label,)):
            row = network.execute('SELECT result FROM jobs WHERE id=?', (key,)).fetchone()
            if row and row[0]:
                matches.append(json.loads(row[0]))
        return matches


def admission(root, db, partner, search_nodes=None):
    config = read_node_config(root)
    if config.get('transport') != 'mtls':
        raise ValueError('admission lookup requires mutual TLS')
    row = db.execute('SELECT url FROM peers WHERE name=?',(partner,)).fetchone()
    if row is None:
        raise ValueError('discover partner before checking admission')
    query = dict(sender=config['name'])
    if search_nodes is not None:
        if type(search_nodes) is not int or search_nodes < 1:
            raise ValueError('search_nodes must be a positive integer')
        query['search_nodes'] = search_nodes
    response = transfer(db,row[0]+'/admission',query,peer_name=partner)
    if not isinstance(response,dict) or type(response.get('accepting')) is not bool:
        raise ValueError('invalid admission response')
    if search_nodes is not None and (type(response.get('search_nodes')) is not int or response['search_nodes'] != search_nodes):
        raise ValueError('partner did not confirm the requested search budget')
    return dict(node=partner,accepting=response['accepting'])


def statement_revision(db, node, partner):
    row = db.execute('SELECT token FROM statement_revisions WHERE first_node=? AND second_node=?',
                     sorted((node, partner))).fetchone()
    return row[0] if row else 'initial'


def reconcile_online(root, db, partner, *, list_matched=False):
    config = read_node_config(root)
    if config.get('transport') != 'mtls':
        raise ValueError('online reconciliation requires mutual TLS')
    row = db.execute('SELECT url FROM peers WHERE name=?', (partner,)).fetchone()
    if not row:
        raise ValueError('discover partner before reconciling')
    request = dict(sender=config['name'], after='', revision=None)
    local_revision = statement_revision(db, config['name'], partner)
    entries = []
    while True:
        remote = transfer(db,row[0]+'/statement',request,peer_name=partner)
        batch = statement_entries(remote, partner, config['name'])
        revision = remote.get('revision')
        if 'revision' in remote or 'next' in remote:
            if not isinstance(revision, str) or not revision or 'next' not in remote:
                raise ValueError('incomplete statement pagination')
            previous = request['after']
            for entry in batch:
                if entry['job'] <= previous:
                    raise ValueError('statement entries out of cursor order')
                previous = entry['job']
        if request['revision'] is not None and revision != request['revision']:
            raise ValueError('statement changed during reconciliation')
        entries.extend(batch)
        cursor = remote.get('next')
        if cursor is None:
            break
        if revision is None or not batch or cursor != batch[-1]['job'] or cursor <= request['after']:
            raise ValueError('invalid statement continuation')
        request.update(after=cursor, revision=revision)
    local = partner_statement(root,db,partner)
    if statement_revision(db, config['name'], partner) != local_revision:
        raise ValueError('local statement changed during reconciliation')
    # Only after cursor/revision checks and collection of the full sequence
    # do we construct a statement without the per-page transport metadata.
    complete = dict(format=remote['format'], node=remote['node'],
                    partner=remote['partner'], entries=entries)
    return reconcile(local, complete, list_matched=list_matched)



def serve(root,port,interrupt,interrupt_before_receipt=False):
    config = read_node_config(root)
    context = tls_context(root, server=True, config=config)
    class Handler(BaseHTTPRequestHandler):
        def reply(self,code,value):
            raw=packed(value)
            self.send_response(code)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if urlsplit(self.path).path == '/record':
                query = parse_qs(urlsplit(self.path).query,keep_blank_values=True)
                if set(query) != {'source'} or len(query['source']) != 1 or not query['source'][0]:
                    return self.reply(400, {})
                with closing(connect(root,'public')) as public:
                    rows = public.execute('SELECT source,body FROM records WHERE shared=1 AND source=?',
                                          (query['source'][0],)).fetchall()
                result = [dict(source=source,body=body) for source,body in rows]
            elif self.path == '/nodes':
                with closing(connect(root,'public')) as public:
                    rows = public.execute("""SELECT source,body,token FROM records LEFT JOIN node_withdrawals USING(source)
                        WHERE shared=1 AND substr(source,-5)='/node' ORDER BY source""")
                    result = [dict(source=s, body=b, **({'publication': t} if t else {})) for s,b,t in rows]
            elif self.path in ('/catalog','/offers'):
                result = published_offers(root) if self.path=='/offers' else catalog(root)
            else:
                return self.reply(404,{})
            with closing(ledger(root)) as db:
                trace(db,'serve',self.path,result)
            self.reply(200,result)

        def do_POST(self):
            if self.path in ('/statement','/admission') and not context:
                return self.reply(403, {'error':'mutual TLS required'})
            if self.path not in ('/consult','/statement','/admission'):
                return self.reply(404,{})
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<=100_000:
                    raise ValueError('invalid size')
                request=json.loads(self.rfile.read(size))
                if context:
                    if not certificate_matches(self.connection.getpeercert(), request['sender']):
                        return self.reply(403, {'error':'sender certificate mismatch'})
                with closing(ledger(root)) as db:
                    if self.path == '/admission':
                        eligible = db.execute('''SELECT 1 FROM peers JOIN consult_grants USING(name,url)
                            LEFT JOIN grant_limits USING(name) WHERE name=? AND (remaining IS NULL OR remaining>0)''',
                            (request['sender'],)).fetchone()
                        answer = dict(accepting=eligible is not None)
                        if 'search_nodes' in request:
                            budget = request['search_nodes']
                            if type(budget) is not int or budget < 1:
                                raise ValueError('search_nodes must be a positive integer')
                            settings = read_node_config(root)
                            ceiling = settings.get('max_search_nodes', budget)
                            answer.update(search_nodes=budget, accepting=bool(eligible) and type(ceiling) is int and budget <= ceiling)
                        return self.reply(200,answer)
                    if self.path == '/statement':
                        partner = request['sender']
                        permitted = config.get('statement_partners', [])
                        if not isinstance(permitted,list) or partner not in permitted:
                            return self.reply(403, {'error':'statement sharing not enabled'})
                        if 'after' not in request:
                            return self.reply(200,partner_statement(root,db,partner))
                        db.execute('BEGIN')
                        revision = statement_revision(db, config['name'], partner)
                        if request['revision'] is not None and request['revision'] != revision:
                            return self.reply(409, {'error':'statement changed; retry reconciliation'})
                        page = partner_statement(root,db,partner,after=request['after'],limit=257)
                        more = len(page['entries']) == 257
                        if more:
                            page['entries'].pop()
                        page.update(revision=revision, next=page['entries'][-1]['job'] if more else None)
                        return self.reply(200,page)
                    trace(db,'accept',self.path,request)
                    result,fresh=deliver(root,db,request,interrupt_before_receipt=interrupt_before_receipt)
                    if fresh and interrupt:
                        os._exit(75)  # Fault injection: durable result, no receipt delivered.
                    trace(db,'reply',self.path,result)
                self.reply(200,result)
            except (ValueError,KeyError,TypeError,OSError,sqlite3.Error):
                self.reply(409,{'error':'request could not be completed'})

    with ThreadingHTTPServer((listen_address(config, context),port),Handler) as server:
        if context:
            server.socket = context.wrap_socket(server.socket, server_side=True)
        (root/'ready').write_text(str(server.server_port))
        server.serve_forever()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    commands=parser.add_subparsers(dest='action',required=True)
    check_listener = commands.add_parser('check-listener', help='check listener settings offline')
    check_listener.add_argument('--certificate-host', help='verify the local node identity and TLS certificate for this host')
    server=commands.add_parser('serve')
    server.add_argument('port',type=int)
    server.add_argument('--interrupt-after-commit',action='store_true')
    server.add_argument('--interrupt-before-receipt',action='store_true')
    discovery = commands.add_parser('discover')
    discovery.add_argument('bootstrap')
    discovery.add_argument('--directory-name', help='verify the bootstrap node identity with mutual TLS')
    registration = commands.add_parser('register')
    registration.add_argument('source')
    registration.add_argument('url')
    draft = commands.add_parser('draft-repair', help='validate and store a scheduling request for public review')
    draft.add_argument('source')
    draft.add_argument('file', type=Path)
    imported = commands.add_parser('import-registration')
    imported.add_argument('name')
    imported.add_argument('source')
    imported.add_argument('url')
    capability = commands.add_parser('offer')
    capability.add_argument('source')
    capability.add_argument('tag')
    capability.add_argument('description')
    capability.add_argument('--rule', action='append', default=[], help='supported rule name (repeatable)')
    find = commands.add_parser('find-capability')
    find.add_argument('tag', nargs='+', help='return offers matching any of these exact tags')
    find.add_argument('--accepting-only', action='store_true')
    find.add_argument('--require-rule', action='append', default=[], help='require every listed rule')
    match = commands.add_parser('match-capability')
    match.add_argument('need')
    match.add_argument('--require-rule', action='append', default=[], help='require every listed rule before model selection')
    match.add_argument('--accepting-only', action='store_true')
    for command in (find, match):
        command.add_argument('--search-nodes', type=int, help='filter by authenticated admission for this repair budget')
    match.add_argument('--allow-tag',action='append',help='only consider this declared operation tag; repeat for alternatives')
    match.add_argument('--model', default='qwen3.5:9b')
    commands.add_parser('resume')
    archive_options = argparse.ArgumentParser(add_help=False)
    archive_options.add_argument('--read-only', action='store_true', help='open an existing ledger without initializing or migrating it')
    commands.add_parser('account', parents=[archive_options])
    admission_parser = commands.add_parser('admission')
    admission_parser.add_argument('partner')
    admission_parser.add_argument('--search-nodes', type=int, help='check eligibility for this exact search budget')
    online = commands.add_parser('reconcile-online')
    online.add_argument('partner')
    online.add_argument('--list-matched', action='store_true', help='include confirmed job IDs')
    for action in ('statement','reconcile'):
        report = commands.add_parser(action, parents=[archive_options])
        if action == 'reconcile':
            report.add_argument('--list-matched', action='store_true', help='include confirmed job IDs')
        report.add_argument('partner')
        report.add_argument('file',type=Path)
    feedback = commands.add_parser('feedback')
    feedback.add_argument('job')
    feedback.add_argument('outcome', choices=['useful','not-useful'])
    feedback.add_argument('observation_file', type=Path)
    commands.add_parser('quality').add_argument('provider')
    dispatch = commands.add_parser('dispatch-status', help='read model attempt states from a local job journal')
    dispatch.add_argument('job')
    dispatch.add_argument('--usage', action='store_true', help='include token counts reported in saved model responses')
    dispatch.add_argument('--request-hash', action='store_true', help='include the canonical SHA-256 of each model request')
    dispatch.add_argument('--checkpoint', action='store_true', help='also check for a saved consultation receipt for this job')
    access = commands.add_parser('permission')
    access.add_argument('peer')
    access.add_argument('mode', choices=['allow', 'revoke'])
    access.add_argument('--remaining', type=int)
    commands.add_parser('permission-status', help='inspect local consultation permission and quota').add_argument('peer')
    mark = commands.add_parser('mark')
    mark.add_argument('job')
    mark.add_argument('label')
    commands.add_parser('revisit').add_argument('label')
    submit=commands.add_parser('send')
    submit.add_argument('recipient')
    submit.add_argument('source')
    submit.add_argument('--offer',nargs=2,metavar=('SOURCE','SHA256'))
    args=parser.parse_args()
    if args.action == 'check-listener':
        try:
            config = read_node_config(args.directory)
            allowed_origins(config)
            context = tls_context(args.directory, server=True, config=config)
            if args.certificate_host is not None:
                check_local_identity(args.directory, config, context, args.certificate_host)
            print(json.dumps(dict(listen_address=listen_address(config, context),
                                  transport=config.get('transport', 'http'))))
        except (ValueError, OSError) as error:
            parser.error(str(error))
    elif args.action == 'dispatch-status':
        if not re.fullmatch(r'[0-9a-f]{64}', args.job):
            parser.error('expected a 64-character lowercase hexadecimal job ID')
        path = args.directory / (args.job + '.sqlite3')
        try:
            with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as journal:
                journal.execute('BEGIN')
                tables = {name for name, in journal.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('attempts','peer_receipt')")}
                saved = journal.execute('SELECT result FROM peer_receipt WHERE id=? AND result IS NOT NULL',
                                        (args.job,)).fetchone() if 'peer_receipt' in tables else None
                no_plan = None
                if 'attempts' in tables:
                    columns = 'status,response' if args.usage else 'status,response IS NOT NULL'
                    rows = journal.execute(f'SELECT {columns} FROM attempts ORDER BY id').fetchall()
                elif saved:
                    receipt = json.loads(saved[0])
                    outcome = receipt.get('outcome') if isinstance(receipt, dict) else None
                    if not isinstance(outcome, dict) or outcome.get('state') != 'NO_PLAN':
                        parser.error('invalid no-plan checkpoint')
                    network = args.directory / 'network.sqlite3'
                    with closing(sqlite3.connect(network.resolve().as_uri() + '?mode=ro', uri=True)) as db:
                        job = db.execute('SELECT request,result,credits FROM jobs WHERE id=?', (args.job,)).fetchone()
                    if not job:
                        parser.error('missing request for no-plan checkpoint')
                    request = json.loads(job[0])
                    validate_job_identity(args.job, request)
                    validate_receipt(request, receipt)
                    if job[2] != receipt['credits'] or (job[1] is not None and json.loads(job[1]) != receipt):
                        parser.error('no-plan checkpoint differs from network ledger')
                    no_plan = dict(feasibility=outcome['feasibility'], nodes=outcome['nodes'],
                                   posted_to_network_ledger=job[1] is not None)
                    rows = []
                else:
                    parser.error('missing model dispatch journal')
                report = dict(job=args.job, attempts=[dict(status=s, has_response=bool(r)) for s,r in rows])
                if args.request_hash and rows:
                    requests = journal.execute('SELECT request FROM attempts ORDER BY id')
                    for attempt, (raw_request,) in zip(report['attempts'], requests):
                        attempt['request_sha256'] = digest(json.loads(raw_request))
                if args.usage:
                    for attempt, (_, raw) in zip(report['attempts'], rows):
                        response = json.loads(raw) if raw is not None else {}
                        for name, field in [('input_tokens', 'prompt_eval_count'), ('output_tokens', 'eval_count')]:
                            count = response.get(field) if isinstance(response, dict) else None
                            attempt[name] = count if type(count) is int and count >= 0 else None
                if args.checkpoint:
                    report['has_consultation_receipt'] = bool(saved)
                    if no_plan is not None:
                        report['no_plan'] = no_plan
        except (sqlite3.Error, ValueError, KeyError, TypeError):
            parser.error('unable to read a model dispatch journal for this job')
        print(json.dumps(report))
    elif args.action=='serve':
        serve(args.directory,args.port,args.interrupt_after_commit,args.interrupt_before_receipt)
    else:
        if getattr(args, 'read_only', False):
            uri = (args.directory/'network.sqlite3').resolve().as_uri() + '?mode=ro'
            try:
                connection = sqlite3.connect(uri, uri=True)
            except sqlite3.Error as error:
                parser.error(f'Cannot open existing ledger: {error}')
        else:
            connection = ledger(args.directory)
        with closing(connection) as db:
            if args.action == 'register':
                result = register(args.directory, args.source, args.url)
            elif args.action == 'draft-repair':
                try:
                    https_url(args.source)
                    spec = json.loads(args.file.read_bytes())
                    if isinstance(spec, dict) and spec.get('operation') == 'schedule-audit-v1':
                        raise ValueError('draft-repair requires a repair request; schedule-audit-v1 selects an audit')
                    validate_roster(spec)
                    ingest(args.directory, 'public', [dict(source=args.source, body=packed(spec).decode())])
                    result = dict(source=args.source, sha256=digest(spec))
                except (ValueError, OSError) as error:
                    parser.error(str(error))
            elif args.action == 'import-registration':
                result = import_registration(args.directory, db, args.name, args.source, args.url)
            elif args.action == 'offer':
                result = offer(args.directory,args.source,args.tag,args.description,rules=args.rule)
            elif args.action == 'find-capability':
                result = find_capability(args.directory,db,*args.tag,accepting_only=args.accepting_only,
                                         required_rules=args.require_rule, search_nodes=args.search_nodes)
            elif args.action == 'match-capability':
                catalog_result = find_capability(args.directory,db,accepting_only=args.accepting_only,
                                                 required_rules=args.require_rule, search_nodes=args.search_nodes)
                result = match_offers(args.need,catalog_result['matches'],args.model,allowed_tags=args.allow_tag)
                result['unavailable'] = catalog_result['unavailable']
                if 'declined' in catalog_result:
                    result['declined'] = catalog_result['declined']
            elif args.action == 'feedback':
                result = practice_feedback(args.directory, db, job=args.job, useful=args.outcome=='useful',
                                           observation=args.observation_file.read_text(encoding='utf-8-sig'))
            elif args.action == 'quality':
                result = practice_feedback(args.directory, db, provider=args.provider)
            elif args.action in ('statement','reconcile'):
                try:
                    local = partner_statement(args.directory,db,args.partner)
                except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as error:
                    parser.error(f'Cannot read local statement: {error}')
                if args.action == 'statement':
                    with args.file.open('xb') as output:
                        output.write(packed(local))
                    result = dict(entries=len(local['entries']))
                else:
                    try:
                        remote = json.loads(args.file.read_bytes())
                        result = reconcile(local, remote, list_matched=args.list_matched)
                    except (OSError, ValueError) as error:
                        parser.error(f'Cannot reconcile partner statement: {error}')
            elif args.action == 'admission':
                result = admission(args.directory,db,args.partner,args.search_nodes)
            elif args.action == 'reconcile-online':
                try:
                    result = reconcile_online(args.directory,db,args.partner, list_matched=args.list_matched)
                except (OSError, HTTPException, ValueError) as error:
                    parser.error(f'Cannot complete online reconciliation: {error}')
            elif args.action == 'account':
                try:
                    result = service_account(args.directory, db)
                except (sqlite3.Error, OSError, ValueError, KeyError, TypeError) as error:
                    parser.error(f'Cannot read local account: {error}')
            elif args.action == 'permission':
                result = set_permission(db, args.peer, args.mode == 'allow', args.remaining)
            elif args.action == 'permission-status':
                result = permission_status(db, args.peer)
            elif args.action in ('mark', 'revisit'):
                result = local_history(args.directory, db, args.label, getattr(args, 'job', None))
            else:
                result=(resume(args.directory,db) if args.action=='resume' else
                    discover(db,args.bootstrap,directory_name=args.directory_name) if args.action=='discover' else
                    send(args.directory,db,args.recipient,args.source,offer_ref=args.offer))
        print(packed(result).decode())
        if args.action in ('reconcile','reconcile-online') and result['differences']:
            raise SystemExit(1)
        if args.action == 'resume' and any(v != 'received' for v in result.values()):
            raise SystemExit(1)
