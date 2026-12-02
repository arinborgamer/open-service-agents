"""Operator-only dashboard operations, sharing the CLI's durable state."""
import json
import os
import random
import re
import threading
import time
import uuid
from . import campaigns, collaboration, creative, discovery, integrations, mail, media, models, payments, projects, quality, storefront
from .providers import provider, search
from .exports import pdf_available


_FULL_AUTO_LOCK = threading.Lock()
_FULL_AUTO_THREAD = None
_FULL_AUTO_STOP = None


def _auto_event(store, kind, message, project_id=None):
    with store.connect() as db:
        discovery._auto_tables(db)
        db.execute('INSERT INTO full_auto_events VALUES(?,?,?,?,?)',
                   (uuid.uuid4().hex, kind, str(message)[:500], project_id, time.time()))


def _auto_config(store):
    with store.connect() as db:
        discovery._auto_tables(db)
        db.execute('INSERT OR IGNORE INTO full_auto_config(id) VALUES(1)')
        return dict(db.execute('SELECT * FROM full_auto_config WHERE id=1').fetchone())


def _auto_update(store, **values):
    allowed = {'opted_in', 'running', 'seed', 'cycle_cap', 'daily_cap', 'paused_reason'}
    if set(values) - allowed:
        raise ValueError('Unsupported Full-Auto setting.')
    with store.connect() as db:
        discovery._auto_tables(db)
        db.execute('INSERT OR IGNORE INTO full_auto_config(id) VALUES(1)')
        assignments = ','.join(f'{key}=?' for key in values)
        db.execute(f'UPDATE full_auto_config SET {assignments},updated=? WHERE id=1',
                   (*values.values(), time.time()))


def _auto_day_start():
    now = time.localtime()
    return time.mktime((now.tm_year, now.tm_mon, now.tm_mday, 0, 0, 0, now.tm_wday, now.tm_yday, now.tm_isdst))


def _auto_daily_count(store):
    with store.connect() as db:
        discovery._auto_tables(db)
        return db.execute('SELECT COUNT(*) FROM full_auto_runs WHERE created>=?', (_auto_day_start(),)).fetchone()[0]


def full_auto_status(store):
    global _FULL_AUTO_THREAD
    config = _auto_config(store)
    with _FULL_AUTO_LOCK:
        alive = bool(_FULL_AUTO_THREAD and _FULL_AUTO_THREAD.is_alive())
    if config['running'] and not alive:
        config['running'] = 0
        config['paused_reason'] = 'Studio restarted; press Start to resume.'
        _auto_update(store, running=0, paused_reason=config['paused_reason'])
    with store.connect() as db:
        events = [dict(row) for row in db.execute(
            'SELECT id,kind,message,project_id,created FROM full_auto_events ORDER BY created DESC LIMIT 30')]
    queue = [p for p in projects.listing(store) if p.get('status') == 'ready_to_pitch' and p.get('full_auto', {}).get('pitch_draft')]
    queue.sort(key=lambda p: (-p.get('full_auto', {}).get('score', 0), p.get('updated', 0)))
    return {'opted_in': bool(config['opted_in']), 'running': bool(config['running'] and alive),
            'concurrency':1,
            'stopping': bool(config['running'] and alive and _FULL_AUTO_STOP and _FULL_AUTO_STOP.is_set()),
            'seed':config['seed'], 'cycle_cap':config['cycle_cap'], 'daily_cap':config['daily_cap'],
            'today_count':_auto_daily_count(store), 'paused_reason':config['paused_reason'],
            'events':events, 'queue':[{'id':p['id'],'name':p['name'],'product_title':p['product_title'],
                'score':p['full_auto']['score'],'rationale':p['full_auto']['rationale'],
                'pitch_draft':p['full_auto']['pitch_draft']} for p in queue[:100]]}


def _instagram_handle(profile_url):
    parsed = discovery.public_url(profile_url)
    if parsed.hostname.lower() not in ('instagram.com', 'www.instagram.com', 'm.instagram.com'):
        return ''
    parts = [part for part in parsed.path.split('/') if part]
    return parts[0] if len(parts) == 1 and parts[0].lower() not in ('reel', 'p', 'stories', 'explore') else ''


def _public_reels(handle):
    if not re.fullmatch(r'[A-Za-z0-9_.]{1,30}', handle):
        return []
    rows = integrations.reach('web', 'search',
                              f'site:instagram.com/{handle}/reel/ OR site:instagram.com/reel/ "{handle}" Instagram', limit=10)
    urls = []
    for row in rows:
        url = row.get('url') if isinstance(row, dict) else None
        if not isinstance(url, str):
            continue
        try:
            canonical = media.video_url(url)
        except ValueError:
            continue
        if not canonical.startswith('https://www.instagram.com/reel/'):
            continue
        path = discovery.public_url(url).path
        snippet = f"{row.get('title', '')} {row.get('text', '')}"
        if not (path.lower().startswith(f'/{handle.lower()}/reel/')
                or re.search(rf'(?<![\w.])@{re.escape(handle)}(?![\w.])', snippet, re.I)):
            continue
        if canonical not in urls:
            urls.append(canonical)
        if len(urls) == 2:
            break
    return urls


def _create_auto_project(store, creator, query):
    name = creator.get('name') or _instagram_handle(creator.get('profile_url', '')) or 'Creator'
    niche = (creator.get('niche') or query).replace('site:instagram.com', '').replace('Reels', '').strip()[:500]
    notes = str(creator.get('audience_notes') or 'No public audience details found; validate directly with the creator.')[:2000]
    return projects.save(store, {'name':name[:150], 'profile_url':creator['profile_url'],
        'product_title':(niche[:260] or 'Creator') + ' resource concept',
        'audience':notes[:500] or 'Creator audience; validate in conversation.',
        'problem':'Possible audience need to validate: practical ' + (niche or 'creator') + ' guidance.',
        'format':'ebook', 'chapter_count':3, 'status':'shortlist', 'notes':
        'Auto-discovered from public search. Research only; no creator permission or agreement recorded.'})


def _record_auto_run(store, profile_key, project_id, state):
    now = time.time()
    with store.connect() as db:
        discovery._auto_tables(db)
        db.execute('INSERT INTO full_auto_runs VALUES(?,?,?,?,?,?) ON CONFLICT(profile_key) DO UPDATE SET '
                   'project_id=COALESCE(excluded.project_id,full_auto_runs.project_id),status=excluded.status,updated=excluded.updated',
                   (uuid.uuid4().hex, profile_key, project_id, state, now, now))


def _auto_skip_result(reason, reel_url='', review_status='skipped'):
    return {'score':0, 'rationale':'Not scored: '+reason,
        'product_brief':'Research skipped. No creator-specific product concept was prepared because an accessible Reel review was unavailable. Confirm permission and source material with the creator first.',
        'pitch_draft':'Not drafted: no timestamped visual observation is available to reference.',
        'visual_observation':'No accessible visual observation.', 'review_status':review_status, 'reviewed_reel':reel_url}


def _process_auto_creator(store, creator, query, stop_event):
    if stop_event.is_set():
        return 'stopped', None
    handle = _instagram_handle(creator.get('profile_url', ''))
    if not handle:
        try:
            key = discovery.profile_identity(creator.get('profile_url', ''))
            _record_auto_run(store, key, None, 'skipped')
        except ValueError:
            pass
        _auto_event(store, 'skipped', 'Skipped: search result was not a public Instagram creator profile.')
        return 'skipped', None
    project = _create_auto_project(store, creator, query)
    profile_key = discovery.profile_identity(project['profile_url'])
    _record_auto_run(store, profile_key, project['id'], 'discovered')
    _auto_event(store, 'discovered', 'Found '+project['name']+' from '+query, project['id'])
    try:
        reels = _public_reels(handle)
    except Exception as exc:
        reels = []
        reason = (str(exc)[:200] if isinstance(exc,ValueError) else 'Public Reel search was unavailable.')
    else:
        reason = 'No publicly accessible recent Reel was found.'
    if not reels:
        projects.save_full_auto_result(store, project['id'], project['version'], _auto_skip_result(reason))
        _auto_event(store, 'skipped', 'Reel review skipped: '+reason, project['id'])
        return 'skipped', project['id']
    if stop_event.is_set():
        return 'stopped', project['id']
    for reel_url in reels:
        if stop_event.is_set():
            return 'stopped', project['id']
        try:
            result = media.review_public_reel(store, reel_url, force_gemini=True)
            break
        except media.RateLimitError:
            _record_auto_run(store, profile_key, project['id'], 'quota_paused')
            projects.save_full_auto_result(store, project['id'], project['version'],
                _auto_skip_result('Gemini Free Tier quota reached. This creator was not retried; review manually after quota recovery.',
                                  reel_url, review_status='quota_paused'))
            _auto_event(store, 'paused', 'Quota reached while reviewing this creator; the project was saved for manual follow-up and will not be auto-retried.', project['id'])
            raise
        except (ValueError, OSError) as exc:
            reason = str(exc)[:200] if isinstance(exc, ValueError) else 'The Reel reader could not access this public video.'
    else:
        projects.save_full_auto_result(store, project['id'], project['version'], _auto_skip_result(reason, reel_url))
        _auto_event(store, 'skipped', 'Reel review unavailable: '+reason, project['id'])
        return 'skipped', project['id']
    review = result['visual_review']
    analysis = projects.full_auto_analysis({**creator, 'niche':query}, query, review)
    analysis.update(review_status='complete', reviewed_reel=reel_url)
    saved = projects.save_full_auto_result(store, project['id'], project['version'], analysis)
    _auto_event(store, 'scored', f"Fit {analysis['score']}/100 · {analysis['rationale']}", saved['id'])
    _record_auto_run(store, profile_key, project['id'], 'reviewed')
    return 'reviewed', project['id']


def _full_auto_cycle(store, stop_event, seed, cycle_cap, daily_cap, delay=None):
    if stop_event.is_set():
        return 0
    remaining = max(0, daily_cap - _auto_daily_count(store))
    if remaining == 0:
        return 0
    query, creators = discovery.discover_auto_creators(store, seed, limit=10)
    _auto_event(store, 'keyword', f'Auto keyword: {query} · {len(creators)} new candidates')
    cap = min(5, max(1, int(cycle_cap)), remaining)
    processed = 0
    pause = delay or (lambda seconds, event: event.wait(seconds))
    for creator in creators:
        if stop_event.is_set() or processed >= cap or _auto_daily_count(store) >= daily_cap:
            break
        profile_key = discovery.profile_identity(creator['profile_url'])
        _record_auto_run(store, profile_key, None, 'processing')
        try:
            result, project_id = _process_auto_creator(store, creator, query, stop_event)
        except media.RateLimitError:
            raise
        except Exception as exc:
            result, project_id = 'skipped', None
            message = str(exc)[:200] if isinstance(exc,ValueError) else 'Creator research could not be completed.'
            _auto_event(store, 'skipped', 'Creator skipped: '+message)
        _record_auto_run(store, profile_key, project_id, result)
        if result == 'stopped':
            break
        if result != 'duplicate':
            processed += 1
        if not stop_event.is_set() and _auto_daily_count(store) < daily_cap:
            pause(random.uniform(8, 15), stop_event)
    return processed


def _full_auto_loop(store, stop_event):
    try:
        while not stop_event.is_set():
            config = _auto_config(store)
            if not config['opted_in']:
                break
            if _auto_daily_count(store) >= min(15, config['daily_cap']):
                _auto_update(store, paused_reason='Daily creator cap reached; start again after the local day changes.')
                _auto_event(store, 'paused', 'Paused: daily creator cap reached.')
                break
            try:
                count = _full_auto_cycle(store, stop_event, config['seed'], config['cycle_cap'], config['daily_cap'])
            except media.RateLimitError:
                _auto_update(store, paused_reason='Gemini Free Tier returned 429 RESOURCE_EXHAUSTED. No retry was made.')
                _auto_event(store, 'paused', 'Paused: Gemini Free Tier quota reached (429 RESOURCE_EXHAUSTED).')
                break
            except Exception as exc:
                _auto_event(store, 'skipped', 'Cycle stopped safely: '+(str(exc)[:200] if isinstance(exc, ValueError) else 'reader or search service unavailable.'))
                stop_event.wait(30)
                continue
            if not count and not stop_event.is_set():
                stop_event.wait(30)
    finally:
        reason = 'Stopped by operator.' if stop_event.is_set() else _auto_config(store)['paused_reason']
        _auto_update(store, running=0, paused_reason=reason)


def start_full_auto(store, data):
    global _FULL_AUTO_THREAD, _FULL_AUTO_STOP
    config = _auto_config(store)
    if not config['opted_in'] and data.get('gemini_free_tier_opt_in') is not True:
        raise ValueError('Confirm the one-time Gemini Free Tier visual-review opt-in first.')
    cycle_cap = data.get('cycle_cap', 5)
    daily_cap = data.get('daily_cap', 15)
    if type(cycle_cap) is not int or not 1 <= cycle_cap <= 5 or type(daily_cap) is not int or not 1 <= daily_cap <= 15:
        raise ValueError('Use a cycle cap from 1-5 and a daily cap from 1-15.')
    seed = data.get('seed', '')
    seed = models.text(seed, 'optional broad niche seed', 120) if seed else ''
    _auto_update(store, opted_in=1, running=1, seed=seed, cycle_cap=cycle_cap, daily_cap=daily_cap, paused_reason='')
    with _FULL_AUTO_LOCK:
        if _FULL_AUTO_THREAD and _FULL_AUTO_THREAD.is_alive():
            already_running = True
        else:
            already_running = False
            _FULL_AUTO_STOP = threading.Event()
            _FULL_AUTO_THREAD = threading.Thread(target=_full_auto_loop, args=(store, _FULL_AUTO_STOP),
                                                 name='sW1TE-full-auto', daemon=True)
            _FULL_AUTO_THREAD.start()
    if already_running:
        return full_auto_status(store)
    _auto_event(store, 'started', 'Full-Auto started with sequential processing and hard caps.')
    return full_auto_status(store)


def stop_full_auto(store):
    global _FULL_AUTO_STOP
    with _FULL_AUTO_LOCK:
        stop_event = _FULL_AUTO_STOP
        alive = bool(_FULL_AUTO_THREAD and _FULL_AUTO_THREAD.is_alive())
    if alive and stop_event:
        stop_event.set()
        _auto_update(store, paused_reason='Stop requested; current review will finish before the loop exits.')
        _auto_event(store, 'stopping', 'Stop requested; no new creator will start.')
    else:
        _auto_update(store, running=0, paused_reason='Stopped by operator.')
    return full_auto_status(store)


def rows(store, sql, args=()):
    with store.connect() as db:
        return [dict(r) for r in db.execute(sql, args)]


def get(store, path):
    if path == '/v1/full-auto':
        return full_auto_status(store)
    if path == '/v1/operations':
        from . import operations
        return operations.status(store)
    if path.startswith('/v1/revenue-split/'):
        return payments.revenue_split(store,path[len('/v1/revenue-split/'):])
    if path == '/v1/artwork':
        from . import artwork
        return artwork.status(store)
    if path == '/v1/collaboration':
        return collaboration.listing(store)
    if path.startswith('/v1/collaboration/'):
        return collaboration.owner_snapshot(store, path[len('/v1/collaboration/'):])
    if path == '/v1/product-designs':
        from .product_design import catalog
        return catalog()
    if path == '/v1/readers':
        return integrations.catalog()
    if path == '/v1/video-tasks':
        return media.listing(store)
    if path == '/v1/creator-projects':
        return projects.listing(store)
    if path.startswith('/v1/creator-projects/'):
        return projects.get(store, path[len('/v1/creator-projects/'):])
    if path == '/v1/readiness':
        return projects.readiness()
    if path == '/v1/templates':
        return list(storefront.TEMPLATES)
    if path == '/v1/creative':
        return creative.list_tasks(store)
    if path.startswith('/v1/quality/'):
        return quality.report(store.job(path[len('/v1/quality/'):]))
    if path == '/v1/overview':
        return {'jobs': store.jobs(), 'ledger': payments.ledger(store), 'configuration': {
            'model': os.environ.get('OSA_MODEL','granite4:3b'), 'payment_mode': os.environ.get('OSA_PAYMENT_MODE','demo'),
            'payments': bool(os.environ.get('WHOP_API_KEY') and os.environ.get('WHOP_ACCOUNT_ID') == 'biz_Q7Svq5Q5prY27w'), 'mail': os.environ.get('OSA_MAIL_ENABLED') == 'true',
            'inbox': os.environ.get('OSA_IMAP_ENABLED') == 'true', 'search': integrations.executable('agent-reach').is_file() if os.environ.get('OSA_SEARCH_PROVIDER','agent-reach')=='agent-reach' else bool(os.environ.get('BRAVE_API_KEY')),
            'youtube': bool(os.environ.get('OSA_YOUTUBE_API_KEY')), 'pdf': pdf_available()}}
    if path == '/v1/leads':
        return [{'id': r['id'], **json.loads(r['content'])} for r in rows(store, 'SELECT * FROM leads ORDER BY updated DESC LIMIT 300')]
    if path == '/v1/research':
        return [{'id': r['id'], **json.loads(r['content'])} for r in rows(store, 'SELECT * FROM research ORDER BY created DESC LIMIT 100')]
    if path == '/v1/campaigns':
        return campaigns.metrics(store)
    if path == '/v1/mail':
        return rows(store, 'SELECT m.*,cm.campaign_id,cm.variant FROM mail m LEFT JOIN campaign_mail cm ON cm.mail_id=m.id ORDER BY m.due DESC LIMIT 300')
    if path == '/v1/replies':
        return rows(store, 'SELECT * FROM replies ORDER BY created DESC LIMIT 200')
    if path == '/v1/products':
        return rows(store, 'SELECT p.*,s.published FROM products p LEFT JOIN storefronts s ON s.product_id=p.id')
    if path == '/v1/storefronts':
        return [{**r, 'content': json.loads(r['content'])} for r in rows(store, 'SELECT * FROM storefronts')]
    if path == '/v1/orders':
        return rows(store, 'SELECT id,product_id,email,amount,currency,state,mode,created FROM orders ORDER BY created DESC LIMIT 300')
    if path == '/v1/analytics':
        return {'page_requests': rows(store, 'SELECT product_id,page,SUM(count) requests FROM visits GROUP BY product_id,page'),
                'orders': rows(store, 'SELECT product_id,mode,state,COUNT(*) orders,SUM(amount) amount_minor,currency FROM orders GROUP BY product_id,mode,state,currency'),
                'note': 'Page requests include repeats and bots. Orders are not net settlements. No visitors are individually tracked.'}
    if path == '/v1/advisor':
        return [{**r, 'answer': json.loads(r['answer'])} for r in rows(store, 'SELECT * FROM advisor ORDER BY created DESC LIMIT 50')]
    raise KeyError(path)


def post(store, path, data):
    if path == '/v1/full-auto/start':
        return start_full_auto(store, data)
    if path == '/v1/full-auto/stop':
        return stop_full_auto(store)
    if path == '/v1/storefronts/preview':
        return storefront.editor_preview(store,data)
    if path == '/v1/artwork':
        from . import artwork
        return artwork.enqueue(store,data)
    if path == '/v1/collaboration/invite':
        return collaboration.invite(store, data)
    if path == '/v1/collaboration/revoke':
        return collaboration.revoke(store, data)
    if path == '/v1/collaboration/message':
        return collaboration.send_message(store, data.get('project_id'), data, actor='operator')
    if path == '/v1/collaboration/meeting':
        return collaboration.decide_meeting(store, data)
    if path == '/v1/collaboration/retry':
        return collaboration.retry_assistant(store, data)
    if path == '/v1/video-tasks':
        return media.enqueue(store,data)
    if path == '/v1/creator-projects':
        return projects.save(store, data)
    if path == '/v1/creator-projects/visual-review/attach':
        return projects.attach_visual_review(store, data)
    if path == '/v1/creator-sources':
        return projects.source(store, data)
    if path == '/v1/creator-sources/remove':
        return projects.remove_source(store, data)
    if path == '/v1/creator-projects/generate':
        return projects.generate(store, data)
    if path == '/v1/creator-projects/fork':
        return projects.fork_edition(store,data)
    if path == '/v1/storefronts/template':
        return storefront.template(store, data['product_id'], data['template_id'])
    if path == '/v1/creative/outlines':
        return creative.enqueue(store, 'outlines', data)
    if path == '/v1/creative/revision':
        return creative.enqueue(store, 'revision', data)
    if path == '/v1/creative/select':
        return creative.select_outline(store, data['id'], data['variant'])
    if path == '/v1/creative/apply':
        return creative.apply_revision(store, data['id'])
    if path == '/v1/creative/retry':
        return creative.retry(store, data['id'])
    if path == '/v1/jobs/fork':
        return {'id': store.fork_draft(data['id'])}
    if path == '/v1/leads':
        return discovery.save_lead(store, data)
    if path == '/v1/discover':
        return discovery.discover_creators(data.get('query'), data.get('source','agent-reach'))
    if path == '/v1/research/search':
        return search(models.text(data.get('query'), 'query', 300), backend=data.get('provider'))
    if path == '/v1/readers/instagram':
        return integrations.reach('instagram',data.get('action','profile'),data.get('query'))
    if path in ('/v1/research/fetch','/v1/research/youtube'):
        reader = discovery.read_youtube if path.endswith('/youtube') else discovery.read_source
        result = reader(data.get('url'), data.get('rights','public_reference'))
        rid = uuid.uuid4().hex
        with store.connect() as db:
            db.execute('INSERT INTO research VALUES(?,?,?)', (rid, json.dumps(result), time.time()))
        return {'id': rid, **result}
    if path == '/v1/research/save':
        clean = models.brief({'id':'source','topic':'source','audience':'research','problem':'reference','sources':[data]})['sources'][0]
        clean.pop('id', None)
        rid = uuid.uuid4().hex
        with store.connect() as db:
            db.execute('INSERT INTO research VALUES(?,?,?)', (rid, json.dumps(clean), time.time()))
        return {'id': rid, **clean}
    if path == '/v1/artifacts/edit':
        return store.edit_artifact(data['job_id'], data['stage'], data['artifact'], expected=data.get('expected'))
    if path == '/v1/jobs/retry':
        return {'id': store.retry(data['id'])}
    if path == '/v1/campaigns':
        return campaigns.create(store, data)
    if path == '/v1/mail/approve':
        mail.approve(store, data['id'])
        return {'state':'approved'}
    if path == '/v1/mail/cancel':
        with store.connect() as db:
            changed = db.execute("UPDATE mail SET state='cancelled' WHERE id=? AND state IN ('draft','approved')", (data['id'],)).rowcount
            if changed != 1:
                raise ValueError('Only a draft or approved unsent message can be cancelled.')
        return {'state':'cancelled'}
    if path == '/v1/mail/edit':
        body = models.text(data.get('body'), 'message body', 15000)
        subject = models.text(data.get('subject'), 'subject', 200)
        if '\n' in subject or '\r' in subject:
            raise ValueError('Subject cannot contain line breaks.')
        with store.connect() as db:
            if db.execute("UPDATE mail SET subject=?,body=? WHERE id=? AND state='draft'", (subject, body, data['id'])).rowcount != 1:
                raise ValueError('Only unapproved drafts can be edited.')
        return {'state':'draft'}
    if path == '/v1/inbox/sync':
        return campaigns.sync_inbox(store)
    if path == '/v1/replies/label':
        if data.get('status') not in ('interested','not-interested','opt-out','automatic'):
            raise ValueError('Unknown reply label.')
        with store.connect() as db:
            if db.execute('UPDATE replies SET status=? WHERE id=?', (data['status'],data['id'])).rowcount != 1:
                raise ValueError('Unknown reply.')
        return {'status':data['status']}
    if path == '/v1/suppress':
        mail.suppress(store, data['email'], 'operator opt-out')
        return {'state':'suppressed'}
    if path == '/v1/storefronts':
        return storefront.configure(store, data)
    if path == '/v1/advisor':
        job = store.job(data['job_id'])
        question = models.text(data.get('question'), 'question', 2000)
        response = provider(data.get('provider','ollama')).generate('advice',
            'Answer the business question based on the supplied evidence and draft. Distinguish facts from hypotheses. Give a next experiment, not earnings promises. Never impersonate a real person.',
            {'brief':job['brief'], 'question':question, 'draft_titles':{k:v['title'] for k,v in job['artifacts'].items()}})
        answer = models.artifact(response, {s['id'] for s in job['brief']['sources']})
        rid = uuid.uuid4().hex
        with store.connect() as db:
            db.execute('INSERT INTO advisor VALUES(?,?,?,?,?)', (rid,job['id'],question,json.dumps(answer),time.time()))
        return {'id':rid,'answer':answer}
    raise KeyError(path)
