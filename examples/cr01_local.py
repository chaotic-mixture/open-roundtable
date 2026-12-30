"""Optional temporary loopback chooser for hosts with a limited commit budget."""
from contextlib import contextmanager, ExitStack
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import time
from urllib.request import ProxyHandler, Request, build_opener

from examples.auto_consult import api, encoded
from examples.cr01_search import CONTEXT
from open_roundtable.data import NoRedirect
from open_roundtable.local_model import installed_profile


# Use the text weights alone. Disable both prefix reuse and the server's RAM cache.
FLAGS = ['--offline','--no-webui','--no-mmproj','--load-mode','mmap','--flash-attn','on',
         '--no-context-shift','-np','1','-ngl','34','-c',str(CONTEXT),'-b','512','-ub','256',
         '--cache-ram','0','--ctx-checkpoints','0','--no-cache-prompt','--reasoning','off',
         '-t','8','--no-host','--no-repack']


class MemoryPressure(ValueError):
    """Only raised before a model dispatch is reserved."""


def _check_memory(required,checks=60,*,physical=0):
    if os.name!='nt':
        return
    import ctypes
    info = (ctypes.c_ulonglong*8)()
    info[0] = 64
    # Wait only before reserving a new request. Never retry a dispatched call.
    low = 0
    for _ in range(checks):
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
            raise OSError('cannot check available commit')
        available = info[4]//2**20
        if available>=required and info[2]//2**20>=physical:
            return
        low = low+1 if available<512 else 0
        if low>=3 or available<256:
            break
        time.sleep(0.5)
    raise MemoryPressure('low available commit, resume when more memory is available')


def _sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def _weights(models,profile):
    tag = profile['model']
    if not re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9._-]*:[a-zA-Z0-9][a-zA-Z0-9._-]*',tag):
        raise ValueError('expected an explicit local library name and tag')
    manifest = models/'manifests'/'registry.ollama.ai'/'library'/Path(*tag.split(':'))
    raw = manifest.read_bytes()
    advertised = profile['digest']
    if hashlib.sha256(raw).hexdigest()!=advertised:
        # Multi-runner installs wrap the selected distribution manifest.
        # Only trust the verified inner bytes when locating the model blob.
        refs = [r['digest'] for r in json.loads(raw)['layers']
                if r['mediaType']=='application/vnd.docker.distribution.manifest.v2+json']
        if not re.fullmatch('[0-9a-f]{64}',advertised) or refs!=['sha256:'+advertised]:
            raise ValueError('installed manifest mismatch')
        raw = (models/'blobs'/('sha256-'+advertised)).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=advertised:
            raise ValueError('selected distribution manifest mismatch')
    blob, = [row['digest'] for row in json.loads(raw)['layers']
             if row['mediaType']=='application/vnd.ollama.image.model']
    if not re.fullmatch('sha256:[a-f0-9]{64}',blob):
        raise ValueError('wrong local model digest format')
    path = models/'blobs'/blob.replace(':','-')
    if _sha(path)!=blob[7:]:
        raise ValueError('local model blob mismatch')
    return path.resolve(),blob


def _body(request):
    opts = request['options']
    if (request.get('think',False) is not False or opts['num_ctx']!=CONTEXT
            or request['stream'] is not False):
        raise ValueError('unsupported chat settings')
    fmt = dict(type='json_schema',json_schema=dict(name='plan',strict=True,schema=request['format']))
    return dict(model=request['model'],messages=request['messages'],response_format=fmt,
                temperature=opts['temperature'],max_tokens=opts['num_predict'],seed=opts['seed'],
                stream=False,cache_prompt=False,chat_template_kwargs=dict(enable_thinking=False))


def _receipt(result):
    choice, = result['choices']
    usage = result['usage']
    message = choice['message']
    if message.get('reasoning_content') or result.get('truncated'):
        raise ValueError('unexpected reasoning or prompt truncation')
    if usage['total_tokens']!=usage['prompt_tokens']+usage['completion_tokens']:
        raise ValueError('unreconciled chat token count')
    cached = usage.get('prompt_tokens_details',{}).get('cached_tokens')
    if cached is None:
        cached = result.get('timings',{}).get('cache_n')
    return dict(model=result['model'],done=True,done_reason=choice['finish_reason'],
                prompt_eval_count=usage['prompt_tokens'],eval_count=usage['completion_tokens'],
                prompt_eval_cached_count=cached,message=message)


class _Provider:
    def __init__(self,port,process,engine):
        self.base = f'http://127.0.0.1:{port}'
        self.process = process
        self.engine = engine
        self.client = build_opener(ProxyHandler({}),NoRedirect())

    def ready(self):
        _check_memory(1200,checks=4)
        if self.process.poll() is not None:
            raise ValueError('local chooser stopped before dispatch')

    def local(self,path,body=None,timeout=300):
        data = None if body is None else encoded(body).encode()
        req = Request(self.base+path,data=data,headers={'Content-Type':'application/json'})
        with self.client.open(req,timeout=timeout) as reply:
            return json.load(reply)

    def __call__(self,path,payload=None):
        if path!='/api/chat':
            return api(path,payload)
        return _receipt(self.local('/v1/chat/completions',_body(payload)))


def local_chooser(server,models,backend,tag,*,cpu_only=False):
    return cycling(lambda:_load(server,models,backend,tag,cpu_only=cpu_only))


def _flags(cpu_only):
    flags = FLAGS.copy()
    if cpu_only:
        for name,value in (('-ngl','0'),('-b','128'),('-ub','64'),('-t','6')):
            flags[flags.index(name)+1] = value
        flags.remove('--no-host')
        flags.extend(['--device','none','--no-kv-offload','--no-op-offload'])
    return flags


@contextmanager
def cycling(loader):
    """Free a resident server under pressure only between requests."""
    with ExitStack() as stack:
        class Resident:
            def __init__(self):
                self.active = stack.enter_context(loader())
                self.engine = self.active.engine

            def ready(self):
                try:
                    self.active.ready()
                except MemoryPressure:
                    print('Releasing the idle chooser before the next dispatch',flush=True)
                    stack.close()
                    self.active = stack.enter_context(loader())
                    if self.active.engine!=self.engine:
                        raise ValueError('local engine changed during reload')
                    self.active.ready()

            def __call__(self,path,payload=None):
                return self.active(path,payload)

        yield Resident()


@contextmanager
def _load(server,models,backend,tag,*,cpu_only=False):
    """Start only the explicitly requested binary. Release it at the end of the batch."""
    weights,blob = _weights(models,installed_profile(api,tag))
    env = os.environ.copy()
    server,backend = server.resolve(),backend.resolve()
    env['GGML_BACKEND_PATH'] = str(backend)
    env['PATH'] = os.pathsep.join((str(backend.parent),str(server.parent),env.get('PATH','')))
    flags = _flags(cpu_only)
    engine = dict(weights=blob,server=_sha(server),backend=_sha(backend),flags=flags)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    args = [str(server),'-m',str(weights),'--alias',tag,'--host','127.0.0.1','--port',str(port),*flags]
    # Scale the initial host guard to the selected weight file. Retain the
    # same per-dispatch headroom for smaller local choosers.
    size = (weights.stat().st_size+2**20-1)//2**20
    if cpu_only:
        # Read-only file-backed weights, no device copy. Keep separate room for the
        # cache, small compute batches and the ordinary per-dispatch safety margin.
        _check_memory(2400,physical=size+2400)
    else:
        _check_memory(size+1200)
    proc = subprocess.Popen(args,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    try:
        provider = _Provider(port,proc,engine)
        begin = time.perf_counter()
        while time.perf_counter()-begin<120:
            provider.ready()
            try:
                if provider.local('/health',timeout=2).get('status')=='ok':
                    break
            except OSError:
                pass
            time.sleep(0.25)
        else:
            raise ValueError('local chooser startup timed out')
        details = provider.local('/props')
        if (Path(details['model_path']).resolve()!=weights or details['model_alias']!=tag
                or details['total_slots']!=1 or not details.get('chat_template')):
            raise ValueError('wrong local chooser profile')
        engine.update(build=details['build_info'],
                      template=hashlib.sha256(details['chat_template'].encode()).hexdigest())
        print(f"Local text engine {engine['build']} ready after {time.perf_counter()-begin:.3f}s",flush=True)
        yield provider
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=30)
