"""Compare two exported partner statements without access to either node's database."""
import argparse
import json
import re
from pathlib import Path

from examples.peer_node import reconcile, statement_entries


def compare(local, partner, *, list_matched=False, require_job=None):
    if require_job is not None and not re.fullmatch(r'[0-9a-f]{64}', require_job):
        raise ValueError('expected a 64-character lowercase hexadecimal job ID')
    if not isinstance(local, dict):
        raise ValueError('invalid local statement')
    node, peer = local.get('node'), local.get('partner')
    if not all(isinstance(name, str) and name.strip() for name in (node, peer)) or node == peer:
        raise ValueError('expected two distinct statement parties')
    entries = statement_entries(local, node, peer)
    if len({entry['job'] for entry in entries}) != len(entries):
        raise ValueError('duplicate local statement job')
    report = reconcile(local, partner, list_matched=list_matched or require_job is not None)
    if require_job is not None:
        report['required_job'] = dict(job=require_job, matched=require_job in report['matched_jobs'])
        if not list_matched:
            del report['matched_jobs']
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('local', type=Path)
    parser.add_argument('partner', type=Path)
    parser.add_argument('--list-matched', action='store_true')
    parser.add_argument('--require-job', help='require a matching settled receipt for this job ID')
    args = parser.parse_args()
    try:
        report = compare(json.loads(args.local.read_bytes()), json.loads(args.partner.read_bytes()),
                         list_matched=args.list_matched, require_job=args.require_job)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print(json.dumps(report))
    unmet = args.require_job is not None and not report['required_job']['matched']
    raise SystemExit(1 if report['differences'] or unmet else 0)
