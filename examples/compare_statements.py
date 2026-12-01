"""Compare two exported partner statements without access to either node's database."""
import argparse
import json
from pathlib import Path

from examples.peer_node import reconcile, statement_entries


def compare(local, partner, *, list_matched=False):
    if not isinstance(local, dict):
        raise ValueError('invalid local statement')
    node, peer = local.get('node'), local.get('partner')
    if not all(isinstance(name, str) and name.strip() for name in (node, peer)) or node == peer:
        raise ValueError('expected two distinct statement parties')
    entries = statement_entries(local, node, peer)
    if len({entry['job'] for entry in entries}) != len(entries):
        raise ValueError('duplicate local statement job')
    return reconcile(local, partner, list_matched=list_matched)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('local', type=Path)
    parser.add_argument('partner', type=Path)
    parser.add_argument('--list-matched', action='store_true')
    args = parser.parse_args()
    try:
        report = compare(json.loads(args.local.read_bytes()), json.loads(args.partner.read_bytes()),
                         list_matched=args.list_matched)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(report))
    raise SystemExit(1 if report['differences'] else 0)
