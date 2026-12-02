"""Scoped creator collaboration. No sending, payments, publication or calendar tools."""
import hashlib
import json
import re
import secrets
import time
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import models, product_design, projects


PUBLIC_FIELDS = ('id', 'version', 'name', 'product_title', 'audience', 'problem', 'format',
                 'chapter_count', 'design', 'creative_brief', 'status')
EDIT_FIELDS = ('product_title', 'audience', 'problem', 'format', 'chapter_count', 'design', 'creative_brief')


def _key(data):
    key = data.get('request_key')
    if not isinstance(key, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{16,80}', key):
        raise ValueError('Supply a unique request key before sending.')
    return key


def _hash(token):
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        raise PermissionError('Creator access required.')
    return hashlib.sha256(token.encode()).hexdigest()


def authenticate(store, token):
    with store.connect() as db:
        row = db.execute('SELECT project_id FROM creator_access WHERE token_hash=? AND expires>?',
                         (_hash(token), time.time())).fetchone()
    if not row:
        raise PermissionError('Creator link expired or was revoked.')
    return row['project_id']


def invite(store, data):
    """Operator-only. Return the token once; never persist its plaintext."""
    days = data.get('days', 14)
    if type(days) is not int or not 1 <= days <= 30:
        raise ValueError('Choose 1-30 days for creator access.')
    token = secrets.token_urlsafe(32)
    expires = time.time() + days * 86400
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        project = projects._read(db, data.get('project_id'))
        projects._version(project, data.get('version'))
        db.execute('INSERT OR REPLACE INTO creator_access VALUES(?,?,?)',
                   (project['id'], _hash(token), expires))
        projects._activity(db, project['id'], 'Private creator link issued. Previous link revoked. No invitation sent.')
    return {'token': token, 'expires': expires, 'path': '/creator#' + token}


def revoke(store, data):
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        project = projects._read(db, data.get('project_id'))
        projects._version(project, data.get('version'))
        db.execute('DELETE FROM creator_access WHERE project_id=?', (project['id'],))
        projects._activity(db, project['id'], 'Creator access revoked.')
    return {'revoked': True}


def _messages(db, project_id):
    recent=[dict(r) for r in db.execute(
        'SELECT rowid AS sequence,id,actor,body,needs_owner,created FROM creator_messages WHERE project_id=? '
        'ORDER BY created DESC,rowid DESC LIMIT 150', (project_id,))]
    pending=[dict(r) for r in db.execute(
        'SELECT rowid AS sequence,id,actor,body,needs_owner,created FROM creator_messages WHERE project_id=? AND needs_owner=1 '
        'ORDER BY created,rowid LIMIT 30', (project_id,))]
    ordered=sorted({r['id']:r for r in recent+pending}.values(),key=lambda r:(r['created'],r['sequence']))
    return [{k:v for k,v in r.items() if k!='sequence'} for r in ordered]


def _meetings(db, project_id):
    return [dict(r) for r in db.execute('SELECT * FROM creator_meetings WHERE project_id=? ORDER BY created DESC,rowid DESC LIMIT 100',
                                       (project_id,))]


def _message(db, project_id, actor, body, needs_owner=False, request_key=None):
    mid = uuid.uuid4().hex
    db.execute('INSERT INTO creator_messages(id,project_id,actor,body,needs_owner,created,request_key) '
               'VALUES(?,?,?,?,?,?,?)', (mid, project_id, actor, body, int(needs_owner), time.time(), request_key))
    return mid


def snapshot(store, project_id):
    """Explicit allowlist, never a redacted copy of the operator object."""
    with store.connect() as db:
        db.execute('BEGIN')
        p = projects._read(db, project_id)
        result = {k: p[k] for k in PUBLIC_FIELDS if k in p}
        result['sources'] = [{k: s[k] for k in ('id', 'title', 'url', 'kind', 'text', 'rights')}
                             for s in projects._sources(db, project_id)]
        result['messages'] = _messages(db, project_id)
        result['meetings'] = _meetings(db, project_id)
        result['assistant'] = [dict(r) for r in db.execute(
            'SELECT id,state,error FROM creator_assistant_tasks WHERE project_id=? ORDER BY created DESC,rowid DESC LIMIT 10', (project_id,))]
        result['draft'] = None
        if p.get('job_id'):
            job = db.execute('SELECT id,state,provider FROM jobs WHERE id=?', (p['job_id'],)).fetchone()
            if job:
                stages = {r['stage']: json.loads(r['content']) for r in db.execute(
                    'SELECT stage,content FROM artifacts WHERE job_id=?', (job['id'],))
                    if re.fullmatch(r'chapter_\d+|transformation', r['stage'])}
                digest = projects._edition_digest(db, job['id'])
                result['draft'] = {**dict(job), 'sections': stages, 'digest': digest,
                                   'approved': bool(digest) and p.get('approval_digest') == digest}
    return result


def owner_snapshot(store, project_id):
    data = snapshot(store, project_id)
    with store.connect() as db:
        access = db.execute('SELECT expires FROM creator_access WHERE project_id=?', (project_id,)).fetchone()
        tasks=[{**dict(r),'result':json.loads(r['result'])} for r in db.execute(
            'SELECT id,state,error,result,message_id FROM creator_assistant_tasks WHERE project_id=? ORDER BY created DESC,rowid DESC LIMIT 10',(project_id,))]
    return {'messages': data['messages'], 'meetings': data['meetings'], 'assistant': tasks,
            'access_expires': access['expires'] if access else None}


def listing(store):
    with store.connect() as db:
        return {'needs_answer': [dict(r) for r in db.execute(
            'SELECT m.id,m.project_id,m.body,m.created FROM creator_messages m WHERE needs_owner=1 ORDER BY created LIMIT 200')],
            'meetings': [dict(r) for r in db.execute(
                "SELECT * FROM creator_meetings WHERE state='requested' ORDER BY created LIMIT 100")]}


def save_brief(store, project_id, data):
    p = projects.get(store, project_id)
    projects._version(p, data.get('version'))
    previous = {**p, 'design': p.get('design', product_design.DEFAULT),
                'creative_brief': models.creative_brief(p.get('creative_brief', {}))}
    submitted = {key: data[key] for key in EDIT_FIELDS if key in data}
    if 'design' in submitted:
        submitted['design'] = product_design.validate(submitted['design'])
    if 'creative_brief' in submitted:
        submitted['creative_brief'] = models.creative_brief(submitted['creative_brief'])
    for key in ('product_title', 'audience', 'problem'):
        if isinstance(submitted.get(key), str):
            submitted[key] = submitted[key].strip()
    changes = {key: value for key, value in submitted.items()
               if type(value) is not type(previous.get(key)) or value != previous.get(key)}
    # A new draft is required when an approved or in-review brief is changed.
    if changes:
        projects.save(store, {**p, **changes, 'version': data['version'],
                              'status': 'agreed' if p['status'] in projects.PRODUCTION else p['status'],
                              'approval_notes': ''})
    return snapshot(store, project_id)


def add_material(store, project_id, data):
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        p = projects._read(db, project_id)
        projects._version(p, data.get('version'))
        title = models.text(data.get('title'), 'material title', 300)
        text = models.text(data.get('text'), 'original material', 5000)
        if data.get('authorized') is not True:
            raise ValueError('Confirm you own or can authorize adaptation of this material.')
        if len(projects._sources(db, project_id)) >= 20:
            raise ValueError('This collaboration already has 20 sources. Ask the team to organize them.')
        sid = uuid.uuid4().hex
        source = {'title': title, 'text': text, 'url': p['profile_url'], 'kind': 'notes', 'rights': 'permission',
                  'permission_note': 'Creator authorized adaptation through their private workspace.'}
        db.execute('INSERT INTO creator_sources VALUES(?,?,?,?)', (sid, project_id, json.dumps(source), time.time()))
        projects._invalidate_edition(p)
        if p['status'] in projects.PRODUCTION:
            p['status'] = 'agreed'
        projects._write(db, p)
        projects._activity(db, project_id, 'Creator added original material: ' + title)
        _message(db, project_id, 'assistant', 'Your extra material is saved. The team needs to create a new draft using it.', True)
    return snapshot(store, project_id)


def edit_section(store, project_id, data):
    stage = data.get('stage', '')
    if not isinstance(stage, str) or not re.fullmatch(r'chapter_\d+|transformation', stage):
        raise ValueError('Choose a product section.')
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        p = projects._read(db, project_id)
        projects._version(p, data.get('version'))
        job = db.execute('SELECT * FROM jobs WHERE id=?', (p.get('job_id'),)).fetchone()
        if not job or job['state'] != 'ready' or job['id'] != data.get('job_id'):
            raise ValueError('Wait for a completed draft and refresh before editing.')
        if data.get('digest') != projects._edition_digest(db, job['id']):
            raise ValueError('This edition changed. Refresh before saving your edit.')
        old = db.execute('SELECT content FROM artifacts WHERE job_id=? AND stage=?', (job['id'], stage)).fetchone()
        if not old:
            raise ValueError('Unknown product section.')
        brief = json.loads(job['brief'])
        clean = models.artifact(data.get('artifact'), {s['id'] for s in brief['sources']})
        clean.update(edited_by='creator', stage=stage)
        # Copy in the same transaction: neither an old approval nor a buyer's download is mutated.
        jid = uuid.uuid4().hex
        db.execute("INSERT INTO jobs(id,request_key,brief,provider,state,available,created) VALUES(?,?,?,?,'ready',?,?)",
                   (jid, jid, job['brief'], job['provider'], time.time(), time.time()))
        db.execute('INSERT INTO artifacts SELECT ?,stage,content FROM artifacts WHERE job_id=?', (jid, job['id']))
        db.execute('INSERT INTO creator_editions VALUES(?,?)',(jid,project_id))
        db.execute('INSERT INTO edits VALUES(?,?,?,?,?)', (uuid.uuid4().hex, jid, stage, old['content'], time.time()))
        db.execute('UPDATE artifacts SET content=? WHERE job_id=? AND stage=?', (json.dumps(clean), jid, stage))
        p.update(job_id=jid, job_version=p['version'], approval_notes='', approval_digest='', status='production')
        projects._write(db, p)
        projects._activity(db, project_id, 'Creator edited ' + stage + '. Previous edition preserved; fresh review required.')
    return snapshot(store, project_id)


def approve(store, project_id, data):
    note = models.text(data.get('note'), 'approval note', 1000)
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        p = projects._read(db, project_id)
        projects._version(p, data.get('version'))
        job = db.execute('SELECT state FROM jobs WHERE id=?', (p.get('job_id'),)).fetchone()
        digest = projects._edition_digest(db, p.get('job_id'))
        if not job or job['state'] != 'ready' or data.get('digest') != digest or data.get('job_id') != p['job_id']:
            raise ValueError('Refresh and review the completed current edition before approving.')
        p.update(approval_notes='Creator workspace approval: ' + note, approval_digest=digest, status='review')
        from .storage import freeze_edition
        freeze_edition(db,p['job_id'])
        projects._write(db, p)
        db.execute('INSERT INTO creator_reviews VALUES(?,?,?,?,?,?)',
                   (uuid.uuid4().hex, project_id, p['job_id'], digest, note, time.time()))
        projects._activity(db, project_id, 'Creator approved the exact current edition. Publication remains a separate operator action.')
    return snapshot(store, project_id)


def send_message(store, project_id, data, *, actor='creator'):
    body = models.text(data.get('body'), 'message', 3000)
    key = _key(data)
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        projects._read(db, project_id)
        existing = db.execute('SELECT body FROM creator_messages WHERE project_id=? AND actor=? AND request_key=?',
                              (project_id, actor, key)).fetchone()
        if existing:
            if existing['body'] != body:
                raise ValueError('This request key belongs to a different message.')
        else:
            if actor=='creator' and db.execute('SELECT COUNT(*) FROM creator_messages WHERE project_id=? AND needs_owner=1', (project_id,)).fetchone()[0]>=20:
                raise ValueError('The team has 20 unanswered items for this collaboration. Please wait for a reply before sending more.')
            mid = _message(db, project_id, actor, body, actor == 'creator', key)
            if actor == 'operator':
                reply_to = data.get('reply_to')
                if reply_to:
                    db.execute('UPDATE creator_messages SET needs_owner=0 WHERE id=? AND project_id=?', (reply_to, project_id))
                    db.execute("UPDATE creator_assistant_tasks SET state='cancelled',lease_token=NULL WHERE message_id=? AND project_id=? AND state IN ('queued','running','failed','draft')",
                               (reply_to, project_id))
            else:
                # Sensitive subjects are always routed to the operator, without asking a model to decide authority.
                sensitive = re.search(r'\b(price|pricing|cost|fee|charge|money|dollars?|currency|pay|payment|split|refund|contract|agreement|legal|laws?|tax|meeting|call|schedule|available|discount|guarantee|publish|delete|cancel)\b', body, re.I)
                workflow=None if sensitive else _workflow_answer(body)
                if workflow:
                    _message(db,project_id,'assistant','sW1TE automated assistant: '+workflow)
                    db.execute('UPDATE creator_messages SET needs_owner=0 WHERE id=?',(mid,))
                elif sensitive:
                    _message(db, project_id, 'assistant', 'I’m the sW1TE automated assistant. I’ve sent this to the team for a decision. '
                             'For a call, use Request a meeting; a time is confirmed only after the operator checks availability.')
                else:
                    db.execute('INSERT INTO creator_assistant_tasks(id,project_id,message_id,created) VALUES(?,?,?,?)',
                               (uuid.uuid4().hex, project_id, mid, time.time()))
    return owner_snapshot(store, project_id) if actor == 'operator' else snapshot(store, project_id)


def _workflow_answer(body):
    """Only application-owned facts are sent autonomously; AI prose is an operator draft."""
    if len(body)>240:
        return None
    prefix=r'(?:how (?:do|can|should) i|where (?:do|can) i) '
    for pattern,answer in (
        (r'(?:add|upload|share) (?:my own |my |extra |original |more )?(?:notes|material|a transcript|a document|an example|examples|transcripts|documents)',
         'Open Your material, add a title and your text, confirm that you can authorize its use, then choose Add material. A new draft is needed to incorporate it.'),
        (r'(?:edit|change|revise) (?:the |my |a )?(?:chapter|section|text|exercise)',
         'Open Your product when a draft is ready. Choose a section, edit its text and learning blocks, then save a revised edition. The previous edition stays saved.'),
        (r'(?:download|preview|review) (?:the |my |a )?(?:product|ebook|edition|pack|draft)',
         'Open Your product. Use Preview saved edition to read it or Download pack to get the files. Save your edits first, and approve only the edition you have reviewed.'),
        (r'(?:change|edit|set) (?:the |my )?(?:colour|color|voice|brand|layout|direction)',
         'Open Your direction to edit your voice, teaching goals, cover credit and layout. Save your direction; the team will prepare a new draft when it changes.')):
        if re.fullmatch(prefix+pattern+r'[?.!]*',body.strip(),re.I):return answer
    return None


def request_meeting(store, project_id, data):
    key = _key(data)
    topic = models.text(data.get('topic'), 'meeting topic', 500)
    tz = models.text(data.get('timezone'), 'timezone', 80)
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError('Choose a valid timezone, such as Asia/Kolkata or America/New_York.') from None
    preferences = models.text(data.get('preferences'), 'preferred dates and times', 1000)
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        projects._read(db, project_id)
        old = db.execute('SELECT * FROM creator_meetings WHERE project_id=? AND request_key=?', (project_id, key)).fetchone()
        if old:
            if (old['topic'], old['timezone'], old['preferences']) != (topic, tz, preferences):
                raise ValueError('This request key belongs to a different meeting.')
        else:
            if db.execute("SELECT COUNT(*) FROM creator_meetings WHERE project_id=? AND state='requested'", (project_id,)).fetchone()[0] >= 3:
                raise ValueError('You already have three pending requests. Send a message to update them.')
            db.execute('INSERT INTO creator_meetings(id,project_id,topic,timezone,preferences,state,created,request_key) '
                       "VALUES(?,?,?,?,?,'requested',?,?)", (uuid.uuid4().hex, project_id, topic, tz, preferences, time.time(), key))
            _message(db, project_id, 'assistant', 'Meeting requested. Waiting for the operator to check availability; no time is booked yet.')
            projects._activity(db, project_id, 'Creator requested a meeting. Operator availability required.')
    return snapshot(store, project_id)


def _date(value):
    if not isinstance(value, str):
        raise ValueError('Choose a date and time including a timezone offset.')
    try:
        result = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except ValueError:
        raise ValueError('Choose a valid date and time.') from None
    if result.tzinfo is None:
        raise ValueError('Include a timezone offset in the meeting time.')
    return result.astimezone(timezone.utc)


def decide_meeting(store, data):
    state = data.get('state')
    if state not in ('confirmed', 'declined', 'cancelled'):
        raise ValueError('Confirm, decline or cancel this meeting.')
    response = projects._optional(data, 'response', 1000)
    start = end = location = None
    if state == 'confirmed':
        if data.get('availability_checked') is not True:
            raise ValueError('Check your availability before confirming a meeting.')
        start, end = _date(data.get('starts')), _date(data.get('ends'))
        if start <= datetime.now(timezone.utc) or not 0 < (end - start).total_seconds() <= 4 * 3600:
            raise ValueError('Choose a future meeting lasting at most four hours.')
        location = models.text(data.get('location'), 'meeting link or location', 1000)
        if re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', location) and not location.startswith('https://'):
            raise ValueError('Use an HTTPS meeting link or a plain-text location.')
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        meeting = db.execute('SELECT * FROM creator_meetings WHERE id=?', (data.get('id'),)).fetchone()
        if not meeting or type(data.get('version')) is not int or meeting['version'] != data['version']:
            raise ValueError('This meeting changed. Refresh before responding.')
        if meeting['state'] != 'requested' and not (meeting['state'] == 'confirmed' and state == 'cancelled'):
            raise ValueError('Only a pending request can be confirmed or declined; confirmed meetings can be cancelled.')
        if state=='cancelled' and meeting['state']=='confirmed':
            start,end,location=_date(meeting['starts']),_date(meeting['ends']),meeting['location']
        if state == 'confirmed':
            for other in db.execute("SELECT starts,ends FROM creator_meetings WHERE state='confirmed'"):
                if start < _date(other['ends']) and end > _date(other['starts']):
                    raise ValueError('This time overlaps a confirmed meeting. Choose another slot.')
        db.execute('UPDATE creator_meetings SET state=?,starts=?,ends=?,location=?,response=?,version=version+1 WHERE id=?',
                   (state, start.isoformat() if start else None, end.isoformat() if end else None, location, response, meeting['id']))
        _message(db, meeting['project_id'], 'operator', 'Meeting ' + state + '. ' + response)
        projects._activity(db, meeting['project_id'], 'Meeting ' + state + ' by operator.')
    return owner_snapshot(store, meeting['project_id'])


def run_one(store):
    """One bounded AI reply. It cannot negotiate or execute external actions."""
    from .providers import Ollama
    now = time.time()
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute("UPDATE creator_assistant_tasks SET state='queued',lease_token=NULL WHERE state='running' AND lease_until<?", (now,))
        task = db.execute("SELECT * FROM creator_assistant_tasks WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
        if not task:
            return None
        token = uuid.uuid4().hex
        db.execute("UPDATE creator_assistant_tasks SET state='running',attempts=attempts+1,lease_token=?,lease_until=? WHERE id=?",
                   (token, now + 180, task['id']))
        project = projects._read(db, task['project_id'])
        message = db.execute('SELECT body FROM creator_messages WHERE id=?', (task['message_id'],)).fetchone()['body']
        notes=[{'title':s['title'],'text':s['text'][:700]} for s in projects._sources(db,task['project_id'])[:6]]
        chapter_rows=db.execute('SELECT stage,content FROM artifacts WHERE job_id=? ORDER BY stage', (project.get('job_id'),)).fetchall()
        chapter_notes=[]
        for r in chapter_rows:
            if re.fullmatch(r'chapter_\d+',r['stage']) and len(chapter_notes)<6:
                a=json.loads(r['content']);chapter_notes.append({'title':a['title'],'excerpt':a['body'][:500],
                    'outcome':a.get('learning',{}).get('outcome',''),'checks':a.get('learning',{}).get('checks',[])})
    # Only public project data; no private notes, agreements, keys or operator-wide context.
    context = {k: project[k] for k in PUBLIC_FIELDS if k in project}
    context.update(source_notes=notes,draft_sections=chapter_notes)
    try:
        answer = Ollama().conversation(message, context)
        body = models.text(answer.get('reply'), 'assistant reply', 1800)
        # Free-form AI replies require operator review. A model cannot grant itself business authority.
        error = None
    except Exception:
        body = 'The writing assistant is unavailable. Your message is saved for the team to answer.'
        error = 'Assistant unavailable; check the local model and retry from Studio.'
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        current = db.execute('SELECT state,lease_token FROM creator_assistant_tasks WHERE id=?', (task['id'],)).fetchone()
        pending=db.execute('SELECT needs_owner FROM creator_messages WHERE id=?',(task['message_id'],)).fetchone()
        if current['state'] != 'running' or current['lease_token'] != token or not pending['needs_owner']:
            return task['id']
        if projects._read(db,task['project_id'])['version']!=project['version']:
            error='Project changed while drafting. Retry to use the current details.'
            body='The project changed while the assistant was preparing a draft. The team will review your question using the current details.'
        if error:_message(db,task['project_id'],'assistant',body)
        db.execute("UPDATE creator_assistant_tasks SET state=?,error=?,result=?,lease_token=NULL WHERE id=?",
                   ('failed' if error else 'draft', error,json.dumps({'reply':body}) if not error else '{}', task['id']))
    return task['id']


def retry_assistant(store, data):
    with store.connect() as db:
        if db.execute("UPDATE creator_assistant_tasks SET state='queued',error=NULL WHERE id=? AND state='failed' AND message_id IN (SELECT id FROM creator_messages WHERE needs_owner=1)", (data.get('id'),)).rowcount != 1:
            raise ValueError('Choose a failed assistant reply.')
    return {'state': 'queued'}
