"""Compare named fields and verifiable claims on full rosters, one model turn each."""
from functools import partial
import json

from examples.auto_consult import encoded
from examples.discussion_cases import ACTIONS, visible
from examples.discussion_turns import CONTEXT, _object, parse_turn, request_for
from open_roundtable.decisions import decision_report
from open_roundtable.schedule_expert import check, supports_claim


def _claim(content):
    try:
        data = json.loads(content,object_pairs_hook=_object)
    except (ValueError,TypeError):
        return None
    if (not isinstance(data,dict) or set(data)!={'decision','rule','ids'}
            or data['decision'] not in ACTIONS or data['rule'] not in ('none','P','V','R','L')
            or not isinstance(data['ids'],list) or not all(isinstance(i,str) for i in data['ids'])):
        return None
    return data


def _request(case, mode, config):
    req = request_for(case,'solo','E',config['profile'],thinking=config['thinking'])
    rows = []
    for token in visible(case,'E',pool=True):
        (shift,worker,room),span = token.split(':')
        start,end = map(int,span.split('-'))
        rows.append(dict(id=shift,worker=worker,room=room,start=start,end=end))
    old = req['messages'][0]['content']
    intro = ('Vote on releasing the roster shown. Each shift has an id, worker, room, start and end. '
             'Times are absolute hours. ')
    prompt = intro + old[old.index('Hour 24'):]
    parser = parse_turn
    if mode == 'witness':
        prompt = prompt[:prompt.index('Return a JSON')] + (
            'Return JSON with decision, rule and ids. For release use rule none and an empty ids array. '
            'For revise name one actual violation and its exact shift IDs. P is an overlapping worker pair, '
            'V an overlapping room pair, R the two shifts bordering a short positive rest gap, '
            'L the shifts making up an overlong continuous block.')
        req['format'] = dict(type='object',required=['decision','rule','ids'],additionalProperties=False,
                             properties=dict(decision=dict(type='string',enum=list(ACTIONS)),
                                             rule=dict(type='string',enum=['none','P','V','R','L']),
                                             ids=dict(type='array',items=dict(type='string',
                                                      enum=[s['id'] for s in rows]))))
        parser = partial(parse_turn,validator=_claim)
    req['messages'][0]['content'] = prompt
    req['messages'][1]['content'] = json.dumps({'shifts':rows},separators=(',',':'))
    if sum(len(m['content'].encode()) for m in req['messages'])+256+req['options']['num_predict']>CONTEXT:
        raise ValueError('named shift input exceeds available context')
    return req, parser


def evidence_trial(kernel, case, mode, config, call):
    req, parser = _request(case,mode,config)
    topic = kernel.create(case['case'],credits=2)
    kernel.join(topic,'E',kind='model',source=config['profile']['model'])
    kernel.join(topic,'audit',kind='expert')
    kernel.start(topic)
    record = call(req,parser)
    if not kernel.post(topic,'E',encoded(record)):
        raise ValueError('model charge failed')
    opinion = record['opinion']
    action = opinion['decision'] if opinion else None
    roster = visible(case,'E',pool=True)
    audit = 'revise' if any(check(roster).values()) else 'release'
    supported = action==audit
    if mode=='witness':
        supported = bool(opinion and supports_claim(roster,action,opinion['rule'],opinion['ids']))
    if not kernel.post(topic,'audit',encoded(dict(action=audit,supported=supported))):
        raise ValueError('audit charge failed')
    if action:
        kernel.propose(topic,action,previous_version=0)
        kernel.vote(topic,'E',True,version=1)
        kernel.vote(topic,'audit',supported,version=1)
    report = decision_report(kernel.db,topic)
    approved = report['root']['status']=='accepted'
    if approved!=supported or audit!=case['answer'] or report['account']['work_credits']!=2:
        raise ValueError('evidence trial disagrees with independent score or charges')
    return dict(case=case['case'],mode=mode,rule=case['rule'],answer=case['answer'],decision=action,
                correct=int(action==audit),ratified=int(approved),status=report['root']['status'],
                claimed_rule=opinion.get('rule') if opinion else None,
                ids=''.join(opinion.get('ids',[])) if opinion else '',calls=1,expert_calls=1,credits=2,
                input_tokens=record['prompt'],output_tokens=record['generated'],cached_tokens=record['cached'],
                seconds=record['seconds'],truncated=int(record['stop']=='length'))
