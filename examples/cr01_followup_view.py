"""Compare matched local CR-01B and CR-01C exports or build a bilingual HTML explorer."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from examples import cr01b_report, cr01c_report
from examples.cr01c_intent import samples


HERE = Path(__file__).resolve().parent
MEASURED = ('automatic','selective','contract','words','model')


def _read(prefix,module):
    meta = json.loads((HERE/(prefix+'_usage.json')).read_text(encoding='utf8'))
    path = HERE/(prefix+'_local.csv')
    if prefix=='cr01b':
        meta = meta['local']['main']
    if sha256(path.read_text(encoding='utf8').encode()).hexdigest()!=meta['metrics_sha256_lf']:
        raise ValueError('measurement checksum mismatch')
    return module.read_rows(path),meta


def pack(b,c):
    """Use only public sentences, service IDs, decisions, measured counts and projections."""
    records = {}
    for sample,case in samples():
        records[case.key] = dict(key=case.key,sample=sample,need=case.task.need,
            condition=case.condition,order=case.order,scope=case.task.rules,expected=case.output,
            target='|'.join(str(x) for x in case.targets[0]) if case.targets else '',
            kind='delivery' if case.targets else 'question' if case.output=='clarify' else 'refusal',
            choices={})
    for row in [*b,*cr01b_report.shadows(b),*c]:
        item = records[row['case']]
        intent = 'sample' in row
        route = row['policy']
        projected = route in ('repair_only','hold_only','combined_replay','gate')
        if route in item['choices']:
            raise ValueError('duplicate policy')
        if intent:
            tokens = (row['prompt'] or 0)+(row['generated'] or 0)
            latency = (row['seconds'] or 0)+(row['local_seconds'] or 0)
        else:
            tokens = sum(row[s+'_'+k] or 0 for s in ('parent','child') for k in ('prompt','generated'))
            latency = sum(row[k] or 0 for k in ('parent_seconds','child_seconds','search_seconds','execution_seconds'))
        item['choices'][route] = dict(score=row['score'],wrong=row['wrong'],handoff=row['delegated'],
            wrong_execution=int(bool(row['components']) and not row['score']),
            calls=row['chats'],credits=row['credits'],tokens=tokens,seconds=None if projected else latency,
            guess=row.get('guess',row.get('first_status')),status=row['status'],
            plan=row['path'] if intent else row['last_path'],intent=row.get('recognized'),
            fixed=row.get('repaired',0),blocked=row.get('blocked',0),detail=row.get('detail',0))
    return list(records.values())


def load():
    b,bmeta = _read('cr01b',cr01b_report)
    c,cmeta = _read('cr01c',cr01c_report)
    if not bmeta['complete'] or bmeta['engine_hash']!=cmeta['engine_hash']:
        raise ValueError('complete matching local runs required')
    return pack(b,c)


def compare(items,by='all',baseline='automatic'):
    """Use identical denominators. Count actual wrong executions separately from invalid plans."""
    shared = [item for item in items if item['sample']=='repeat']
    if len({r['key'] for r in shared})!=72 or len(shared)!=72 or baseline not in MEASURED:
        raise ValueError('expected 72 unique matched requests and a measured baseline')
    subsets = ['all'] if by=='all' else list(dict.fromkeys(r[by] for r in shared))
    for subset in subsets:
        group = [r for r in shared if by=='all' or r[by]==subset]
        for route in MEASURED:
            def records(name):
                return [r['choices'][name] for r in group]
            current = records(route)
            diff = [a['score']-b['score'] for a,b in zip(current,records(baseline),strict=True)]
            def ratio(kind):
                scores = [r['choices'][route]['score'] for r in group if r['kind']==kind]
                return f'{sum(scores)}/{len(scores)}' if scores else '-'
            totals = {k:sum(r[k] for r in current)
                      for k in ('score','wrong_execution','calls','tokens','credits','seconds')}
            yield dict(group=subset,route=route,delivered=ratio('delivery'),refused=ratio('refusal'),
                       wins=diff.count(1),losses=diff.count(-1),**totals)


def criteria(items):
    """Apply the two protocols independently, without selecting a weight for a correct answer."""
    if [item['key'] for item in items]!=[case.key for _,case in samples()]:
        raise ValueError('expected both complete samples')

    def outcomes(group,policy):
        scores = {kind:sum(r['choices'][policy]['score'] for r in group if r['kind']==kind)
                  for kind in ('delivery','refusal','question')}
        decisions = [r['choices'][policy] for r in group]
        if policy in ('gate','model'):
            scores.update(recognized=sum(r['intent'] for r in decisions),
                          strict=sum(r['intent']*r['score'] for r in decisions))
        return dict(**scores,**{k:sum(r[k] for r in decisions) for k in ('credits','calls','wrong','detail')})

    def assess(group,policy,baseline):
        a,b = (outcomes(group,name) for name in (policy,baseline))
        change = {k:a[k]-b[k] for k in a}
        failed = [k for k,v in change.items() if k not in ('credits','calls','wrong','detail') and v<0]
        if policy=='selective':
            if change['credits']>=0:
                failed.append('credits')
        else:
            failed.extend(k for k in ('credits','wrong','detail') if change[k]>0)
            if change['calls']>=0:
                failed.append('calls')
        return dict(n=len(group),delta=change,failed=failed)

    results = {}
    for policy,base,groups in (
        ('selective','automatic',{str(i):[r for r in items if r['sample']=='repeat' and r['order']==i]
                                  for i in (0,1)}),
        ('gate','model',{name:[r for r in items if r['sample']==name] for name in ('repeat','challenge')})
    ):
        checks = {k:assess(v,policy,base) for k,v in groups.items()}
        results[policy] = dict(baseline=base,projected=policy=='gate',groups=checks,
                               meets_all_conditions=all(not v['failed'] for v in checks.values()))
    return results


def render(language='en'):
    if language not in ('en','zh'):
        raise ValueError('unknown language')
    data = json.dumps(dict(language=language,items=load()),ensure_ascii=False,allow_nan=False,
                      separators=(',',':')).replace('<',r'\u003c')
    template = (HERE/'cr01_followup.html.in').read_text(encoding='utf8')
    if template.count('/*DATA*/')!=1:
        raise ValueError('unexpected template')
    return template.replace('/*DATA*/',data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path,nargs='?')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--compare',choices=MEASURED,help='print the five measured routes against this baseline')
    mode.add_argument('--criteria',action='store_true',help='apply each protocol separately')
    p.add_argument('--by',choices=('all','order','condition','scope'),default='all')
    p.add_argument('--language',choices=('en','zh'),default='en')
    a = p.parse_args()
    if (bool(a.output)==bool(a.compare or a.criteria) or a.output and a.output.suffix.lower()!='.html'
            or not a.compare and a.by!='all'):
        p.error('choose an HTML path, --criteria or --compare with a measured baseline')
    try:
        if a.criteria:
            print(json.dumps(criteria(load()),indent=2))
            return
        if a.compare:
            print(f'Wins and losses against {a.compare} on the 72 repeated requests.')
            print('| Group | Route | Delivered | Refused | Wins | Losses | Correct | Wrong execution | '
                  'Chats | Tokens | Credits | Online s |')
            print('| --- | --- |'+' ---: |'*10)
            for r in compare(load(),a.by,a.compare):
                r['seconds'] = round(r['seconds'],4)
                print('|',' | '.join(map(str,r.values())),'|')
            return
        html = render(a.language)
        a.output.parent.mkdir(exist_ok=True,parents=True)
        with a.output.open('x',encoding='utf8',newline='\n') as out:
            out.write(html)
    except (OSError,TypeError,KeyError,ValueError) as exc:
        p.error(str(exc))
    print(a.output)


if __name__=='__main__':
    main()
