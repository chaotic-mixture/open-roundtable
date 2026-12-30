"""Replay the pooled ballots with an auditable, non-voting arithmetic source. No inference."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

from examples.arithmetic_advice import TEXT, supplement
from examples.civic_audit import accounts, read_only, read_turns
from examples.civic_cases import SEATS, canonical, digest
from examples.civic_compare import grades
from examples.civic_run import charged, ratify
from examples.evidence_compare import split_checkpoint, trials
from examples.evidence_report import input_source
from examples.evidence_run import ISSUES, STUDY
from open_roundtable.core import Kernel

EXPERT = 'public-arithmetic'
VERSION = 'public-surveys-1'


def source_id(issue):
    """Closed registry. A different claim, report or permission needs a new review."""
    if issue not in ISSUES:
        raise ValueError('only registered public surveys can be cited')
    return digest([VERSION, issue.name, issue.options, issue.brief, issue.reports, issue.claims])


def decode(report, pattern):
    match = re.fullmatch(re.escape(pattern).replace(r'\{\}', r'([0-9]{1,8})'), report)
    if not match:
        raise ValueError('source does not match the registered format')
    total, percent = map(int, match.groups())
    return dict(total=total, target_percent=percent)


def calculate(issue):
    """Evaluate registered claims from their two records, without consulting the scoring keys."""
    fingerprint = source_id(issue)
    first, second, unit = TEXT[issue.name]
    order = 'BA' if issue.name == 'internet' else 'AB'
    fields = {option: decode(report, template) for option, report, template in
              zip(order, issue.reports, (first, second), strict=True)}
    products = supplement('counts', fields, unit)
    x, y = (products['records'][key] for key in order)
    if issue.name == 'shade':
        local = (x['total'] < 4000, y['target_percent'] >= 50)
    elif issue.name == 'internet':
        local = (x['target_count'] >= 2000, y['total'] >= 3000)
    elif issue.name == 'meals':
        local = (x['target_count'] >= 1600, y['target_count'] < 1620)
    else:
        raise ValueError('unregistered comparison')
    strict = x['target_count'] > y['target_count']
    checks = ''.join('T' if b else 'F' for b in (*local, strict))
    return dict(verified_input=fingerprint, version=VERSION, issue=issue.name,
                sources=issue.reports, claims=issue.claims, **products,
                comparison=f'{order[0]} > {order[1]}', facts=checks)


def publish(kernel, issue, cache):
    identity = source_id(issue)
    if identity in cache:
        return cache[identity]
    note = calculate(issue)
    body = canonical(note)
    source = kernel.create('Calculation / '+identity, credits=1)
    kernel.join(source, EXPERT, kind='expert')
    kernel.start(source)
    if not kernel.post(source, EXPERT, body):
        raise ValueError('expert post unfunded')
    version = kernel.propose(source, body, previous_version=0)
    kernel.vote(source, EXPERT, True, version=version)
    cache[identity] = source
    return source


def attach(kernel, topic, source, issue):
    """Read the cited version back before counting a single policy vote."""
    state = kernel.get(source)
    if (state['state'] != 'RESOLVED' or len(state['proposals']) != 1
            or len(state['messages']) != 1 or state['credits'] != 0
            or [m['id'] for m in state['members']] != [EXPERT]):
        raise ValueError('invalid expert source')
    proposal = state['proposals'][0]
    post = state['messages'][0]
    if (post['member'] != EXPERT or post['cost'] != 1 or post['body'] != proposal['body']
            or proposal['version'] != 1 or state['current_version'] != 1):
        raise ValueError('expert post and proposal differ')
    value = json.loads(proposal['body'])
    identity = source_id(issue)
    if (not isinstance(value, dict) or value.get('verified_input') != identity
            or state['title'] != 'Calculation / '+identity or value.get('version') != VERSION
            or value.get('issue') != issue.name or value.get('claims') != list(issue.claims)
            or value.get('sources') != list(issue.reports)):
        raise ValueError('citation refers to a different input')
    version = kernel.cite(topic, source)
    links = kernel.get(topic)['citations']
    if (len(links) != 1 or links[0]['source'] != source or links[0]['version'] != version
            or links[0]['body'] != proposal['body']):
        raise ValueError('unexpected citation')
    return value


def build(rows, kernel, *, checkpoint=False):
    """A new local ledger. The measured polls remain unchanged and the checker adds no voter."""
    cache, results, notes = {}, [], {}
    if checkpoint:
        rows = split_checkpoint(rows)[0]
    for p in trials(rows, checkpoint=checkpoint):
        issue = p.issue
        source = publish(kernel, issue, cache)
        title = f'Replay / {p.repeat} / {issue.name}'
        topic = kernel.create(title, credits=len(SEATS))
        for name in SEATS:
            kernel.join(topic, name, kind='model')
        kernel.start(topic)
        note = attach(kernel, topic, source, issue)
        notes[issue.name] = note
        if note['facts'] != p.key:
            raise ValueError('independent key disagrees with arithmetic')
        paid = 0
        counts = Counter()
        differences = []
        for r in p.path('pooled'):
            if charged(r):
                # Reconstruct the old work. Do not count it as a new model call.
                item = dict(status=r['status'], answer=r.get('answer'))
                if not kernel.post(topic, r['member'], canonical(item)):
                    raise ValueError('unfunded recorded work')
                paid += 1
            if 'answer' in r:
                facts = r['answer']['facts']
                score = grades(facts, note['facts'])
                counts.update(score)
                if score != 'CCC':
                    differences.append(dict(member=r['member'], original=facts, grades=score))
        state = ratify(kernel, topic, issue, p.answers['pooled'])
        outcome = p.decisions['pooled']
        if ({m['id'] for m in state['members']} != set(SEATS)
                or len(SEATS)-state['credits'] != paid
                or (outcome in ('A', 'B') and
                    state['proposals'][-1]['body'] != issue.options['AB'.index(outcome)])):
            raise ValueError('policy changed in replay')
        results.append(dict(issue=issue.name, repeat=p.repeat, decision=outcome,
                            reference=note['verified_input'], original_credits=paid,
                            correct=counts['C'], wrong=counts['W'], unknown=counts['U'],
                            missing=len(SEATS)-len(p.answers['pooled']), differences=differences))
    old = sum(r['original_credits'] for r in results)
    cost = kernel.db.execute('SELECT SUM(cost) FROM messages').fetchone()[0]
    if cost != old + len(cache):
        raise ValueError('citation charged more than once')
    return dict(replayed_credits=old, expert_credits=len(cache), replay_ledger_credits=cost,
                references=len(results), avoided_duplicate_posts=len(results)-len(cache),
                new_model_calls=0, sources=notes, trials=results,
                **{k: sum(r[k] for r in results) for k in ('correct', 'wrong', 'unknown', 'missing')})


def run(rows, *, save=None, verify=None, checkpoint=False):
    if save and verify:
        raise ValueError('choose either a new ledger or a read-only audit')
    with closing(Kernel(':memory:')) as expected:
        result = build(rows, expected, checkpoint=checkpoint)
        result['checkpoint'] = checkpoint
        if save:
            with save.open('xb'):
                pass
            with closing(sqlite3.connect(save)) as db:
                expected.db.backup(db)
        if verify or save:
            with closing(read_only(verify or save)) as db:
                if accounts(db, include_citations=True) != accounts(expected.db, include_citations=True):
                    raise ValueError('evidence replay ledger mismatch')
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--save', type=Path, help='save a new replay ledger and verify it')
    mode.add_argument('--verify', type=Path, help='open an existing replay ledger read-only')
    mode.add_argument('--sources-only', action='store_true', help='show only the fixed public calculations')
    parser.add_argument('--checkpoint', action='store_true', help='use the frozen five-trial checkpoint')
    args = parser.parse_args()
    if args.sources_only:
        result = [calculate(issue) for issue in ISSUES]
    else:
        root, partial = input_source(checkpoint=args.checkpoint)
        rows = read_turns(root/'evidence_turns.csv', STUDY, allow_prefix=partial)
        result = run(rows, save=args.save, verify=args.verify, checkpoint=partial)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
