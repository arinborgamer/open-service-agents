"""SQLite durable jobs and commercial state; every row belongs to one local operator."""
import json
import sqlite3
import time
import uuid
from pathlib import Path
from contextlib import contextmanager


def edition_locked(db, job_id):
    return bool(db.execute('SELECT 1 FROM products WHERE job_id=?', (job_id,)).fetchone() or
                db.execute('SELECT 1 FROM creator_reviews WHERE job_id=?', (job_id,)).fetchone())


def freeze_edition(db, job_id):
    """Freeze actual approved files, so later renderer upgrades cannot change delivery."""
    cached=db.execute('SELECT content FROM edition_bundles WHERE job_id=?',(job_id,)).fetchone()
    if cached:return bytes(cached['content'])
    from .exports import bundle
    row=db.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
    if not row:raise ValueError('Unknown edition.')
    job={**dict(row),'brief':json.loads(row['brief']),'artifacts':{r['stage']:json.loads(r['content']) for r in
         db.execute('SELECT stage,content FROM artifacts WHERE job_id=?',(job_id,))}}
    content=bundle(job)
    db.execute('INSERT INTO edition_bundles VALUES(?,?,?)',(job_id,content,time.time()))
    return content


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "state.sqlite3"
        with self.connect() as db:
            db.executescript('''
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY, request_key TEXT UNIQUE NOT NULL, brief TEXT NOT NULL,
                    provider TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
                    available REAL NOT NULL, lease_until REAL, lease_token TEXT, error TEXT, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS artifacts (
                    job_id TEXT NOT NULL, stage TEXT NOT NULL, content TEXT NOT NULL,
                    PRIMARY KEY(job_id, stage));
                CREATE TABLE IF NOT EXISTS products (
                    id TEXT PRIMARY KEY, job_id TEXT NOT NULL, amount INTEGER NOT NULL, currency TEXT NOT NULL,
                    partner_bps INTEGER NOT NULL, approved INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY, product_id TEXT NOT NULL, link_id TEXT UNIQUE, email TEXT NOT NULL,
                    amount INTEGER NOT NULL, currency TEXT NOT NULL, state TEXT NOT NULL, mode TEXT NOT NULL,
                    payment_id TEXT UNIQUE, url TEXT, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS ledger (
                    payment_id TEXT PRIMARY KEY, order_id TEXT NOT NULL, gross INTEGER NOT NULL,
                    partner_share INTEGER NOT NULL, currency TEXT NOT NULL, mode TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS suppressions (email TEXT PRIMARY KEY, reason TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS mail (
                    id TEXT PRIMARY KEY, recipient TEXT NOT NULL, subject TEXT NOT NULL, body TEXT NOT NULL,
                    state TEXT NOT NULL, evidence TEXT NOT NULL, due REAL NOT NULL, sent REAL, error TEXT);
                CREATE TABLE IF NOT EXISTS leads(id TEXT PRIMARY KEY,profile_url TEXT UNIQUE,content TEXT NOT NULL,updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS research(id TEXT PRIMARY KEY,content TEXT NOT NULL,created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS campaigns(id TEXT PRIMARY KEY,name TEXT NOT NULL,created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS campaign_mail(mail_id TEXT PRIMARY KEY,campaign_id TEXT NOT NULL,variant TEXT NOT NULL,lead_id TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS campaign_followup_delays(mail_id TEXT PRIMARY KEY,delay_seconds REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS mail_headers(mail_id TEXT PRIMARY KEY,message_id TEXT UNIQUE NOT NULL);
                CREATE TABLE IF NOT EXISTS replies(id TEXT PRIMARY KEY,mail_id TEXT NOT NULL,sender TEXT NOT NULL,subject TEXT NOT NULL,body TEXT NOT NULL,status TEXT NOT NULL,created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS imap_seen(account TEXT NOT NULL,validity TEXT NOT NULL,uid TEXT NOT NULL,PRIMARY KEY(account,validity,uid));
                CREATE TABLE IF NOT EXISTS imap_cursor(account TEXT PRIMARY KEY,validity TEXT NOT NULL,uid INTEGER NOT NULL);
                CREATE TABLE IF NOT EXISTS storefronts(product_id TEXT PRIMARY KEY,content TEXT NOT NULL,published INTEGER NOT NULL,updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS visits(product_id TEXT NOT NULL,day TEXT NOT NULL,page TEXT NOT NULL,count INTEGER NOT NULL,PRIMARY KEY(product_id,day,page));
                CREATE TABLE IF NOT EXISTS checkout_requests(nonce TEXT PRIMARY KEY,product_id TEXT NOT NULL,email TEXT NOT NULL,order_id TEXT,state TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS advisor(id TEXT PRIMARY KEY,job_id TEXT NOT NULL,question TEXT NOT NULL,answer TEXT NOT NULL,created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS edits(id TEXT PRIMARY KEY,job_id TEXT NOT NULL,stage TEXT NOT NULL,previous TEXT NOT NULL,created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS creative_tasks(
                    id TEXT PRIMARY KEY,kind TEXT NOT NULL,payload TEXT NOT NULL,provider TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'queued',result TEXT NOT NULL DEFAULT '{}',attempts INTEGER NOT NULL DEFAULT 0,
                    available REAL NOT NULL,lease_until REAL,lease_token TEXT,error TEXT,created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS whop_catalog(product_id TEXT PRIMARY KEY,provider_product_id TEXT,variant_id TEXT,state TEXT NOT NULL,created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS order_affiliates(order_id TEXT PRIMARY KEY,affiliate_code TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS idx_mail_state_due ON mail(state,due);
                CREATE INDEX IF NOT EXISTS idx_orders_product_state ON orders(product_id,state);
                CREATE INDEX IF NOT EXISTS idx_replies_mail_id ON replies(mail_id);
                CREATE TABLE IF NOT EXISTS creator_projects (
                    id TEXT PRIMARY KEY, content TEXT NOT NULL, version INTEGER NOT NULL,
                    updated REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS creator_sources (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, content TEXT NOT NULL,
                    created REAL NOT NULL);
                CREATE INDEX IF NOT EXISTS idx_creator_sources_project ON creator_sources(project_id);
                CREATE TABLE IF NOT EXISTS creator_activity (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, message TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS reader_media (
                    id TEXT PRIMARY KEY, payload TEXT NOT NULL, state TEXT NOT NULL,
                    result TEXT NOT NULL DEFAULT '{}', error TEXT, created REAL NOT NULL, started REAL);
                CREATE TABLE IF NOT EXISTS creator_access (
                    project_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, expires REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS creator_messages (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, actor TEXT NOT NULL, body TEXT NOT NULL,
                    needs_owner INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL, request_key TEXT,
                    UNIQUE(project_id,actor,request_key));
                CREATE INDEX IF NOT EXISTS idx_creator_messages_project ON creator_messages(project_id,created);
                CREATE TABLE IF NOT EXISTS creator_meetings (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, topic TEXT NOT NULL, timezone TEXT NOT NULL,
                    preferences TEXT NOT NULL, state TEXT NOT NULL, starts TEXT, ends TEXT, location TEXT,
                    response TEXT NOT NULL DEFAULT '', version INTEGER NOT NULL DEFAULT 1, created REAL NOT NULL,
                    request_key TEXT NOT NULL, UNIQUE(project_id,request_key));
                CREATE TABLE IF NOT EXISTS creator_reviews (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, job_id TEXT NOT NULL,
                    digest TEXT NOT NULL, note TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS creator_editions (
                    job_id TEXT PRIMARY KEY, project_id TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS edition_bundles (
                    job_id TEXT PRIMARY KEY, content BLOB NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS creator_assistant_tasks (
                    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, message_id TEXT NOT NULL UNIQUE,
                    state TEXT NOT NULL DEFAULT 'queued', attempts INTEGER NOT NULL DEFAULT 0,
                    lease_token TEXT, lease_until REAL, error TEXT, created REAL NOT NULL,
                    result TEXT NOT NULL DEFAULT '{}');
                CREATE TABLE IF NOT EXISTS artwork_tasks (
                    id TEXT PRIMARY KEY, job_id TEXT NOT NULL, prompt TEXT NOT NULL, digest TEXT NOT NULL,
                    state TEXT NOT NULL DEFAULT 'queued', lease_token TEXT, lease_until REAL,
                    error TEXT, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS artwork_task_providers (
                    task_id TEXT PRIMARY KEY, provider TEXT NOT NULL, model TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS artwork_cache (
                    cache_key TEXT PRIMARY KEY, image TEXT NOT NULL, created REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS cloudflare_artwork_days (
                    account_hash TEXT NOT NULL, utc_day TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
                    paused INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(account_hash,utc_day));
            ''')
            if 'result' not in {r['name'] for r in db.execute('PRAGMA table_info(creator_assistant_tasks)')}:
                db.execute("ALTER TABLE creator_assistant_tasks ADD COLUMN result TEXT NOT NULL DEFAULT '{}'")
            db.execute("INSERT OR IGNORE INTO creator_editions SELECT json_extract(content,'$.job_id'),id FROM creator_projects WHERE json_extract(content,'$.job_id') IS NOT NULL")
            db.execute('INSERT OR IGNORE INTO creator_editions SELECT job_id,project_id FROM creator_reviews')
            db.execute("INSERT INTO creator_reviews SELECT lower(hex(randomblob(16))),id,json_extract(content,'$.job_id'),json_extract(content,'$.approval_digest'),json_extract(content,'$.approval_notes'),updated FROM creator_projects p WHERE json_extract(content,'$.approval_digest')!='' AND json_extract(content,'$.job_id') IS NOT NULL AND NOT EXISTS(SELECT 1 FROM creator_reviews r WHERE r.job_id=json_extract(p.content,'$.job_id') AND r.digest=json_extract(p.content,'$.approval_digest'))")

    def edit_artifact(self, job_id, stage, content, expected=None):
        from .models import artifact
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            job = db.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
            old = db.execute('SELECT content FROM artifacts WHERE job_id=? AND stage=?', (job_id, stage)).fetchone()
            if not job or job['state'] != 'ready' or not old:
                raise ValueError('Only a completed draft stage can be edited.')
            if edition_locked(db, job_id):
                raise ValueError('An approved product is immutable. Create a revised product before editing.')
            if expected is not None and json.loads(old['content']) != expected:
                raise ValueError('This section changed since the revision was requested. Create a new suggestion.')
            preserved = json.loads(old['content'])
            clean = artifact({**({'learning':preserved['learning']} if 'learning' in preserved else {}), **content},
                             {s['id'] for s in json.loads(job['brief'])['sources']})
            clean['edited_by'] = 'operator'
            db.execute('INSERT INTO edits VALUES(?,?,?,?,?)', (uuid.uuid4().hex, job_id, stage, old['content'], time.time()))
            db.execute('UPDATE artifacts SET content=? WHERE job_id=? AND stage=?', (json.dumps(clean), job_id, stage))
        return clean

    def fork_draft(self, job_id):
        """Copy a completed edition; existing buyers keep their approved edition."""
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
            if not old or old['state'] != 'ready':
                raise ValueError('Only a completed product can be copied into a new edition.')
            new_id = uuid.uuid4().hex
            brief = json.loads(old['brief'])
            brief['id'] = 'edition-' + new_id
            db.execute("INSERT INTO jobs(id,request_key,brief,provider,state,available,created) VALUES(?,?,?,?,'ready',?,?)",
                       (new_id, new_id, json.dumps(brief, sort_keys=True), old['provider'], time.time(), time.time()))
            db.execute('INSERT INTO artifacts SELECT ?,stage,content FROM artifacts WHERE job_id=?', (new_id, job_id))
            db.execute('INSERT INTO creator_editions SELECT ?,project_id FROM creator_editions WHERE job_id=?',(new_id,job_id))
        return new_id

    def product_bundle(self, job_id):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            cached=db.execute('SELECT content FROM edition_bundles WHERE job_id=?',(job_id,)).fetchone()
            if cached:return bytes(cached['content'])
            if edition_locked(db,job_id):return freeze_edition(db,job_id)
        from .exports import bundle
        return bundle(self.job(job_id))

    def product_pdf(self, job_id):
        with self.connect() as db:
            frozen=db.execute('SELECT 1 FROM edition_bundles WHERE job_id=?',(job_id,)).fetchone()
            locked=edition_locked(db,job_id)
        if frozen or locked:
            import io,zipfile
            with zipfile.ZipFile(io.BytesIO(self.product_bundle(job_id))) as archive:
                if 'product.pdf' not in archive.namelist():raise ValueError('This approved edition has no PDF. Create a new edition to add one.')
                return archive.read('product.pdf')
        from .exports import pdf_bytes
        return pdf_bytes(self.job(job_id))

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=20)
        db.row_factory = sqlite3.Row
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def enqueue(self, brief, provider, request_key=None):
        job_id = uuid.uuid4().hex
        key = request_key or job_id
        serialized = json.dumps(brief, sort_keys=True)
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT * FROM jobs WHERE request_key=?", (key,)).fetchone()
            if existing:
                if existing["brief"] != serialized or existing["provider"] != provider:
                    raise ValueError("Idempotency key already belongs to a different request.")
                return existing["id"]
            db.execute("INSERT INTO jobs(id,request_key,brief,provider,available,created) VALUES(?,?,?,?,?,?)",
                       (job_id, key, serialized, provider, time.time(), time.time()))
        return job_id

    def claim(self):
        now = time.time()
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE jobs SET state='failed',lease_token=NULL,error='Gemini request interrupted. Check provider usage before explicit retry.' WHERE provider='gemini' AND state='running' AND lease_until<?", (now,))
            db.execute("UPDATE jobs SET state='queued', lease_token=NULL WHERE state='running' AND lease_until<?", (now,))
            db.execute("UPDATE jobs SET state='failed',error='Retry budget exhausted' WHERE state='queued' AND attempts>=3")
            row = db.execute("SELECT * FROM jobs WHERE state='queued' AND available<=? AND attempts<3 ORDER BY created LIMIT 1", (now,)).fetchone()
            if not row:
                return None
            token = uuid.uuid4().hex
            db.execute("UPDATE jobs SET state='running', attempts=attempts+1,lease_until=?,lease_token=? WHERE id=?",
                       (now + 1800, token, row["id"]))
            return {**dict(row), "lease_token": token, "attempts": row["attempts"] + 1}

    def save_artifact(self, job, stage, content):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            owned = db.execute("SELECT 1 FROM jobs WHERE id=? AND lease_token=? AND state='running'", (job["id"], job["lease_token"])).fetchone()
            if not owned:
                raise RuntimeError("Job lease lost.")
            db.execute("INSERT OR REPLACE INTO artifacts VALUES(?,?,?)", (job["id"], stage, json.dumps(content)))
            db.execute("UPDATE jobs SET lease_until=? WHERE id=?", (time.time() + 1800, job["id"]))

    def finish(self, job, error=None):
        with self.connect() as db:
            state = ("failed" if job['provider']=='gemini' or job["attempts"] >= 3 else "queued") if error else "ready"
            db.execute("UPDATE jobs SET state=?,error=?,available=?,lease_token=NULL WHERE id=? AND lease_token=?",
                       (state, error, time.time() + 30 * job["attempts"], job["id"], job["lease_token"]))

    def job(self, job_id):
        with self.connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
            if not row:
                raise ValueError("Unknown job.")
            result = dict(row)
            result["brief"] = json.loads(result["brief"])
            result["artifacts"] = {r["stage"]: json.loads(r["content"]) for r in
                db.execute("SELECT stage,content FROM artifacts WHERE job_id=?", (job_id,))}
            result['locked'] = edition_locked(db, job_id)
            lineage=db.execute('SELECT project_id FROM creator_editions WHERE job_id=?',(job_id,)).fetchone()
            result['creator_project_id']=lineage['project_id'] if lineage else None
            return result

    def jobs(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT id,provider,state,attempts,error,created FROM jobs ORDER BY created DESC LIMIT 100")]

    def retry(self, job_id):
        """Explicit operator recovery after fixing inputs/configuration; retain checkpoints."""
        with self.connect() as db:
            changed = db.execute("UPDATE jobs SET state='queued',attempts=0,error=NULL,available=?,lease_until=NULL,lease_token=NULL WHERE id=? AND state='failed'",
                                 (time.time(), job_id)).rowcount
            if changed != 1:
                raise ValueError("Only a failed job can be explicitly retried.")
        return job_id
