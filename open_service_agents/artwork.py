"""Explicit, optional artwork. Missing credentials never select a fake provider."""
import base64
import hashlib
import io
import json
import os
import re
import time
import uuid
import urllib.request
import urllib.error

from . import models, projects
from .storage import edition_locked

MODEL = '@cf/black-forest-labs/flux-1-schnell'
STEPS = 4
OUTPUT_BOUNDS = (768, 1024)
DAILY_ATTEMPT_LIMIT = 100


class ArtworkBudgetError(ValueError):
    """Controlled local budget/remote quota messages, safe for operator display."""


def _budget_scope():
    account = os.environ.get('OSA_CLOUDFLARE_ACCOUNT_ID','').lower()
    return hashlib.sha256(account.encode()).hexdigest(), time.strftime('%Y-%m-%d',time.gmtime(time.time()))


def _cloudflare_budget(store):
    scope, day = _budget_scope()
    with store.connect() as db:
        row = db.execute('SELECT attempts,paused FROM cloudflare_artwork_days WHERE account_hash=? AND utc_day=?',(scope,day)).fetchone()
    attempts, paused = (row['attempts'],bool(row['paused'])) if row else (0,False)
    return {'utc_day':day,'attempts_today':attempts,'daily_attempt_limit':DAILY_ATTEMPT_LIMIT,
            'remaining_attempts':max(0,DAILY_ATTEMPT_LIMIT-attempts),'paused':paused,
            'scope':'This app only; not an account-wide Neuron balance.'}


def _cloudflare_image(store, prompt):
    account=os.environ.get('OSA_CLOUDFLARE_ACCOUNT_ID','')
    if not re.fullmatch(r'[a-fA-F0-9]{32}',account) or not os.environ.get('OSA_CLOUDFLARE_API_TOKEN'):
        raise ValueError('Artwork provider is not configured.')
    scope, day = _budget_scope()
    cache_key=hashlib.sha256(json.dumps([scope,MODEL,STEPS,OUTPUT_BOUNDS,'canonical-v2',prompt]).encode()).hexdigest()
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        cached=db.execute('SELECT image FROM artwork_cache WHERE cache_key=?',(cache_key,)).fetchone()
        if cached:return cached['image']
        db.execute('INSERT OR IGNORE INTO cloudflare_artwork_days(account_hash,utc_day) VALUES(?,?)',(scope,day))
        budget=db.execute('SELECT attempts,paused FROM cloudflare_artwork_days WHERE account_hash=? AND utc_day=?',(scope,day)).fetchone()
        if budget['paused']:
            raise ArtworkBudgetError('Cloudflare reported a quota/rate limit. New image requests are paused until the next UTC day; cached images remain available.')
        if budget['attempts'] >= DAILY_ATTEMPT_LIMIT:
            raise ArtworkBudgetError('Daily image request budget reached. New requests resume at 00:00 UTC; cached images remain available.')
        # Reserve before I/O. Timeouts and uncertain outcomes are never refunded or retried.
        db.execute('UPDATE cloudflare_artwork_days SET attempts=attempts+1 WHERE account_hash=? AND utc_day=?',(scope,day))
    try:
        image=_generate(prompt)
    except urllib.error.HTTPError as exc:
        if exc.code != 429:raise
        exc.close()
        with store.connect() as db:
            db.execute('UPDATE cloudflare_artwork_days SET paused=1 WHERE account_hash=? AND utc_day=?',(scope,day))
        raise ArtworkBudgetError('Cloudflare reported a quota/rate limit. New image requests are paused until the next UTC day; no automatic retry was made.') from None
    with store.connect() as db:
        db.execute('INSERT OR IGNORE INTO artwork_cache VALUES(?,?,?)',(cache_key,image,time.time()))
    return image


def status(store):
    with store.connect() as db:
        tasks=[dict(r) for r in db.execute('SELECT id,job_id,state,error,created FROM artwork_tasks ORDER BY created DESC LIMIT 50')]
    from . import gemini
    options = [
        {'id':'cloudflare','name':'Cloudflare FLUX','model':MODEL,
         'configured':bool(os.environ.get('OSA_CLOUDFLARE_ACCOUNT_ID') and os.environ.get('OSA_CLOUDFLARE_API_TOKEN')),
         'note':'Primary provider. Four steps; identical completed requests are cached. Saved files are capped at 768 × 1024.'},
        {'id':'gemini','name':'Gemini image','model':gemini.IMAGE_MODEL,
         'configured':bool(os.environ.get('OSA_GEMINI_API_KEY')) and os.environ.get('OSA_GEMINI_IMAGES_ENABLED')=='true',
         'note':'Paid API usage. Off until an image budget is separately approved.'}]
    return {'provider':'Artwork providers','model':MODEL,'providers':options,'primary_provider':'cloudflare',
            'cloudflare_budget':_cloudflare_budget(store),
            'configured':any(option['configured'] for option in options),
            'tasks':tasks,'note':'Choose a connected provider. Generation uses its quota and needs visual review.'}


def enqueue(store, data):
    from . import gemini
    name = data.get('provider','cloudflare')
    options = {option['id']:option for option in status(store)['providers']}
    if not isinstance(name,str) or name not in options:
        raise ValueError('Choose a supported artwork provider.')
    if not options[name]['configured']:
        raise ValueError('Run Set Up Artwork.cmd for Cloudflare or Set Up Gemini.cmd for Gemini; paid Gemini images also need separate usage approval.')
    if name=='cloudflare' and not re.fullmatch(r'[a-fA-F0-9]{32}',os.environ.get('OSA_CLOUDFLARE_ACCOUNT_ID','')):
        raise ValueError('Check the Cloudflare account ID in private configuration.')
    if name=='gemini':gemini.credential()
    prompt=models.text(data.get('prompt'),'art direction',1500)
    if data.get('reviewed') is not True:
        raise ValueError('Review the art direction and provider usage before generating.')
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        job=db.execute('SELECT * FROM jobs WHERE id=?',(data.get('job_id'),)).fetchone()
        if not job or job['state']!='ready':
            raise ValueError('Complete the product draft before making cover artwork.')
        if edition_locked(db,job['id']) or db.execute(
                "SELECT 1 FROM creator_projects WHERE json_extract(content,'$.job_id')=? AND json_extract(content,'$.approval_digest')!=''", (job['id'],)).fetchone():
            raise ValueError('This edition is approved. Create a new draft edition before changing its artwork.')
        existing=db.execute("SELECT id FROM artwork_tasks WHERE job_id=? AND state IN ('queued','running')",(job['id'],)).fetchone()
        if existing:return {'id':existing['id'],'existing':True}
        if db.execute('SELECT COUNT(*) FROM artwork_tasks WHERE created>?',(time.time()-3600,)).fetchone()[0]>=12:
            raise ValueError('Hourly artwork limit reached. Review the existing images before generating more.')
        aid=uuid.uuid4().hex
        db.execute('INSERT INTO artwork_tasks(id,job_id,prompt,digest,created) VALUES(?,?,?,?,?)',
                   (aid,job['id'],prompt,projects._edition_digest(db,job['id']),time.time()))
        db.execute('INSERT INTO artwork_task_providers VALUES(?,?,?)',(aid,name,options[name]['model']))
    return {'id':aid,'existing':False}


def _generate(prompt):
    account=os.environ.get('OSA_CLOUDFLARE_ACCOUNT_ID','')
    token=os.environ.get('OSA_CLOUDFLARE_API_TOKEN','')
    if not re.fullmatch(r'[a-fA-F0-9]{32}',account) or not token:
        raise ValueError('Artwork provider is not configured.')
    # The published Schnell input schema has no width/height controls. Do not send
    # unsupported dimensions or claim local resizing reduces provider compute.
    payload={'prompt':'Create a polished editorial illustration for a digital product. No text, lettering, logos or watermarks. '+prompt,'steps':STEPS}
    url='https://api.cloudflare.com/client/v4/accounts/'+account+'/ai/run/'+MODEL
    request=urllib.request.Request(url,data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=120) as response:
        raw=response.read(8_000_001)
        if len(raw)>8_000_000:raise ValueError('Artwork response exceeded its size limit.')
        if response.headers.get_content_type().startswith('image/'):
            return _canonical(raw,OUTPUT_BOUNDS)
    result=json.loads(raw)
    if result.get('success') is False:raise ValueError('Artwork provider rejected the request.')
    image=result.get('result',{}).get('image')
    if not isinstance(image,str):raise ValueError('Artwork provider did not return an image.')
    return _canonical(base64.b64decode(image,validate=True),OUTPUT_BOUNDS)


def _canonical(raw,bounds=(1600,1600)):
    from PIL import Image
    with Image.open(io.BytesIO(raw)) as image:
        if image.format not in ('PNG','JPEG','WEBP') or image.width*image.height>16_000_000:
            raise ValueError('Unsupported image format or dimensions.')
        image.load()
        image=image.convert('RGB');image.thumbnail(bounds,Image.Resampling.LANCZOS)
        out=io.BytesIO();image.save(out,format='JPEG',quality=90)
    return base64.b64encode(out.getvalue()).decode('ascii')


def run_one(store):
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        # Network requests are never automatically retried: a timeout may already consume provider quota.
        db.execute("UPDATE artwork_tasks SET state='failed',error='Interrupted image request. Check provider usage before making another request.',lease_token=NULL WHERE state='running' AND lease_until<?",(time.time(),))
        task=db.execute("SELECT t.*,p.provider,p.model FROM artwork_tasks t LEFT JOIN artwork_task_providers p ON p.task_id=t.id WHERE t.state='queued' ORDER BY t.created LIMIT 1").fetchone()
        if not task:return None
        token=uuid.uuid4().hex
        db.execute("UPDATE artwork_tasks SET state='running',lease_token=?,lease_until=? WHERE id=?",(token,time.time()+180,task['id']))
    try:
        with store.connect() as db:
            if edition_locked(db,task['job_id']) or projects._edition_digest(db,task['job_id'])!=task['digest']:
                raise ValueError('This edition changed or was approved before artwork generation.')
        provider_name=task['provider'] or 'cloudflare'
        if provider_name=='gemini':
            from . import gemini
            image=_canonical(gemini.image(task['prompt'],model=task['model']))
        elif provider_name=='cloudflare':
            image=_cloudflare_image(store,task['prompt'])
        else:
            raise ValueError('Unknown queued artwork provider.')
        with store.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            current=db.execute('SELECT * FROM artwork_tasks WHERE id=?',(task['id'],)).fetchone()
            if current['state']!='running' or current['lease_token']!=token:return task['id']
            if projects._edition_digest(db,task['job_id'])!=task['digest'] or edition_locked(db,task['job_id']) or db.execute(
                    "SELECT 1 FROM creator_projects WHERE json_extract(content,'$.job_id')=? AND json_extract(content,'$.approval_digest')!=''",(task['job_id'],)).fetchone():
                raise ValueError('Edition changed or was approved while artwork was being generated.')
            brief=json.loads(db.execute('SELECT brief FROM jobs WHERE id=?',(task['job_id'],)).fetchone()['brief'])
            content={'title':'Cover illustration','body':'AI-generated illustration. Review visual quality, rights and suitability before publication.',
                     'citations':[brief['sources'][0]['id']],'provider':provider_name,'model':task['model'] or MODEL,'image':image,'mime':'image/jpeg'}
            db.execute('INSERT OR REPLACE INTO artifacts VALUES(?,?,?)',(task['job_id'],'cover_art',json.dumps(content)))
            db.execute("UPDATE artwork_tasks SET state='ready',lease_token=NULL WHERE id=?",(task['id'],))
    except Exception as exc:
        error=str(exc) if isinstance(exc,ArtworkBudgetError) else 'Artwork could not be attached. Check provider connection, quota and whether the edition changed; no replacement image was inserted.'
        with store.connect() as db:
            db.execute("UPDATE artwork_tasks SET state='failed',lease_token=NULL,error=? WHERE id=? AND lease_token=?",
                       (error,task['id'],token))
    return task['id']
