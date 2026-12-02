"""Bounded public research. Never fetch credentials, local networks or hidden profiles."""
import hashlib
import http.client
import ipaddress
import json
import os
import re
import socket
import ssl
import time
from html.parser import HTMLParser
from urllib.parse import urlsplit, urlunsplit, urljoin, urlencode
from urllib.robotparser import RobotFileParser
from .models import text, email
from .providers import search, request_json

AGENT = 'OpenServiceAgents/0.2 (+https://github.com/arinborgamer/open-service-agents)'


def public_url(url):
    parsed = urlsplit(text(url, 'URL', 2048))
    if (parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password
            or parsed.port not in (None, 80, 443) or any(ord(c) < 33 for c in url)):
        raise ValueError('Only public HTTP(S) URLs on standard ports are supported.')
    return parsed


def public_addresses(host, port):
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(r[4][0]).is_global for r in addresses):
        raise ValueError('Private, loopback, reserved and link-local networks are blocked.')
    return addresses


def fetch(url, redirects=0, follow_redirects=True):
    """Pin a validated DNS answer for the actual socket, including HTTPS SNI."""
    if redirects > 3:
        raise ValueError('Too many redirects.')
    p = public_url(url)
    port = p.port or (443 if p.scheme == 'https' else 80)
    addresses = public_addresses(p.hostname, port)
    family, kind, protocol, _, address = addresses[0]
    conn = http.client.HTTPConnection(p.hostname, port, timeout=15)
    raw = socket.socket(family, kind, protocol)
    raw.settimeout(15)
    try:
        raw.connect(address)
        conn.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=p.hostname) if p.scheme == 'https' else raw
        conn.request('GET', urlunsplit(('', '', p.path or '/', p.query, '')),
                     headers={'User-Agent': AGENT, 'Accept': 'text/html,text/plain', 'Accept-Encoding': 'identity'})
        response = conn.getresponse()
        status, headers = response.status, dict(response.getheaders())
        location = response.getheader('Location')
        kind = response.getheader('Content-Type', '').split(';')[0].strip().lower()
        data = response.read(1_000_001)
        if len(data) > 1_000_000:
            raise ValueError('Source exceeds the 1 MB limit.')
    finally:
        conn.close()
        raw.close()
    if status in (301, 302, 303, 307, 308) and location:
        final = urljoin(url, location)
        if not follow_redirects:
            return status, kind, data, final
        return fetch(final, redirects + 1)
    return status, kind, data, url


class Extractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.in_title = False
        self.title, self.parts = [], []

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'nav', 'footer', 'noscript', 'svg'):
            self.skip += 1
        if tag == 'title':
            self.in_title = True

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'nav', 'footer', 'noscript', 'svg'):
            self.skip = max(0, self.skip - 1)
        if tag == 'title':
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)
        elif not self.skip and data.strip():
            self.parts.append(data.strip())


def read_source(url, rights='public_reference'):
    if rights not in ('owned', 'licensed', 'permission', 'public_reference'):
        raise ValueError('Unknown usage basis.')
    p = public_url(url)
    robots_url = urlunsplit((p.scheme, p.netloc, '/robots.txt', '', ''))
    status, _, data, _ = fetch(robots_url)
    if status in (401, 403) or status >= 500 or (status != 404 and status >= 400):
        raise ValueError('Robots policy unavailable or access disallowed; supply permissioned notes manually.')
    if status == 200:
        robot = RobotFileParser()
        robot.parse(data.decode('utf-8', errors='replace').splitlines())
        if not robot.can_fetch(AGENT, url):
            raise ValueError('Robots policy disallows fetching this source.')
        delay = robot.crawl_delay(AGENT)
        if delay:
            raise ValueError('This source requests a crawl delay; import notes manually or use its official API.')
    status, kind, raw, final = fetch(url, follow_redirects=False)
    # Do not follow a page redirect onto another path/site without checking its policy.
    if final != url:
        raise ValueError('Source redirected. Review and submit the final URL explicitly: ' + final)
    if status != 200 or kind not in ('text/html', 'text/plain'):
        raise ValueError('Source is unavailable or not HTML/plain text. No paywall or login bypass is attempted.')
    parser = Extractor()
    if kind == 'text/html':
        parser.feed(raw.decode('utf-8', errors='replace'))
        content = '\n'.join(parser.parts)
    else:
        content = raw.decode('utf-8', errors='replace')
    content = text(content, 'extracted content', 1_000_000)
    return {'title': ''.join(parser.title).strip()[:300] or p.hostname, 'url': final,
            'text': content[:5000], 'rights': rights, 'evidence_type': 'fetched_excerpt',
            'truncated': len(content) > 5000, 'retrieved': time.time()}


def discover_creators(query, source='agent-reach'):
    query = text(query, 'search query', 300)
    if source in ('agent-reach', 'brave'):
        rows = search(query, backend=source)
        return [{'name': r['title'][:150], 'profile_url': r['url'], 'niche': query,
                 'audience_notes': r['text'][:2000] or 'Inspect source for audience fit.',
                 'evidence_type': r.get('evidence_type','search_snippet'), 'email': None} for r in rows]
    if source != 'youtube':
        raise ValueError('Discovery source must be agent-reach, brave or youtube.')
    key = os.environ.get('OSA_YOUTUBE_API_KEY')
    if not key:
        raise ValueError('Configure OSA_YOUTUBE_API_KEY for YouTube discovery.')
    # Credentials in a header, never in query strings or application logs.
    headers = {'X-Goog-Api-Key': key}
    data = request_json('https://www.googleapis.com/youtube/v3/search?' + urlencode(
        {'part': 'snippet', 'type': 'channel', 'q': query, 'maxResults': 15}), headers=headers)
    ids = [r['id']['channelId'] for r in data.get('items', [])]
    if not ids:
        return []
    details = request_json('https://www.googleapis.com/youtube/v3/channels?' + urlencode(
        {'part': 'snippet,statistics', 'id': ','.join(ids)}), headers=headers)
    return [{'name': r['snippet']['title'][:150], 'profile_url': 'https://www.youtube.com/channel/' + r['id'],
             'niche': query, 'audience_notes': r['snippet'].get('description', '')[:1800] or 'Review channel content.',
             'email': None, 'evidence_type': 'youtube_api', 'statistics': r.get('statistics', {})}
            for r in details.get('items', [])]


AUTO_NICHES = (
    'fitness coach creator', 'solo SaaS and AI builder creator', 'video editing creator',
    'personal finance educator creator', 'productivity creator', 'graphic design educator creator',
    'home cooking creator', 'photography educator creator', 'language learning creator',
    'career coaching creator', 'beauty and skincare creator', 'music production creator',
    'gaming streamer creator', 'travel creator', 'parenting creator', 'DIY craft creator',
    'illustration and art creator', 'comedy storytelling creator', 'small business creator',
)


def auto_query_plan(theme=''):
    """Finite, inspectable query plan; each query is used once before rotation."""
    seed = text(theme, 'broad niche seed', 120).strip() if isinstance(theme, str) and theme.strip() else ''
    niches = [seed + ' ' + niche for niche in AUTO_NICHES] if seed else list(AUTO_NICHES)
    return list(dict.fromkeys(f'site:instagram.com {niche} creator Reels' for niche in niches))


def _auto_tables(db):
    db.execute('CREATE TABLE IF NOT EXISTS auto_search_queries(query TEXT PRIMARY KEY,uses INTEGER NOT NULL DEFAULT 0,yielded INTEGER NOT NULL DEFAULT 0,last_used REAL NOT NULL DEFAULT 0)')
    db.execute('CREATE TABLE IF NOT EXISTS full_auto_events(id TEXT PRIMARY KEY,kind TEXT NOT NULL,message TEXT NOT NULL,project_id TEXT,created REAL NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS full_auto_runs(id TEXT PRIMARY KEY,profile_key TEXT NOT NULL,project_id TEXT,status TEXT NOT NULL,created REAL NOT NULL,updated REAL NOT NULL)')
    db.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_full_auto_profile_key ON full_auto_runs(profile_key)')
    db.execute('CREATE TABLE IF NOT EXISTS full_auto_config(id INTEGER PRIMARY KEY CHECK(id=1),opted_in INTEGER NOT NULL DEFAULT 0,running INTEGER NOT NULL DEFAULT 0,seed TEXT NOT NULL DEFAULT \'\',cycle_cap INTEGER NOT NULL DEFAULT 5,daily_cap INTEGER NOT NULL DEFAULT 15,paused_reason TEXT NOT NULL DEFAULT \'\',updated REAL NOT NULL DEFAULT 0)')


def next_auto_query(store, theme=''):
    now = time.time()
    plan = auto_query_plan(theme)
    placeholders = ','.join('?' for _ in plan)
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        _auto_tables(db)
        for query in plan:
            db.execute('INSERT OR IGNORE INTO auto_search_queries(query) VALUES(?)', (query,))
        query = db.execute(f'SELECT query FROM auto_search_queries WHERE query IN ({placeholders}) ORDER BY uses,last_used,query LIMIT 1', plan).fetchone()[0]
        db.execute('UPDATE auto_search_queries SET uses=uses+1,last_used=? WHERE query=?', (now, query))
    return query


def record_auto_query_yield(store, query, yielded):
    with store.connect() as db:
        _auto_tables(db)
        db.execute('UPDATE auto_search_queries SET yielded=yielded+? WHERE query=?', (max(0, int(yielded)), query))


def deduplicate_auto_creators(store, candidates):
    """Remove duplicate candidates and profiles already present in creator projects."""
    seen = set()
    with store.connect() as db:
        _auto_tables(db)
        existing = [json.loads(row[0]).get('profile_url', '') for row in
                    db.execute('SELECT content FROM creator_projects')]
        prior_runs = [row[0] for row in db.execute('SELECT profile_key FROM full_auto_runs')]
    seen.update(profile_identity(url) for url in existing if url)
    seen.update(prior_runs)
    unique = []
    for candidate in candidates:
        if not isinstance(candidate, dict) or not candidate.get('profile_url'):
            continue
        try:
            key = profile_identity(candidate['profile_url'])
        except ValueError:
            continue
        if key in seen:
            continue
        seen.add(key)
        unique.append(candidate)
    return unique


def discover_auto_creators(store, theme='', source='agent-reach', limit=10):
    query = next_auto_query(store, theme)
    candidates = discover_creators(query, source)[:max(1, min(int(limit), 10))]
    unique = deduplicate_auto_creators(store, candidates)
    record_auto_query_yield(store, query, len(unique))
    return query, unique


def profile_identity(url):
    """Normalize Instagram handles without changing case-sensitive paths on other sites."""
    parsed = public_url(url)
    host = parsed.hostname.lower()
    if host in ('instagram.com', 'www.instagram.com', 'm.instagram.com'):
        path = parsed.path.strip('/')
        if path and '/' not in path:
            return 'instagram.com/' + path.lower()
    return url


def save_lead(store, data):
    url = text(data.get('profile_url'), 'profile URL', 2048)
    public_url(url)  # URL metadata is not automatically fetched.
    clean = {'name': text(data.get('name'), 'creator name', 150), 'profile_url': url,
             'niche': text(data.get('niche'), 'niche', 500),
             'audience_notes': text(data.get('audience_notes'), 'audience evidence', 2000),
             'email': email(data['email']) if data.get('email') else None,
             'contact_basis': str(data.get('contact_basis', ''))[:1000],
             'status': data.get('status', 'review'), 'evidence_type': str(data.get('evidence_type', 'operator_notes'))[:80]}
    if clean['status'] not in ('review', 'qualified', 'declined'):
        raise ValueError('Unknown lead status.')
    if clean['status'] == 'qualified' and not clean['contact_basis'].strip():
        raise ValueError('Record a specific contact basis before qualifying a lead.')
    lid = hashlib.sha256(url.encode()).hexdigest()[:24]
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        terminal = any(profile_identity(json.loads(r['content'])['profile_url']) == profile_identity(url) and
                       json.loads(r['content']).get('status') in ('declined', 'opt-out')
                       for r in db.execute('SELECT content FROM creator_projects'))
        if terminal:
            clean['status'] = 'declined'
            if clean['email']:
                db.execute('INSERT OR REPLACE INTO suppressions VALUES(?,?)',
                           (clean['email'], 'creator project declined or opted out'))
                db.execute("UPDATE mail SET state='cancelled' WHERE recipient=? AND state IN ('draft','approved') AND id NOT LIKE 'delivery_%'",
                           (clean['email'],))
        db.execute('INSERT INTO leads(id,profile_url,content,updated) VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET content=excluded.content,updated=excluded.updated',
                   (lid, url, json.dumps(clean), time.time()))
    return {'id': lid, **clean}


def read_youtube(url, rights='public_reference'):
    from urllib.parse import parse_qs
    p=public_url(url)
    host=p.hostname.lower()
    vid=(p.path.strip('/') if host=='youtu.be' else parse_qs(p.query).get('v',[''])[0])
    if host in ('youtube.com','www.youtube.com') and p.path.startswith(('/live/','/shorts/')):
        vid=p.path.split('/')[2]
    if host not in ('youtube.com','www.youtube.com','youtu.be') or not re.fullmatch(r'[A-Za-z0-9_-]{11}',vid):
        raise ValueError('Supply a valid public YouTube video URL.')
    if rights not in ('owned','licensed','permission','public_reference'):
        raise ValueError('Unknown usage basis.')
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        raise ValueError('Install caption support with: pip install -e .[research]') from None
    try:
        track=YouTubeTranscriptApi().fetch(vid,languages=['en'])
        excerpt=' '.join(part.text for part in track)
    except Exception:
        raise ValueError('Public English captions unavailable or access blocked. Import permissioned notes manually; do not bypass restrictions.') from None
    return {'title':'YouTube caption excerpt · '+vid,'url':'https://www.youtube.com/watch?v='+vid,
        'text':text(excerpt,'caption text',2_000_000)[:5000],'rights':rights,'evidence_type':'public_caption_excerpt',
        'truncated':len(excerpt)>5000,'retrieved':time.time()}
