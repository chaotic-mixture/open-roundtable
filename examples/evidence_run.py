"""Phase 3. Separate the value of source reports from that of anonymous preferences."""
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
from functools import partial
import json
import re

from examples import civic_run, transit_debate
from examples.civic_cases import (
    BUDGET, ISSUES as PREVIOUS, LIMIT, MAJORITY, SEATS, Issue, _unique, canonical, digest,
    truth as previous_key,
)

ISSUES = (
    *PREVIOUS[-2:],
    Issue('meals', 'distributed', ('School breakfast', 'Weekend meal packs'),
          'A offers breakfast at school without an application. B delivers food to approved '
          'homes on weekends. Consider stigma, reach and gaps outside school hours. All figures '
          'count distinct children per week. Priority means living in a food-insecure household.',
          ('A reaches at least 1600 priority children.', 'B reaches fewer than 1620 priority children.',
           'A reaches strictly more priority children than B.'),
          ('School register for A: 3600 children, 45% priority.',
           'Delivery register for B: 2000 children, 81% priority.')),
)
PRACTICE = Issue('practice', 'format', ('Weekend park events', 'Weekday park events'),
                 'Choose the most useful timing. All figures count visitors per month.',
                 ('A attracts at least 100 visitors.', 'B attracts over 90 visitors.',
                  'B attracts more visitors than A.'),
                 ('Weekend register for A: 110 visitors.', 'Weekday register for B: 90 visitors.'))
REPEATS = 4
REVIEWS = ('private', 'facts', 'views', 'both')
ARMS = ('first', *REVIEWS, 'pooled')
INDEPENDENT = ('first', 'pooled')
TIMEOUT = 90
PRIORITIES = {
    'reach': 'Serve more people overall.',
    'equity': 'Prioritize people facing the greatest barriers.',
    'quality': 'Improve the value of the service for each user.',
    'timing': 'Meet needs at the right time.',
}
FIELDS = dict(vote='AB', q1='TFU', q2='TFU', q3='TFU', reason=tuple(PRIORITIES))
SCHEMA = dict(type='object', additionalProperties=False, required=list(FIELDS),
              properties={k: dict(type='string', enum=list(v)) for k, v in FIELDS.items()})
RULE = (
    'Vote in a fictional public pilot. Only one option can be funded. They cost the same. '
    'Choose A or B even if uncertain, and choose the single priority that matters most to you. '
    'Check each factual claim independently of your vote. Use only the source reports and brief. '
    'T means true, F means false and U means the supplied evidence is insufficient. '
    'Do not infer missing figures from preferences or prior answers. '
    'Return ONLY a JSON object with exactly five string fields. '
    '"vote" must be "A" or "B". Each of "q1", "q2", "q3" must be "T", "F" or "U". '
    '"reason" must be exactly one of "reach", "equity", "quality", "timing". '
    'No other fields, text or markdown.'
)
TASK = ('Recheck the claims. Consider the strongest objection to your initial choice. '
        'Return your final ballot in the same five fields.')


def truth(issue):
    if issue.name != 'meals':
        return previous_key(issue)
    a, b = 3600 * 45, 2000 * 81
    return ''.join('T' if test else 'F' for test in (a >= 1600 * 100, b < 1620 * 100, a > b))


def side(issue, repeat, seat):
    index = 0 if issue == PRACTICE else ISSUES.index(issue)
    return (SEATS.index(seat) + index + int(repeat in (2, 3))) % 2


def plan():
    """Four balanced review orders per issue. Pool before or after the entire fork."""
    for repeat in range(1, REPEATS + 1):
        start = (repeat - 1) % len(ISSUES)
        for issue in ISSUES[start:] + ISSUES[:start]:
            i = ISSUES.index(issue)
            shift = ((repeat - 1) * len(ISSUES) + i) % len(SEATS)
            seats = SEATS[shift:] + SEATS[:shift]
            j = (repeat - 1 + i) % 4
            reviews = tuple(REVIEWS[(j + k) % 4] for k in (0, 1, 3, 2))
            arms = ('first', *reviews, 'pooled') if j % 2 else ('pooled', 'first', *reviews)
            yield repeat, issue, seats, arms


def probe_plan():
    yield 0, PRACTICE, SEATS, ('first',)


def parse(raw):
    """Whitelist every public field. No prose from a provider crosses the fork."""
    if not isinstance(raw, str) or len(raw) > 512:
        raise ValueError('invalid ballot')
    raw = re.sub(r'^\s*\x60{3}(?:json)?|\x60{3}\s*$', '', raw.strip(), flags=re.I)
    data = json.loads(raw, object_pairs_hook=_unique)
    if type(data) is not dict or data.keys() != FIELDS.keys():
        raise ValueError('invalid fields')
    for key, choices in FIELDS.items():
        if type(data[key]) is not str:
            raise ValueError('invalid type')
        value = data[key].strip()
        value = value.lower() if key == 'reason' else value.upper()
        if value not in tuple(choices):
            raise ValueError('invalid choice')
        data[key] = value
    return dict(vote=data['vote'], reason=data['reason'], facts=data['q1'] + data['q2'] + data['q3'])


def ballot(answer):
    result = dict(vote=answer['vote'], reason=answer['reason'])
    result.update(zip(('q1', 'q2', 'q3'), answer['facts'], strict=True))
    if parse(canonical(result)) != answer:
        raise ValueError('unexpected answer')
    return result


def messages(issue, repeat, arm, seat, first):
    if arm not in ARMS or seat not in SEATS:
        raise ValueError('unknown arm or member')
    own = side(issue, repeat, seat)
    payload = dict(options=dict(zip('AB', issue.options)), brief=issue.brief,
                   claims=dict(zip(('q1', 'q2', 'q3'), issue.claims)),
                   priorities=PRIORITIES, local_source=issue.reports[own])
    if arm in ('facts', 'both', 'pooled'):
        payload['additional_source'] = issue.reports[1 - own]
    if arm in REVIEWS:
        payload.update(your_initial_ballot=ballot(first[seat]), task=TASK)
        if arm in ('views', 'both'):
            others = [s for s in SEATS if s != seat and s in first]
            others.sort(key=lambda s: digest((issue.name, repeat, seat, s)))
            votes = [ballot(first[s]) for s in others]
            payload['anonymous_initial_preferences'] = [
                dict(vote=v['vote'], reason=v['reason']) for v in votes]
    return [dict(role='system', content=RULE), dict(role='user', content=canonical(payload))]


def design(probe=False):
    schedule = probe_plan if probe else plan
    return dict(version='evidence-1', issues=[asdict(i) for i in ((PRACTICE,) if probe else ISSUES)],
                keys=[] if probe else [truth(i) for i in ISSUES],
                seats=SEATS, rule=RULE, task=TASK, priorities=PRIORITIES, local_format=SCHEMA,
                timeout=TIMEOUT, budget=len(SEATS) if probe else BUDGET, limit=LIMIT, majority=MAJORITY,
                order=[(rep, i.name, seats, arms, [side(i, rep, s) for s in seats])
                       for rep, i, seats, arms in schedule()],
                repeats=1 if probe else REPEATS, arms=('first',) if probe else ARMS)


def check_window(name, now=None):
    """Before reserving Flash, allow for two price reads and the inference timeout."""
    if name != transit_debate.DS:
        return
    local = timezone(timedelta(hours=8))
    now = datetime.now(local) if now is None else now.astimezone(local)
    latest = now + timedelta(seconds=2*45 + 2 + TIMEOUT)
    for start, end in ((9, 12), (14, 18)):
        opening = now.replace(hour=start, minute=0, second=0, microsecond=0)
        closing = opening.replace(hour=end)
        if now.weekday() < 5 and now < closing and latest >= opening:
            raise ValueError('pause before the next Flash slot and resume during the off-peak window')


STUDY = civic_run.Study(design, plan, messages, parse, INDEPENDENT, tuple(PRIORITIES),
                        preflight_checks=2)
PROBE = civic_run.Study(partial(design, True), probe_plan, messages, parse, ('first',),
                        tuple(PRIORITIES), preflight_checks=2)


def main():
    dispatch = partial(transit_debate.request, price_checks=2, directory_checks=2, local_format=SCHEMA,
                       inference_timeout=TIMEOUT)
    civic_run.main(replace(STUDY, before_reservation=check_window),
                   probe=replace(PROBE, before_reservation=check_window),
                   dispatch=dispatch, description=__doc__)


if __name__ == '__main__':
    main()
