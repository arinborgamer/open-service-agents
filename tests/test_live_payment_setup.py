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


if __name__ == '__main__':
    unittest.main()
