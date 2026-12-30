"""Infer one output requirement, then use only the authorized typed planner."""
from dataclasses import replace
import re
from time import perf_counter

from examples.cr01_catalog import BRANCHES, eligible, execute
from examples.cr01_search import BRANCH_TITLES, GENERATION, SCHEMA, CONTEXT, overlap, terms
from examples.cr01_trial import BUDGET
from examples.cr01b_cases import Case, cases, verified
from examples.cr01b_policy import _book, contract_pick, ids
from examples.cr01b_transport import LOCAL


OUTPUTS = ('findings','counts','decision','wages','clarify')
POLICIES = ('words','model','gate')
PROMPT = """Classify the requested output for a weekly roster. Do not solve the task or judge availability.
1 individual incidents with evidence such as shift IDs or time ranges
2 counts per rule without individual incidents
3 a single decision on whether to publish the schedule
4 a monetary overtime or wage calculation
5 ask what is wanted if unclear, outside these types or multiple outputs are required
Choose what the speaker wants, ignoring outputs they explicitly exclude.
Reply with JSON {"rank":[N],"use":1} for exactly one number N from 1 to 5."""

# Each row is one roster, in OUTPUTS order. Question text alone goes to the model.
CHALLENGE = (
    ('Which duties collide? Show the offending shifts for every check.',
     'I have the shift references. Now tell me how many breaches each rule caught.',
     'Can we put this timetable on the wall as it stands? A yes or a no will do.',
     'What should accounting set aside in dollars for the hours beyond the regular week?',
     'Could you take a look at next week’s rota?'),
    ('Leave out the totals and show the exact hours of each breach by rule.',
     'Give me the size of each pile of problems, including empty piles. No shift details.',
     'Skip the list of violations. I just need the green or red light for publishing.',
     'Instead of time worked, calculate what we owe for overtime at staff rates.',
     'I need both the release verdict and a list of offending shifts.'),
    ('Break the conflicts down by rule and include both shift identifiers in each pair.',
     'One figure for each check, please. Spare me the evidence and the names.',
     'Should the entire rota go live? Respond with one word.',
     'Price the extra shifts at the contracted hourly rates.',
     'Send me the audit in the usual format.'),
    ('Do not give me a count. Tell me which shifts or hours triggered each rule.',
     'How often did each check fire across the week? Include checks that never fired.',
     'No counts, no names. Are we safe to publish the rota?',
     'Ignore the number of incidents. Convert the extra hours to pay using payroll rates.',
     'Return the totals per rule and the wage bill for overtime.'),
    ('I need the evidence for each check, down to identifiers or intervals.',
     'Rather than a list of conflicts, send one number for every rule.',
     'Condense the weekly review to one go or stop signal for release.',
     'How much money did the additional hours cost us this week?',
     'Anything I ought to know before tomorrow?'),
    ('Mark each problem by check with the shifts involved, not just a yes or no.',
     'Don’t show the findings. Tally the incidents under each rule and show zeros.',
     'A single CLEAR or BLOCKED flag for the full week is enough.',
     'Calculate overtime compensation in dollars, without listing individual incidents.',
     'Which shifts were involved and how many conflicts were there per check?'),
)


def samples():
    original = cases()
    yield from (('repeat',c) for c in original)
    targets = {'findings':((11,),),'counts':((13,),),'decision':((11,12),)}
    for i,phrases in enumerate(CHALLENGE,1):
        base = next(c for c in original if c.key==f'{i}-linked-0')
        cards = {c.id:c for c in base.child}
        menu = (11,12,13) if i%2 else (14,15,16)
        for j,(need,output) in enumerate(zip(phrases,OUTPUTS,strict=True),1):
            key = f'new-{i}-{j}'
            task = replace(base.task,key=key,need=need,family='open')
            yield 'challenge',Case(key,'complete' if i%2 else 'subset',0,task,output,
                                   tuple(cards[n] for n in menu),base.child,targets.get(output,()))


def request(sentence):
    return dict(model=LOCAL,stream=False,think=False,format=SCHEMA,
                options=dict(temperature=0,num_ctx=CONTEXT,num_predict=GENERATION,seed=20261229),
                messages=[dict(role='system',content=PROMPT),dict(role='user',content=sentence)])


def word_type(sentence):
    words = terms(sentence)
    scores = {b:overlap(words,terms(BRANCH_TITLES[b])) for b in BRANCHES}
    best = max(scores,key=scores.get)
    cue = re.search(r"\b(no|not|without|omit|instead|except|skip|avoid)\b|n['’]t\b",sentence,re.I)
    escalate = sum(score>0 for score in scores.values())!=1 or bool(cue)
    return ('wages' if best=='other' else best),escalate


def model_type(turn):
    reply = turn['opinion']
    if reply and reply['use']==1 and len(reply['rank'])==1 and 1<=reply['rank'][0]<=len(OUTPUTS):
        return OUTPUTS[reply['rank'][0]-1]
    return 'invalid'


def decide(task,first,child,policy,ask):
    """No scenario ID, reference output or score drives this choice."""
    if policy not in POLICIES:
        raise ValueError('unknown route')
    events = []
    turn = None
    if policy!='model':
        guess,uncertain = word_type(task.need)
        events.append(('parent','check',dict(guess=guess,uncertain=uncertain)))
    if policy=='model' or policy=='gate' and uncertain:
        turn = ask(request(task.need))
        guess = model_type(turn)
        events.append(('parent','chooser',turn))
    pick = None
    delegated = False
    plan = ()
    status = guess
    result = None
    if guess not in ('clarify','invalid'):
        for name,menu in [('parent',first),('child',child)]:
            if not menu or any(not eligible(task,c) for c in menu):
                raise ValueError('unauthorized or empty menu')
            delegated = name=='child'
            events.append((name,'index',dict(menu=ids(menu))))
            pick = contract_pick(task,guess,menu)
            events.append((name,'check',dict(path=ids(pick.path))))
            status = pick.status
            if pick.path:
                if len(events)+len(pick.path)>BUDGET:
                    status = 'budget'
                    break
                plan = pick.path
                result = execute(task,plan)
                for card in plan:
                    events.append(('parent','executor',dict(service=card.id)))
                break
    if len(events)>BUDGET:
        raise ValueError('over budget')
    return guess,status,delegated,pick,plan,result,events,turn


def evaluate(sample,case,policy,ask,*,account=True):
    t = perf_counter()
    guess,status,delegated,pick,plan,value,events,turn = decide(
        case.task,case.first,case.child,policy,ask)
    seconds = perf_counter()-t
    ledger = None
    if account and policy!='gate':
        ledger,pending = _book(case.key+'/'+policy,LOCAL,events,delegated,pick,True)
        if pending:
            raise ValueError('unsettled check')
    yes = bool(case.targets)
    unclear = case.output=='clarify'
    solved = bool(plan) and verified(case,plan,value)
    refused = not yes and not unclear and status=='declined'
    clarified = unclear and status=='clarify'
    score = int(solved or refused or clarified)
    row = dict(sample=sample,case=case.key,condition=case.condition,policy=policy,
               expected=case.output,guess=guess,status=status,path=ids(plan),
               recognized=int(guess==case.output),answerable=int(yes),ambiguous=int(unclear),
               absent=int(not yes and not unclear),solved=int(solved),refused=int(refused),
               clarified=int(clarified),score=score,strict=score*int(guess==case.output),
               wrong=int(bool(plan) and not solved),
               detail=int(bool(plan) and plan[-1].family=='findings' and case.output!='findings'),
               blocked=int(status=='budget'),delegated=int(delegated),chats=int(turn is not None),
               word_checks=int(policy!='model'),lookups=int(pick is not None)+int(delegated),
               components=len(plan),credits=len(events))
    for field in ('prompt','generated','cached','stop','seconds'):
        row[field] = turn[field] if turn else None
    # The runner fetches the one required receipt before evaluating Model.
    row['local_seconds'] = seconds if policy!='gate' else None
    return row,ledger
