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
    if not isinstance(model, str) or not model or model.lower().endswith((':cloud', '-cloud')):
        raise ValueError('choose an exact locally installed model tag')
    catalog = api('/api/tags')
    if not isinstance(catalog, dict) or not isinstance(catalog.get('models'), list):
        raise ValueError('invalid local model catalog')
    matches = [row for row in catalog['models'] if isinstance(row, dict) and row.get('name') == model]
    if len(matches) != 1:
        raise ValueError('choose an exact locally installed model tag')
    row = matches[0]
    if not isinstance(row.get('digest'), str) or not re.fullmatch(r'[a-f0-9]{64}', row['digest']):
        raise ValueError('missing model digest')
    show = api('/api/show', {'model': model})
    if not isinstance(show, dict):
        raise ValueError('invalid model metadata')
    if any(obj.get(k) for obj in (row, show) for k in ('remote_host', 'remote_model')):
        raise ValueError('a local model is required')
    capabilities = show.get('capabilities', [])
    if (not isinstance(capabilities, list) or not all(isinstance(s, str) for s in capabilities)
            or 'completion' not in capabilities):
        raise ValueError('model does not advertise text generation')
    metadata = show.get('model_info', {})
    info = show['thinking'] if show.get('thinking') is not None else {}
    if not isinstance(metadata, dict) or not isinstance(info, dict):
        raise ValueError('invalid model metadata')
    limits = [v for k, v in metadata.items() if k.endswith('.context_length')]
    if any(type(v) is not int or v <= 0 for v in limits):
        raise ValueError('invalid model context length')
    controls = info.get('values', [])
    if (not isinstance(controls, list)
            or not all(type(v) is bool or isinstance(v, str) and v for v in controls)):
        raise ValueError('invalid model thinking controls')
    service = api('/api/version')
    if not isinstance(service, dict) or not isinstance(service.get('version'), str) or not service['version']:
        raise ValueError('missing local service version')
    return dict(model=model, digest=row['digest'], version=service['version'],
                capabilities=sorted(capabilities), controls=controls,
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
