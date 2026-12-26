"""Paired synthetic release decisions, with two information conditions per roster."""
from random import Random
from string import ascii_uppercase

from examples.overnight_score import expected
from open_roundtable.schedule_expert import check


SEATS = 'ABCDE'
ACTIONS = ('release', 'revise')
PATTERNS = ('anchor', 'join', 'crowded')


def _findings(shifts):
    hourly = expected(shifts)
    if hourly != check(shifts):
        raise ValueError('hourly and interval checks disagree')
    return {rule for rule, violations in hourly.items() if violations}


def score(shifts):
    return 'revise' if _findings(shifts) else 'release'


def visible(case, seat, *, pool=False):
    updates = case['updates']
    additional = list(updates.values()) if pool or case['view'] == 'shared' else [updates[seat]]
    return sorted(case['common'] + additional)


def _roster(pair, unsafe, block=0):
    """Move or extend one shift by one hour. Keep identities and report owners paired."""
    rng = Random(1401 + pair + 10000*block)
    offset = rng.randrange(1,24) if block else 0
    tier, index = divmod(pair, 4)
    rule = 'PVRL'[index]
    start = (22, 45, 69)[tier] + index
    stop = start + 4
    other = stop + (8 if rule == 'R' else 0) - int(unsafe and rule != 'L')
    finish = other + 4 + int(unsafe and rule == 'L')
    left = ('j', 'u', start, stop)
    right = ('k' if rule == 'V' else 'j', 'u' if rule == 'V' else 'v', other, finish)
    common = [('m','x',21,26), ('m','y',34,37), ('n','x',26,31)]
    updates = [right, ('o','z',14,19), ('p','t',20,24), ('q','w',48,52)]
    if tier == 0:
        common.append(left)
        updates.append(('n','z',41,44))
    else:
        updates.append(left)
    if tier == 2:
        common.extend([('q','x',52,56), ('o','y',27,32), ('r','w',52,56),
                       ('s','t',63,66), ('s','z',66,71), ('p','x',64,69),
                       ('j','z',97,99), ('k','u',99,103)])
    # Shuffle shift IDs, workers, rooms and the owners of the five additions.
    ids = rng.sample(ascii_uppercase, len(common) + len(updates))
    workers = dict(zip('jkmnopqrs', rng.sample('abcdefghijklm', 9)))
    rooms = dict(zip('tuvwxyz', rng.sample('rstuvwxyz', 7)))

    def label(row):
        worker, room, begin, end = row
        return f'{ids.pop()}{workers[worker]}{rooms[room]}:{begin+offset}-{end+offset}'

    rng.shuffle(updates)
    public = [label(row) for row in common]
    extra = {name: label(row) for name, row in zip(SEATS, updates, strict=True)}
    shifts = public + list(extra.values())
    if _findings(shifts) != ({rule} if unsafe else set()):
        raise ValueError('case missed its intended rule boundary')
    return dict(pattern=PATTERNS[tier], rule=rule, common=public, updates=extra,
                answer=score(shifts))


def issues():
    rosters = [_roster(i, unsafe) for i in range(12) for unsafe in (False, True)]
    Random(1413).shuffle(rosters)
    return [dict(item, roster=index, view=view, case=f'{index:02}-{view}')
            for index, item in enumerate(rosters, 1) for view in ('shared', 'distributed')]


def boundary(row):
    return ((row['roster']-1)//24, row['view'], row['pattern'], row['rule'])


def follow_up_issues(triggers=None):
    """New shared inputs. Retain both sides whenever either side was selected."""
    result = []
    for block in range(1,5):
        rosters = [_roster(i, unsafe, block) for i in range(12) for unsafe in (False, True)]
        Random(1413+10000*block).shuffle(rosters)
        for number, item in enumerate(rosters,1+24*block):
            result.append(dict(item,roster=number,view='shared',case=f'{number:02}-shared'))
    if triggers is None:
        return result
    lookup = {row['case']:boundary(row) for row in result}
    if set(triggers)-lookup.keys():
        raise ValueError('unknown screen case')
    selected = {lookup[key] for key in triggers}
    return [row for row in result if boundary(row) in selected]
