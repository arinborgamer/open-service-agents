import tempfile
import subprocess
import sys
import smtplib
import imaplib
import unittest
from pathlib import Path
from unittest.mock import patch

from open_service_agents.gmail_setup import connect, credentials, verify, GmailSaveError, GmailConnectionError


class GmailSetupTests(unittest.TestCase):
    def test_ordinary_password_and_config_injection_are_rejected(self):
        for value in ('short-password', 'a' * 16 + '\nOSA_MAIL_ENABLED=true'):
            with self.assertRaises(ValueError):
                credentials('owner@gmail.com', value)
        self.assertEqual(credentials('Owner@gmail.com', 'abcd efgh ijkl mnop'),
                         ('owner@gmail.com', 'abcdefghijklmnop'))

    def test_saves_after_authentication_preserves_keys_and_disables_workers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'runtime.env'
            original = 'RAZORPAY_KEY_SECRET=preserved\nOSA_MAIL_ENABLED=true\nOSA_MAIL_ENABLED=true\n'
            path.write_text(original)
            with patch('open_service_agents.gmail_setup.verify') as auth:
                connect(path, 'owner@gmail.com', 'abcdefghijklmnop')
            auth.assert_called_once()
            saved = path.read_text()
            self.assertIn('RAZORPAY_KEY_SECRET=preserved', saved)
            self.assertIn('OSA_SMTP_USER=owner@gmail.com', saved)
            self.assertIn('OSA_IMAP_PASSWORD=abcdefghijklmnop', saved)
            self.assertEqual(saved.count('OSA_MAIL_ENABLED='), 1)
            self.assertIn('OSA_MAIL_ENABLED=false', saved)
            self.assertIn('OSA_IMAP_ENABLED=false', saved)
            self.assertEqual(next((path.parent/'backups').glob('*.env')).read_text(), original)

    def test_auth_failure_preserves_existing_configuration(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'runtime.env'
            path.write_text('UNCHANGED=yes\n')
            with patch('open_service_agents.gmail_setup.verify', side_effect=OSError):
                with self.assertRaises(OSError):
                    connect(path, 'owner@gmail.com', 'abcdefghijklmnop')
            self.assertEqual(path.read_text(), 'UNCHANGED=yes\n')

    def test_verification_only_authenticates_and_uses_tls(self):
        with patch('open_service_agents.gmail_setup.smtplib.SMTP') as smtp, \
                patch('open_service_agents.gmail_setup.imaplib.IMAP4_SSL') as imap:
            verify('owner@gmail.com', 'abcdefghijklmnop')
        smtp.return_value.__enter__.return_value.starttls.assert_called_once()
        smtp.return_value.__enter__.return_value.login.assert_called_once()
        smtp.return_value.__enter__.return_value.send_message.assert_not_called()
        imap.return_value.__enter__.return_value.login.assert_called_once()
        imap.return_value.__enter__.return_value.select.assert_not_called()

    def test_save_failure_is_distinct_from_failed_gmail_authentication(self):
        with patch('open_service_agents.gmail_setup.verify'), \
                patch('open_service_agents.gmail_setup.save_private_settings', side_effect=PermissionError):
            with self.assertRaises(GmailSaveError):
                connect('unused.env', 'owner@gmail.com', 'abcdefghijklmnop')

    def test_rejected_sending_login_is_explained_without_provider_text(self):
        with patch('open_service_agents.gmail_setup.smtplib.SMTP') as smtp:
            smtp.return_value.__enter__.return_value.login.side_effect = smtplib.SMTPAuthenticationError(
                535, b'provider response contains confidential-value')
            with self.assertRaisesRegex(GmailConnectionError, 'Google rejected') as error:
                verify('owner@gmail.com', 'abcdefghijklmnop')
        self.assertNotIn('confidential-value', str(error.exception))

    def test_rejected_inbox_login_is_distinct_from_sending_login(self):
        with patch('open_service_agents.gmail_setup.smtplib.SMTP'), \
                patch('open_service_agents.gmail_setup.imaplib.IMAP4_SSL') as imap:
            imap.return_value.__enter__.return_value.login.side_effect = imaplib.IMAP4.error('private-value')
            with self.assertRaisesRegex(GmailConnectionError, 'Sending login worked') as error:
                verify('owner@gmail.com', 'abcdefghijklmnop')
        self.assertNotIn('private-value', str(error.exception))

    def test_network_failure_has_a_sanitized_connection_message(self):
        with patch('open_service_agents.gmail_setup.smtplib.SMTP', side_effect=OSError('private-value')):
            with self.assertRaisesRegex(GmailConnectionError, 'connect securely') as error:
                verify('owner@gmail.com', 'abcdefghijklmnop')
        self.assertNotIn('private-value', str(error.exception))

    def test_imap_disconnect_is_distinct_from_rejected_inbox_login(self):
        with patch('open_service_agents.gmail_setup.smtplib.SMTP'), \
                patch('open_service_agents.gmail_setup.imaplib.IMAP4_SSL') as imap:
            imap.return_value.__enter__.return_value.login.side_effect = imaplib.IMAP4.abort('private-value')
            with self.assertRaisesRegex(GmailConnectionError, 'connection was interrupted') as error:
                verify('owner@gmail.com', 'abcdefghijklmnop')
        self.assertNotIn('private-value', str(error.exception))

    def test_concurrent_setup_processes_preserve_independent_settings(self):
        script = (
            "from open_service_agents.account_setup import save_private_settings; "
            "import sys; save_private_settings(sys.argv[1], {sys.argv[2]:'fictional'}, 'test')"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'runtime.env'
            path.write_text('PRESERVED=yes\n')
            children = [subprocess.Popen([sys.executable, '-c', script, str(path), 'KEY_'+str(i)])
                        for i in range(4)]
            for child in children:
                self.assertEqual(child.wait(timeout=15), 0)
            saved = dict(line.split('=', 1) for line in path.read_text().splitlines())
            self.assertEqual(saved, {'PRESERVED': 'yes', **{'KEY_'+str(i): 'fictional' for i in range(4)}})
