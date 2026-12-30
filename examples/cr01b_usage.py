"""Read-only CR-01B transport accounting, including explicitly refused and unfinished requests."""
import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
import math
from pathlib import Path
import sqlite3

from examples.cr01_vectors import digest, readonly
from examples.cr01b_policy import evaluate
from examples.cr01b_report import stats
from examples.cr01b_run import _read_params, _validate, dispatch, parameters, schedule, verify
from examples.cr01b_transport import Stop, choice_request


def _category(status):
    if status in ('returned','reserved','http_429','http_429_1302','http_429_1305',
                  'http_429_denied','http_429_unknown','transport_error','model_mismatch'):
        return status
    return 'unresolved'


def _check_closed(db,meta,case,policy,row,ledger):
    """Validate a closed trial even when a later call has no receipt."""
    def ask(slot,request):
        return dispatch(db,case.key+'/'+policy,slot,request,None,meta['limit'])
    rebuilt,book = evaluate(case,policy,meta['model'],ask)
    for name in ('search_seconds','execution_seconds'):
        if not math.isfinite(row[name]) or row[name]<0:
            raise ValueError('invalid operation time')
        rebuilt[name] = row[name]
    if rebuilt!=row or book!=ledger:
        raise ValueError('partial batch failed replay')


def usage(root,pilot):
    path = Path(root)/('pilot' if pilot else 'main')
    finished = (path/'metrics.csv').is_file()
    if finished:
        _,verified = verify(path,pilot)
    with closing(readonly(path/'journal.sqlite3')) as db:
        db.execute('BEGIN')
        meta = _read_params(db)
        if meta!=parameters(pilot,meta['provider'],meta['engine']):
            raise ValueError('wrong cohort')
        expected = {c.key+'/'+p:(c,p) for c,p in schedule(pilot)}
        starts,ends,accepted = [],[],[]
        http = Counter()
        trials = {}
        rejected_seconds = 0.0
        orphan = 0
        for key,body,ledger,checksum in db.execute('SELECT * FROM trials'):
            if checksum!=digest([key,body,ledger]):
                raise ValueError('mismatched trial')
            trials[key] = json.loads(body)
            if not finished:
                _check_closed(db,meta,*expected[key],trials[key],ledger)
        for key,slot,q,start,status,raw,h,seconds in db.execute('SELECT * FROM attempts'):
            case,policy = expected[key]
            allowed = ('parent',) if pilot else ('parent','child')
            stage = slot.removesuffix('/second')
            if (policy=='contract' or stage not in allowed or slot!=stage and meta['provider']!='bigmodel'
                    or q!=digest(choice_request(case,stage=='child',meta['model']))):
                raise ValueError('unexpected dispatch')
            http[_category(status)] += 1
            starts.append(datetime.fromisoformat(start).timestamp())
            if seconds is not None:
                if seconds<0 or not math.isfinite(seconds):
                    raise ValueError('invalid timing')
                ends.append(starts[-1]+seconds)
            if status!='returned':
                if raw is not None:
                    raise ValueError('unexpected receipt')
                rejected_seconds += seconds or 0
                continue
            turn = json.loads(raw)
            _validate(turn)
            if h!=digest([key,slot,q,start,raw]) or turn['seconds']!=seconds:
                raise ValueError('mismatched response')
            accepted.append(turn)
            if key not in trials:
                orphan += 1
            else:
                if any(trials[key][stage+'_'+field]!=turn[field] for field in
                       ('seconds','prompt','generated','cached','stop')):
                    raise ValueError('unreconciled usage')
    rows = list(trials.values())
    if (sum(r['chats'] for r in rows)+orphan!=len(accepted)
            or sum(http.values())>(7 if pilot and meta['provider']=='bigmodel' else meta['limit'])):
        raise ValueError('usage imbalance')
    timed = len(ends)==len(starts)
    result = dict(stage='pilot' if pilot else 'main',model=meta['model'],complete=finished,
                  case_hash=meta['cases'],engine_hash=digest(meta['engine']),
                  inference_attempts=sum(http.values()),status=dict(http),
                  http_rejections=sum(n for k,n in http.items() if k.startswith('http_429')),
                  reservations_without_outcome=http['reserved'],
                  returned=len(accepted),unclosed_receipts=orphan,missing_usage=sum(http.values())-len(accepted),
                  input_tokens=sum(t['prompt'] for t in accepted),output_tokens=sum(t['generated'] for t in accepted),
                  cached_tokens=(sum(t['cached'] for t in accepted)
                                 if accepted and all(t['cached'] is not None for t in accepted) else None),
                  response_seconds=sum(t['seconds'] for t in accepted),
                  unreturned_seconds=rejected_seconds if timed else None,
                  first_to_last_seconds=(max(ends)-min(starts) if timed and ends else None),
                  closed_trials=len(rows),
                  closed_credits=sum(r['credits'] for r in rows),
                  listed_inference_cny=0 if meta['provider']=='bigmodel' else None,
                  account_statement_cny=None)
    if rows:
        result['closed'] = stats(rows)
    if finished:
        if len(verified)!=len(rows) or orphan:
            raise ValueError('expected all trials to close')
        result['metrics_sha256_lf'] = sha256((path/'metrics.csv').read_text(encoding='utf8').encode()).hexdigest()
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    args = p.parse_args()
    try:
        records = [usage(args.root,pilot) for pilot in (True,False)
                   if (args.root/('pilot' if pilot else 'main')/'journal.sqlite3').is_file()]
        if not records:
            raise ValueError('no journals')
        print(json.dumps(records,indent=2,allow_nan=False))
    except (ValueError,KeyError,TypeError,OSError,sqlite3.Error,Stop) as exc:
        p.error('could not reconcile journal ('+type(exc).__name__+')')


if __name__=='__main__':
    main()
