import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from open_service_agents.image_setup import save_credentials


class ImageSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'runtime.env'
        self.original='OSA_MAIL_ENABLED=false\nOSA_PAYMENT_MODE=demo\nOSA_GEMINI_API_KEY=keep-private-fixture\n'
        self.path.write_text(self.original)

    def test_saves_private_fields_and_owner_plan_declaration_without_network(self):
        with patch('urllib.request.urlopen') as network:
            save_credentials(self.path,'a'*32,'fixture-token-not-a-real-secret',free_plan_confirmed=True)
            network.assert_not_called()
        text=self.path.read_text()
        for line in self.original.splitlines():self.assertIn(line,text)
        self.assertIn('OSA_CLOUDFLARE_FREE_CONFIRMED=true',text)
        self.assertIn('OSA_CLOUDFLARE_ACCOUNT_ID='+'a'*32,text)
        self.assertEqual(next((self.path.parent/'backups').glob('*.env')).read_text(),self.original)

    def test_invalid_input_keeps_existing_settings_unchanged(self):
        for account,token,free in [(None,'a'*25,False),('a'*31,'a'*25,False),('a'*32,'short',False),
                                   ('a'*32,'token\nOSA_MAIL_ENABLED=true',False),('a'*32,'a'*25,'true')]:
            with self.subTest(account=account,free=free),self.assertRaises(ValueError):
                save_credentials(self.path,account,token,free_plan_confirmed=free)
            self.assertEqual(self.path.read_text(),self.original)

    def test_disk_failure_leaves_settings_unchanged(self):
        with patch('open_service_agents.account_setup.os.replace',side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):save_credentials(self.path,'a'*32,'fixture-token-not-a-real-secret')
        self.assertEqual(self.path.read_text(),self.original)


if __name__=='__main__':unittest.main()
