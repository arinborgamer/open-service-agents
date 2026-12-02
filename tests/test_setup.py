import json
import os
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest.mock import patch

from open_service_agents import projects, whop_setup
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

    def test_setup_reports_whop_without_implying_provider_approval(self):
        with patch.dict(os.environ, {'WHOP_API_KEY': 'private-key', 'WHOP_ACCOUNT_ID': whop_setup.ACCOUNT_ID,
                                     'OSA_FROM_EMAIL': 'owner@example.com', 'OSA_SMTP_HOST': 'smtp.example.com'}):
            result = projects.readiness()
        steps = {step['id']: step for step in result['owner_steps']}
        self.assertEqual(steps['payments']['state'], 'Details saved')
        self.assertIn('approval', steps['payments']['detail'])
        self.assertEqual(steps['email']['state'], 'Details saved')
        self.assertNotIn('private-key', json.dumps(result))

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

    def test_setup_status_never_mutates_existing_env_file(self):
        with tempfile.TemporaryDirectory() as directory:
            env = Path(directory) / '.env'
            original = 'WHOP_API_KEY=private\nWHOP_ACCOUNT_ID=' + whop_setup.ACCOUNT_ID + '\n'
            env.write_text(original, encoding='utf-8')
            with patch.dict(os.environ, {}, clear=True):
                status = whop_setup.status(env)
            self.assertEqual(status['workspace'], 'matched')
            self.assertEqual(env.read_text(encoding='utf-8'), original)


if __name__ == '__main__':
    unittest.main()
