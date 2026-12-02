import json
import os
import tempfile
import threading
import unittest
import urllib.request
from unittest.mock import patch

from open_service_agents import projects
from open_service_agents.account_setup import save_test_keys
from pathlib import Path
from open_service_agents.server import make_server
from open_service_agents.storage import Store


class WorkspaceSetupTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = Store(self.directory.name)
        self.environment = patch.dict(os.environ, {'OSA_API_TOKEN': 'setup-test-token-private-000000000000'}, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)

    def page(self, preview=False):
        server = make_server(self.store, port=0, preview=preview)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/studio?preview=1').read().decode()

    def test_old_preview_query_cannot_turn_owner_workspace_into_fixture(self):
        self.assertIn('data-workspace-mode="owner"', self.page())

    def test_preview_requires_explicit_server_mode(self):
        self.assertIn('data-workspace-mode="preview"', self.page(preview=True))

    def test_setup_reports_accounts_without_implying_provider_approval(self):
        with patch.dict(os.environ, {'RAZORPAY_KEY_ID': 'private-key', 'RAZORPAY_KEY_SECRET': 'private-secret',
                                     'OSA_FROM_EMAIL': 'owner@example.com', 'OSA_SMTP_HOST': 'smtp.example.com'}):
            result = projects.readiness()
        steps = {step['id']: step for step in result['owner_steps']}
        self.assertEqual(steps['payments']['state'], 'Details saved')
        self.assertIn('approval', steps['payments']['detail'])
        self.assertEqual(steps['email']['state'], 'Details saved')
        self.assertEqual(steps['instagram']['state'], 'Not connected')
        self.assertNotIn('private-key', json.dumps(result))
        self.assertNotIn('private-secret', json.dumps(result))

    def test_missing_accounts_remain_owner_steps_and_local_is_not_hosted(self):
        result = projects.readiness()
        steps = {step['id']: step for step in result['owner_steps']}
        self.assertEqual(steps['payments']['state'], 'Needs you')
        self.assertEqual(steps['email']['state'], 'Needs you')
        self.assertFalse(result['https_address_configured'])

    def test_https_configuration_never_claims_a_public_or_verified_host(self):
        with patch.dict(os.environ, {'OSA_PUBLIC_URL': 'https://192.168.1.20'}):
            result = projects.readiness()
        self.assertTrue(result['https_address_configured'])
        self.assertNotIn('public_host_configured', result)

    def test_private_key_setup_preserves_other_settings_and_keeps_live_off(self):
        path = Path(self.directory.name) / 'runtime.env'
        original = '# private config\nOSA_API_TOKEN=untouched\nOSA_MAIL_ENABLED=false\nOSA_PAYMENT_MODE=live\nOSA_LIVE_PAYMENTS=true\nRAZORPAY_KEY_ID=old\nRAZORPAY_KEY_ID=duplicate\n'
        path.write_text(original)
        with patch('urllib.request.urlopen') as request:
            save_test_keys(path, 'rzp_test_example', 's' * 24, 'w' * 32)
        saved = path.read_text()
        self.assertIn('OSA_API_TOKEN=untouched', saved)
        self.assertIn('OSA_MAIL_ENABLED=false', saved)
        self.assertIn('OSA_PAYMENT_MODE=test', saved)
        self.assertIn('OSA_LIVE_PAYMENTS=false', saved)
        self.assertEqual(saved.count('RAZORPAY_KEY_ID='), 1)
        self.assertEqual(next((path.parent/'backups').glob('*.env')).read_text(), original)
        request.assert_not_called()

    def test_live_key_or_newline_is_rejected_without_writing(self):
        path = Path(self.directory.name) / 'runtime.env'
        path.write_text('UNCHANGED=yes\n')
        for key_id, key_secret in [('rzp_live_example', 's'*32), ('rzp_test_example', 's'*32+'\nOSA_MAIL_ENABLED=true')]:
            with self.assertRaises(ValueError):
                save_test_keys(path, key_id, key_secret, 'w'*32)
        self.assertEqual(path.read_text(), 'UNCHANGED=yes\n')
        self.assertFalse((path.parent/'backups').exists())
