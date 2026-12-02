import hashlib
import json
import os
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from open_service_agents import operations, studio
from open_service_agents.storage import Store
from open_service_agents.server import make_server


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = Store(self.root / 'source')

    def seed(self):
        with self.store.connect() as db:
            db.execute("INSERT INTO edition_bundles VALUES('edition', ?, 1)", (b'approved original files',))
            db.execute("INSERT INTO reader_media(id,payload,state,result,created) VALUES(?,?,'ready',?,1)",
                       ('a' * 32, '{}', json.dumps({'sheet_count': 1, 'transcript': 'creator notes'})))
        media = self.store.root / 'reader-media' / ('a' * 32)
        media.mkdir(parents=True)
        (media / 'sheet-0.jpg').write_bytes(b'fixture sheet')
        (self.store.root / 'runtime.env').write_text('SECRET=not part of backup')

    def test_online_snapshot_restores_frozen_files_and_ready_video_without_secrets(self):
        self.seed()
        # WAL writes continue on independent connections during the online snapshot.
        def write():
            for n in range(20):
                with self.store.connect() as db:
                    db.execute('INSERT INTO events VALUES(?,?)', (str(n), n))
        with ThreadPoolExecutor() as pool:
            future = pool.submit(write)
            result = operations.backup(self.store, self.root / 'snapshot')
            future.result()
        self.assertTrue(result['verified'])
        operations.restore(self.root / 'snapshot', self.root / 'restored')
        restored = Store(self.root / 'restored')
        with restored.connect() as db:
            self.assertEqual(db.execute("SELECT content FROM edition_bundles WHERE job_id='edition'").fetchone()[0],
                             b'approved original files')
            self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
            self.assertEqual(json.loads(db.execute('SELECT result FROM reader_media').fetchone()[0])['transcript'], 'creator notes')
        self.assertEqual((restored.root / 'reader-media' / ('a' * 32) / 'sheet-0.jpg').read_bytes(), b'fixture sheet')
        self.assertFalse((restored.root / 'runtime.env').exists())
        self.assertEqual(sorted(p.name for p in (self.root / 'snapshot').iterdir()),
                         ['manifest.json', 'reader-media', 'state.sqlite3'])

    def test_never_overwrites_source_existing_target_or_nested_backup(self):
        for target in (self.store.root, self.store.root / 'nested'):
            with self.assertRaises(ValueError):
                operations.backup(self.store, target)
        operations.backup(self.store, self.root / 'snapshot')
        with self.assertRaises(ValueError):
            operations.restore(self.root / 'snapshot', self.store.root)
        self.assertTrue(self.store.path.is_file())

    def test_corruption_and_manifest_traversal_fail_before_restore(self):
        operations.backup(self.store, self.root / 'snapshot')
        snapshot = self.root / 'snapshot'
        original = (snapshot / 'state.sqlite3').read_bytes()
        (snapshot / 'state.sqlite3').write_bytes(original + b'tampered')
        with self.assertRaises(ValueError):
            operations.restore(snapshot, self.root / 'bad')
        self.assertFalse((self.root / 'bad').exists())
        (snapshot / 'state.sqlite3').write_bytes(original)
        manifest = json.loads((snapshot / 'manifest.json').read_text())
        manifest['files']['../outside'] = hashlib.sha256(b'').hexdigest()
        (snapshot / 'manifest.json').write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            operations.restore(snapshot, self.root / 'bad')

    def test_missing_ready_media_rejects_incomplete_backup(self):
        self.seed()
        (self.store.root / 'reader-media' / ('a' * 32) / 'sheet-0.jpg').unlink()
        with self.assertRaises(ValueError):
            operations.backup(self.store, self.root / 'incomplete')
        self.assertFalse((self.root / 'incomplete').exists())

    def test_status_counts_failures_and_does_not_claim_live_verification(self):
        with self.store.connect() as db:
            db.execute("INSERT INTO jobs(id,request_key,brief,provider,state,available,created) VALUES('job','key','{}','demo','failed',0,0)")
        with patch.dict(os.environ, {'OSA_PUBLIC_URL': 'http://127.0.0.1:8787', 'OSA_PAYMENT_MODE': 'test',
                                     'OSA_LIVE_PAYMENTS': 'false', 'RAZORPAY_KEY_SECRET': 'never display this'}):
            result = studio.get(self.store, '/v1/operations')
        self.assertEqual(result['failed_tasks'], 1)
        self.assertFalse(result['remote_access_configured'])
        self.assertFalse(result['live_collection_enabled'])
        self.assertNotIn('never display this', json.dumps(result))
        self.assertIn('not_verified', result['payment_verification'])

    def test_operations_endpoint_requires_operator_authentication(self):
        with patch.dict(os.environ, {'OSA_API_TOKEN': 'isolated-operator-token-1234567890'}):
            server = make_server(self.store, port=0)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                url = f'http://127.0.0.1:{server.server_port}/v1/operations'
                with self.assertRaises(urllib.error.HTTPError) as response:
                    urllib.request.urlopen(url, timeout=5)
                self.assertEqual(response.exception.code, 401)
                request = urllib.request.Request(url, headers={'Authorization': 'Bearer isolated-operator-token-1234567890'})
                with urllib.request.urlopen(request, timeout=5) as result:
                    self.assertFalse(json.load(result)['public_store_required'])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=5)


if __name__ == '__main__':
    unittest.main()
