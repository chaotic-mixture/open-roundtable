"""Read a completed run without credentials, reconcile its SQLite ledger and export numeric evidence."""
from contextlib import closing
import csv
from decimal import Decimal
import io
import json
import re
import sqlite3

from examples.civic_cases import LIMIT, _unique, digest
from examples.civic_run import ORIGINAL, Kernel, collect, read_design, slot_id, verify_row
from examples.transit_debate import RELAY

COLUMNS = ('repeat', 'issue', 'arm', 'member', 'attempted', 'status', 'vote', 'facts',
           'input', 'output', 'cached', 'total', 'ms', 'wallet_delta_usd', 'returned_model')
NUMERIC = ('repeat', 'input', 'output', 'cached', 'total', 'ms')


def read_only(path):
    conn = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA trusted_schema=OFF')
    conn.execute('PRAGMA query_only=ON')
    return conn


def _check(db):
    if (db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok'
            or db.execute('PRAGMA foreign_key_check').fetchone()):
        raise ValueError('database check failed')


def accounts(db, *, include_citations=False):
    """Compare both database projections independent of generated topic IDs."""
    _check(db)
    tracked = ('members', 'funding_entries', 'messages', 'proposals', 'votes')
    forbidden = ('feedback', 'prior_votes', 'tags', 'delegations', 'ballot_advice')
    if include_citations:
        tracked += ('citations',)
        titles = dict(db.execute('SELECT id,title FROM topics'))
    else:
        forbidden += ('citations',)
    for table in forbidden:
        if db.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone():
            raise ValueError('unexpected ledger activity')
    topics = {}
    for topic in db.execute('SELECT * FROM topics'):
        account = dict(topic)
        title = account.pop('title')
        if title in topics:
            raise ValueError('repeated title')
        identity = account.pop('id')
        for table in tracked:
            values = []
            for entry in db.execute(f'SELECT * FROM {table} WHERE topic=? ORDER BY rowid', (identity,)):
                entry = dict(entry)
                entry.pop('topic')
                if table in ('funding_entries', 'messages'):
                    del entry['id']
                if table == 'citations':
                    entry['source'] = titles[entry['source']]
                values.append(entry)
            account[table] = values
        topics[title] = account
    return topics


def replay(folder, study=ORIGINAL):
    """Check every prompt hash, the phase debits and versioned votes. No API calls."""
    with (closing(read_only(folder / 'receipts.sqlite3')) as db,
          closing(read_only(folder / 'ledger.sqlite3')) as actual,
          closing(Kernel(':memory:')) as expected):
        _check(db)
        rows = collect(db, expected, study=study)
        if accounts(expected.db) != accounts(actual):
            raise ValueError('ledger mismatch')
        expected_order = ['{repeat}/{issue}/{arm}/{member}'.format(**row) for row in rows]
        if [r[0] for r in db.execute('SELECT slot FROM turns ORDER BY rowid')] != expected_order:
            raise ValueError('unexpected dispatch order')
        validate(rows, study)
        return rows


def prefix(folder, study=ORIGINAL):
    """Read one consistent snapshot, including any last reservation without a receipt."""
    with closing(read_only(folder/'receipts.sqlite3')) as db:
        db.execute('BEGIN')
        return prefix_from_db(db, study)


def prefix_from_db(db, study=ORIGINAL):
    """Read the response order in a caller's snapshot, e.g. together with trigger records."""
    read_design(db, study)
    saved = db.execute('SELECT slot, request_hash, receipt FROM turns ORDER BY rowid').fetchall()
    rows, reserved = [], None
    expected = 0
    for rep, issue, seats, arms in study.plan():
        first = {}
        for arm in arms:
            for member in seats:
                expected += 1
                if expected > len(saved):
                    continue
                slot, key, receipt = saved[expected-1]
                if slot != slot_id(rep, issue, arm, member):
                    raise ValueError('unexpected dispatch order')
                eligible = study.eligible(arm, member, first)
                prompt = study.messages(issue, rep, arm, member, first) if eligible else None
                if key != digest([member, prompt, LIMIT]):
                    raise ValueError('changed prompt')
                if receipt is None:
                    if expected != len(saved):
                        raise ValueError('later slot after uncertain dispatch')
                    reserved = slot
                    continue
                row = json.loads(receipt, object_pairs_hook=_unique)
                if not isinstance(row, dict) or set(row).intersection(COLUMNS[:4]):
                    raise ValueError('invalid receipt')
                verify_row(row, study)
                if arm == 'first' and 'answer' in row:
                    first[member] = row['answer']
                rows.append(dict(repeat=rep, issue=issue.name, arm=arm, member=member, **row))
    if len(saved) > expected:
        raise ValueError('unexpected slot')
    validate(rows, study, allow_prefix=True)
    return rows, reserved, expected


def validate(rows, study=ORIGINAL, *, allow_prefix=False):
    """Check the scheduled cohort and cases before any aggregation or publication."""
    pos = 0
    for rep, issue, seats, arms in study.plan():
        # Some prospective policies need the first choices to verify a skip.
        # All studies see the same mapping used by the live dispatcher.
        eligible = {}
        for arm in arms:
            for name in seats:
                if pos >= len(rows):
                    if allow_prefix:
                        return
                    raise ValueError('incomplete export')
                row = rows[pos]
                pos += 1
                if (row['repeat'], row['issue'], row['arm'], row['member']) != (rep, issue.name, arm, name):
                    raise ValueError('unexpected slot or order')
                if set(row) - (set(COLUMNS) - {'vote', 'facts'}) - {'answer'}:
                    raise ValueError('unexpected receipt data')
                status = row['status']
                skip = not study.eligible(arm, name, eligible)
                if (status == 'skipped') != skip:
                    raise ValueError('missing or extra review')
                if arm == 'first' and status == 'ok':
                    eligible[name] = row['answer']
                receipt = {k: v for k, v in row.items() if k not in COLUMNS[:4]}
                verify_row(receipt, study)
                if 'wallet_delta_usd' in row:
                    value = row['wallet_delta_usd']
                    if (name not in RELAY or not row['attempted'] or not isinstance(value, str)
                            or not re.fullmatch(r'-?\d{1,12}(?:\.\d{1,16})?(?:E-?\d{1,2})?', value)
                            or not Decimal(value).is_finite()):
                        raise ValueError('invalid wallet reading')
                if 'returned_model' in row and not re.fullmatch(
                        re.escape(name) + r'-\d{4}-?\d{2}-?\d{2}', row['returned_model']):
                    raise ValueError('unexpected provider label')
    if pos != len(rows):
        raise ValueError('extra receipt')


def csv_text(rows, fields):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue()


def export_turns(rows, study=ORIGINAL, *, allow_prefix=False):
    """Only fixed choices, never free text, credentials, paths, timestamps or opaque IDs."""
    validate(rows, study, allow_prefix=allow_prefix)
    extra = ('reason',) if study.reasons else ()
    public = []
    for row in rows:
        item = {k: row[k] for k in COLUMNS if k in row}
        item['attempted'] = int(row['attempted'])
        if 'answer' in row:
            item.update({k: row['answer'][k] for k in ('vote', 'facts', *extra)})
        public.append(item)
    return csv_text(public, COLUMNS + extra)


def read_turns(path, study=ORIGINAL, *, allow_prefix=False):
    rows = []
    with path.open(encoding='utf-8-sig', newline='') as file:
        reader = csv.DictReader(file)
        extra = ('reason',) if study.reasons else ()
        if reader.fieldnames != list(COLUMNS + extra):
            raise ValueError('unexpected export columns')
        for raw in reader:
            if None in raw or None in raw.values() or raw['attempted'] not in ('0', '1'):
                raise ValueError('malformed row')
            item = {k: v for k, v in raw.items() if v != ''}
            for k in NUMERIC:
                if k in item:
                    if not re.fullmatch(r'\d{1,15}', item[k]):
                        raise ValueError('invalid numeric field')
                    item[k] = int(item[k])
            if not {'ms', 'repeat', 'issue', 'arm', 'member', 'status'} <= item.keys():
                raise ValueError('incomplete row')
            item['attempted'] = item['attempted'] == '1'
            ballot_fields = {'vote', 'facts', *extra}
            if ballot_fields & item.keys():
                if not ballot_fields <= item.keys():
                    raise ValueError('missing vote or check')
                item['answer'] = dict(vote=item.pop('vote'), facts=item.pop('facts'),
                                      reason=item.pop('reason', 'Withheld.'))
            rows.append(item)
    validate(rows, study, allow_prefix=allow_prefix)
    return rows
