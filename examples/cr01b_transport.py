"""Explicit, single-route transport for fixed CR-01B public synthetic choices."""
import argparse
from contextlib import closing
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re
import time
import tomllib

from examples.cr01_search import build_request, GENERATION, MESSAGE_BYTES, parse_choice
from examples.cr01_vectors import digest
from examples.cr01b_cases import cases
from examples.discussion_turns import parse_turn


LOCAL = 'qwen3.5:4b'
GLM = 'glm-4.7-flash'
MODELS = {'local':LOCAL,'bigmodel':GLM}
POLICY = dict(skip_empty_keys=True,allow_paid_fallback=False,allow_unlisted_models=False,
              allow_cross_provider_fallback=False)
PRICE_PATH = '/cn/guide/start/pricing.md'
PAYLOAD_HASH = '59502bfd550a40a70a24d2401d178cfbc22cd19da944c8e53e11ab006bf1c7d3'


class Stop(Exception):
    """Only fixed status codes cross the transport boundary."""


def _read():
    try:
        path = Path(os.environ['LOCALAPPDATA'])/'OpenRoundtable'/'api-keys.local.toml'
        return tomllib.loads(path.read_text(encoding='utf-8-sig'))
    except (KeyError,OSError,ValueError):
        raise Stop('configuration_unavailable') from None


def _credential(settings):
    policy = settings.get('policy')
    if (not isinstance(policy,dict) or set(policy)!=set(POLICY)
            or any(policy[k] is not v for k,v in POLICY.items())):
        raise Stop('policy_mismatch')
    providers = settings.get('providers')
    entry = providers.get('bigmodel') if isinstance(providers,dict) else None
    if (not isinstance(entry,dict) or set(entry)!={'free_only','model','api_key'}
            or entry.get('model')!=GLM or entry.get('free_only') is not True):
        raise Stop('route_disabled')
    token = entry.get('api_key')
    if not isinstance(token,str) or not re.fullmatch(r'[!-~]+',token):
        raise Stop('no_usable_key')
    return token


def inspect(settings):
    """No credential, URL, untrusted configuration text or request is returned."""
    try:
        _credential(settings)
        state = 'needs_live_price_check'
    except Stop as exc:
        state = str(exc)
    result = {'bigmodel':state}
    providers = settings.get('providers',{})
    for name in ('openrouter','siliconflow','deepseek','dashscope','aihubmix'):
        entry = providers.get(name,{}) if isinstance(providers,dict) else {}
        free = 'no_verified_free_route' if name in ('openrouter','siliconflow') else 'paid_disabled'
        result[name] = free if isinstance(entry,dict) and entry.get('api_key') else 'skipped'
    relays = settings.get('relays',{})
    enabled = isinstance(relays, dict) and any(
        isinstance(r, dict) and r.get('enabled') is True for r in relays.values())
    result['relay'] = 'no_verified_free_route' if enabled else 'disabled'
    return result


def _refusal(raw):
    """Only retain public provider error codes, never the server's explanation."""
    try:
        code = str(json.loads(raw)['error']['code'])
    except (ValueError,TypeError,KeyError,RecursionError):
        code = ''
    if code in ('1302','1305'):
        return 'http_429_'+code
    if code in ('1113','1308','1309','1310','1311','1313','1314','1315','1316','1317','1318','1319','1320','1321'):
        return 'http_429_denied'
    return 'http_429_unknown'


def _https(host,path,body=None,token=None,*,timeout=45):
    """Pinned direct TLS, no proxy, redirect, retry or response logging."""
    headers = {'Accept':'text/markdown' if body is None else 'application/json'}
    if body is not None:
        headers.update({'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    try:
        with closing(HTTPSConnection(host,timeout=timeout)) as conn:
            conn.request('GET' if body is None else 'POST',path,body=body,headers=headers)
            with conn.getresponse() as reply:
                if reply.status==429 and body is not None:
                    raise Stop(_refusal(reply.read(16384)))
                if reply.status!=200:
                    raise Stop('http_'+str(reply.status))
                raw = reply.read(512001)
                if len(raw)>512000:
                    raise Stop('oversized_reply')
                return raw.decode('utf8')
    except Stop:
        raise
    except Exception:
        raise Stop('transport_error') from None


def free_price(document):
    """Require one unambiguous official row. Fail closed on a schema change."""
    rows = []
    for line in document.splitlines():
        cells = [v.strip() for v in line.lstrip('> ').strip('| ').split('|')]
        if cells and cells[0].casefold()==GLM:
            rows.append(cells[1:])
    return rows==[['200K','免费','免费','限时免费','免费']]


def _check_price():
    try:
        price = _https('docs.bigmodel.cn',PRICE_PATH)
    except Stop:
        raise Stop('price_unavailable') from None
    if not free_price(price):
        raise Stop('free_price_unconfirmed')


def choice_request(case,child,model):
    cards = case.child if child else case.first
    if not cards:
        raise ValueError('no cards to disclose')
    profile = dict(model=model,context=16384,capabilities=['completion','thinking'],
                   controls=[False,True],illustrated=True)
    req,n = build_request(case.task,cards,profile,seed=20261229)
    if req is None or n>MESSAGE_BYTES:
        raise ValueError('message limit exceeded')
    return req


def public_payloads():
    """The entire approved set must match, even when no one asks for a particular menu."""
    hashes = [digest(choice_request(c,child,GLM)) for pilot in (True,False)
              for c in cases(pilot) for child in ((False,) if pilot else (False,True))]
    return hashes


def _body(request):
    return json.dumps(dict(model=GLM,messages=request['messages'],stream=False,temperature=0,
                           do_sample=False,thinking={'type':'disabled'},max_tokens=GENERATION,
                           response_format={'type':'json_object'}),
                      ensure_ascii=False,separators=(',',':')).encode()


def _receipt(value):
    try:
        usage = value['usage']
        choice, = value['choices']
        message = choice['message']
        prompt = usage['prompt_tokens']
        output = usage['completion_tokens']
        cached = (usage.get('prompt_tokens_details') or {}).get('cached_tokens')
        if value['model']!=GLM:
            raise Stop('model_mismatch')
        if (message.get('reasoning_content') or message.get('thinking') or message.get('tool_calls')
                or (usage.get('completion_tokens_details') or {}).get('reasoning_tokens')):
            raise Stop('unexpected_reasoning_or_tool')
        if (type(prompt) is not int or type(output) is not int or prompt<=0 or not 0<=output<=GENERATION
                or usage['total_tokens']!=prompt+output or prompt+output>16384
                or cached is not None and (type(cached) is not int or not 0<=cached<=prompt)):
            raise Stop('invalid_usage')
        reason = choice['finish_reason']
        if reason not in ('stop','length'):
            reason = 'invalid'
        opinion = parse_choice(message.get('content')) if reason=='stop' and not message.get('refusal') else None
        return dict(prompt=prompt,generated=output,cached=cached,stop=reason,opinion=opinion)
    except Stop:
        raise
    except Exception:
        raise Stop('unusable_receipt') from None


class FreeBigModel:
    """A synchronous chooser for one reviewed no-charge endpoint only."""
    def __init__(self):
        hashes = public_payloads()
        if digest(hashes)!=PAYLOAD_HASH:
            raise Stop('unapproved_messages')
        self.allowed = frozenset(hashes)
        self.checked = None
        self.probes = 0

    def ready(self,request):
        if digest(request) not in self.allowed:
            raise Stop('unapproved_messages')
        _credential(_read())
        if self.checked is None or time.monotonic()-self.checked>=300:
            _check_price()
            self.checked = time.monotonic()
            self.probes += 1

    def __call__(self,request):
        if digest(request) not in self.allowed:
            raise Stop('unapproved_messages')
        if self.checked is None or time.monotonic()-self.checked>=300:
            raise Stop('price_expired')
        token = _credential(_read())
        raw = _https('open.bigmodel.cn','/api/paas/v4/chat/completions',_body(request),token)
        try:
            value = json.loads(raw)
        except (TypeError,ValueError,RecursionError):
            raise Stop('invalid_json') from None
        return _receipt(value)


class Local:
    def __init__(self,provider):
        self.provider = provider

    def ready(self,request):
        if hasattr(self.provider,'ready'):
            self.provider.ready()

    def __call__(self,request):
        try:
            raw = self.provider('/api/chat',request)
            turn = parse_turn(request,raw,validator=parse_choice)
            if turn['thinking_observed']:
                raise Stop('unexpected_reasoning_or_tool')
            if turn['stop'] not in ('stop','length'):
                turn['stop'] = 'invalid'
            return {k:turn[k] for k in ('prompt','generated','cached','stop','opinion')}
        except Stop:
            raise
        except Exception:
            raise Stop('local_dispatch_failed') from None


def main():
    p = argparse.ArgumentParser(description='Inspect project API eligibility without calling a model')
    p.add_argument('--price',action='store_true',help='check the public price without credentials')
    args = p.parse_args()
    try:
        state = inspect(_read())
        if args.price and state['bigmodel']=='needs_live_price_check':
            _check_price()
            state['bigmodel'] = 'free_price_confirmed'
        print(json.dumps(state,indent=2))
    except Stop as exc:
        p.error(str(exc))


if __name__=='__main__':
    main()
