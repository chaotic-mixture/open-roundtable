"""Run or replay the CR-01 fixed-member capability experiment on local models."""
import argparse
from contextlib import closing, nullcontext
from dataclasses import asdict
import json
import math
from pathlib import Path
import sqlite3
from time import perf_counter

from examples.auto_consult import api, encoded
from examples.cr01_catalog import Catalog, ORDERS, SIZES, tasks
from examples.cr01_search import DENSE, Menu, ROUTES, parse_choice
from examples.cr01_trial import trial
from examples.cr01_vectors import digest, embedding_profile, load_index, readonly, vector_request, vectors_from
from examples.discussion_experiment import _csv
from examples.discussion_turns import parse_turn
from open_roundtable.local_model import installed_profile
from open_roundtable.run_journal import single_writer


def _create(db,config):
    db.executescript("""
        CREATE TABLE settings(config TEXT NOT NULL, hash TEXT NOT NULL);
        CREATE TABLE setup(size INTEGER, publication INTEGER, seconds REAL, hash TEXT,
                           PRIMARY KEY(size,publication));
        CREATE TABLE attempts(trial TEXT, slot TEXT, request TEXT NOT NULL, receipt TEXT, hash TEXT,
                              PRIMARY KEY(trial,slot));
        CREATE TABLE trials(key TEXT PRIMARY KEY, ledger TEXT NOT NULL, metrics TEXT NOT NULL,
                            hash TEXT NOT NULL);
    """)
    with db:
        db.execute('INSERT INTO settings VALUES (?,?)',(encoded(config),digest(config)))


def _config(db):
    (value,h), = db.execute('SELECT config,hash FROM settings').fetchall()
    config = json.loads(value)
    if digest(config)!=h or config['version']!=1:
        raise ValueError('invalid experiment settings')
    return config


def _check_models(config,provider,*,preparing=False):
    embedding = config['index']['profile']
    chat = config['chat']
    if (not preparing and getattr(provider,'engine',None)!=config['engine']
            or installed_profile(provider,chat['model'])!=chat
            or embedding_profile(provider,embedding['model'])!=embedding):
        raise ValueError('installed model or service changed')


def _dispatch(db,provider,key,slot,request,dims):
    row = db.execute('SELECT request,receipt,hash FROM attempts WHERE trial=? AND slot=?',
                     (key,slot)).fetchone()
    body = encoded(request)
    if row is not None:
        sent,reply,checksum = row
        if reply is None:
            raise ValueError('unknown dispatch, refusing to retry')
        if sent!=body or digest([key,slot,sent,reply])!=checksum:
            raise ValueError('request or receipt changed')
        return json.loads(reply)
    if provider is None:
        raise ValueError('missing receipt')
    if hasattr(provider,'ready'):
        provider.ready()
    with db:
        db.execute('INSERT INTO attempts(trial,slot,request) VALUES (?,?,?)',(key,slot,body))
    start = perf_counter()
    result = provider('/api/embed' if slot=='vector' else '/api/chat',request)
    elapsed = perf_counter()-start
    if slot=='vector':
        query, = vectors_from(request,result,dims)
        turn = dict(vector=list(query),prompt=result['prompt_eval_count'])
    else:
        turn = parse_turn(request,result,validator=parse_choice)
    turn.update(seconds=elapsed,request_sha256=digest(request))
    reply = encoded(turn)
    with db:
        db.execute('UPDATE attempts SET receipt=?,hash=? WHERE trial=? AND slot=?',
                   (reply,digest([key,slot,body,reply]),key,slot))
    return turn


def _menus(db,size,order,batch,live):
    start = perf_counter()
    catalog = Catalog(size,order)
    menus = {}
    for task in batch:
        key = task.rules,task.family=='restricted'
        if key not in menus:
            menus[key] = Menu(catalog.allowed(task))
    elapsed = perf_counter()-start
    old = db.execute('SELECT seconds,hash FROM setup WHERE size=? AND publication=?',
                     (size,order)).fetchone()
    if old is None:
        if not live:
            raise ValueError('missing catalog receipt')
        with db:
            db.execute('INSERT INTO setup VALUES (?,?,?,?)',
                       (size,order,elapsed,digest([size,order,elapsed])))
    elif not math.isfinite(old[0]) or old[0]<0 or old[1]!=digest([size,order,old[0]]):
        raise ValueError('catalog receipt mismatch')
    return menus


def _measure(db,provider,config,vectors,menu,size,order,task,route,seed):
    key = f'{size}/{order}/{task.key}/{route}'
    saved = db.execute('SELECT ledger,metrics,hash FROM trials WHERE key=?',(key,)).fetchone()
    def ask(slot,request):
        return _dispatch(db,provider if saved is None else None,key,slot,request,
                         config['index']['profile']['dimensions'])
    metrics,ledger,times = trial(key,task,route,menu,vectors,config,seed,ask)
    row = dict(size=size,order=order,case=task.key,family=task.family,rules=task.rules,
               route=route,**metrics,**times)
    if saved is not None:
        original,values,checksum = saved
        if original!=ledger or checksum!=digest([key,original,values]):
            raise ValueError('ledger or measured results changed')
        record = json.loads(values)
        for name in times:
            if not math.isfinite(record[name]) or record[name]<0:
                raise ValueError('invalid duration')
            row[name] = record[name]
        if encoded(row)!=values:
            raise ValueError('replay metrics mismatch')
    else:
        if provider is None:
            raise ValueError('missing trial')
        values = encoded(row)
        with db:
            db.execute('INSERT INTO trials VALUES (?,?,?,?)',
                       (key,ledger,values,digest([key,ledger,values])))
    return row


def _check_axes(config,index):
    for axis,choices in (('sizes',SIZES),('orders',ORDERS)):
        values = config[axis]
        if (not values or any(type(v) is not int or v not in choices for v in values)
                or len(values)!=len(set(values))):
            raise ValueError('unsupported or repeated catalog setting')
    if config['index']!=index or max(config['sizes'])>index['size']:
        raise ValueError('wrong or insufficient catalog index')
    if any(type(config.get(k,False)) is not bool for k in ('pilot','illustrated','swap_first_two')):
        raise ValueError('invalid experiment switches')


def _inputs(db,index):
    config = _config(db)
    _check_axes(config,index)
    batch = tasks(config['pilot'])
    if config['tasks']!=digest([asdict(t) for t in batch]):
        raise ValueError('task inputs changed')
    if db.execute('SELECT 1 FROM attempts WHERE receipt IS NULL').fetchone():
        raise ValueError('unknown dispatch, refusing to retry')
    if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
        raise ValueError('journal integrity check failed')
    return config,batch


def _stage_queries(db,index,provider):
    """Issue each known query once before loading the large chooser, without batching."""
    config,batch = _inputs(db,index)
    profile = index['profile']
    tag = profile['model']
    present = any(m['name']==tag for m in provider('/api/ps')['models'])
    count = 0
    for size in config['sizes']:
        for order in config['orders']:
            for task in batch:
                request = vector_request(tag,[task.need])
                for route in DENSE:
                    key = f'{size}/{order}/{task.key}/{route}'
                    completed = db.execute('SELECT 1 FROM trials WHERE key=?',(key,)).fetchone()
                    _dispatch(db,None if completed else provider,key,'vector',request,profile['dimensions'])
                    count += 1
    if not present and any(m['name']==tag for m in provider('/api/ps')['models']):
        provider('/api/generate',dict(model=tag,keep_alive=0,stream=False))
    return count


def _bind_engine(db,provider):
    config = _config(db)
    if config['engine'] is None and hasattr(provider,'engine'):
        if (db.execute('SELECT 1 FROM trials').fetchone()
                or db.execute("SELECT 1 FROM attempts WHERE slot!='vector'").fetchone()):
            raise ValueError('cannot change chooser during a run')
        config['engine'] = provider.engine
        with db:
            db.execute('UPDATE settings SET config=?,hash=?',(encoded(config),digest(config)))
    _check_models(config,provider)


def _batch(db,index,vectors,provider,progress):
    config,batch = _inputs(db,index)
    rows = []
    for size in config['sizes']:
        for order in config['orders']:
            menus = _menus(db,size,order,batch,provider is not None)
            for i,task in enumerate(batch):
                menu = menus[task.rules,task.family=='restricted']
                shift = (i+order+SIZES.index(size)) % len(ROUTES)
                for route in ROUTES[shift:]+ROUTES[:shift]:
                    rows.append(_measure(db,provider,config,vectors,menu,size,order,task,
                                         route,20261229+i))
                if progress and (i+1)%5==0:
                    print(f'{size=} {order=} tasks={i+1}/{len(batch)} trials={len(rows)}',flush=True)
    count = sum(r['chat_calls']+r['embed_calls'] for r in rows)
    if (db.execute('SELECT count(*) FROM trials').fetchone()[0]!=len(rows)
            or db.execute('SELECT count(*) FROM setup').fetchone()[0]!=len(config['sizes'])*len(config['orders'])
            or db.execute('SELECT count(*) FROM attempts').fetchone()[0]!=count):
        raise ValueError('journal rows do not reconcile')
    if provider is not None:
        _check_models(config,provider)
    return rows


def run(folder,index,model=None,*,sizes=None,orders=None,pilot=None,illustrated=None,resume=False,provider=api,
        chooser=None,progress=False,swap_first_two=None):
    path = folder/'journal.sqlite3'
    vectors,report = load_index(index)
    if resume:
        if any(v is not None for v in (model,sizes,orders,pilot,illustrated,swap_first_two)):
            raise ValueError('resume uses saved settings')
        with closing(readonly(path)) as db:
            config = _config(db)
    else:
        if folder.exists():
            raise ValueError('choose a fresh run directory')
        batch = tasks(bool(pilot))
        config = dict(version=1,chat=installed_profile(provider,model),index=report,
                      engine=getattr(provider,'engine',None),illustrated=bool(illustrated),
                      swap_first_two=bool(swap_first_two),
                      sizes=list(SIZES if sizes is None else sizes),
                      orders=list(ORDERS if orders is None else orders),pilot=bool(pilot),
                      tasks=digest([asdict(t) for t in batch]))
    _check_axes(config,report)
    _check_models(config,provider,preparing=chooser is not None)
    if not resume:
        folder.mkdir(parents=True,exist_ok=False)
    with single_writer(folder), closing(sqlite3.connect(path)) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('PRAGMA synchronous=FULL')
        if not resume:
            _create(db,config)
        if chooser is not None:
            count = _stage_queries(db,report,provider)
            if progress:
                print(f'{count} individual query receipts ready',flush=True)
        with chooser if chooser is not None else nullcontext(provider) as live:
            _bind_engine(db,live)
            rows = _batch(db,report,vectors,live,progress)
        (folder/'metrics.csv').write_bytes(_csv(rows))
    return rows


def verify(folder,index):
    vectors,report = load_index(index)
    with closing(readonly(folder/'journal.sqlite3')) as db:
        rows = _batch(db,report,vectors,None,False)
    if (folder/'metrics.csv').read_bytes()!=_csv(rows):
        raise ValueError('metrics export mismatch')
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--index',type=Path,required=True)
    p.add_argument('--model')
    p.add_argument('--llama-server',type=Path,help='optional local text-only server binary')
    p.add_argument('--models',type=Path,help='local Ollama model store')
    p.add_argument('--backend',type=Path,help='local GGML backend library')
    p.add_argument('--sizes',type=int,nargs='+',choices=SIZES)
    p.add_argument('--orders',type=int,nargs='+',choices=ORDERS)
    p.add_argument('--pilot',action='store_true',default=None)
    p.add_argument('--illustrated',action='store_true',default=None,help='include the workflow examples')
    p.add_argument('--swap-first-two',action='store_true',default=None,
                   help='swap the first two displayed cards after retrieving a menu')
    flags = p.add_mutually_exclusive_group()
    flags.add_argument('--resume',action='store_true')
    flags.add_argument('--verify-only',action='store_true')
    a = p.parse_args()
    try:
        engine = (a.llama_server,a.models,a.backend)
        if any(engine) and (not all(engine) or a.verify_only):
            p.error('the optional engine requires all three paths and a live run')
        if a.verify_only:
            if any(v is not None for v in (a.model,a.sizes,a.orders,a.pilot,a.illustrated,a.swap_first_two)):
                p.error('verification reads stored settings')
            rows = verify(a.folder,a.index)
        else:
            source = None
            if all(engine):
                from examples.cr01_local import local_chooser
                tag = a.model
                if a.resume:
                    with closing(readonly(a.folder/'journal.sqlite3')) as db:
                        tag = _config(db)['chat']['model']
                source = local_chooser(*engine,tag)
            rows = run(a.folder,a.index,a.model,sizes=a.sizes,orders=a.orders,
                       pilot=a.pilot,illustrated=a.illustrated,resume=a.resume,chooser=source,
                       progress=True,swap_first_two=a.swap_first_two)
        print(json.dumps(dict(trials=len(rows),**{k:sum(r[k] for r in rows)
              for k in ('chat_calls','embed_calls','credits','solved','refusal')}),indent=2))
    except (KeyError,TypeError,ValueError,OSError,sqlite3.Error) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
