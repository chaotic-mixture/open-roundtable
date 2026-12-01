"""Check one trial node's recorded traffic against its private controls offline."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import re
import uuid
from urllib.parse import parse_qsl

from open_roundtable.data import connect


def seed_control(root):
    """Install one synthetic control in a fresh private store, including on concurrent retries."""
    with closing(connect(root, 'private')) as db, db:
        db.execute('BEGIN IMMEDIATE')
        records = db.execute('SELECT source, body FROM records LIMIT 2').fetchall()
        if not records:
            db.execute('INSERT INTO records(source,body) VALUES (?,?)',
                       ('private-key-' + uuid.uuid4().hex, 'secret-' + uuid.uuid4().hex))
            return {'control_created': True}
        if (len(records) == 1 and re.fullmatch(r'private-key-[0-9a-f]{32}', records[0][0])
                and re.fullmatch(r'secret-[0-9a-f]{32}', records[0][1])):
            return {'control_created': False}
        raise ValueError('seed controls in a fresh trial store')

def evidence_strings(value):
    if isinstance(value, str):
        yield value
        if value.lstrip().startswith(('{', '[', '"')):
            try:
                decoded = json.loads(value)
            except ValueError:
                return
            yield from evidence_strings(decoded)
    elif isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from evidence_strings(item)
    elif isinstance(value, (tuple, list)):
        for item in value:
            yield from evidence_strings(item)


def traffic_strings(row):
    yield from evidence_strings(row)
    route = row[1]
    if isinstance(route, str):
        query = route.partition('?')[2].partition('#')[0]
        for name, value in parse_qsl(query, keep_blank_values=True):
            yield name
            yield from evidence_strings(value)


def private_markers(root):
    path = (root / 'private.sqlite3').resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(path, uri=True)) as private:
        private.execute('BEGIN')
        if private.execute('SELECT scope FROM metadata').fetchall() != [('private',)]:
            raise ValueError('private control store identity mismatch')
        if private.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('private control store integrity check failed')

        markers = {value for row in private.execute('SELECT source, body FROM records') for value in row}
    if not markers or not all(isinstance(value, str) and value for value in markers):
        raise ValueError('expected nonempty private controls in the trial store')
    return markers


def audit(root):
    markers = private_markers(root)
    rows = hits = 0
    path = (root / 'network.sqlite3').resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(path, uri=True)) as network:
        for row in network.execute('SELECT direction, route, body FROM traffic'):
            rows += 1
            if any(marker in field for field in traffic_strings(row) for marker in markers):
                hits += 1
    if not rows:
        raise ValueError('no recorded traffic to check')
    return dict(private_fields_checked=len(markers), traffic_rows_checked=rows, matching_rows=hits)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--seed-control', action='store_true', help='initialize a synthetic private control before the trial')
    args = parser.parse_args()
    try:
        result = seed_control(args.directory) if args.seed_control else audit(args.directory)
    except (ValueError, sqlite3.Error) as error:
        parser.error(str(error))
    print(json.dumps(result))
    raise SystemExit(int(result.get('matching_rows', 0) > 0))
