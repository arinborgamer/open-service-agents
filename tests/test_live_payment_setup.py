import io
import json
from contextlib import redirect_stdout
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from open_service_agents import live_payment_setup as setup
from open_service_agents.account_setup import save_private_settings


class LivePaymentSetupTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.runtime = self.root / 'runtime.env'
        self.pending = self.root / 'pending.json'
        self.original = ('# private\nOSA_PAYMENT_MODE=test\nOSA_LIVE_PAYMENTS=false\n'
                         'RAZORPAY_KEY_ID=rzp_test_example\nRAZORPAY_KEY_SECRET=old-secret\n'
                         'RAZORPAY_WEBHOOK_SECRET=' + 't' * 32 + '\n'
                         'OSA_PUBLIC_URL=http://127.0.0.1:8787\nOSA_MAIL_ENABLED=true\n'
                         'OSA_MAIL_AUTH=password\nOSA_FROM_EMAIL=owner@example.com\n'
                         'OSA_SMTP_HOST=smtp.example.com\nOSA_SMTP_USER=owner@example.com\n'
                         'OSA_SMTP_PASSWORD=mail-private\nOSA_PROVIDER=ollama\n')
        self.runtime.write_text(self.original, encoding='utf-8')

    def stage(self):
        setup.stage(self.runtime, self.pending, 'rzp_live_example', 'live-private',
                    'w' * 32, 'https://creator.example.com')

    def activate(self, token=None, confirmation=setup.CONFIRMATION):
        token = token or setup.preview(self.runtime, self.pending)['review_token']
        setup.activate(self.runtime, self.pending, review_token=token, owner_confirmation=confirmation)

    def test_staging_is_disabled_private_and_never_touches_runtime_or_network(self):
        with patch('urllib.request.urlopen') as request, patch('smtplib.SMTP') as smtp:
            self.stage()
        profile = json.loads(self.pending.read_text())
        self.assertEqual(self.runtime.read_text(), self.original)
        self.assertEqual(profile['changes']['OSA_LIVE_PAYMENTS'], 'false')
        self.assertEqual(profile['changes']['OSA_PAYMENT_MODE'], 'live')
        self.assertFalse((self.root / 'backups').exists())
        request.assert_not_called()
        smtp.assert_not_called()

    def test_staging_while_already_live_does_not_claim_active_collection_is_off(self):
        live = self.original.replace('OSA_PAYMENT_MODE=test', 'OSA_PAYMENT_MODE=live').replace(
            'OSA_LIVE_PAYMENTS=false', 'OSA_LIVE_PAYMENTS=true')
        self.runtime.write_text(live)
        original_stage = setup.stage

        def stage_fixture(_runtime, _pending, *values):
            original_stage(self.runtime, self.pending, *values)

        output = io.StringIO()
        with patch.object(setup, 'stage', side_effect=stage_fixture), \
                patch('sys.argv', ['live-payment-setup', 'stage']), \
                patch.object(setup.getpass, 'getpass', side_effect=['rzp_live_example', 'private', 'w' * 32]), \
                patch('builtins.input', side_effect=['https://creator.example.com', 'STAGE']), redirect_stdout(output):
            setup.main()
        self.assertEqual(self.runtime.read_text(), live)
        self.assertEqual(json.loads(self.pending.read_text())['changes']['OSA_LIVE_PAYMENTS'], 'false')
        self.assertIn('Active runtime settings are unchanged', output.getvalue())
        self.assertNotIn('Live payments remain off', output.getvalue())

    def test_preview_is_sanitized_and_reports_checks_as_unverified(self):
        self.stage()
        result = setup.preview(self.runtime, self.pending)
        rendered = json.dumps(result)
        for value in ('live-private', 'mail-private', 'rzp_live_example', 'w' * 32):
            self.assertNotIn(value, rendered)
        self.assertIn('not tested', result['delivery'])
        self.assertIn('not checked', result['provider_approval'])
        self.assertEqual(self.runtime.read_text(), self.original)

    def test_activation_requires_explicit_owner_confirmation(self):
        self.stage()
        for confirmation in ('', 'yes', 'ACTIVATE', 'I approve'):
            with self.assertRaisesRegex(ValueError, 'adult merchant owner'):
                self.activate(confirmation=confirmation)
        self.assertEqual(self.runtime.read_text(), self.original)

    def test_activation_changes_only_payment_keys_and_backs_up_original(self):
        self.stage()
        fresh = self.original.replace('OSA_PROVIDER=ollama', 'OSA_PROVIDER=new-model')
        fresh = fresh.replace('mail-private', 'new-mail-secret')
        self.runtime.write_text(fresh)
        with patch('urllib.request.urlopen') as request, patch('smtplib.SMTP') as smtp:
            self.activate()
        settings = setup._settings(self.runtime.read_text())
        self.assertEqual(settings['OSA_PROVIDER'], 'new-model')
        self.assertEqual(settings['OSA_SMTP_PASSWORD'], 'new-mail-secret')
        self.assertEqual(settings['OSA_MAIL_ENABLED'], 'true')
        self.assertEqual(settings['OSA_LIVE_PAYMENTS'], 'true')
        self.assertEqual(settings['OSA_PAYMENT_MODE'], 'live')
        self.assertEqual(settings['RAZORPAY_KEY_SECRET'], 'live-private')
        self.assertEqual(next((self.root / 'backups').glob('*.env')).read_text(), fresh)
        request.assert_not_called()
        smtp.assert_not_called()

    def test_changed_payment_secret_or_url_requires_restaging(self):
        for key in ('RAZORPAY_KEY_SECRET', 'RAZORPAY_WEBHOOK_SECRET', 'OSA_PUBLIC_URL'):
            with self.subTest(key=key):
                self.runtime.write_text(self.original)
                self.stage()
                save_private_settings(self.runtime, {key: 'rotated'}, 'test')
                with self.assertRaisesRegex(ValueError, 'changed after staging'):
                    setup.preview(self.runtime, self.pending)

    def test_edit_after_preview_requires_new_review_including_pending_secret(self):
        self.stage()
        reviewed = setup.preview(self.runtime, self.pending)
        self.runtime.write_text(self.original + 'OSA_MODEL=new-model\n')
        with self.assertRaisesRegex(ValueError, 'since preview'):
            self.activate(token=reviewed['review_token'])
        reviewed = setup.preview(self.runtime, self.pending)
        profile = json.loads(self.pending.read_text())
        profile['changes']['RAZORPAY_KEY_SECRET'] = 'rotated-live-secret'
        self.pending.write_text(json.dumps(profile))
        with self.assertRaisesRegex(ValueError, 'after staging'):
            self.activate(token=reviewed['review_token'])
        self.assertIn('OSA_LIVE_PAYMENTS=false', self.runtime.read_text())

    def test_writer_cas_rejects_a_concurrent_edit_after_validation(self):
        self.stage()
        token = setup.preview(self.runtime, self.pending)['review_token']
        newer = self.original.replace('mail-private', 'concurrent-new-secret')

        def concurrent_write(path, changes, label, *, expected_text):
            self.runtime.write_text(newer)
            return save_private_settings(path, changes, label, expected_text=expected_text)

        with patch.object(setup, 'save_private_settings', side_effect=concurrent_write):
            with self.assertRaisesRegex(ValueError, 'changed since review'):
                self.activate(token=token)
        self.assertEqual(self.runtime.read_text(), newer)
        self.assertFalse((self.root / 'backups').exists())

    def test_duplicate_runtime_or_pending_keys_fail_without_activation(self):
        self.runtime.write_text(self.original + 'OSA_PROVIDER=duplicate\n')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.stage()
        self.runtime.write_text(self.original)
        self.stage()
        raw = self.pending.read_text().replace('"version": 1', '"version": 1, "version": 1')
        self.pending.write_text(raw)
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            setup.preview(self.runtime, self.pending)

    def test_test_keys_controls_and_local_or_temporary_urls_are_rejected(self):
        cases = [('rzp_test_example', 'secret', 'https://creator.example.com'),
                 ('rzp_live_example', 'secret\nOSA_MAIL_ENABLED=true', 'https://creator.example.com')]
        cases += [('rzp_live_example', 'secret', url) for url in (
            'http://creator.example.com', 'https://localhost', 'https://192.168.0.2',
            'https://8.8.8.8', 'https://[::1]', 'https://preview.trycloudflare.com',
            'https://creator.example.com/path', 'https://owner:secret@creator.example.com',
            'https://creator.example.com?secret=x', 'https://127.0.0.1.nip.io')]
        for key, secret, url in cases:
            with self.subTest(url=url, key=key):
                with self.assertRaises(ValueError):
                    setup.stage(self.runtime, self.pending, key, secret, 'w' * 32, url)
        self.assertFalse(self.pending.exists())
        self.assertEqual(self.runtime.read_text(), self.original)

    def test_pending_cannot_be_the_active_file(self):
        with self.assertRaisesRegex(ValueError, 'separate'):
            setup.stage(self.runtime, self.runtime, 'rzp_live_example', 'secret', 'w' * 32,
                        'https://creator.example.com')
        self.assertEqual(self.runtime.read_text(), self.original)

    def test_missing_or_disabled_delivery_never_turns_mail_or_live_on(self):
        self.stage()
        for old, new in (('OSA_MAIL_ENABLED=true', 'OSA_MAIL_ENABLED=false'),
                         ('OSA_SMTP_PASSWORD=mail-private', 'OSA_SMTP_PASSWORD='),
                         ('OSA_SMTP_USER=owner@example.com', 'OSA_SMTP_USER=bad-address'),
                         ('OSA_MAIL_AUTH=password', 'OSA_MAIL_AUTH=unknown')):
            modified = self.original.replace(old, new)
            self.runtime.write_text(modified)
            with self.assertRaises(ValueError):
                setup.preview(self.runtime, self.pending)
            self.assertEqual(self.runtime.read_text(), modified)

    def test_pending_replacement_failure_keeps_previous_profile_and_cleans_temp(self):
        self.stage()
        old = self.pending.read_bytes()
        before = set(self.root.iterdir())
        with patch.object(setup.os, 'replace', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                self.stage()
        self.assertEqual(self.pending.read_bytes(), old)
        self.assertEqual(set(self.root.iterdir()), before)
        self.assertEqual(self.runtime.read_text(), self.original)

    def test_activation_replacement_failure_keeps_runtime_and_recoverable_backup(self):
        self.stage()
        token = setup.preview(self.runtime, self.pending)['review_token']
        with patch('open_service_agents.account_setup.os.replace', side_effect=OSError('disk failure')):
            with self.assertRaises(OSError):
                self.activate(token=token)
        self.assertEqual(self.runtime.read_text(), self.original)
        self.assertEqual(next((self.root / 'backups').glob('*.env')).read_text(), self.original)
        self.assertEqual({p.name for p in self.root.iterdir()},
                         {'runtime.env', 'runtime.env.lock', 'pending.json', 'pending.json.lock', 'backups'})

    def test_backup_failure_never_replaces_runtime(self):
        self.stage()
        token = setup.preview(self.runtime, self.pending)['review_token']
        with patch('open_service_agents.account_setup.shutil.copy2', side_effect=OSError('backup failed')):
            with self.assertRaises(OSError):
                self.activate(token=token)
        self.assertEqual(self.runtime.read_text(), self.original)


if __name__ == '__main__':
    unittest.main()
