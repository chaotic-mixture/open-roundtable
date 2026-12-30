"""Build or verify a local, reusable MiniLM index for the synthetic CR-01 catalog."""
import argparse
from array import array
from contextlib import closing
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
from time import perf_counter

from examples.auto_consult import api, encoded
from examples.cr01_catalog import Catalog, SIZES, SCOPES
from open_roundtable.run_journal import single_writer


BATCH = 32
EMBED = 'all-minilm:22m'
WINDOW = 256


def digest(value):
    return sha256(encoded(value).encode()).hexdigest()


def embedding_profile(call, tag):
    if not tag or tag.lower().endswith((':cloud','-cloud')):
        raise ValueError('choose a local embedding model')
    matches = [row for row in call('/api/tags')['models'] if row.get('name') == tag]
    if len(matches) != 1:
        raise ValueError('missing installed embedding tag')
    item = matches[0]
    show = call('/api/show', {'model':tag})
    info = show['model_info']
    arch = info['general.architecture']
    dims = info[arch+'.embedding_length']
    context = info[arch+'.context_length']
    if (any(row.get(k) for row in (item,show) for k in ('remote_model','remote_host'))
            or 'embedding' not in show.get('capabilities',[])
            or not re.fullmatch('[0-9a-f]{64}',item.get('digest',''))
            or type(dims) is not int or dims<=0 or type(context) is not int or context<WINDOW):
        raise ValueError('expected a local embedding profile')
    return dict(model=tag,digest=item['digest'],dimensions=dims,context=context,
                version=call('/api/version')['version'])


def vector_request(tag, texts):
    return dict(model=tag, input=texts, truncate=False, options=dict(num_ctx=WINDOW))


def normalized(values):
    if not values or any(type(v) not in (int,float) or not math.isfinite(v) for v in values):
        raise ValueError('non-finite embedding')
    norm = math.sqrt(sum(v*v for v in values))
    if not math.isfinite(norm) or norm==0:
        raise ValueError('invalid embedding length')
    return array('f',(v/norm for v in values))


def vectors_from(request, reply, dims):
    rows = reply.get('embeddings')
    count = reply.get('prompt_eval_count')
    if (reply.get('model')!=request['model'] or type(count) is not int
            or not 0<count<=len(request['input'])*WINDOW
            or not isinstance(rows,list) or len(rows)!=len(request['input'])
            or not all(isinstance(v,list) and len(v)==dims for v in rows)):
        raise ValueError('invalid embedding receipt')
    return [normalized(row) for row in rows]


def _pack(rows):
    numbers = array('f')
    for row in rows:
        numbers.extend(row)
    if sys.byteorder!='little':
        numbers.byteswap()
    return numbers.tobytes()


def _unpack(data, count, dims):
    if len(data)!=count*dims*4:
        raise ValueError('wrong vector size')
    numbers = array('f',data)
    if sys.byteorder!='little':
        numbers.byteswap()
    rows = [numbers[i:i+dims] for i in range(0,len(numbers),dims)]
    if any(not math.isclose(sum(v*v for v in row),1,abs_tol=1e-5) for row in rows):
        raise ValueError('corrupt vector length')
    return rows


def _levels(size):
    seen = set()
    for n in SIZES:
        catalog = Catalog(n,0)
        available = {card.text for rules,_ in SCOPES
                     for card in catalog._scopes[rules,False]}
        new = sorted(available - seen)
        seen.update(available)
        for i in range(0,len(new),BATCH):
            yield n, new[i:i+BATCH]
        if n==size:
            return


def readonly(path):
    if not path.is_file():
        raise ValueError(f'missing {path.name}')
    return sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)


def _walk(db, config, provider, progress):
    profile = config['profile']
    if config['version']!=1 or config['size'] not in SIZES:
        raise ValueError('unknown index parameters')
    rows = {}
    costs = {}
    checks = []
    for i,(size,texts) in enumerate(_levels(config['size'])):
        request = vector_request(profile['model'],texts)
        key = digest(request)
        record = db.execute('SELECT request, data, hash, tokens, seconds FROM batches WHERE id=?',(i,)).fetchone()
        if record is None:
            if provider is None:
                raise ValueError('missing index batch')
            with db:
                db.execute('INSERT INTO batches(id,request) VALUES (?,?)',(i,key))
            start = perf_counter()
            result = provider('/api/embed',request)
            vectors = vectors_from(request,result,profile['dimensions'])
            data = _pack(vectors)
            tokens = result['prompt_eval_count']
            seconds = perf_counter()-start
            checksum = digest([key,sha256(data).hexdigest(),tokens,seconds])
            with db:
                db.execute('UPDATE batches SET data=?,hash=?,tokens=?,seconds=? WHERE id=?',
                           (data,checksum,tokens,seconds,i))
        else:
            saved, data, checksum, tokens, seconds = record
            if data is None:
                raise ValueError('unknown index dispatch, refusing to retry')
            if (saved!=key or digest([key,sha256(data).hexdigest(),tokens,seconds])!=checksum
                    or type(tokens) is not int or not 0<tokens<=len(texts)*WINDOW
                    or not math.isfinite(seconds) or seconds<0):
                raise ValueError('index evidence mismatch')
            vectors = _unpack(data,len(texts),profile['dimensions'])
        rows.update(zip(texts,vectors,strict=True))
        checks.append(checksum)
        charge = costs.setdefault(str(size),dict(calls=0,texts=0,tokens=0,seconds=0.0))
        for k,v in dict(calls=1,texts=len(texts),tokens=tokens,seconds=seconds).items():
            charge[k] += v
        if progress and i%50==0:
            print(f'{size} registrations, {len(rows)} unique descriptions indexed',flush=True)
    if db.execute('SELECT count(*) FROM batches').fetchone()[0]!=len(checks):
        raise ValueError('unexpected embedding batches')
    return rows, dict(**config, incremental=costs, index_hash=digest([config,checks]))


def load_index(folder):
    with closing(readonly(folder/'index.sqlite3')) as db:
        if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            raise ValueError('index integrity check failed')
        config, = db.execute('SELECT config FROM settings').fetchall()
        return _walk(db,json.loads(config[0]),None,False)


def build(folder, *, size=None, model=None, resume=False, provider=api, progress=False):
    path = folder/'index.sqlite3'
    if resume:
        with closing(readonly(path)) as db:
            row, = db.execute('SELECT config FROM settings').fetchall()
            config = json.loads(row[0])
        if size is not None or model is not None:
            raise ValueError('resume uses saved settings')
        if embedding_profile(provider,config['profile']['model'])!=config['profile']:
            raise ValueError('embedding model changed')
    else:
        if size is None:
            size = SIZES[-1]
        if size not in SIZES or folder.exists():
            raise ValueError('choose a supported size and fresh index directory')
        config = dict(version=1,size=size,profile=embedding_profile(provider,model or EMBED))
        folder.mkdir(parents=True,exist_ok=False)
    with single_writer(folder), closing(sqlite3.connect(path)) as db:
        if not resume:
            with db:
                db.execute('CREATE TABLE settings(config TEXT NOT NULL)')
                db.execute('INSERT INTO settings VALUES (?)',(encoded(config),))
                db.execute('CREATE TABLE batches(id INTEGER PRIMARY KEY,request TEXT,data BLOB,hash TEXT,tokens INTEGER,seconds REAL)')
        _, report = _walk(db,config,provider,progress)
        if embedding_profile(provider,config['profile']['model'])!=config['profile']:
            raise ValueError('embedding profile changed during index build')
        return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder',type=Path)
    p.add_argument('--model')
    p.add_argument('--size',type=int,choices=SIZES)
    flags = p.add_mutually_exclusive_group()
    flags.add_argument('--resume',action='store_true')
    flags.add_argument('--verify-only',action='store_true')
    a = p.parse_args()
    try:
        if a.verify_only:
            if a.size or a.model:
                p.error('verification reads stored settings')
            _, report = load_index(a.folder)
        else:
            report = build(a.folder,size=a.size,model=a.model,resume=a.resume,progress=True)
        print(json.dumps(report,indent=2))
    except (ValueError,KeyError,TypeError,OSError,sqlite3.Error) as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
