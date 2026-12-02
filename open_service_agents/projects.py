"""Permissioned creator projects. No network, sending, publishing, or payment actions."""
import json
import hashlib
import math
import os
import re
import shutil
import time
import uuid

from . import models, product_design
from .discovery import profile_identity, public_url


STATUSES = ('shortlist', 'ready_to_pitch', 'contacted', 'discussion', 'agreed', 'production', 'review',
            'launched', 'declined', 'opt-out')
PRODUCTION = ('production', 'review', 'launched')
BRIEF_FIELDS = ('name', 'profile_url', 'product_title', 'audience', 'problem', 'format', 'chapter_count', 'design', 'creative_brief', 'visual_reviews', 'full_auto')


def _optional(data, name, limit):
    value = data.get(name, '')
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f'{name} must be text, at most {limit} characters.')
    return value.strip()


def _read(db, project_id):
    row = db.execute('SELECT * FROM creator_projects WHERE id=?', (project_id,)).fetchone()
    if not row:
        raise ValueError('Unknown creator project.')
    return {**json.loads(row['content']), 'id': row['id'], 'version': row['version'],
            'updated': row['updated']}


def _version(project, expected):
    if type(expected) is not int or project['version'] != expected:
        raise ValueError('This project changed. Refresh it before saving.')


def _sources(db, project_id):
    return [{'id': row['id'], **json.loads(row['content'])} for row in db.execute(
        'SELECT * FROM creator_sources WHERE project_id=? ORDER BY created,id', (project_id,))]


def _activity(db, project_id, message):
    db.execute('INSERT INTO creator_activity VALUES(?,?,?,?)',
               (uuid.uuid4().hex, project_id, message, time.time()))


def _write(db, project):
    clean = {k: v for k, v in project.items() if k not in ('id', 'version', 'updated')}
    db.execute('UPDATE creator_projects SET content=?,version=version+1,updated=? WHERE id=?',
               (json.dumps(clean), time.time(), project['id']))


def _invalidate_edition(project):
    project.update(job_id=None, job_version=None, approval_notes='', approval_digest='')


def _edition_digest(db, job_id):
    job = db.execute('SELECT brief FROM jobs WHERE id=?', (job_id,)).fetchone()
    if not job:
        return ''
    artifacts = {r['stage']: json.loads(r['content']) for r in db.execute(
        'SELECT stage,content FROM artifacts WHERE job_id=?', (job_id,))}
    return hashlib.sha256(json.dumps({'brief': json.loads(job['brief']), 'artifacts': artifacts},
                                     sort_keys=True).encode()).hexdigest()


def _suppress_contacts(db, project):
    if project['status'] not in ('declined', 'opt-out'):
        return
    for row in db.execute('SELECT id,profile_url,content FROM leads').fetchall():
        if profile_identity(row['profile_url']) != profile_identity(project['profile_url']):
            continue
        lead = json.loads(row['content'])
        lead['status'] = 'declined'
        db.execute('UPDATE leads SET content=?,updated=? WHERE id=?', (json.dumps(lead), time.time(), row['id']))
        if lead.get('email'):
            db.execute('INSERT OR REPLACE INTO suppressions VALUES(?,?)',
                       (lead['email'], 'creator project: ' + project['status']))
            db.execute("UPDATE mail SET state='cancelled' WHERE recipient=? AND state IN ('draft','approved') AND id NOT LIKE 'delivery_%'",
                       (lead['email'],))


def get(store, project_id):
    with store.connect() as db:
        project = _read(db, project_id)
        project['sources'] = _sources(db, project_id)
        project['activity'] = [dict(r) for r in db.execute(
            'SELECT message,created FROM creator_activity WHERE project_id=? ORDER BY created DESC LIMIT 30',
            (project_id,))]
    if project.get('job_id'):
        job = store.job(project['job_id'])
        project['job_state'] = job['state']
        project['job_provider'] = job['provider']
    return project


def listing(store):
    with store.connect() as db:
        projects = []
        for row in db.execute('SELECT * FROM creator_projects ORDER BY updated DESC LIMIT 1000'):
            item = {**json.loads(row['content']), 'id': row['id'], 'version': row['version'], 'updated': row['updated']}
            item['source_count'] = db.execute('SELECT COUNT(*) FROM creator_sources WHERE project_id=?',
                                              (row['id'],)).fetchone()[0]
            projects.append(item)
    return projects


def save(store, data):
    if not isinstance(data, dict):
        raise ValueError('Supply a project object.')
    profile = models.text(data.get('profile_url'), 'creator profile URL', 2048)
    public_url(profile)  # Validation only; never fetch a profile implicitly.
    status = data.get('status', 'shortlist')
    if status not in STATUSES:
        raise ValueError('Unknown creator stage.')
    share = data.get('creator_share_bps', 6000)
    if type(share) is not int or not 0 <= share <= 10000:
        raise ValueError('Creator share must be 0-10000 basis points.')
    clean = {'name': models.text(data.get('name'), 'creator name', 150), 'profile_url': profile,
             'product_title': models.text(data.get('product_title'), 'product title', 300),
             'audience': models.text(data.get('audience'), 'audience', 500),
             'problem': models.text(data.get('problem'), 'reader problem', 1000),
             'format': data.get('format', 'ebook'), 'chapter_count': data.get('chapter_count', 3),
             'status': status, 'creator_share_bps': share}
    affiliate_code = _optional(data, 'whop_affiliate_code', 100)
    if affiliate_code and not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', affiliate_code):
        raise ValueError('Whop affiliate code may contain only letters, digits, hyphens and underscores.')
    clean['whop_affiliate_code'] = affiliate_code
    if clean['format'] not in ('ebook', 'workbook', 'course', 'coaching'):
        raise ValueError('Choose a supported product format.')
    if type(clean['chapter_count']) is not int or not 3 <= clean['chapter_count'] <= 12:
        raise ValueError('Choose 3-12 chapters.')
    for key, limit in (('agreement_notes', 3000), ('approval_notes', 2000), ('next_action', 500), ('notes', 3000)):
        clean[key] = _optional(data, key, limit)
    if status in ('agreed', *PRODUCTION) and not clean['agreement_notes']:
        raise ValueError('Record the adult-signed agreement reference and responsibilities first.')
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if data.get('id'):
            old = _read(db, data['id'])
            _version(old, data.get('version'))
            if 'creator_share_bps' not in data:
                clean['creator_share_bps']=old['creator_share_bps']
            if 'whop_affiliate_code' not in data:
                clean['whop_affiliate_code']=old.get('whop_affiliate_code','')
            if 'creative_brief' in data:
                clean['creative_brief'] = models.creative_brief(data['creative_brief'])
            elif 'creative_brief' in old:
                clean['creative_brief'] = old['creative_brief']
            if 'design' in data:
                requested_design=product_design.validate(data['design'])
                if 'design' in old or requested_design != product_design.DEFAULT:
                    clean['design']=requested_design
            elif 'design' in old:
                clean['design']=old['design']
            clean.update(id=old['id'], job_id=old.get('job_id'), job_version=old.get('job_version'),
                         approval_digest=old.get('approval_digest', ''),
                         visual_reviews=old.get('visual_reviews', []), full_auto=old.get('full_auto', {}))
            if any(clean.get(k) != old.get(k) for k in BRIEF_FIELDS):
                _invalidate_edition(clean)
            if status in PRODUCTION:
                _brief(clean, _sources(db, old['id']))
            if clean['approval_notes'] and clean['approval_notes'] != old['approval_notes']:
                ready = db.execute('SELECT state FROM jobs WHERE id=?', (clean.get('job_id'),)).fetchone()
                if not ready or ready['state'] != 'ready':
                    raise ValueError('Complete the linked draft before recording final creator approval.')
                clean['approval_digest'] = _edition_digest(db, clean['job_id'])
                from .storage import freeze_edition
                freeze_edition(db,clean['job_id'])
                db.execute('INSERT INTO creator_reviews VALUES(?,?,?,?,?,?)',
                           (uuid.uuid4().hex, old['id'], clean['job_id'], clean['approval_digest'],
                            'Operator recorded: '+clean['approval_notes'], time.time()))
            if not clean['approval_notes']:
                clean['approval_digest'] = ''
            if status in ('review', 'launched'):
                job = db.execute('SELECT state,provider,brief FROM jobs WHERE id=?', (clean.get('job_id'),)).fetchone()
                if not job or job['state'] != 'ready':
                    raise ValueError('Complete the linked product draft before review or launch.')
                if json.loads(job['brief']) != _brief(clean, _sources(db, old['id'])):
                    raise ValueError('The linked draft is outdated. Generate a new edition before review.')
                if status == 'launched' and (not clean['approval_notes'] or job['provider'] == 'demo'):
                    raise ValueError('A real draft and recorded creator approval are required to record a launch.')
                if status == 'launched' and clean['approval_digest'] != _edition_digest(db, clean['job_id']):
                    raise ValueError('The draft changed after approval. Record fresh creator approval of the current files.')
            _write(db, clean)
            if old['status'] != status:
                _activity(db, old['id'], f"Stage changed from {old['status']} to {status} (operator recorded).")
            else:
                _activity(db, old['id'], 'Project details updated.')
            project_id = old['id']
        else:
            if status in PRODUCTION:
                raise ValueError('Save the project and its permitted sources before production.')
            project_id = uuid.uuid4().hex
            clean['design']=product_design.validate(data.get('design',product_design.NEW_DEFAULT))
            if 'creative_brief' in data:
                clean['creative_brief'] = models.creative_brief(data['creative_brief'])
            clean['visual_reviews'] = []
            clean['full_auto'] = {}
            clean.update(job_id=None, job_version=None, approval_digest='')
            if clean['approval_notes']:
                raise ValueError('Complete a product before recording final creator approval.')
            db.execute('INSERT INTO creator_projects VALUES(?,?,1,?)', (project_id, json.dumps(clean), time.time()))
            _activity(db, project_id, 'Creator project created. No message sent.')
        _suppress_contacts(db, clean)
    return get(store, project_id)


def source(store, data):
    clean = {'title': models.text(data.get('title'), 'source title', 300),
             'url': models.text(data.get('url'), 'source URL', 2048),
             'text': models.text(data.get('text'), 'source text / transcript', 5000),
             'rights': data.get('rights'), 'kind': data.get('kind', 'notes'),
             'permission_note': _optional(data, 'permission_note', 2000)}
    public_url(clean['url'])
    if clean['rights'] not in ('owned', 'permission', 'licensed', 'public_reference'):
        raise ValueError('Choose the source usage basis.')
    if clean['kind'] not in ('notes', 'caption', 'transcript', 'article'):
        raise ValueError('Choose a supported source type.')
    if clean['rights'] in ('permission', 'licensed') and not clean['permission_note']:
        raise ValueError('Record where permission or a commercial-use license was granted.')
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        project = _read(db, data.get('project_id'))
        _version(project, data.get('version'))
        if project['status'] in ('review', 'launched'):
            raise ValueError('Move this project back to production before changing sources.')
        if len(_sources(db, project['id'])) >= 20:
            raise ValueError('At most 20 sources per project.')
        sid = uuid.uuid4().hex
        db.execute('INSERT INTO creator_sources VALUES(?,?,?,?)', (sid, project['id'], json.dumps(clean), time.time()))
        _invalidate_edition(project)
        _write(db, project)
        _activity(db, project['id'], 'Source added: ' + clean['title'])
    return get(store, project['id'])


def remove_source(store, data):
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        project = _read(db, data.get('project_id'))
        _version(project, data.get('version'))
        if project['status'] in PRODUCTION:
            raise ValueError('Move back to discussion before removing production sources.')
        if db.execute('DELETE FROM creator_sources WHERE id=? AND project_id=?',
                      (data.get('source_id'), project['id'])).rowcount != 1:
            raise ValueError('Unknown project source.')
        _invalidate_edition(project)
        _write(db, project)
        _activity(db, project['id'], 'Source removed. Existing generated editions retain their source snapshot.')
    return get(store, project['id'])


def attach_visual_review(store, data):
    """Explicitly approve one completed frames-only review for a linked project."""
    if not isinstance(data, dict) or data.get('approved') is not True:
        raise ValueError('Explicitly approve this visual review before attaching it.')
    project_id = data.get('project_id')
    task_id = data.get('task_id')
    if not isinstance(task_id, str) or not task_id:
        raise ValueError('Choose a completed Reel visual review.')
    from . import media
    task = media.get(store, task_id)
    if task['state'] != 'ready' or task['payload'].get('mode') not in ('frames', 'speech'):
        raise ValueError('Only completed visual observations can be attached.')
    if task['payload'].get('project_id') != project_id:
        raise ValueError('This Reel review was not queued for the selected creator project.')
    if task['payload'].get('rights') not in ('owned', 'permission', 'licensed'):
        raise ValueError('Use a Reel review with creator permission or a suitable usage license.')
    review = task['result'].get('visual_review')
    if not isinstance(review, dict) or not isinstance(review.get('text'), str) or not review['text'].strip():
        raise ValueError('This task has no completed visual observations to attach.')
    observations = review['text'].strip()[:8000]
    summary_match = re.search(r'(?ims)^#{0,6}\s*(?:visual summary|key visual takeaways|visual takeaways)\s*:?[ \t]*\n(.*?)(?=^#{1,6}\s|\Z)', observations)
    takeaways = (summary_match.group(1).strip() if summary_match else '')[:1800]
    if not takeaways:
        takeaways = 'Review the timestamped observations below; the model supplied no separate summary.'
    timestamps = review.get('timestamps', [])
    if (not isinstance(timestamps, list) or not timestamps or len(timestamps) > 10 or
            any(type(t) not in (int, float) or not math.isfinite(t) or t < 0 for t in timestamps)):
        raise ValueError('The visual review timestamps are invalid.')
    record = {'task_id': task_id, 'title': str(task['result'].get('title') or 'Reel visual review')[:300],
              'reel_url': task['payload']['url'], 'rights': task['payload']['rights'],
              'permission_note': task['payload'].get('permission_note', '')[:2000],
              'provider': str(review.get('provider', ''))[:30], 'model': str(review.get('model', ''))[:100],
              'timestamps': timestamps, 'observations': observations, 'takeaways': takeaways,
              'approved_at': time.time()}
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        project = _read(db, project_id)
        _version(project, data.get('version'))
        if project['status'] in PRODUCTION:
            raise ValueError('Move this project back to discussion before attaching new visual evidence.')
        reviews = project.setdefault('visual_reviews', [])
        if not any(item.get('task_id') == task_id for item in reviews):
            source_count = db.execute('SELECT COUNT(*) FROM creator_sources WHERE project_id=?', (project_id,)).fetchone()[0]
            if source_count + len(reviews) >= 20:
                raise ValueError('Remove an existing source or Reel review before attaching another (limit 20).')
            reviews.append(record)
            project['visual_reviews'] = reviews
            _invalidate_edition(project)
            _write(db, project)
            _activity(db, project_id, 'Operator approved and attached Reel visual evidence for product planning.')
    return get(store, project_id)


def full_auto_analysis(creator, query, review):
    """Create a provisional product concept and pitch from public, visible evidence only."""
    from .brand import CONTACT_EMAIL
    name = models.text(creator.get('name') or 'there', 'creator name', 150)
    niche = models.text(creator.get('niche') or query, 'creator niche', 500)
    notes = models.text(creator.get('audience_notes') or 'No public audience details found; validate directly with the creator.', 'public profile context', 2000)
    observation = ''
    visual_text = ''
    timestamps = []
    visual_summary = ''
    if isinstance(review, dict):
        visual_text = models.text(review.get('text') or '', 'visual review', 8000)
        timestamps = review.get('timestamps') or []
        summary_match = re.search(r'(?ims)^#{0,6}\s*(?:visual summary|key visual takeaways|visual takeaways)\s*:?[ \t]*\n(.*?)(?=^#{1,6}\s|\Z)', visual_text)
        visual_summary = (summary_match.group(1).strip() if summary_match else '')[:1000]
        for line in visual_text.splitlines():
            clean = line.strip().lstrip('-*• ').strip()
            if re.search(r'(?:\d{1,2}:\d{2}|\d+(?:\.\d+)?\s*s)\b', clean) and len(clean) > 12:
                observation = clean[:280]
                break
        if not observation:
            for line in visual_text.splitlines():
                clean = line.strip().lstrip('-*• ').strip()
                if clean and not clean.startswith('#') and len(clean) > 25:
                    observation = clean[:280]
                    break
    if not observation:
        raise ValueError('A specific timestamped visual observation is required for a pitch draft.')
    words = (niche + ' ' + notes + ' ' + observation).lower()
    high_fit = ('fitness', 'saas', 'ai builder', 'video edit', 'finance', 'productivity',
                'design', 'educat', 'coach', 'photograph', 'cooking', 'language')
    pain_signals = ('struggle', 'mistake', 'problem', 'pain point', 'confusing', 'overwhelm', 'hard to', 'avoid', 'stuck')
    offer_signals = ('course', 'template', 'consult', 'program', 'workshop', 'membership', 'paid offer', 'coaching')
    audience_signals = ('followers', 'students', 'clients', 'customers', 'community', 'subscribers')
    niche_score = 20 if any(term in words for term in high_fit) else 0
    visual_score = 25 if timestamps and visual_text else 0
    pain_score = 20 if any(term in words for term in pain_signals) else 0
    offer_score = 15 if any(term in words for term in offer_signals) else (8 if 'coach' in words else 0)
    profile_score = 20 if any(term in notes.lower() for term in audience_signals) else 0
    score = min(100, niche_score + visual_score + pain_score + offer_score + profile_score)
    rationale = (f'{score}/100 provisional: scored from niche, visible content, audience/pain and offer signals. '
                 'Follower count, engagement, revenue and Reel age are unverified; validate fit in conversation.')
    format_name = 'workbook' if any(term in words for term in ('step', 'checklist', 'routine', 'workflow', 'tutorial')) else 'ebook'
    angle = ('Turn the visible ' + observation + ' into a creator-led, practical resource; '
             'confirm the audience problem, examples and format with the creator before production.')
    product_brief = (f'RESEARCH CONCEPT ONLY — not approved product content.\nNiche hypothesis: {niche}\n'
                     f'Public context to validate: {notes[:500] or "No audience metrics or pain points verified."}\n'
                     f'Visual signal: {visual_summary or observation}\nSuggested format: {format_name}\nProduct angle: {angle}\n'
                     'Creator permission and editorial approval are required before adapting content or generating a sale-ready product.')
    pitch = (f'Hi {name}, I noticed your Reel’s visual sequence: “{observation}” '
             f'It made me wonder whether a creator-led {format_name} could help your audience with a practical next step. '
             'There’s $0 upfront. We’d use Whop checkout in USD and discuss a 60% creator / 40% sW1TE split '
             'for eligible sales attributed to your affiliate code. '
             f'Open to a short discovery call? You can reach us at {CONTACT_EMAIL}.')
    return {'score':score, 'rationale':rationale, 'product_brief':product_brief,
            'pitch_draft':pitch, 'visual_observation':observation,
            'visual_summary':visual_summary, 'review_observations':visual_text,
            'review_timestamps':timestamps,
            'review_provider':str(review.get('provider',''))[:30], 'review_model':str(review.get('model',''))[:100]}


def save_full_auto_result(store, project_id, expected_version, result):
    if not isinstance(result, dict) or type(result.get('score')) is not int or not 0 <= result['score'] <= 100:
        raise ValueError('Full-Auto result needs a 0-100 fit score.')
    saved = {'score':result['score'],
             'rationale':models.text(result.get('rationale'), 'fit rationale', 500),
             'product_brief':models.text(result.get('product_brief'), 'product concept', 6000),
             'pitch_draft':models.text(result.get('pitch_draft'), 'pitch draft', 1500),
             'visual_observation':models.text(result.get('visual_observation'), 'visual observation', 300),
             'visual_summary':str(result.get('visual_summary') or '')[:1000],
             'review_observations':str(result.get('review_observations') or '')[:8000],
             'review_timestamps':result.get('review_timestamps') or [],
             'review_provider':str(result.get('review_provider') or '')[:30],
             'review_model':str(result.get('review_model') or '')[:100],
             'review_status':result.get('review_status', 'complete'),
             'reviewed_reel':result.get('reviewed_reel', '')}
    timestamps = saved['review_timestamps']
    if (not isinstance(timestamps, list) or len(timestamps) > 10 or
            any(type(value) not in (int, float) or not math.isfinite(value) or value < 0 for value in timestamps)):
        raise ValueError('Full-Auto visual timestamps are invalid.')
    if saved['review_status'] not in ('complete', 'skipped', 'quota_paused'):
        raise ValueError('Unknown Full-Auto review state.')
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        project = _read(db, project_id)
        _version(project, expected_version)
        project['full_auto'] = saved
        project['status'] = 'ready_to_pitch' if saved['review_status'] == 'complete' and saved['score'] >= 60 else 'shortlist'
        _write(db, project)
        _activity(db, project_id, 'Full-Auto prepared a research-only brief and unsent pitch draft.')
    return get(store, project_id)


def _brief(project, sources):
    if not project.get('agreement_notes'):
        raise ValueError('Record the adult-signed creator agreement before production.')
    if any(s['rights'] == 'public_reference' for s in sources):
        raise ValueError('Public-reference notes are for research. Obtain adaptation permission before production.')
    brief_sources = list(sources)
    visual_reviews = project.get('visual_reviews', [])
    if not brief_sources and not visual_reviews:
        raise ValueError('Add creator-authorized source notes, a transcript, or an approved visual Reel review first.')
    if len(brief_sources) + len(visual_reviews) > 20:
        raise ValueError('This project has too many sources and Reel reviews for one product brief.')
    for review in visual_reviews:
        text = ('Approved visual-only Reel evidence. Use only visible frames; this contains no audio or transcript. '
                'Infer style, hooks, pacing and audience pain points only where the observations support them. '
                'Mark uncertain points as hypotheses.\n\nKey visual takeaways:\n' + review['takeaways'] +
                '\n\nTimestamped observations:\n' + review['observations'])
        brief_sources.append({'title': review['title'][:300], 'url': review['reel_url'],
                              'text': text[:5000], 'rights': review['rights']})
    creative_brief = dict(project.get('creative_brief') or {})
    brief_data = {'id': 'creator-' + project.get('id', 'draft'), 'topic': project['product_title'],
                  'audience': project['audience'], 'problem': project['problem'], 'format': project['format'],
                  'chapter_count': project['chapter_count'], 'sources': brief_sources,
                  **({'creative_brief':creative_brief} if creative_brief else {}),
                  **({'design':product_design.resolve(project['design'],project['profile_url'])} if 'design' in project else {}),
                  'creators': [{'name': project['name'], 'profile_url': project['profile_url'],
                                'niche': project['problem'][:500], 'audience_notes': project['audience']}]}
    return models.brief(brief_data)


def generate(store, data):
    name = data.get('provider', 'ollama')
    if name not in ('ollama', 'cloudflare', 'gemini', 'demo'):
        raise ValueError('Unknown model provider.')
    if name in ('cloudflare','gemini'):
        from .providers import provider
        provider(name)
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        project = _read(db, data.get('id'))
        _version(project, data.get('version'))
        if project['status'] not in ('agreed', 'production'):
            raise ValueError('Record an agreement and move to agreed before queuing a product.')
        if project.get('job_id') and not data.get('new_edition'):
            return {'id': project['job_id'], 'existing': True}
        brief = _brief(project, _sources(db, project['id']))
        job_id = uuid.uuid4().hex
        db.execute('INSERT INTO jobs(id,request_key,brief,provider,available,created) VALUES(?,?,?,?,?,?)',
                   (job_id, job_id, json.dumps(brief, sort_keys=True), name, time.time(), time.time()))
        db.execute('INSERT INTO creator_editions VALUES(?,?)',(job_id,project['id']))
        project.update(job_id=job_id, job_version=project['version'], status='production', approval_notes='', approval_digest='')
        _write(db, project)
        _activity(db, project['id'], f'Product draft queued with {name}. Sources saved as an edition snapshot.')
    return {'id': job_id, 'existing': False}


def fork_edition(store, data):
    """A linked editable copy, with the approved edition retained unchanged."""
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        p=_read(db,data.get('id'));_version(p,data.get('version'))
        job=db.execute('SELECT * FROM jobs WHERE id=?',(p.get('job_id'),)).fetchone()
        if not job or job['state']!='ready':raise ValueError('Complete a draft before creating an editable edition.')
        jid=uuid.uuid4().hex
        db.execute("INSERT INTO jobs(id,request_key,brief,provider,state,available,created) VALUES(?,?,?,?,'ready',?,?)",
                   (jid,jid,job['brief'],job['provider'],time.time(),time.time()))
        db.execute('INSERT INTO artifacts SELECT ?,stage,content FROM artifacts WHERE job_id=?',(jid,job['id']))
        db.execute('INSERT INTO creator_editions VALUES(?,?)',(jid,p['id']))
        p.update(job_id=jid,job_version=p['version'],approval_notes='',approval_digest='',status='production')
        _write(db,p);_activity(db,p['id'],'Editable edition created. The previous edition is preserved.')
    return get(store,p['id'])


def readiness():
    """Presence/configuration only: never contact a provider or reveal a credential."""
    from . import integrations
    reach_installed = integrations.executable('agent-reach').is_file()
    payments_configured = os.environ.get('WHOP_ACCOUNT_ID') == 'biz_Q7Svq5Q5prY27w' and bool(os.environ.get('WHOP_API_KEY'))
    email_configured = all(os.environ.get(k) for k in ('OSA_FROM_EMAIL', 'OSA_SMTP_HOST'))
    instagram_enabled = os.environ.get('OSA_INSTAGRAM_ENABLED') == 'true'
    configured_url = os.environ.get('OSA_PUBLIC_URL', 'http://127.0.0.1:8787')
    from urllib.parse import urlsplit
    public = urlsplit(configured_url)
    return {'https_address_configured': public.scheme == 'https' and bool(public.hostname),
        'owner_steps': [
            {'id': 'payments', 'name': 'Whop storefront and checkout', 'state': 'Details saved' if payments_configured else 'Needs you',
             'detail': 'Whop hosts checkout and digital delivery. Workspace readiness does not verify account or product approval, affiliate attribution, checkout, or settlement.',
             'help': 'Set Up Payments.cmd checks WHOP_API_KEY and the Whop workspace in the ignored root .env without changing it. Configure and test the Whop webhook separately.'},
            {'id': 'email', 'name': 'Your business email', 'state': 'Details saved' if email_configured else 'Needs you',
             'detail': 'Choose the address creators will hear from. Sending is ' + ('enabled; verify the mailbox before use.' if os.environ.get('OSA_MAIL_ENABLED') == 'true' else 'off.'),
             'help': 'Use a dedicated address if you want to separate business from personal messages. Connect and test the mailbox before enabling sending; only reviewed messages with an appropriate contact basis may be sent.'},
            {'id': 'instagram', 'name': 'Your Instagram identity', 'state': 'Access enabled' if instagram_enabled else 'Not connected',
             'detail': 'A separate business account is optional. You can start now with creator-supplied notes or transcripts.',
             'help': 'Account login does not grant automated access to other creators. Use an appropriately permitted API route and creator content permission. Session access remains separate from discovery and source intake.'}
        ], 'checks': [
          {'name': 'Product writing', 'state': 'details saved' if os.environ.get('OSA_GEMINI_API_KEY') else 'local', 'detail': 'Choose local AI, Cloudflare or Gemini. Check model access, project quota and actual draft quality before production.'},
        {'name': 'Creator materials', 'state': 'ready', 'detail': 'Paste permitted notes, captions or transcripts. No Instagram login is needed for supplied text.'},
          {'name': 'Image generation', 'state': 'details saved' if os.environ.get('OSA_GEMINI_API_KEY') or all(os.environ.get(k) for k in ('OSA_CLOUDFLARE_ACCOUNT_ID','OSA_CLOUDFLARE_API_TOKEN')) else 'optional',
           'detail': 'Cloudflare FLUX and Gemini images are supported. Gemini images need separate paid-usage approval. Creator-supplied artwork is also supported.'},
        {'name': 'Creator discovery', 'state': 'installed' if reach_installed else 'not-installed',
         'detail': 'Agent Reach is the default key-free search route. Brave is optional. Hosted search can impose limits.'},
        {'name': 'Email', 'state': 'enabled' if os.environ.get('OSA_MAIL_ENABLED') == 'true' else 'off',
         'detail': 'Only reviewed messages are sent. Sender setup and an authorized contact basis are still required.'},
        {'name': 'Whop', 'state': 'configured' if payments_configured else 'needs-you',
         'detail': 'Configuration presence is not proof of product approval, affiliate attribution, successful checkout, or settlement.'},
        {'name': 'Web & video readers', 'state': 'installed' if reach_installed else 'not-installed',
         'detail': 'See Web & video tools for pinned repos, permission-recorded video tasks and Instagram session readiness.'},
          {'name': 'Hosting', 'state': 'prepared', 'detail': 'Keep your dashboard private. A reachable HTTPS backend is needed for webhooks and delivery links; a public storefront is optional. Independent 24/7 operation needs an online server.'}
    ]}
