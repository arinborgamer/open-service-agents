"""Pinned open-source readers. Fixed commands, no shell, no implicit browser login."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile

from .models import text


TOOLS = (
    {'id':'agent-reach', 'name':'Agent Reach', 'repository':'https://github.com/Panniantong/Agent-Reach',
     'revision':'c70ae6da5d39bc90e09ad2ae0575ccc89f31e284', 'license':'MIT',
     'capabilities':'Web search and reading; experimental Instagram profiles and posts. Instagram requires owner-controlled setup.'},
    {'id':'watch-for-me', 'name':'watch-for-me', 'repository':'https://github.com/usedeepmark/watch-for-me',
     'revision':'44e2b71a64a4a0a515eff80404a8fd205637b3e9', 'license':'MIT',
     'capabilities':'Video frame extraction. Dashboard speech uses a separate small local Whisper model; no cloud transcription key is required.'},
    {'id':'claude-eyes', 'name':'Claude Eyes', 'repository':'https://github.com/moritzkremb/claude-eyes',
     'revision':'a5409613b2bfba96147efbebb6c92b400fe305c8', 'license':'MIT',
     'capabilities':'Local video indexing, contact sheets and OCR. Local speech needs whisper.cpp and a speech model.'},
)


def root():
    return Path(os.environ.get('OSA_TOOLS_DIR', Path(__file__).resolve().parents[1] / '.local' / 'tools')).resolve()


def executable(tool):
    folder, name = {'agent-reach':('agent-reach-env','agent-reach'), 'claude-eyes':('eyes-env','eyes')}[tool]
    return root() / folder / ('Scripts' if os.name == 'nt' else 'bin') / (name + ('.exe' if os.name == 'nt' else ''))


def watch_script():
    return root() / 'watch-for-me' / 'skills' / 'watch-for-me' / 'scripts' / 'watch.py'


def catalog():
    records = []
    for tool in TOOLS:
        available = watch_script().is_file() and bool(shutil.which('uv')) if tool['id']=='watch-for-me' else executable(tool['id']).is_file()
        records.append({**tool, 'installed':available})
    return {'tools':records, 'search_provider':os.environ.get('OSA_SEARCH_PROVIDER','agent-reach'),
            'instagram_enabled':os.environ.get('OSA_INSTAGRAM_ENABLED')=='true',
            'speech_enabled':os.environ.get('OSA_VIDEO_SPEECH_ENABLED')=='true',
            'payment_provider':'Whop', 'payment_currency':'USD',
            'note':'Open-source software is free to install. Hosted search has limits; compute, downloads and account eligibility still apply.'}


def child_env(extra=None):
    # Provider keys, owner tokens and custom Python hooks are not inherited by readers.
    allowed = {'PATH','SYSTEMROOT','WINDIR','COMSPEC','TEMP','TMP','USERPROFILE','HOME',
               'HOMEDRIVE','HOMEPATH','APPDATA','LOCALAPPDATA','PROGRAMFILES','PROGRAMFILES(X86)',
               'LANG','LC_ALL','SSL_CERT_FILE','SSL_CERT_DIR','UV_CACHE_DIR','HF_HOME'}
    result = {k:v for k,v in os.environ.items() if k.upper() in allowed}
    result['PYTHONIOENCODING'] = 'utf-8'
    result['PYTHONUTF8'] = '1'
    if extra:
        result.update(extra)
    return result


def run_tool(args, timeout=45, extra_env=None):
    """Bounded execution; terminate descendants on timeout (ASR can spawn a worker)."""
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        options = {'creationflags':subprocess.CREATE_NO_WINDOW} if os.name=='nt' else {'start_new_session':True}
        process = subprocess.Popen([str(a) for a in args], stdout=stdout, stderr=stderr,
                                   stdin=subprocess.DEVNULL, shell=False, env=child_env(extra_env), **options)
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            if os.name=='nt':
                subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'], stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW, timeout=15)
            else:
                # watch-for-me owns nested process groups: let its SIGTERM handler
                # cancel those before escalating the outer process group.
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=12)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=15)
            raise ValueError('Reader timed out. Saved material is unchanged; retry a shorter input.') from None
        stdout.seek(0)
        raw = stdout.read(4_000_001)
        if len(raw)>4_000_000:
            raise ValueError('Reader output exceeded its size limit.')
        return process.returncode, raw.decode('utf-8',errors='replace')


def reach(channel, action, value, limit=10):
    binary = executable('agent-reach')
    if not binary.is_file():
        raise ValueError('Install the pinned readers with scripts/install_readers.py first.')
    if (channel,action) not in (('web','search'),('instagram','profile'),('instagram','posts'),('instagram','search')):
        raise ValueError('Unsupported reader action.')
    if channel=='instagram' and os.environ.get('OSA_INSTAGRAM_ENABLED')!='true':
        raise ValueError('Instagram session access is off. Complete owner-controlled Agent Reach login/setup before enabling it.')
    args = [binary,channel,action,'--timeout','30']
    if action in ('search','posts'):
        args += ['--limit',str(limit)]
    args += ['--',text(value,'reader query',300)]
    code, raw = run_tool(args)
    try:
        result = json.loads(raw)
    except (ValueError, TypeError):
        raise ValueError('Agent Reach returned an unreadable response.') from None
    if not isinstance(result,dict):
        raise ValueError('Agent Reach returned an invalid result object.')
    if code or result.get('ok') is not True:
        error=result.get('error')
        status=error.get('code') if isinstance(error,dict) else None
        message = {'RATE_LIMITED':'Search provider rate limit reached. Wait before retrying.',
                   'NEED_SETUP':'The selected reader needs owner setup before it can run.',
                   'NEED_LOGIN':'The selected reader needs an owner-controlled login.'}.get(status,
                   'Reader request failed. Check local setup and upstream availability.')
        raise ValueError(message)
    items = result.get('items')
    if not isinstance(items,list):
        raise ValueError('Reader response is missing its result list.')
    return items[:limit]


def search(query):
    from .discovery import public_url
    records = []
    for item in reach('web','search',query):
        if not isinstance(item,dict) or not item.get('url'):
            continue
        try:
            public_url(item['url'])
        except ValueError:
            continue
        records.append({'title':str(item.get('title') or item['url'])[:300], 'url':item['url'],
                        'text':str(item.get('text') or '')[:2000], 'rights':'public_reference',
                        'evidence_type':'agent_reach_search'})
    return records
