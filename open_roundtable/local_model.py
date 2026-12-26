"""Address and advertised controls of the owner-operated local model service."""
import os
import re


def ollama_origin():
    port = int(os.environ.get('ROUNDTABLE_OLLAMA_PORT', '11434'))
    if not 1 <= port <= 65535:
        raise ValueError('local model port must be between 1 and 65535')
    return f'http://127.0.0.1:{port}'


def installed_profile(api, model):
    """Read only local metadata. Never pull weights or follow a cloud alias."""
    matches = [row for row in api('/api/tags')['models'] if row['name'] == model]
    if len(matches) != 1 or model.lower().endswith((':cloud', '-cloud')):
        raise ValueError('choose an exact locally installed model tag')
    row = matches[0]
    if not re.fullmatch(r'[a-f0-9]{64}', row.get('digest', '')):
        raise ValueError('missing model digest')
    show = api('/api/show', {'model': model})
    if any(obj.get(k) for obj in (row, show) for k in ('remote_host', 'remote_model')):
        raise ValueError('a local model is required')
    capabilities = show.get('capabilities', [])
    if 'completion' not in capabilities:
        raise ValueError('model does not advertise text generation')
    limits = [v for k, v in show.get('model_info', {}).items()
              if k.endswith('.context_length') and type(v) is int]
    info = show.get('thinking') or {}
    return dict(model=model, digest=row['digest'], version=api('/api/version')['version'],
                capabilities=sorted(capabilities), controls=info.get('values', []),
                default=info.get('default'), context=max(limits, default=None))


def thinking_options(profile, setting):
    """Translate the caller's explicit choice, respecting model-specific levels."""
    if setting == 'default':
        return {}
    value = {'off': False, 'on': True}.get(setting, setting)
    controls = profile['controls']
    if 'thinking' not in profile['capabilities'] and not controls:
        if value is False:
            return {}
        raise ValueError('model does not advertise thinking')
    # Older renderers advertise the capability without a list of levels.
    if value not in (controls or [False, True]):
        raise ValueError('unsupported reasoning control for this model')
    return {'think': value}
