"""Local-only experiment for CR-01C. Preserve a receipt before executing any model choice."""
import argparse
from contextlib import closing
from dataclasses import asdict
import json
import math
from pathlib import Path
import sqlite3

from examples.auto_consult import encoded
from examples.cr01_vectors import digest, readonly
from examples.cr01b_run import _create, _read_params, connect, dispatch
from examples.cr01b_transport import LOCAL, Stop
from examples.cr01c_intent import POLICIES, evaluate, request, samples
from examples.discussion_experiment import _csv
from open_roundtable.run_journal import single_writer


def parameters(engine):
    items = list(samples())
    return dict(version=1,experiment='CR-01C',model=LOCAL,engine=engine,limit=len(items),
                cases=digest([(name,asdict(case)) for name,case in items]),
                prompts=digest([request(case.task.need) for _,case in items]))


def paired(sample,case,turn,*,account=True):
    def received(wanted):
        if wanted!=request(case.task.need):
            raise ValueError('changed request')
        return turn
    rows,books = [],[]
    for policy in POLICIES:
        row,ledger = evaluate(sample,case,policy,received,account=account)
        rows.append(row)
        if ledger is not None:
            books.append(ledger)
    return rows,books


def _batch(db,params,provider,progress=False):
    if _read_params(db)!=params:
        raise ValueError('engine, cases or prompt changed')
    if db.execute("SELECT count(*) FROM attempts WHERE status!='returned'").fetchone()[0]:
        raise Stop('unresolved_dispatch')
    batch = []
    for number,(sample,case) in enumerate(samples(),1):
        key = case.key
        old = db.execute('SELECT metrics,ledger,checksum FROM trials WHERE trial=?',(key,)).fetchone()
        turn = dispatch(db,key,'intent',request(case.task.need),None if old else provider,params['limit'])
        rows,books = paired(sample,case,turn)
        ledger = encoded(books)
        if old:
            raw,recorded,h = old
            if ledger!=recorded or digest([key,raw,ledger])!=h:
                raise ValueError('altered ledger or metrics')
            for row,record in zip(rows,json.loads(raw),strict=True):
                if row['policy']!='gate':
                    value = record['local_seconds']
                    if not math.isfinite(value) or value<0:
                        raise ValueError('invalid operation time')
                    row['local_seconds'] = value
            if raw!=encoded(rows):
                raise ValueError('altered result')
        else:
            if provider is None:
                raise ValueError('missing trial')
            raw = encoded(rows)
            with db:
                db.execute('INSERT INTO trials VALUES (?,?,?,?)',(key,raw,ledger,digest([key,raw,ledger])))
        batch.extend(rows)
        if progress and number%12==0:
            print(number,'of',params['limit'],'intent calls complete',flush=True)
    for table in ('trials','attempts'):
        n = db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
        if n!=params['limit']:
            raise ValueError('unexpected journal size')
    return batch


def run(root,engine,provider,*,resume=False,progress=False):
    journal = root/'journal.sqlite3'
    if resume:
        if not journal.is_file():
            raise ValueError('need existing journal')
    else:
        root.mkdir(parents=True,exist_ok=False)
    params = parameters(engine)
    with single_writer(root), closing(sqlite3.connect(journal)) as db:
        db.execute('PRAGMA synchronous=FULL')
        if not resume:
            _create(db,params)
        rows = _batch(db,params,provider,progress)
        path = root/'metrics.csv'
        if path.exists():
            if path.read_bytes()!=_csv(rows):
                raise ValueError('altered export')
        else:
            with path.open('xb') as f:
                f.write(_csv(rows))
    return rows


def verify(root):
    with closing(readonly(root/'journal.sqlite3')) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            raise ValueError('integrity check failed')
        params = parameters(_read_params(db)['engine'])
        rows = _batch(db,params,None)
    if _csv(rows)!=(root/'metrics.csv').read_bytes():
        raise ValueError('altered export')
    return params,rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--live-local',action='store_true')
    mode.add_argument('--verify-only',action='store_true')
    p.add_argument('--resume',action='store_true')
    p.add_argument('--llama-server',type=Path)
    p.add_argument('--models',type=Path)
    p.add_argument('--backend',type=Path)
    p.add_argument('--cpu-only',action='store_true')
    a = p.parse_args()
    paths = (a.llama_server,a.models,a.backend)
    if ((a.cpu_only or any(paths)) and not all(paths)
            or a.verify_only and (a.resume or any(paths))):
        p.error('use engine options together on a live run')
    try:
        if a.live_local:
            with connect('local',paths if all(paths) else (),a.cpu_only) as (provider,engine):
                run(a.root,engine,provider,resume=a.resume,progress=True)
        params,rows = verify(a.root)
        observed = [r for r in rows if r['policy']!='gate']
        print(json.dumps(dict(model=params['model'],calls=sum(r['chats'] for r in observed),
                              observed_credits=sum(r['credits'] for r in observed),
                              projected_rows=len(rows)-len(observed))))
    except Stop as exc:
        p.error(str(exc))
    except (OSError,TypeError,ValueError,KeyError,sqlite3.Error) as exc:
        p.error('runner or verification stopped ('+type(exc).__name__+')')


if __name__=='__main__':
    main()
