"""Run a fixed, funded CR-01 service request. Score only after routing ends."""
from contextlib import closing
from dataclasses import dataclass
from time import perf_counter

from examples.auto_consult import encoded
from examples.cr01_catalog import answer_paths, correct, execute, valid_path
from examples.cr01_search import DENSE, choose, build_request, decode, display_order
from examples.cr01_vectors import digest, vector_request
from examples.discussion_experiment import _ledger_rows
from open_roundtable.accounting import budget_report
from open_roundtable.core import Kernel


BUDGET = 7
HANDOFF = 2


@dataclass(frozen=True)
class Decision:
    menu: tuple
    rank: tuple
    path: tuple
    status: str
    nbytes: int


def _post(kernel, topic, seat, body):
    if not kernel.post(topic,seat,encoded(body)):
        raise ValueError('work charge exceeds budget')


def _fund(kernel, key, config):
    parent = kernel.create(key,credits=BUDGET)
    kernel.join(parent,'index',kind='expert')
    kernel.join(parent,'vector',kind='model',source=config['index']['profile']['model'])
    kernel.join(parent,'chooser',kind='model',source=config['chat']['model'])
    kernel.join(parent,'executor',kind='expert')
    child = kernel.delegate(parent,'specialist','Specialist search',HANDOFF)
    kernel.join(child,'index',kind='expert')
    kernel.join(child,'chooser',kind='model',source=config['chat']['model'])
    kernel.start(parent)
    return parent,child


def _lookup(k, topic, task, method, menu, query, vectors, profile, seed, ask):
    start = perf_counter()
    cards = choose(method,menu,task,vectors,query)
    if profile.get('swap_first_two'):
        cards = display_order(cards,method,task,True)
    direct = method=='rules' and task.family=='restricted'
    if cards and not direct:
        request,nbytes = build_request(task,cards,profile,seed=seed)
    else:
        request,nbytes = None,0
    elapsed = perf_counter()-start
    ids = tuple(c.id for c in cards)
    _post(k,topic,'index',dict(method=method,cards=len(ids),menu=digest(ids),message_bytes=nbytes))
    if not cards:
        return Decision((),(),(),'empty',0),elapsed
    if direct:
        choice = dict(rank=list(range(1,len(cards)+1)),use=1)
    elif request is None:
        return Decision((),(),(),'over_limit',nbytes),elapsed
    else:
        turn = ask('child' if method=='delegate' else 'parent',request)
        _post(k,topic,'chooser',turn)
        choice = turn['opinion']
    start = perf_counter()
    rank,path,status = decode(cards,choice)
    if status=='selected':
        mapping = {c.id:c for c in cards}
        if not valid_path(task,[mapping[i] for i in path]):
            status = 'incompatible'
    elapsed += perf_counter()-start
    return Decision(ids,rank,path,status,nbytes),elapsed


def _settle(kernel, child, decision):
    # The child can ratify a recommendation or an explicit refusal. No claim
    # about schedule correctness is available until the parent runs the tools.
    if decision.status not in ('selected','declined'):
        return
    version = kernel.propose(child,encoded(dict(status=decision.status,plan=decision.path)),previous_version=0)
    kernel.vote(child,'chooser',True,version=version)
    kernel.vote(child,'index',True,version=version)
    if kernel.settle(child)!=HANDOFF:
        raise ValueError('incorrect transfer')


def _ids(values):
    return '|'.join(map(str,values))


def _bad(decision, paths):
    return int(decision.status in ('incompatible','bad_index') or
               decision.status=='selected' and decision.path not in paths)


def score(task,first,last,output):
    """No references to gold labels are permitted before this function."""
    paths = answer_paths(task)
    useful = set().union(*paths)
    def cover(ids):
        return int(any(set(path)<=set(ids) for path in paths))
    def recall(ids):
        return len(useful.intersection(ids))/len(useful) if useful else None
    solved = int(last.status=='selected' and correct(task,last.path,output))
    refusal = int(not paths and last.status=='declined')
    return dict(answerable=int(bool(paths)), gold=len(useful),
                first_menu=_ids(first.menu), first_bytes=first.nbytes,
                first_rank=_ids(first.rank), first_path=_ids(first.path), first_status=first.status,
                menu_hit=cover(first.menu), retrieved_recall3=recall(first.menu[:3]),
                recall3=recall(first.rank), hit3=cover(first.rank),
                first_wrong=_bad(first,paths), first_solved=solved*int(first is last),
                first_refusal=int(not paths and first.status=='declined'),
                final_menu=_ids(last.menu), final_rank=_ids(last.rank), final_path=_ids(last.path),
                status=last.status, wrong=_bad(last,paths), solved=solved, refusal=refusal,
                score=solved+refusal)


def trial(key, task, route, menu, vectors, config, seed, dispatch):
    """The study measures a service receipt, never a change in parent voting power."""
    receipts = {}
    def ask(slot, request):
        if slot in receipts or slot not in ('vector','parent','child'):
            raise ValueError('model slot already spent')
        result = dispatch(slot,request)
        receipts[slot] = result
        return result

    with closing(Kernel(':memory:')) as k:
        parent,child = _fund(k,key,config)
        profile = dict(config['chat'],illustrated=config.get('illustrated',False),
                       swap_first_two=config.get('swap_first_two',False))
        query = None
        if route in DENSE:
            vector = ask('vector',vector_request(config['index']['profile']['model'],[task.need]))
            query = vector['vector']
            _post(k,parent,'vector',{name:v for name,v in vector.items() if name!='vector'})
        first = None
        search = 0.0
        if route!='delegate':
            first,search = _lookup(k,parent,task,route,menu,query,vectors,profile,seed,ask)
        handoff = first is None or first.status!='selected'
        child_search = 0.0
        if handoff:
            k.start(child)
            last,child_search = _lookup(k,child,task,'delegate',menu,None,None,profile,seed,ask)
            search += child_search
            _settle(k,child,last)
        else:
            last = first
        execution = 0.0
        output = None
        steps = 0
        if last.status=='selected':
            start = perf_counter()
            selected = [menu.by_id[i] for i in last.path]
            output = execute(task,selected)
            execution = perf_counter()-start
            for member in last.path:
                _post(k,parent,'executor',dict(service=member,plan=last.path,result=digest(output)))
                steps += 1
        account = budget_report(k.db,parent)
        ledger = encoded(_ledger_rows(k.db))
    chats = [r for label,r in receipts.items() if label!='vector']
    lookups = 1 + int(handoff and route!='delegate')
    charges = lookups+steps+len(receipts)
    if (account['work_credits']!=charges or account['work_messages']!=charges
            or account['accounted_credits']!=BUDGET or charges>BUDGET):
        raise ValueError('inconsistent trial budget')
    first = first or last
    child_receipt = receipts.get('child',{})
    metrics = dict(pool=len(menu.cards),**score(task,first,last,output),
                   delegated=int(handoff),lookups=lookups,components=steps,
                   credits=charges,unsettled=account['unsettled_work_credits'],
                   chat_calls=len(chats),embed_calls=int(query is not None),
                   child_input=child_receipt.get('prompt',0),
                   child_output=child_receipt.get('generated',0),
                   child_seconds=child_receipt.get('seconds',0.0),
                   child_bytes=last.nbytes if handoff else 0,
                   input_tokens=sum(r['prompt'] for r in chats),
                   output_tokens=sum(r['generated'] for r in chats),
                   cached_tokens=(sum(r['cached'] for r in chats) if all(r['cached'] is not None for r in chats) else None),
                   embed_tokens=receipts.get('vector',{}).get('prompt',0),
                   truncated=sum(r['stop']=='length' for r in chats),
                   chat_seconds=sum((r['seconds'] for r in chats),0.0),
                   embed_seconds=receipts.get('vector',{}).get('seconds',0.0))
    return metrics,ledger,dict(search_seconds=search,child_search_seconds=child_search,
                               execution_seconds=execution)
