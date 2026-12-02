"""Private launch diagnostics and online backups; never copy account credentials."""
import hashlib
import ipaddress
import json
import os
import re
import shutil
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import urlsplit


def _connect(path):
    return sqlite3.connect(path.resolve().as_uri() + '?mode=ro&immutable=1', uri=True, timeout=20)


def _digest(path):
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def _files(database):
    """Only completed video sheets live outside SQLite; other product assets are inline."""
    paths = {'state.sqlite3'}
    with closing(_connect(database)) as db:
        if db.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
            raise ValueError('Backup database did not pass its integrity check.')
        for task_id, raw in db.execute("SELECT id,result FROM reader_media WHERE state='ready'"):
            result = json.loads(raw)
            count = result.get('sheet_count', 0)
            if not re.fullmatch(r'[a-f0-9]{32}', task_id) or type(count) is not int or not 0 <= count <= 8:
                raise ValueError('Backup contains invalid video records.')
            paths.update(f'reader-media/{task_id}/sheet-{i}.jpg' for i in range(count))
    return paths


def _target(source, destination):
    target = Path(destination).resolve()
    if target.exists() or target == source or source in target.parents:
        raise ValueError('Choose a new backup or restore folder outside the source folder.')
    target.parent.mkdir(parents=True, exist_ok=True)
    return target


def _copy(source, destination, relative):
    item = source / relative
    resolved = item.resolve()
    if source not in resolved.parents or not item.is_file() or item.is_symlink():
        raise ValueError('Backup is missing a required file or contains an unsafe file path.')
    target = destination / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(item, target)


def backup(store, destination):
    """SQLite's online backup includes committed WAL data, unlike copying the DB file."""
    target = _target(store.root, destination)
    with tempfile.TemporaryDirectory(prefix='.osa-backup-', dir=target.parent) as temporary:
        staging = Path(temporary) / 'snapshot'
        staging.mkdir(mode=0o700)
        with closing(sqlite3.connect(staging / 'state.sqlite3')) as output, store.connect() as source:
            source.backup(output)
            output.execute('PRAGMA journal_mode=DELETE')
        paths = _files(staging / 'state.sqlite3')
        for relative in sorted(paths - {'state.sqlite3'}):
            _copy(store.root, staging, relative)
        manifest = {'version': 1, 'created': time.time(),
                    'files': {p: _digest(staging / p) for p in sorted(paths)},
                    'scope': 'Database, inline approved files and completed video sheets. Credentials and reader caches excluded.'}
        (staging / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        verify(staging)
        staging.rename(target)  # No replacement of an existing destination.
    return {'path': str(target), 'verified': True, 'files': len(paths), 'credentials_included': False}


def verify(source):
    """Verify corruption and path safety. Hashes are not proof of backup provenance."""
    source = Path(source).resolve()
    try:
        manifest = json.loads((source / 'manifest.json').read_text(encoding='utf-8'))
        files = manifest['files']
        if manifest['version'] != 1 or not isinstance(files, dict) or not 1 <= len(files) <= 100000:
            raise ValueError('Invalid backup manifest.')
        for relative, digest in files.items():
            if relative != 'state.sqlite3' and not re.fullmatch(r'reader-media/[a-f0-9]{32}/sheet-[0-7]\.jpg', relative):
                raise ValueError('Backup manifest contains an unsafe file path.')
            item = source / relative
            if source not in item.resolve().parents or item.is_symlink() or not item.is_file():
                raise ValueError('Backup is missing a required file.')
            if not isinstance(digest, str) or _digest(item) != digest:
                raise ValueError('Backup file checksum does not match.')
        if set(files) != _files(source / 'state.sqlite3'):
            raise ValueError('Backup manifest does not match its database records.')
    except (OSError, sqlite3.Error, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError('Backup could not be verified. Keep the original workspace unchanged.') from exc
    return manifest


def restore(source, destination):
    """Restore to an unused isolated folder. Never start workers or load runtime.env."""
    source = Path(source).resolve()
    manifest = verify(source)
    target = _target(source, destination)
    with tempfile.TemporaryDirectory(prefix='.osa-restore-', dir=target.parent) as temporary:
        staging = Path(temporary) / 'restored'
        staging.mkdir(mode=0o700)
        for relative, expected in manifest['files'].items():
            _copy(source, staging, relative)
            if _digest(staging / relative) != expected:
                raise ValueError('Backup changed during restore.')
        _files(staging / 'state.sqlite3')
        staging.rename(target)
    return {'path': str(target), 'verified': True, 'services_started': False,
            'next': 'Inspect in isolation. Reconcile pending mail and payments before switching any service to this copy.'}


def _remote_url(value):
    try:
        url = urlsplit(value)
        host = url.hostname or ''
        if url.scheme != 'https' or not host or url.username or url.password or host.lower() == 'localhost':
            return False
        try:
            return ipaddress.ip_address(host).is_global
        except ValueError:
            return '.' in host and not host.lower().endswith(('.localhost', '.local', '.internal'))
    except ValueError:
        return False


def status(store):
    failed = queued = 0
    with store.connect() as db:
        for table in ('jobs', 'creative_tasks', 'reader_media', 'artwork_tasks', 'creator_assistant_tasks'):
            # Table names are a fixed allowlist, never derived from request input.
            states = dict(db.execute(f'SELECT state,COUNT(*) FROM {table} GROUP BY state'))
            failed += states.get('failed', 0)
            queued += states.get('queued', 0) + states.get('running', 0)
        mail_errors = db.execute("SELECT COUNT(*) FROM mail WHERE state='failed'").fetchone()[0]
    from .whop_setup import status as whop_status
    payment_setup = whop_status()
    return {'failed_tasks': failed, 'active_tasks': queued, 'mail_errors': mail_errors,
            'remote_access_configured': _remote_url(os.environ.get('OSA_PUBLIC_URL', '')),
            'remote_access_verified': False,
            'payment_provider': 'Whop',
            'payment_currency': 'USD',
            'whop_account_configured': payment_setup['workspace'] == 'matched',
            'live_collection_enabled': os.environ.get('OSA_PAYMENT_MODE') == 'live' and os.environ.get('OSA_LIVE_PAYMENTS') == 'true',
            'payment_verification': 'not_verified_by_configuration',
            'mail_sending_enabled': os.environ.get('OSA_MAIL_ENABLED') == 'true',
            'inbox_sync_enabled': os.environ.get('OSA_IMAP_ENABLED') == 'true',
            'public_store_required': False}
