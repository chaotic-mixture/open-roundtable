"""Two public, structured opinion rounds. No arbitrary external prompts."""
import argparse
from contextlib import closing
import json
import re
from datetime import datetime, timezone, timedelta
from pathlib import Path
import time

from examples.auto_consult import api
from examples.cr01b_transport import (
    GLM, LOCAL, Stop, _body, _check_price, _credential, _https, _read, inspect)
from examples.cr01_relay import catalog, configured
from open_roundtable.core import Kernel
from open_roundtable.local_model import installed_profile

TOPIC = 'Should a seven-credit planner always run a word check before deciding whether to ask a model?'
FACTS = ('Delivery is mandatory when feasible. Minimize model calls second. '
         'A word check costs 1. A model interpretation costs 1. Some requests need the model, '
         'two directory searches with checks costing 2 each, and two execution steps costing 1 each. '
         'The alternative can go straight to the model.')
REASONS = {
    'save': 'A word check can avoid model calls for simple requests.',
    'budget': 'Paying for both checks can leave too little for execution.',
    'ambiguity': 'Words alone may misinterpret exclusions.',
    'reserve': 'Reserve execution credits before optional work.'}
SCHEMA = dict(type='object',additionalProperties=False,required=['vote','reason'],
              properties=dict(vote=dict(type='string',enum=['yes','no']),
                              reason=dict(type='string',enum=list(REASONS))))


def messages(peers):
    text = TOPIC+' '+FACTS
    if peers is not None:
        text += ' Reconsider after hearing this anonymous first ballot: '+json.dumps(
            [[v,REASONS[r]] for v,r in peers if v in ('yes','no')])
    return [dict(role='system',content='Return exactly {"vote":"yes" or "no","reason":"save" or "budget" or "ambiguity" or "reserve"}. Choose one string per field. No explanation. JSON reason '
                 '(one key from this map) '+json.dumps(REASONS)),
            dict(role='user',content=text)]


DS = 'deepseek-flash'


def check_ds(d, now, page):
    weekday = now.weekday()<5
    periods = ['00:00-09:00','12:00-14:00','18:00-24:00'] if weekday else ['00:00-24:00']
    if (d['model']!=DS or d['timezone']!='Asia/Shanghai' or d['off_peak_only'] is not True
            or d['mon_fri_allowed' if weekday else 'sat_sun_allowed']!=periods
            or not any(a<=now.strftime('%H:%M')<b for a,b in (p.split('-') for p in periods))
            or d['max_input_cny_per_million']<1 or d['max_output_cny_per_million']<4
            or d['pricing_url']!='https://api-docs.deepseek.com/zh-cn/quick_start/pricing/'):
        raise Stop('route_disabled')
    plain = ''.join(re.sub('<[^>]*>', '',page).split())
    for label in ('模型deepseek-flash(1)deepseek-v4-pro','百万tokens输入（缓存未命中）空闲时段1元',
                  '百万tokens输出空闲时段4元','9:00-12:00、14:00-18:00为高峰时段'):
        if plain.count(label)!=1:
            raise Stop('price_unconfirmed')


def deepseek(peers):
    from examples.cr01b_transport import POLICY
    cfg = _read()
    d = cfg['providers']['deepseek']
    if cfg['policy']!=POLICY or not d['api_key']:
        raise Stop('policy_mismatch')
    page = _https('api-docs.deepseek.com','/zh-cn/quick_start/pricing/')
    check_ds(d,datetime.now(timezone(timedelta(hours=8))),page)
    body = dict(model=DS,messages=messages(peers),thinking={'type':'disabled'},
                temperature=0,max_tokens=64,response_format={'type':'json_object'})
    return response(_https('api.deepseek.com','/chat/completions',json.dumps(body).encode(),d['api_key']),DS)


def glm(peers):
    _check_price()
    key = _credential(_read())
    raw = _https('open.bigmodel.cn','/api/paas/v4/chat/completions',
                 _body(dict(messages=messages(peers))),key)
    return response(raw,GLM)


def response(raw,model):
    data = json.loads(raw)
    if data['model']!=model:
        raise Stop('model_mismatch')
    choice, = data['choices']
    u = data['usage']
    m = choice['message']
    if (u['total_tokens']!=u['prompt_tokens']+u['completion_tokens']
            or m.get('reasoning_content') or m.get('tool_calls')):
        raise Stop('unexpected_response')
    return (m.get('content') if choice['finish_reason']=='stop' and not m.get('refusal') else None,
            u['prompt_tokens'],u['completion_tokens'])


def local(peers):
    installed_profile(api,LOCAL)
    d = api('/api/chat',dict(model=LOCAL,messages=messages(peers),format=SCHEMA,stream=False,
                             think=False,options=dict(temperature=0,num_predict=64,num_ctx=2048)))
    if d['model']!=LOCAL or not d['done']:
        raise Stop('model_mismatch')
    return (d['message']['content'] if d['done_reason']=='stop' else None,
            d['prompt_eval_count'],d['eval_count'])


def expert(peers):
    return json.dumps(dict(vote='yes' if 1+1+2*2+2<=7 else 'no',reason='budget')),0,0


def ballot(raw):
    try:
        v = json.loads(raw)
        if (set(v)=={'vote','reason'} and v['vote'] in ('yes','no') and v['reason'] in REASONS):
            return v['vote'],v['reason']
    except (TypeError,KeyError,ValueError):
        pass
    return None


def discuss(folder,seats,routes,*,gap=12):
    folder.mkdir(parents=True,exist_ok=False)
    log = folder/'events.jsonl'
    def record(**event):
        with log.open('a',encoding='utf8') as f:
            print(json.dumps(event),file=f)
    with closing(Kernel(folder/'topic.sqlite3')) as kernel:
        topic = kernel.create(TOPIC,credits=2*len(seats))
        for name in seats:
            kernel.join(topic,name,kind='expert' if name=='expert' else 'model')
        kernel.start(topic)
        first = {}
        turns = []
        for stage in (1,2):
            if stage==2 and len(first)<2:
                break
            for name,call in seats.items():
                if stage==2 and name not in first:
                    continue
                peers = None if stage==1 else [v for k,v in first.items() if k!=name]
                if stage==2 and name==GLM:
                    time.sleep(gap)
                record(stage=stage,member=name,status='reserved')
                start = time.monotonic()
                row = dict(stage=stage,member=name)
                try:
                    raw,p,g = call(peers)
                    if not all(type(n) is int and n>=0 for n in (p,g)) or g>64:
                        raise Stop('invalid_usage')
                    answer = ballot(raw)
                    row.update(input=p,output=g,status='ok' if answer else 'invalid')
                    if answer:
                        row.update(vote=answer[0],reason=answer[1])
                        if stage==1:
                            first[name]=answer
                except Exception as e:
                    row['status'] = str(e) if isinstance(e,Stop) else 'unavailable'
                row['seconds'] = round(time.monotonic()-start,4)
                record(**row)
                turns.append(row)
                if 'input' in row and not kernel.post(topic,name,json.dumps(row)):
                    raise ValueError('budget exceeded')
        final = [r for r in turns if r['stage']==2 and r['status']=='ok']
        complete = len(final)==len(first) and len(final)>=2
        yes = sum(r['vote']=='yes' for r in final)
        outcome = 'incomplete'
        if complete:
            outcome = 'tie' if 2*yes==len(final) else 'yes' if 2*yes>len(final) else 'no'
            if outcome!='tie':
                version = kernel.propose(topic,'Adopt the default' if outcome=='yes' else 'Reject the default',
                                         previous_version=0)
                # Submit dissent first. The kernel closes on a strict majority.
                for r in sorted(final,key=lambda r:r['vote']==outcome):
                    if kernel.get(topic)['state']!='RESOLVED':
                        kernel.vote(topic,r['member'],r['vote']==outcome,version=version)
        state = kernel.get(topic)
        result = dict(topic=TOPIC,routes=routes,reasons=REASONS,turns=turns,final_participants=len(final),
                      participant_majority=outcome,kernel_state=state['state'],
                      credits=2*len(seats)-state['credits'])
        (folder/'result.json').write_text(json.dumps(result,indent=2),encoding='utf8')
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--live-free',action='store_true')
    parser.add_argument('--deepseek',action='store_true')
    args = parser.parse_args()
    if args.folder.exists():
        parser.error('choose a fresh directory')
    seats = {'expert':expert,LOCAL:local}
    routes = {}
    if args.live_free:
        cfg = _read()
        routes = inspect(cfg)
        routes['relay_checks'] = configured(cfg)
        if routes['openrouter']!='skipped':
            try:
                routes['public_catalog'] = catalog()
            except Stop:
                routes['public_catalog'] = 'unverified'
        if routes['bigmodel']=='needs_live_price_check':
            seats[GLM]=glm
            routes['bigmodel']='price_checked_before_each_dispatch'
    if args.deepseek:
        seats[DS]=deepseek
        routes['deepseek']='off_peak_price_check_before_dispatch'
    print(json.dumps(discuss(args.folder,seats,routes),indent=2))


if __name__=='__main__':
    main()
