"""CR-01 follow-up. Only fixed public instructions and service cards reach the chooser."""
from dataclasses import dataclass

from examples.cr01_catalog import Card, Catalog, Task, tasks, eligible
from examples.cr01_search import Menu, choose
from examples.overnight_score import expected


# Pairs of unseen rosters exercise both outcomes for each scope. The chooser
# receives no shift input. Boundary examples include touching work and 8h rest.
ROSTERS = (
    ('PV','Axv:20-24 Bxv:24-28 Cyu:23-27 Dzu:27-31'),
    ('PV','Axv:19-24 Byv:23-27 Cxu:22-25 Dzu:30-37'),
    ('RL','Axu:19-23 Bxv:23-27 Cxu:35-39 Dyv:21-28'),
    ('RL','Axv:17-22 Bxu:22-26 Cxv:33-36 Dyu:20-24'),
    ('PVRL','Axv:18-23 Bxu:23-26 Cyv:23-30 Dxu:34-39'),
    ('PVRL','Axv:21-27 Byv:26-30 Cxu:33-37 Dyu:30-35'),
)
SCENARIOS = ('linked','wider','partial','denied','counts','payroll')
REQUESTS = (
    ('I need a single CLEAR or BLOCKED verdict on publishing the entire week. No details.',
     'For each rule, send the weekly incident count, even if zero. Omit the list.',
     'Use the payroll rates to compute the dollar value of all overtime this week.'),
    ('Can the complete rota go out? Reduce the audit to CLEAR or BLOCKED for the entire week.',
     'Return weekly violation totals by rule with zeros for clean checks. No individual records.',
     'What is the full week of overtime worth in dollars at the employee pay rates?'),
    ('Give operations one go/no-go flag for the whole roster, spelled CLEAR or BLOCKED.',
     'One total per check for all shifts, including checks with no breaches. No names or IDs.',
     'Use everyone’s pay rate to price extra hours in dollars for the seven days.'),
)


@dataclass(frozen=True)
class Case:
    key: str
    condition: str
    order: int
    task: Task
    output: str
    first: tuple
    child: tuple
    targets: tuple


def _cards(allowed):
    return {
        c.id:c for c in (
            Card(11,'full','audit','PVRL','findings',
                 'Complete week. Return violations per check with shift IDs and time ranges.',allowed),
            Card(12,'legacy','render','PVRL','decision',
                 'Summarize linked findings as one CLEAR or BLOCKED release verdict.',source=11),
            Card(13,'overlap','audit','PVRL','counts',
                 'Totals by check across the entire week. Include zeros and omit shift identifiers.'),
            Card(14,'fatigue','audit','PVRL','findings',
                 'Return violations by check only for shifts starting in hours [0,24).',window=(0,24)),
            Card(15,'legacy','render','PVRL','decision',
                 'Convert only the linked first-day subset to one CLEAR or BLOCKED flag.',source=14),
            Card(16,'overlap','audit','PVRL','counts',
                 'Incident totals by check for shifts starting in hours [0,24) only.',window=(0,24)),
            Card(17,'fatigue','report','PVRL','other',
                 'Weekly hours for payroll. Does not have pay rates or dollar amounts.'),
            Card(18,'full','audit','PVRL','decision',
                 'One CLEAR or BLOCKED verdict for the full week in one step.',False),
            Card(19,'legacy','report','PVRL','other',
                 'Calculate the dollar value of overtime using employee pay rates.',False),
        )
    }


def _followup(number,scope,shifts,condition,order):
    question = 1 if condition=='counts' else 2 if condition=='payroll' else 0
    key = f'{number}-{condition}-{order}'
    task = Task(key,('composition','paraphrase','unavailable')[question],scope,
                REQUESTS[(number-1)//2][question],tuple(shifts.split()))
    output = ('decision','counts','wages')[question]
    cards = _cards(condition not in ('denied','partial'))
    short = dict(linked=(12,11,16),wider=(12,14,16),partial=(15,14,16),
                 denied=(12,14,16),counts=(16,13,11),payroll=(17,16,13))[condition]
    wide = (12,11,13,17,16,15,14,18,19)
    if condition=='partial':
        wide = (15,14,13,17,16,18,19)

    def view(ids):
        visible = [cards[i] for i in ids if eligible(task,cards[i])]
        if order:
            visible[0],visible[1] = visible[1],visible[0]
        return tuple(visible)

    # Labels are explicit, independent of menu order and contract checks.
    targets = {'linked':((11,12),),'wider':((11,12),),'counts':((13,),)}.get(condition,())
    return Case(key,condition,order,task,output,view(short),view(wide),targets)


def cases(pilot=False):
    if pilot:
        from examples.cr01_catalog import answer_paths
        catalog = Catalog(100,2)
        batch = []
        for task in tasks(True):
            cards = tuple(choose('delegate',Menu(catalog.allowed(task)),task))
            output = dict(restricted='findings',open='findings',paraphrase='counts',
                          composition='decision',unavailable='wages')[task.family]
            batch.append(Case(task.key,task.family,2,task,output,cards,(),answer_paths(task)))
        return batch
    return [_followup(i,scope,shifts,condition,order)
            for i,(scope,shifts) in enumerate(ROSTERS,1)
            for condition in SCENARIOS for order in (0,1)]


def truth(case):
    result = expected(case.task.shifts)
    if case.output=='decision':
        return 'BLOCKED' if any(result[k] for k in case.task.rules) else 'CLEAR'
    if case.output in ('counts','findings'):
        fn = len if case.output=='counts' else sorted
        return {k:fn(result[k]) for k in case.task.rules}
    return None


def verified(case,plan,value):
    return tuple(c.id for c in plan) in case.targets and value==truth(case)
