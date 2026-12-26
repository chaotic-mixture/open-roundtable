"""Command line entry point for offline demonstrations and local consultations."""
import argparse
import json
import sqlite3
import sys
from pathlib import Path
from contextlib import closing
from .core import Kernel

from .demo import run_demo


def main():
    parser = argparse.ArgumentParser(description='SQLite roundtable with optional local Ollama consultation')
    commands = parser.add_subparsers(dest='command', required=True)
    demo = commands.add_parser('demo', help='run the synthetic SQLite state-machine demonstration')
    demo.add_argument('--db', required=True, help='path for a new SQLite database')
    audit = commands.add_parser('audit', help='check a schedule-audit-v1 request offline')
    audit.add_argument('input', help='audit request JSON file, or - to read from standard input')
    audit.add_argument('--consult-input', action='store_true', help='check all four rules on a scheduling consultation input')
    audit.add_argument('--fail-on-findings', action='store_true', help='exit with status 1 if any requested rule has findings')
    preview = commands.add_parser('repair-preview', help='preview the expert default repair offline')
    preview.add_argument('--require-preferences', action='store_true', help='require every encoded preference')
    preview.add_argument('input', type=Path, help='scheduling consultation JSON file')
    review = commands.add_parser('review-priorities', help='review ranked repairs with a bounded priority search')
    review.add_argument('input', type=Path)
    review.add_argument('--db', required=True, type=Path, help='new review ledger')
    review.add_argument('--mode', choices=('ranked', 'direct', 'delegated', 'selective'), default='selective')
    review.add_argument('--strategy', choices=('basic', 'pairs', 'tight-first', 'combined'), default='combined')
    review.add_argument('--review-nodes', type=int, default=10000, help='additional search visits across all priorities')
    replay = commands.add_parser('verify-priorities', help='replay a saved priority review offline')
    replay.add_argument('db', type=Path)
    disruption = commands.add_parser('reduce-disruption', help='draft closer starts from a verified priority decision')
    disruption.add_argument('db', type=Path)
    disruption.add_argument('--checks', type=int, default=10000, help='maximum number of alternative starts to test')
    consult = commands.add_parser('consult', help='submit a weekly roster and plain-language preferences')
    consult.add_argument('input',type=Path)
    consult.add_argument('--db',required=True,type=Path)
    consult.add_argument('--model',default='qwen3.5:9b')
    consult.add_argument('--nested', action='store_true', help='delegate repair to a funded expert-and-model panel')
    consult.add_argument('--thinking', help='check and request off, on, default or a model-specific level')
    consult.add_argument('--max-output-tokens', type=int, help='cap generation including reasoning tokens')
    profile = commands.add_parser('model-profile', help='inspect an installed local model without inference')
    profile.add_argument('--model', required=True, help='exact tag from ollama list')
    profile.add_argument('--thinking', default='default', help='check a requested reasoning setting')
    verify = commands.add_parser('verify-batch',help='reconcile preference results offline')
    verify.add_argument('directory',type=Path)
    create = commands.add_parser('create', help='create a draft in a new or existing database')
    create.add_argument('db', type=Path)
    create.add_argument('title')
    create.add_argument('credits', type=int)
    join = commands.add_parser('join', help='seat a member on a draft topic')
    join.add_argument('db', type=Path)
    join.add_argument('topic')
    join.add_argument('member')
    join.add_argument('kind', choices=['expert','human','model','roundtable'])
    join.add_argument('--source')
    start = commands.add_parser('start', help='start a draft with seated members')
    start.add_argument('db', type=Path)
    start.add_argument('topic')
    topics = commands.add_parser('topics', help='list saved topics with their IDs, states and balances')
    topics.add_argument('db', type=Path)
    show = commands.add_parser('show', help='display the saved topic, balance, messages and ballots')
    show.add_argument('db', type=Path)
    show.add_argument('topic')
    account = commands.add_parser('account', help='count work once across a topic and its delegated tables')
    account.add_argument('db', type=Path)
    account.add_argument('topic')
    account.add_argument('--expected-credits', type=int, help='check the total allocation against an outside record')
    tally = commands.add_parser('explain-vote', help='explain a current ballot and compare matching delegated motions')
    tally.add_argument('db', type=Path)
    tally.add_argument('topic')
    observe = commands.add_parser('observe-vote', help='save a non-voting tally on identical local motions')
    observe.add_argument('db', type=Path)
    observe.add_argument('topic', help='receiving topic')
    observe.add_argument('source', help='advisory topic')
    observe.add_argument('--target-version', type=int, required=True)
    observe.add_argument('--source-version', type=int, required=True)
    post = commands.add_parser('post', help='record a member message and its cost in local credits')
    post.add_argument('db', type=Path)
    post.add_argument('topic')
    post.add_argument('member')
    post.add_argument('body')
    post.add_argument('--cost', type=int, default=1)
    top_up = commands.add_parser('top-up', help='add local credits to an open, independently funded topic')
    top_up.add_argument('db', type=Path)
    top_up.add_argument('topic')
    top_up.add_argument('amount', type=int)
    top_up.add_argument('--request-id', help='use the same ID for retries of one deposit on this topic')
    cite = commands.add_parser('cite', help='attach a resolved local proposal as historical evidence')
    cite.add_argument('db', type=Path)
    cite.add_argument('topic')
    cite.add_argument('source')
    delegate = commands.add_parser('delegate', help='fund a child roundtable on a draft parent')
    delegate.add_argument('db', type=Path)
    delegate.add_argument('parent')
    delegate.add_argument('member')
    delegate.add_argument('title')
    delegate.add_argument('budget', type=int)
    settle = commands.add_parser('settle', help='deliver a resolved child proposal and refund unused credits')
    settle.add_argument('db', type=Path)
    settle.add_argument('child')
    for name in ('propose','vote'):
        command=commands.add_parser(name)
        command.add_argument('db',type=Path)
        command.add_argument('topic')
        command.add_argument('version',type=int)
        if name=='propose':
            command.add_argument('body')
        else:
            command.add_argument('member')
            command.add_argument('ballot',choices=['yes','no'])
    args = parser.parse_args()
    try:
        if args.command in ('account', 'explain-vote'):
            from .accounting import budget_report
            from .decisions import decision_report
            with closing(sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
                reader = budget_report if args.command == 'account' else decision_report
                result = reader(db, args.topic)
                if (args.command == 'account' and args.expected_credits is not None
                        and result['accounted_credits'] != args.expected_credits):
                    raise ValueError('accounted credits differ from expected allocation')
        elif args.command == 'verify-priorities':
            from examples.verify_priority_review import verify
            result = verify(args.db)
        elif args.command == 'reduce-disruption':
            from examples.reduce_disruption import draft
            result = draft(args.db, checks=args.checks)
        elif args.command in ('repair-preview', 'review-priorities'):
            from examples.user_consult import NoFeasibleCandidate, repair_preview
            try:
                spec = json.loads(args.input.read_bytes())
                if args.command == 'review-priorities':
                    from examples.priority_review import review
                    result = review(spec, args.db, mode=args.mode, review_nodes=args.review_nodes,
                                    strategy=args.strategy)
                else:
                    result = repair_preview(spec, require_preferences=args.require_preferences)
            except NoFeasibleCandidate as exc:
                print(json.dumps(dict(status=exc.status, nodes=exc.nodes, schedule=None)))
                raise SystemExit(3 if exc.status == 'infeasible' else 4)
        elif args.command == 'audit':
            from .schedule_expert import audit_rules, check
            payload = sys.stdin.buffer.read() if args.input == '-' else Path(args.input).read_bytes()
            spec = json.loads(payload)
            if args.consult_input:
                from examples.user_consult import validate_roster
                rows, _ = validate_roster(spec, for_repair=False)
                findings = check([f'{key}:{start}-{start + duration}' for key, start, duration in rows])
                shifts = {key[0]: shift['id'] for (key, _, _), shift in zip(rows, spec['shifts'])}
                workers = {key[1]: shift['worker'] for (key, _, _), shift in zip(rows, spec['shifts'])}
                for rule in ('P', 'V'):
                    findings[rule] = [[shifts[a], shifts[b]] for a, b in sorted(findings[rule])]
                for rule in ('R', 'L'):
                    findings[rule] = [workers[item[0]] + item[1:] for item in findings[rule]]
            else:
                rules = audit_rules(spec)
                if rules is None:
                    raise ValueError('expected a schedule-audit-v1 request')
                findings = check(spec['shifts'], rules=rules)
            result = dict(state='AUDITED', findings={key: sorted(values) for key, values in findings.items()})
        elif args.command == 'model-profile':
            from examples.auto_consult import api
            from .local_model import installed_profile, thinking_options
            result = installed_profile(api, args.model)
            result['request_options'] = thinking_options(result, args.thinking)
        elif args.command=='consult':
            from examples.user_consult import consult
            result=consult(args.input,args.db,args.model,nested=args.nested,thinking=args.thinking,
                           max_output_tokens=args.max_output_tokens)
        elif args.command=='verify-batch':
            from examples.verify_preferences import verify
            result=verify(args.directory)
        elif args.command in ('create','topics','show','join','start','post','top-up','delegate','settle','cite','propose','vote','observe-vote'):
            if args.command != 'create' and not args.db.is_file():
                raise ValueError('database missing')
            with closing(Kernel(args.db)) as k:
                if args.command=='create':
                    result = k.get(k.create(args.title,args.credits))
                elif args.command=='topics':
                    result = k.list_topics()
                elif args.command=='delegate':
                    child = k.delegate(args.parent,args.member,args.title,args.budget)
                    result = dict(parent=args.parent, child=child, budget=args.budget)
                elif args.command=='settle':
                    result = dict(child=args.child, spent=k.settle(args.child))
                elif args.command == 'observe-vote':
                    result = k.observe(args.topic, args.source, target_version=args.target_version,
                                       source_version=args.source_version)
                else:
                    if args.command=='join':
                        k.join(args.topic,args.member,kind=args.kind,source=args.source)
                    elif args.command=='start':
                        k.start(args.topic)
                    elif args.command=='top-up':
                        applied = k.top_up(args.topic, args.amount, request_id=args.request_id)
                    elif args.command=='post':
                        if not k.post(args.topic,args.member,args.body,cost=args.cost):
                            raise ValueError('insufficient credits: topic paused, message not recorded')
                    elif args.command=='cite':
                        k.cite(args.topic,args.source)
                    elif args.command=='propose':
                        k.propose(args.topic,args.body,previous_version=args.version)
                    elif args.command=='vote':
                        k.vote(args.topic,args.member,args.ballot=='yes',version=args.version)
                    result=k.get(args.topic)
                    if args.command == 'top-up' and args.request_id is not None:
                        result['top_up_applied'] = applied
        else:
            result = run_demo(args.db)
    except (ValueError, OSError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=True, indent=2))
    if args.command == 'review-priorities' and result['status'] == 'unknown':
        raise SystemExit(4)
    if args.command == 'audit' and args.fail_on_findings and any(result['findings'].values()):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
