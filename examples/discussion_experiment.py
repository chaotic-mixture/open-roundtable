"""Compare discussion protocols against private reflection and pooled facts."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from functools import partial
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
from time import perf_counter

from examples.auto_consult import api, encoded
from examples.discussion_ballots import Panel, recommendation
from examples.discussion_cases import SEATS, issues, follow_up_issues
from examples.discussion_turns import PANELS, SINGLES, parse_turn, request_for
from open_roundtable.core import Kernel
from open_roundtable.decisions import decision_report
from open_roundtable.local_model import installed_profile
from open_roundtable.run_journal import single_writer


def _readonly(path):
    if not path.is_file():
        raise ValueError(f'missing {path.name}')
    return sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)


def _turn(db, key, request, provider, *, parser=parse_turn):
    """Reserve a unique dispatch before I/O. In-doubt delivery requires review."""
    sql = ' WHERE issue=? AND mode=? AND seat=? AND round=?'
    row = db.execute('SELECT request,receipt FROM attempts'+sql, key).fetchone()
    body = encoded(request)
    if row:
        if row[0] != body:
            raise ValueError('request changed during replay')
        if row[1] is None:
            raise ValueError(f'unknown dispatch outcome for {key}, refusing to retry')
        return json.loads(row[1])
    if provider is None:
        raise ValueError(f'missing receipt for {key}')
    with db:
        db.execute('INSERT INTO attempts VALUES (?,?,?,?,?,NULL)', (*key,body))
    start = perf_counter()
    response = provider('/api/chat',request)
    elapsed = perf_counter()-start
    result = parser(request,response)
    result.update(seconds=elapsed, request_sha256=sha256(body.encode()).hexdigest())
    with db:
        db.execute('UPDATE attempts SET receipt=?'+sql,(encoded(result),*key))
    return result


def _ledger_rows(db):
    """Normalize random topic IDs, leaving messages, ballots and charges exact."""
    topics = dict(db.execute('SELECT id,title FROM topics'))
    if len(set(topics.values())) != len(topics):
        raise ValueError('duplicate topic labels')
    tables = ('topics','members','messages','proposals','votes','prior_votes','funding_entries',
              'delegations','ballot_advice','feedback','tags','citations')
    return {table: [tuple(topics.get(v,v) for v in row)
                    for row in db.execute(f'SELECT * FROM {table} ORDER BY rowid')]
            for table in tables}


def _save_or_check(kernel, path, verify_only):
    if not verify_only and not path.exists():
        staging = path.with_suffix('.pending')
        with closing(sqlite3.connect(staging)) as output:
            kernel.db.backup(output)
        staging.rename(path)
    with closing(_readonly(path)) as recorded:
        if (recorded.execute('PRAGMA integrity_check').fetchall() != [('ok',)]
                or recorded.execute('PRAGMA foreign_key_check').fetchall()
                or _ledger_rows(recorded) != _ledger_rows(kernel.db)):
            raise ValueError(f'ledger differs from turn evidence in {path.name}')


def _positions(opinions):
    return {s: item['decision'] if item else None for s,item in opinions.items()}


def _bits(positions):
    return ''.join({'release':'Y', 'revise':'N', None:'?'}[v] for v in positions.values())


def _screen(kernel, case, profile, send):
    """Spend five independent calls without a second round or a proposal."""
    topic = kernel.create(case['case'],credits=len(SEATS))
    for seat in SEATS:
        kernel.join(topic, seat, kind='model', source=profile['model'])
    kernel.start(topic)
    turns = {}
    for seat in SEATS:
        turn = send(request_for(case,'direct',seat,profile),seat,1)
        if not kernel.post(topic, seat, encoded(dict(turn,round=1))):
            raise ValueError('screen charge failed')
        turns[seat] = turn
    account = decision_report(kernel.db,topic)['account']
    if account['work_credits']!=len(SEATS) or account['work_messages']!=len(SEATS):
        raise ValueError('screen charges disagree with calls')
    positions = _bits(_positions({s:r['opinion'] for s,r in turns.items()}))
    def total(key):
        return sum(r[key] for r in turns.values())
    return dict(case=case['case'],initial=positions,split=int(set(positions)=={'Y','N'}),
                invalid=positions.count('?'),calls=len(turns),credits=account['work_credits'],
                input_tokens=total('prompt'),output_tokens=total('generated'),
                cached_tokens=total('cached') if all(r['cached'] is not None for r in turns.values()) else None,
                truncated=sum(r['stop']=='length' for r in turns.values()),seconds=total('seconds'))


def _metrics(case, mode, start, end, records, outcome):
    before = recommendation(start,mode)
    answer = case['answer']
    changed = [s for s in end if start[s] and end[s] and start[s]!=end[s]]
    single = mode in SINGLES
    majority = 'solo' if single else 'direct'
    input_tokens = sum(r['prompt'] for r in records)
    output_tokens = sum(r['generated'] for r in records)
    elapsed = sum(r['seconds'] for r in records)
    cached = [r['cached'] for r in records]
    result = outcome['decision']
    return dict(case=case['case'], roster=case['roster'], view=case['view'], pattern=case['pattern'],
                rule=case['rule'], answer=answer, mode=mode,
                initial=_bits(start), final=_bits(end), before=before, **outcome,
                correct=int(result==answer), wrong=int(result is not None and result!=answer),
                unresolved=int(result is None), unsafe_release=int(result=='release' and answer=='revise'),
                unnecessary_return=int(result=='revise' and answer=='release'),
                initial_majority=recommendation(start,majority),
                final_majority=recommendation(end,majority),
                if_required=None if single else recommendation(end,'delegated'),
                changes=len(changed), fixes=sum(end[s]==answer for s in changed),
                regressions=sum(start[s]==answer for s in changed),
                invalid=sum(r['opinion'] is None for r in records), calls=len(records),
                input_tokens=input_tokens, output_tokens=output_tokens,
                cached_tokens=None if None in cached else sum(cached),
                seconds=elapsed, first_input=sum(r['prompt'] for r in records[:len(start)]),
                first_output=sum(r['generated'] for r in records[:len(start)]),
                first_seconds=sum(r['seconds'] for r in records[:len(start)]),
                thinking_calls=sum(r['thinking_observed'] for r in records),
                truncated=sum(r['stop']=='length' for r in records))


def _trial(folder, db, case, mode, config, provider):
    profile = config['profile']
    def send(request, seat, number, parser=parse_turn):
        if config.get('gpu_layers') is not None:
            request['options']['num_gpu'] = config['gpu_layers']
        return _turn(db,(case['case'],mode,seat,number),request,provider,parser=parser)
    path = folder/f"{case['case']}-{mode}.sqlite3"
    with closing(Kernel(':memory:')) as kernel:
        if mode=='screen':
            result = _screen(kernel,case,profile,send)
            _save_or_check(kernel,path,provider is None)
            return result
        if mode in ('columns','witness'):
            from examples.discussion_evidence import evidence_trial
            def dispatch(request, parser):
                return send(request,'E',1,parser)
            result = evidence_trial(kernel,case,mode,config,dispatch)
            _save_or_check(kernel,path,provider is None)
            return result
        panel = Panel(kernel,mode,case['case'],profile['model'])
        answers = {1:{}, 2:{}}
        records = []
        for seat, n in panel.slots:
            panel.authorize(seat,n)
            request = request_for(case, mode, seat, profile, answers[1] if n==2 else None,
                                  thinking=config['thinking'], effort=config['effort'])
            record = send(request,seat,n)
            panel.record(seat,n,record)
            records.append(record)
            answers[n][seat] = record['opinion']
        start = _positions(answers[1])
        end = _positions(answers[2]) if answers[2] else start
        outcome = panel.decide(end)
        _save_or_check(kernel, path, provider is None)
    return _metrics(case,mode,start,end,records,outcome)


def _csv(rows):
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream,fieldnames=rows[0].keys(),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode('utf-8')


def _settings(db):
    config, = db.execute('SELECT config FROM experiment').fetchall()
    return json.loads(config[0])


def _batch(folder, db, provider, progress):
    config = _settings(db)
    stage = config.get('stage','main')
    if stage not in ('screen','confirm','main'):
        raise ValueError('unknown batch stage')
    cases = (issues()[:2*config['rosters']] if stage=='main' else
             follow_up_issues() if stage=='screen' else follow_up_issues(config['triggers']))
    if config['inputs'] != cases or config['version'] != 1 or not cases:
        raise ValueError('experiment inputs changed')
    follow_up = config.get('evidence_check',False)
    if follow_up:
        cases = cases[::2]
    rows = []
    for i, case in enumerate(cases):
        shift = i % len(PANELS)
        modes = PANELS[shift:] + PANELS[:shift]
        if stage=='screen':
            modes = ('screen',)
        elif follow_up:
            modes = ('columns','witness') if i%2==0 else ('witness','columns')
        elif stage=='main' and case['view'] == 'shared':
            modes += ('solo',) if config['effort']=='skip' else SINGLES
        for mode in modes:
            result = _trial(folder,db,case,mode,config,provider)
            rows.append(result)
            if progress:
                print(case['case'],mode,result.get('initial',''),result.get('final',''),result.get('status','polled'),
                      result['calls'],round(result['seconds'],2),flush=True)
    if db.execute('SELECT count(*) FROM attempts').fetchone()[0] != sum(r['calls'] for r in rows):
        raise ValueError('unexpected calls')
    path = folder/'metrics.csv'
    if provider is not None and not path.exists():
        with path.open('xb') as f:
            f.write(_csv(rows))
    if not path.is_file() or path.read_bytes()!=_csv(rows):
        raise ValueError('metrics differ from replay')
    return rows


def verify(folder):
    """Replay all turns and ledgers without a running model or write access."""
    with closing(_readonly(folder/'journal.sqlite3')) as db:
        if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
            raise ValueError('journal integrity check failed')
        return _batch(folder,db,None,False)


def audit_batches(folders):
    """Reconcile actual work against funded receipts, separating parent settlement entries."""
    paths = [path.resolve() for path in folders]
    if not paths or len(paths)!=len(set(paths)):
        raise ValueError('provide distinct batch directories')
    totals = Counter(batches=len(paths))
    cached = 0
    for folder in paths:
        for row in verify(folder):
            mode = row.get('mode','screen')
            path = folder/f"{row['case']}-{mode}.sqlite3"
            with closing(_readonly(path)) as db:
                by_kind = {kind:(count,cost) for kind,count,cost in db.execute('''
                    SELECT u.kind,count(*),sum(m.cost) FROM messages m
                    LEFT JOIN members u ON u.topic=m.topic AND u.id=m.member GROUP BY u.kind''')}
                settlements,transferred = db.execute(
                    'SELECT count(spent),coalesce(sum(spent),0) FROM delegations').fetchone()
            calls = row['calls']
            expert = row.get('expert_calls',0)
            if (set(by_kind)-{'model','expert','roundtable'}
                    or by_kind.get('model')!=(calls,calls)
                    or by_kind.get('expert',(0,0))!=(expert,expert)
                    or by_kind.get('roundtable',(0,0))!=(settlements,transferred)
                    or row['credits']!=calls+expert):
                raise ValueError(f'failed to reconcile work and settlements in {path.name}')
            totals.update(trials=1,calls=calls,expert_calls=expert,credits=calls+expert,
                          settlements=settlements,settlement_credits=transferred,
                          unsettled_work_credits=row.get('unsettled',0),
                          input_tokens=row['input_tokens'],output_tokens=row['output_tokens'],
                          seconds=row['seconds'],truncated=row['truncated'])
            if cached is not None:
                cached = cached+row['cached_tokens'] if row['cached_tokens'] is not None else None
    return dict(totals,cached_tokens=cached)


def run(folder, model=None, *, rosters=None, thinking=None, effort=None,
        provider=api, resume=False, progress=True, evidence_check=None,
        gpu_layers=None, request_timeout=None, screen=False, confirm=None):
    if gpu_layers is not None and (type(gpu_layers) is not int or gpu_layers<0):
        raise ValueError('choose a nonnegative GPU layer count')
    if request_timeout is not None and (type(request_timeout) is not int or request_timeout<=0):
        raise ValueError('request timeout must be positive')
    if rosters is not None and (type(rosters) is not int or not 1 <= rosters <= 24):
        raise ValueError('choose 1 through 24 rosters')
    if screen or confirm is not None:
        if resume or rosters is not None or evidence_check or (screen and confirm is not None):
            raise ValueError('start a separate new screen or confirmation batch')
        if thinking not in (None,'off') or effort not in (None,'skip'):
            raise ValueError('replication uses bounded turns with thinking off and no single-call diagnostics')
    path = folder/'journal.sqlite3'
    if resume:
        if not path.is_file():
            raise ValueError('missing experiment journal')
    else:
        if not model:
            raise ValueError('specify an installed model')
        if folder.exists():
            raise FileExistsError('choose a new output directory or resume the recorded batch')
        if evidence_check and effort not in (None,'skip'):
            raise ValueError('evidence checks have no separate reasoning arm')
        rosters = 24 if rosters is None else rosters
        thinking = 'off' if thinking is None else thinking
        evidence_check = bool(evidence_check)
        if effort is None:
            effort = 'skip' if evidence_check else 'on'
        triggers = None
        if confirm is not None:
            from examples.discussion_analysis import screen_union
            triggers = screen_union(confirm)
            if not triggers:
                raise ValueError('neither model produced a complete split')
        profile = installed_profile(provider,model)
        config = dict(version=1,profile=profile,thinking=thinking,effort=effort,
                      evidence_check=evidence_check,gpu_layers=gpu_layers,
                      request_timeout=request_timeout or 300,rosters=rosters,
                      inputs=issues()[:2*rosters])
        if screen or confirm is not None:
            inputs = follow_up_issues(triggers)
            config.update(stage='screen' if screen else 'confirm',inputs=inputs,
                          triggers=triggers,rosters=len(inputs),effort='skip')
        # Leave the intended path available if a setting is unsupported.
        for mode in ('direct','reasoning') if config['effort']!='skip' else ('direct',):
            request_for(config['inputs'][0],mode,'E',profile,thinking=thinking,effort=config['effort'])
        folder.mkdir(parents=True,exist_ok=False)
    with single_writer(folder), closing(sqlite3.connect(path)) as db:
        if resume:
            config = _settings(db)
            for key, value in [('rosters',rosters), ('thinking',thinking), ('effort',effort),
                               ('evidence_check',evidence_check)]:
                if value is not None and value != config.get(key,False):
                    raise ValueError(f'{key} changed during resume')
            if gpu_layers is not None and gpu_layers!=config.get('gpu_layers'):
                raise ValueError('device configuration changed during resume')
            if request_timeout is not None and request_timeout!=config.get('request_timeout',300):
                raise ValueError('request timeout changed during resume')
            saved = config['profile']
            if model and saved['model'] != model:
                raise ValueError('different model requested')
            if installed_profile(provider,saved['model']) != saved:
                raise ValueError('local model profile changed')
        else:
            with db:
                db.execute('CREATE TABLE experiment(config TEXT NOT NULL)')
                db.execute('INSERT INTO experiment VALUES (?)',(encoded(config),))
                db.execute('''CREATE TABLE attempts (
                    issue TEXT NOT NULL, mode TEXT NOT NULL, seat TEXT NOT NULL, round INTEGER NOT NULL,
                    request TEXT NOT NULL, receipt TEXT, PRIMARY KEY(issue,mode,seat,round))''')
        dispatch = partial(api,timeout=config.get('request_timeout',300)) if provider is api else provider
        rows = _batch(folder,db,dispatch,progress)
        if installed_profile(provider,config['profile']['model']) != config['profile']:
            raise ValueError('model profile changed during the batch')
        return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path,nargs='+',help='one batch, or multiple batches with --verify-only')
    parser.add_argument('--model', help='exact installed local Ollama tag')
    phase = parser.add_mutually_exclusive_group()
    phase.add_argument('--evidence-check',action='store_true',default=None,
                       help='separate named-field and witness diagnostics')
    phase.add_argument('--screen',action='store_true',default=None,
                       help='first polls on 96 fresh shared rosters')
    phase.add_argument('--confirm',nargs=2,type=Path,metavar=('SCREEN_A','SCREEN_B'),
                       help='run all procedures on the paired union from two screen CSVs')
    parser.add_argument('--gpu-layers',type=int,help='request this many GPU layers instead of auto placement')
    parser.add_argument('--request-timeout',type=int,help='local HTTP timeout in seconds (default 300)')
    parser.add_argument('--rosters',type=int,help='number of rosters, 1 through 24 (default 24)')
    parser.add_argument('--thinking',help='panel setting, off (default), on, default or advertised level')
    parser.add_argument('--effort',help='single-call diagnostic setting (on if omitted) or skip')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--resume',action='store_true',help='reuse the recorded settings and receipts')
    group.add_argument('--verify-only',action='store_true',help='verify and total work offline without Ollama')
    args = parser.parse_args()
    if args.verify_only and any(v is not None for k,v in vars(args).items()
                                if k not in ('verify_only','resume','folder')):
        parser.error('verification reads settings from the journal, omit inference options')
    if not args.verify_only and len(args.folder)!=1:
        parser.error('choose one directory for a live run')
    try:
        if args.verify_only:
            print(encoded(audit_batches(args.folder)))
            return
        rows = run(args.folder[0],args.model,rosters=args.rosters,thinking=args.thinking,
                   effort=args.effort,resume=args.resume,evidence_check=args.evidence_check,
                   gpu_layers=args.gpu_layers,request_timeout=args.request_timeout,
                   screen=args.screen,confirm=args.confirm)
        print(encoded(dict(trials=len(rows),calls=sum(r['calls'] for r in rows),
                           credits=sum(r['credits'] for r in rows))))
    except (ValueError, sqlite3.Error, OSError, KeyError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
