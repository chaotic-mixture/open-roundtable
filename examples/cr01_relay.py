"""Read-only CR-01 route checks. No inference, credential transmission or provider selection."""
import argparse
from contextlib import closing
from decimal import Decimal, InvalidOperation
from http.client import HTTPSConnection
import json

from examples.cr01b_transport import _read, Stop


MODEL = 'qwen/qwen3-8b:free'
CATALOG = '/api/v1/models'
ENDPOINTS = CATALOG+'/'+MODEL+'/endpoints'
MAX_BYTES = 8*1024*1024


def configured(settings):
    """Only return status labels. Never echo a name, endpoint, credential or provider text."""
    relays = settings.get('relays',{})
    if not isinstance(relays,dict):
        raise Stop('invalid_relay_section')
    result = []
    for entry in relays.values():
        if not isinstance(entry,dict):
            result.append(['invalid_settings'])
            continue
        flags = []
        for k,label in (('enabled','disabled'),('free_only','free_only_not_set')):
            if entry.get(k) is not True:
                flags.append(label)
        if entry.get('allow_key_rotation') is not False:
            flags.append('rotation_not_disabled')
        for k,label in (('base_url','endpoint_missing'),('model','model_missing')):
            if not isinstance(entry.get(k),str) or not entry[k].strip():
                flags.append(label)
        result.append(flags or ['requires_separate_route_review'])
    return result


def _fetch(path):
    if path not in (CATALOG,ENDPOINTS):
        raise Stop('unlisted_path')
    try:
        with closing(HTTPSConnection('openrouter.ai',timeout=25)) as client:
            client.request('GET',path,headers={'Accept':'application/json'})
            with client.getresponse() as reply:
                if path==ENDPOINTS and reply.status==404:
                    return None
                if reply.status!=200:
                    raise Stop('catalog_unavailable')
                raw = reply.read(MAX_BYTES+1)
                if len(raw)>MAX_BYTES:
                    raise Stop('catalog_too_large')
                return json.loads(raw)['data']
    except Stop:
        raise
    except Exception:
        raise Stop('catalog_unavailable') from None


def _zero_prices(row):
    price = row.get('pricing') if isinstance(row,dict) else None
    if not isinstance(price,dict) or not {'prompt','completion'}.issubset(price):
        return False
    try:
        return all(Decimal(str(v)).is_zero() for v in price.values())
    except (ValueError,InvalidOperation):
        return False


def catalog():
    """Public listing and endpoint observations do not establish the account's bill."""
    rows = _fetch(CATALOG)
    if not isinstance(rows,list) or not rows or any(not isinstance(v,dict) or not v.get('id') for v in rows):
        raise Stop('invalid_catalog')
    found = [v for v in rows if v['id']==MODEL]
    if len(found)>1:
        raise Stop('ambiguous_listing')
    data = _fetch(ENDPOINTS)
    if data is None:
        endpoints = []
        state = 'http_404'
    else:
        if not isinstance(data,dict) or data.get('id')!=MODEL or not isinstance(data.get('endpoints'),list):
            raise Stop('unverified_endpoint_list')
        endpoints = data['endpoints']
        state = 'listed' if endpoints else 'empty'
    return dict(model=MODEL,exact_listing=bool(found),
                listing_zero_prices=_zero_prices(found[0]) if found else None,
                endpoint_status=state,endpoint_count=len(endpoints),
                endpoints_with_zero_prices=sum(_zero_prices(v) for v in endpoints),
                account_verified=False,inference_enabled=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--configured',action='store_true',help='read local relay settings offline')
    p.add_argument('--catalog',action='store_true',help='two anonymous GETs to the public OpenRouter catalog')
    a = p.parse_args()
    if not (a.configured or a.catalog):
        p.error('choose --configured or --catalog')
    result = {}
    try:
        if a.configured:
            result['local_relay_checks'] = configured(_read())
        if a.catalog:
            result['public_openrouter'] = catalog()
    except Stop as exc:
        p.error(str(exc))
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
