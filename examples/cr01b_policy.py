"""Bounded post-retrieval interventions. No answer key enters the routing decision."""
from contextlib import closing
from dataclasses import dataclass
from time import perf_counter

from examples.auto_consult import encoded
from examples.cr01_catalog import PROVIDERS, eligible, execute, valid_path
from examples.cr01_search import decode
from examples.cr01_trial import BUDGET, HANDOFF, _post
from examples.cr01_vectors import digest
from examples.cr01b_cases import verified
from examples.cr01b_transport import choice_request
from examples.discussion_experiment import _ledger_rows
from open_roundtable.accounting import budget_report
from open_roundtable.core import Kernel


LIVE = ('automatic','selective','contract')
SHADOW = ('repair_only','hold_only','combined_replay')


@dataclass(frozen=True)
class Pick:
    status: str
    rank: tuple
    path: tuple


def _index(cards):
    by_id = {c.id:c for c in cards}
    if len(by_id)!=len(cards):
        raise ValueError('ambiguous menu')
    return by_id


def complete(task,output,plan):
    """The executor has only these read-only adapters. Check every step's scope."""
    if (not valid_path(task,plan) or any(c.window or c.provider not in PROVIDERS for c in plan)
            or plan[-1].family!=output):
        return False
    if len(plan)==1:
        return plan[0].tag=='audit' and output in ('findings','counts')
    return output=='decision' and plan[0].tag=='audit' and plan[1].tag=='render'


def repair(task,output,cards,path,remaining):
    """Resolve only a selected consumer's named producer, inside the original menu."""
    if remaining<2 or len(path)!=1 or not path[0].source:
        return ()
    index = _index(cards)
    dependent = path[0]
    producer = index.get(dependent.source)
    if index.get(dependent.id)!=dependent or producer is None:
        return ()
    proposal = (producer,dependent)
    return proposal if complete(task,output,proposal) else ()


def contract_pick(task,output,cards):
    for c in cards:
        plan = repair(task,output,cards,(c,),2) if c.source else (c,)
        if plan and complete(task,output,plan):
            return Pick('selected',tuple(c.id for c in plan),plan)
    return Pick('declined',(),())


def model_pick(task,cards,choice):
    ranked,ids,status = decode(cards,choice)
    index = _index(cards)
    plan = tuple(index[i] for i in ids)
    if status=='selected' and not valid_path(task,plan):
        status = 'incompatible'
    return Pick(status,ranked,plan)


def intervention(task,output,cards,first,policy):
    check = (policy in ('selective','repair_only','combined_replay')
             and first.status=='incompatible' and len(first.path)==1 and bool(first.path[0].source))
    if check:
        fixed = repair(task,output,cards,first.path,BUDGET-HANDOFF-3)
        if fixed:
            return Pick('selected',first.rank,fixed),True,False
    decline = first.status=='declined' and policy in ('selective','hold_only','combined_replay')
    delegate = first.status!='selected' and not decline and policy!='pilot'
    return first,check,delegate


def ids(cards):
    return '|'.join(str(c.id) for c in cards)


def _book(key,model,events,delegated,final,contract):
    """Replay the bounded operation list into the SQLite kernel and reconcile both topics."""
    with closing(Kernel(':memory:')) as k:
        parent = k.create(key,credits=BUDGET)
        child = k.delegate(parent,'specialist','Wider menu',HANDOFF)
        for topic in (parent,child):
            k.join(topic,'index',kind='expert')
            k.join(topic,'chooser',kind='model',source=model)
            k.join(topic,'check',kind='expert')
        k.join(parent,'executor',kind='expert')
        k.start(parent)
        if delegated:
            k.start(child)
        for part,seat,body in events:
            _post(k,child if part=='child' else parent,seat,body)
        if delegated and final.status in ('selected','declined'):
            version = k.propose(child,encoded(dict(status=final.status,path=ids(final.path))),previous_version=0)
            k.vote(child,'index',True,version=version)
            k.vote(child,'check' if contract else 'chooser',True,version=version)
            if k.settle(child)!=HANDOFF:
                raise ValueError('wrong child transfer')
        book = budget_report(k.db,parent)
        if (book['work_credits']!=len(events) or book['work_messages']!=len(events)
                or book['accounted_credits']!=BUDGET or len(events)>BUDGET):
            raise ValueError('ledger mismatch')
        return encoded(_ledger_rows(k.db)),book['unsettled_work_credits']


def evaluate(case,policy,model,ask,*,account=True):
    if policy not in (*LIVE,*SHADOW,'pilot') or (policy=='pilot')!=bool(not case.child):
        raise ValueError('invalid policy or stage')
    events = []
    turns = {}
    seconds = 0.0
    contract = policy=='contract'

    def choose(slot,cards):
        nonlocal seconds
        start = perf_counter()
        if not cards or any(not eligible(case.task,c) for c in cards):
            raise ValueError('empty or unauthorized menu')
        _index(cards)
        events.append((slot,'index',dict(menu=ids(cards))))
        if contract:
            pick = contract_pick(case.task,case.output,cards)
            events.append((slot,'check',dict(path=ids(pick.path))))
        else:
            request = choice_request(case,slot=='child',model)
            seconds += perf_counter()-start
            turn = turns[slot] = ask(slot,request)
            start = perf_counter()
            events.append((slot,'chooser',turn))
            pick = model_pick(case.task,cards,turn['opinion'])
        seconds += perf_counter()-start
        return pick

    first = choose('parent',case.first)
    start = perf_counter()
    final,checked,handed = intervention(case.task,case.output,case.first,first,policy)
    repaired = checked and final.status=='selected'
    if checked:
        events.append(('parent','check',dict(repaired=repaired,path=ids(final.path))))
    seconds += perf_counter()-start
    if handed:
        final = choose('child',case.child)
    cards = case.child if handed else case.first
    result = None
    steps = 0
    elapsed = 0.0
    if final.status=='selected':
        start = perf_counter()
        if (not valid_path(case.task,final.path) or any(c not in cards for c in final.path)
                or len(events)+len(final.path)>BUDGET):
            raise ValueError('invalid execution')
        result = execute(case.task,final.path)
        elapsed = perf_counter()-start
        steps = len(final.path)
        for c in final.path:
            events.append(('parent','executor',dict(service=c.id,output=digest(result))))
    if len(events)>BUDGET or len(turns)>2 or steps>2:
        raise ValueError('over budget')

    # Scores are generated after the final decision and actual execution.
    yes = bool(case.targets)
    solved = final.status=='selected' and verified(case,final.path,result)
    refusal = not yes and final.status=='declined'
    wrong = final.status in ('bad_index','incompatible') or (final.status=='selected' and not solved)
    ledger = None
    pending = HANDOFF if handed and final.status not in ('selected','declined') else 0
    if account:
        ledger,unsettled = _book(case.key+'/'+policy,model,events,handed,final,contract)
        if unsettled!=pending:
            raise ValueError('unsettled cost mismatch')
    row = dict(case=case.key,condition=case.condition,order=case.order,scope=case.task.rules,
               policy=policy,model=model,answerable=int(yes),first_status=first.status,
               first_rank='|'.join(map(str,first.rank)),first_path=ids(first.path),
               checked=int(checked),repaired=int(repaired),delegated=int(handed),
               last_rank='|'.join(map(str,final.rank)),last_path=ids(final.path),status=final.status,
               solved=int(solved),refusal=int(refusal),wrong=int(wrong),score=int(solved or refusal),
               lost_refusal=int(not yes and first.status=='declined' and not refusal),
               recovered=int(handed and solved),lookups=1+int(handed),checks=sum(e[1]=='check' for e in events),
               components=steps,chats=len(turns),credits=len(events),unsettled=pending)
    for slot in ('parent','child'):
        data = turns.get(slot)
        for field in ('prompt','generated','cached','stop','seconds'):
            row[slot+'_'+field] = data[field] if data else None
    row.update(search_seconds=seconds,execution_seconds=elapsed)
    return row,ledger
