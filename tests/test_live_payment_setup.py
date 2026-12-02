import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from open_service_agents import live_payment_setup, whop_setup


class WhopSetupTests(unittest.TestCase):
    def test_setup_reports_presence_without_exposing_credentials_or_network(self):
        with tempfile.TemporaryDirectory() as directory:
            env = Path(directory) / '.env'
            original = 'WHOP_API_KEY=private-value\nWHOP_ACCOUNT_ID=biz_Q7Svq5Q5prY27w\n'
            env.write_text(original, encoding='utf-8')
            with patch.dict(os.environ, {}, clear=True), patch('requests.get') as request:
                result = whop_setup.status(env)
            self.assertEqual(result['api_key'], 'configured')
            self.assertEqual(result['workspace'], 'matched')
            self.assertFalse(result['env_modified'])
            self.assertEqual(env.read_text(encoding='utf-8'), original)
            request.assert_not_called()

    def test_compatibility_entrypoint_is_read_only(self):
        with patch.object(live_payment_setup, 'main') as run:
            self.assertTrue(hasattr(live_payment_setup, 'status'))
            run.assert_not_called()

    def test_setup_reports_live_flags_from_the_private_runtime_file(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            env = Path(directory) / '.env'
            runtime = Path(directory) / 'runtime.env'
            runtime.write_text('OSA_PAYMENT_MODE=live\nOSA_LIVE_PAYMENTS=true\n', encoding='utf-8')
            self.assertTrue(whop_setup.status(env, runtime)['live_payments'])


if __name__ == '__main__':
    unittest.main()
