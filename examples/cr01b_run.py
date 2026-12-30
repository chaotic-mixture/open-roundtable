"""Run one paired CR-01B cohort, or verify it offline without credentials."""
import argparse
from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sqlite3
from time import perf_counter, sleep

from examples.auto_consult import api, encoded
from examples.cr01_search import parse_choice
from examples.cr01_vectors import digest, readonly
from examples.cr01b_cases import cases
from examples.cr01b_policy import evaluate
from examples.cr01b_transport import FreeBigModel, Local, MODELS, Stop
from examples.discussion_experiment import _csv
from open_roundtable.local_model import installed_profile
from open_roundtable.run_journal import single_writer


REJECTED = ('http_429_1302','http_429_1305')
COOLDOWN = 300
GAP = 12


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def schedule(pilot):
    for i,case in enumerate(cases(pilot)):
        order = ('automatic','selective') if i%2==(i//2)%2 else ('selective','automatic')
        for policy in (('pilot',) if pilot else (*order,'contract')):
            yield case,policy


def parameters(pilot,provider,engine):
    return dict(version=1,pilot=pilot,provider=provider,model=MODELS[provider],engine=engine,
                cases=digest([asdict(c) for c in cases(pilot)]),limit=5 if pilot else 288)


def _create(db,params):
    db.executescript("""
    CREATE TABLE settings(body TEXT NOT NULL,checksum TEXT NOT NULL);
    CREATE TABLE attempts(trial TEXT,slot TEXT,question TEXT NOT NULL,started TEXT NOT NULL,
                          status TEXT NOT NULL,receipt TEXT,checksum TEXT,seconds REAL,
                          PRIMARY KEY(trial,slot));
    CREATE TABLE trials(trial TEXT PRIMARY KEY,metrics TEXT NOT NULL,ledger TEXT NOT NULL,checksum TEXT NOT NULL);
    """)
    with db:
        db.execute('INSERT INTO settings VALUES (?,?)',(encoded(params),digest(params)))


def _validate(turn):
    fields = {'opinion','prompt','generated','cached','stop','seconds'}
    if not isinstance(turn,dict) or set(turn)!=fields:
        raise ValueError('unknown receipt')
    p,g,c = turn['prompt'],turn['generated'],turn['cached']
    if (type(p) is not int or type(g) is not int or p<=0 or not 0<=g<=64 or p+g>16384
            or c is not None and (type(c) is not int or not 0<=c<=p)
            or turn['stop'] not in ('stop','length','invalid')
            or not math.isfinite(turn['seconds']) or turn['seconds']<0):
        raise ValueError('invalid receipt')
    if turn['opinion'] is not None and (parse_choice(encoded(turn['opinion'])) is None or turn['stop']!='stop'):
        raise ValueError('invalid normalized choice')


def _age(started,duration):
    return (datetime.now(timezone.utc)-datetime.fromisoformat(started)).total_seconds()-duration


def _rejections(db,params,recover):
    """Explicit HTTP refusals stay in the journal. Unknown dispatches are never retried."""
    pending = []
    legacy = False
    rows = db.execute("SELECT trial,slot,status,started,seconds,receipt FROM attempts WHERE status!='returned'").fetchall()
    for trial,slot,status,started,seconds,raw in rows:
        # The first pilot stopped on a confirmed HTTP 429 before subtype capture.
        old = (params['pilot'] and trial=='pilot-open/pilot' and slot=='parent' and status=='http_429')
        if (params['provider']!='bigmodel' or slot not in ('parent','child')
                or raw is not None or seconds is None or not math.isfinite(seconds) or seconds<0
                or not (status in REJECTED or old)):
            raise Stop('unresolved_dispatch')
        replacement = db.execute("SELECT started FROM attempts WHERE trial=? AND slot=? AND status='returned'",
                                 (trial,slot+'/second')).fetchone()
        if replacement:
            gap = (datetime.fromisoformat(replacement[0])-datetime.fromisoformat(started)).total_seconds()
            if gap<COOLDOWN+seconds-0.01:
                raise Stop('premature_resubmission')
            if old and not _restored(db,started,replacement[0]):
                raise Stop('missing_recovery_evidence')
            continue
        if not recover or _age(started,seconds)<COOLDOWN:
            raise Stop('paused_after_http_refusal')
        pending.append(trial)
        legacy |= old
    return pending,legacy


def _restored(db,start,end):
    return db.execute("SELECT count(*) FROM attempts WHERE status='returned' AND started>? AND started<? "
                      "AND trial<>?",(start,end,'pilot-open/pilot')).fetchone()[0]>=3


def dispatch(db,trial,slot,request,provider,limit,*,recover=False):
    key = digest(request)
    previous = db.execute('SELECT question,started,status,receipt,checksum,seconds FROM attempts '
                          'WHERE trial=? AND slot=?',(trial,slot)).fetchone()
    if previous:
        question,start,status,raw,checksum,seconds = previous
        if key!=question:
            raise ValueError('changed question')
        if status in (*REJECTED,'http_429') and not slot.endswith('/second'):
            # Historical replacements were checked against their persisted start
            # time in _rejections. An offline replay must not consult the clock.
            if status=='http_429' and recover and provider is not None and not _restored(db,start,stamp()):
                raise Stop('missing_recovery_evidence')
            return dispatch(db,trial,slot+'/second',request,provider if recover else None,limit)
        if status!='returned' or raw is None:
            raise Stop('unresolved_dispatch')
        if key!=question or digest([trial,slot,question,start,raw])!=checksum:
            raise ValueError('altered dispatch')
        turn = json.loads(raw)
        _validate(turn)
        if turn['seconds']!=seconds:
            raise ValueError('altered duration')
        return turn
    if provider is None:
        raise ValueError('missing receipt')
    if db.execute('SELECT COUNT(*) FROM attempts').fetchone()[0]>=(7 if limit==5 else limit):
        raise Stop('request_ceiling')
    if isinstance(provider,FreeBigModel):
        prior = db.execute('SELECT started,seconds FROM attempts ORDER BY rowid DESC LIMIT 1').fetchone()
        if prior:
            delay = GAP-_age(*prior)
            if delay>GAP+1:
                raise Stop('clock_mismatch')
            if delay>0:
                sleep(delay)
    provider.ready(request)
    start = stamp()
    with db:
        db.execute("INSERT INTO attempts VALUES (?,?,?,?,'reserved',NULL,NULL,NULL)",(trial,slot,key,start))
    t = perf_counter()
    try:
        result = provider(request)
        turn = dict(result,seconds=perf_counter()-t)
        _validate(turn)
        raw = encoded(turn)
    except Exception as exc:
        # Never write response bodies, headers or exception messages from network libraries.
        status = str(exc) if isinstance(exc,Stop) else 'unknown_dispatch'
        with db:
            db.execute('UPDATE attempts SET status=?,seconds=? WHERE trial=? AND slot=?',
                       (status,perf_counter()-t,trial,slot))
        raise Stop(status) from None
    with db:
        db.execute("UPDATE attempts SET status='returned',receipt=?,checksum=?,seconds=? WHERE trial=? AND slot=?",
                   (raw,digest([trial,slot,key,start,raw]),turn['seconds'],trial,slot))
    return turn


def _read_params(db):
    (text,checksum), = db.execute('SELECT body,checksum FROM settings').fetchall()
    config = json.loads(text)
    if digest(config)!=checksum:
        raise ValueError('settings changed')
    return config


def _batch(db,params,provider,progress,recover=False):
    if _read_params(db)!=params:
        raise ValueError('run profile changed')
    pending,legacy = _rejections(db,params,recover)
    order = list(schedule(params['pilot']))
    entries = sorted(order,key=lambda pair:legacy and pair[0].key+'/'+pair[1]=='pilot-open/pilot')
    results = {}
    for case,policy in entries:
        key = case.key+'/'+policy
        saved = db.execute('SELECT metrics,ledger,checksum FROM trials WHERE trial=?',(key,)).fetchone()

        def ask(slot,request):
            return dispatch(db,key,slot,request,None if saved else provider,params['limit'],recover=key in pending)

        row,ledger = evaluate(case,policy,params['model'],ask)
        if saved:
            raw,recorded,h = saved
            if ledger!=recorded or digest([key,raw,ledger])!=h:
                raise ValueError('ledger or metrics changed')
            old = json.loads(raw)
            for k in ('search_seconds','execution_seconds'):
                if not math.isfinite(old[k]) or old[k]<0:
                    raise ValueError('invalid operation time')
                row[k] = old[k]
            if raw!=encoded(row):
                raise ValueError('replay disagrees')
        else:
            if provider is None:
                raise ValueError('missing trial')
            raw = encoded(row)
            with db:
                db.execute('INSERT INTO trials VALUES (?,?,?,?)',(key,raw,ledger,digest([key,raw,ledger])))
        results[key] = row
        if progress and (params['pilot'] or len(results)%18==0):
            print('completed',len(results),'trials',sum(r['chats'] for r in results.values()),'chats',flush=True)
    rows = [results[c.key+'/'+p] for c,p in order]
    _rejections(db,params,False)
    accepted = db.execute("SELECT count(*) FROM attempts WHERE status='returned'").fetchone()[0]
    attempts = db.execute('SELECT count(*) FROM attempts').fetchone()[0]
    if (db.execute('SELECT count(*) FROM trials').fetchone()[0]!=len(rows)
            or accepted!=sum(r['chats'] for r in rows) or attempts>(7 if params['pilot'] else params['limit'])):
        raise ValueError('unexpected receipts')
    return rows


def verify(folder,pilot):
    with closing(readonly(folder/'journal.sqlite3')) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            raise ValueError('journal integrity check failed')
        config = _read_params(db)
        params = parameters(pilot,config['provider'],config['engine'])
        rows = _batch(db,params,None,False)
    if (folder/'metrics.csv').read_bytes()!=_csv(rows):
        raise ValueError('export changed')
    return params,rows


def run(root,pilot,name,engine,provider,*,resume=False,progress=False,recover=False):
    params = parameters(pilot,name,engine)
    if not pilot:
        spec,previous = verify(root/'pilot',True)
        if spec!=parameters(True,name,engine) or any(r['first_status'] in ('bad_index','invalid') for r in previous):
            raise ValueError('require five usable pilot choices from this exact route')
    folder = root/('pilot' if pilot else 'main')
    path = folder/'journal.sqlite3'
    if resume:
        if not path.is_file():
            raise ValueError('missing journal')
    else:
        folder.mkdir(parents=True,exist_ok=False)
    with single_writer(folder), closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA synchronous=FULL')
        if not resume:
            _create(db,params)
        rows = _batch(db,params,provider,progress,recover=recover)
        result = _csv(rows)
        export = folder/'metrics.csv'
        if export.exists():
            if export.read_bytes()!=result:
                raise ValueError('existing export changed')
        else:
            with export.open('xb') as out:
                out.write(result)
    return rows


@contextmanager
def connect(name,paths,cpu_only=False):
    if name=='bigmodel':
        yield FreeBigModel(),dict(mode='json_object',thinking=False,temperature=0,sampling=False)
    else:
        model = MODELS[name]
        profile = installed_profile(api,model)
        if paths:
            from examples.cr01_local import local_chooser
            with local_chooser(*paths,model,cpu_only=cpu_only) as chooser:
                yield Local(chooser),dict(profile=profile,engine=chooser.engine)
        else:
            yield Local(api),dict(profile=profile,engine='ollama')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--stage',choices=('pilot','main'),required=True)
    flags = p.add_mutually_exclusive_group(required=True)
    flags.add_argument('--live',choices=tuple(MODELS))
    flags.add_argument('--verify-only',action='store_true')
    p.add_argument('--resume',action='store_true')
    p.add_argument('--recover-rejected',action='store_true',help='resume a cooled, explicitly rejected free call once')
    p.add_argument('--llama-server',type=Path)
    p.add_argument('--models',type=Path)
    p.add_argument('--backend',type=Path)
    p.add_argument('--cpu-only',action='store_true',help='memory-map local weights without device offload')
    args = p.parse_args()
    if args.recover_rejected and not (args.resume and args.live=='bigmodel'):
        p.error('recovery requires a paused free-route journal')
    paths = (args.llama_server,args.models,args.backend)
    if args.cpu_only and not all(paths):
        p.error('CPU mode requires local engine paths')
    if any(paths) and (args.live!='local' or not all(paths)) or args.resume and not args.live:
        p.error('invalid local engine or resume flags')
    pilot = args.stage=='pilot'
    try:
        if args.live:
            with connect(args.live,paths if all(paths) else (),args.cpu_only) as (provider,engine):
                run(args.root,pilot,args.live,engine,provider,resume=args.resume,progress=True,
                    recover=args.recover_rejected)
        config,rows = verify(args.root/args.stage,pilot)
        print(json.dumps(dict(model=config['model'],trials=len(rows),
                              **{k:sum(r[k] for r in rows) for k in ('chats','credits','solved','refusal')})))
    except Stop as exc:
        p.error(str(exc))
    except (ValueError,OSError,TypeError,KeyError,sqlite3.Error) as exc:
        p.error('run failed or evidence mismatch ('+type(exc).__name__+')')


if __name__=='__main__':
    main()
