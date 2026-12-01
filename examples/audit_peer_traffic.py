"""Check one trial node's recorded traffic against its private controls offline."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from urllib.parse import parse_qsl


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


def audit(root):
    def open_store(filename):
        return sqlite3.connect((root / filename).resolve().as_uri() + '?mode=ro', uri=True)

    with closing(open_store('private.sqlite3')) as private:
        markers = {value for row in private.execute('SELECT source, body FROM records') for value in row}
    if not markers or not all(isinstance(value, str) and value for value in markers):
        raise ValueError('expected nonempty private controls in the trial store')
    rows = hits = 0
    with closing(open_store('network.sqlite3')) as network:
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
    args = parser.parse_args()
    try:
        result = audit(args.directory)
    except (ValueError, sqlite3.Error) as error:
        parser.error(str(error))
    print(json.dumps(result))
    raise SystemExit(int(result['matching_rows'] > 0))
