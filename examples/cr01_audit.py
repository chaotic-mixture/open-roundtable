"""Check the public CR-01 row set without model transcripts or local embeddings."""
from collections import defaultdict
from itertools import product
import math

from examples.cr01_catalog import Catalog, ORDERS, SIZES, answer_paths, correct, execute, tasks, valid_path
from examples.cr01_search import (CONTEXT, DENSE, GENERATION, MESSAGE_BYTES, ROUTES,
                                   Menu, build_request, choose, display_order, expand)
from examples.cr01_trial import BUDGET, Decision, score
from examples.cr01_vectors import WINDOW


def _require(test,reason):
    if not test:
        raise ValueError('CR-01 export mismatch: '+reason)


def _ids(text):
    ids = tuple(int(i) for i in text.split('|')) if text else ()
    _require(len(set(ids))==len(ids) and all(i>0 for i in ids),'invalid candidate identifiers')
    return ids


def _decision(r,first):
    prefix = 'first_' if first else 'final_'
    menu,rank,path = (_ids(r[prefix+key]) for key in ('menu','rank','path'))
    status = r['first_status' if first else 'status']
    size = r['first_bytes' if first or not r['delegated'] else 'child_bytes']
    _require(status in ('empty','over_limit','bad_index','invalid','selected','incompatible','declined'),
             'unknown outcome')
    _require(len(menu)<=r['pool']<=r['size'] and all(i<=r['size'] for i in menu),'menu size')
    _require(set(rank)<=set(menu) and len(rank)<=3 and len(path)<=2 and rank[:len(path)]==path,
             'rank and path')
    _require(bool(path)==(status in ('selected','incompatible')),'execution status')
    _require(not rank or status in ('selected','incompatible','declined'),'rank on invalid response')
    _require(bool(menu)==(status not in ('empty','over_limit')),'empty or blocked menu')
    _require((size>MESSAGE_BYTES)==(status=='over_limit'),'byte limit')
    return Decision(menu,rank,path,status,size)


def _charges(r,first,last):
    vector = r['route'] in DENSE
    immediate = r['route']=='delegate'
    handoff = immediate or first.status!='selected'
    direct = r['route']=='rules' and r['family']=='restricted'
    parent_chat = not immediate and bool(first.menu) and not direct
    child_chat = handoff and bool(last.menu)
    calls = int(parent_chat)+int(child_chat)
    _require(r['delegated']==int(handoff) and r['lookups']==1+int(handoff and not immediate),
             'handoff and lookups')
    _require(r['chat_calls']==calls and r['embed_calls']==int(vector),'model calls')
    steps = len(last.path) if last.status=='selected' else 0
    _require(r['components']==steps and (steps or r['execution_seconds']==0),'tool charges')
    _require(r['credits']==calls+int(vector)+r['lookups']+steps<=BUDGET,'credits')
    settled = last.status in ('selected','declined')
    pending = (1+int(child_chat)) if handoff and not settled else 0
    _require(r['unsettled']==pending,'outstanding work')
    _require((0<r['embed_tokens']<=WINDOW) if vector else r['embed_tokens']==r['embed_seconds']==0,
             'embedding usage')
    _require(0<=r['child_search_seconds']<=r['search_seconds'] and
             (handoff or not r['child_search_seconds']),'child lookup time')
    _require(r['truncated']<=calls and
             (r['cached_tokens'] is None or r['cached_tokens']<=r['input_tokens']),'usage limits')
    _require(bool(first.nbytes)==(first.status!='empty' and not direct),'first bytes')
    _require(bool(r['child_bytes'])==bool(child_chat),'child bytes')
    ti,to,ts = r['input_tokens'],r['output_tokens'],r['chat_seconds']
    ci,co,cs = r['child_input'],r['child_output'],r['child_seconds']
    for active,p,g,s in [(parent_chat,ti-ci,to-co,ts-cs),(child_chat,ci,co,cs)]:
        _require((p>0 and 0<=g<=GENERATION and p+g<=CONTEXT and s>=0) if active
                 else p==g==s==0,'chat usage')


def _cases(rows):
    return {t.key:t for t in tasks(rows[0]['case'].startswith('pilot-'))}


def check_rows(rows):
    """Check the Cartesian product, plan membership, accounting and every score."""
    _require(bool(rows),'no trials')
    cases = _cases(rows)
    sizes,orders = {r['size'] for r in rows},{r['order'] for r in rows}
    _require(sizes<=set(SIZES) and orders<=set(ORDERS),'axes')
    expected = set(product(sizes,orders,cases,ROUTES))
    core = {c.id:c for c in Catalog(100,0).cards}
    for r in rows:
        key = r['size'],r['order'],r['case'],r['route']
        _require(key in expected,'unknown or duplicate trial')
        expected.remove(key)
        task = cases[r['case']]
        _require((task.family,task.rules)==(r['family'],r['rules']),'task identity')
        _require(all(v>=0 and math.isfinite(v) for v in r.values() if isinstance(v,(float,int))),
                 'negative or nonfinite value')
        first,last = _decision(r,True),_decision(r,False)
        _charges(r,first,last)
        if r['route']=='delegate' or not r['delegated']:
            _require(first==last,'unexplained second decision')
            last = first
        if r['delegated']:
            _require(len(last.menu)<=12 and last.status not in ('empty','over_limit'),'child menu')
        if r['route'] not in ('full','delegate'):
            _require(len(first.menu)<=3,'local shortlist size')
        if r['route']=='full' and first.menu:
            _require(len(first.menu)==r['pool'],'cut full listing')
        output = None
        if last.path in answer_paths(task):
            _require(last.status=='selected','valid plan blocked')
            output = execute(task,[core[i] for i in last.path])
        scored = score(task,first,last,output)
        _require(all(r[k]==v for k,v in scored.items()),'score')
    _require(not expected,'missing trial')


def _verify_cards(task,d,method,menu,profile):
    if method in DENSE:
        cards = [menu.by_id[i] for i in d.menu if i in menu.by_id]
        _require(len(cards)==len(d.menu)==min(3,len(menu.cards)),'unauthorized vector result')
    else:
        cards = display_order(choose(method,menu,task),method,task,profile['swap_first_two'])
    direct = method=='rules' and task.family=='restricted'
    n = 0 if not cards or direct else build_request(task,cards,profile,seed=0)[1]
    ids = () if n>MESSAGE_BYTES else tuple(c.id for c in cards)
    _require(d.menu==ids and n==d.nbytes,'wrong menu or byte count')
    if direct:
        _require(d.rank==ids and d.path==ids[:1],'rule bypass')
    if d.path:
        path = [menu.by_id[i] for i in d.path]
        _require(valid_path(task,path)==(d.status=='selected'),'interface status')
        if d.status=='selected':
            return execute(task,path)


def replay_cards(rows,*,illustrated,swap_first_two=False):
    """Regenerate permitted pools. Vector scores themselves require the private index."""
    check_rows(rows)
    cases = _cases(rows)
    grouped = defaultdict(dict)
    for r in rows:
        grouped[r['size'],r['order']][r['case'],r['route']] = r
    profile = dict(context=CONTEXT,model='offline',capabilities=[],controls=[],
                   illustrated=illustrated,swap_first_two=swap_first_two)
    linked = defaultdict(int)
    for (size,order),records in grouped.items():
        catalog = Catalog(size,order)
        pools = {}
        for case,task in cases.items():
            scope = task.rules,task.family=='restricted'
            if scope not in pools:
                pools[scope] = Menu(catalog.allowed(task))
            menu = pools[scope]
            for route in ROUTES:
                r = records[case,route]
                _require(len(menu.cards)==r['pool'],'pool size')
                first = _decision(r,True)
                output = _verify_cards(task,first,route,menu,profile)
                if route=='relations':
                    raw = _ids(records[case,'semantic']['first_menu'])
                    seeds = display_order([menu.by_id[i] for i in raw],'semantic',task,swap_first_two)
                    neighbors = display_order(expand(menu,seeds,3),route,task,swap_first_two)
                    _require(tuple(c.id for c in neighbors)==first.menu,'typed expansion')
                last = first
                if r['delegated'] and route!='delegate':
                    last = _decision(r,False)
                    output = _verify_cards(task,last,'delegate',menu,profile)
                _require(r['solved']==int(last.status=='selected' and correct(task,last.path,output)),
                         'tool output')
                if first.status=='incompatible' and len(first.path)==1:
                    dest = menu.by_id[first.path[0]]
                    if dest.source and dest.source in first.menu:
                        plan = (dest.source,dest.id)
                        output = execute(task,[menu.by_id[i] for i in plan])
                        linked[route,'eligible'] += 1
                        linked[route,'correct'] += int(correct(task,plan,output))
                        linked[route,'additional'] += int(correct(task,plan,output) and not r['solved'])
    return {route:{k:linked[route,k] for k in ('eligible','correct','additional')} for route in ROUTES}
