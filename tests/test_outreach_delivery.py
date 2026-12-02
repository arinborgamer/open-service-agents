import os
from pathlib import Path
from email.utils import getaddresses
import tempfile
import unittest
from unittest.mock import patch

from open_service_agents import campaigns, discovery, mail, models
from open_service_agents.storage import Store


class OutreachDeliveryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = Store(Path(temporary.name))
        environment = patch.dict(os.environ, {
            'OSA_MAIL_ENABLED': 'true', 'OSA_MAIL_AUTH': 'password',
            'OSA_SMTP_HOST': 'smtp.example.com', 'OSA_SMTP_USER': 'fixture',
            'OSA_SMTP_PASSWORD': 'fixture', 'OSA_FROM_EMAIL': 'sender@example.com',
            'OSA_MAIL_DAILY_LIMIT': '100', 'OSA_DOWNLOAD_SECRET': 'd' * 48,
            'OSA_PUBLIC_URL': 'https://store.example.com',
        })
        environment.start()
        self.addCleanup(environment.stop)

    def approved_outreach(self):
        mid = mail.draft(self.store, 'creator@example.com', 'A reviewed idea',
                         'Original reviewed message.', 'Creator requested contact.', due=1)
        mail.approve(self.store, mid)
        return mid

    def campaign(self):
        lead = discovery.save_lead(self.store, {
            'name': 'Example creator', 'profile_url': 'https://example.com/creator',
            'niche': 'Publishing', 'audience_notes': 'Original notes.',
            'email': 'creator@example.com', 'status': 'qualified',
            'contact_basis': 'Creator requested contact.',
        })
        with patch('open_service_agents.campaigns.time.time', return_value=1000):
            campaigns.create(self.store, {'name': 'Reviewed campaign', 'lead_ids': [lead['id']],
                'subject': 'A resource', 'body_a': 'Initial message.', 'body_b': 'Alternative.',
                'followup': 'Follow-up message.', 'delay_hours': 72})
        with self.store.connect() as db:
            db.execute("UPDATE mail SET state='approved'")
            return {row['variant']: row['mail_id'] for row in db.execute('SELECT * FROM campaign_mail')}

    def delivery(self):
        with self.store.connect() as db:
            db.execute("INSERT INTO products VALUES('guide','edition',9900,'USD',6000,1)")
            db.execute("INSERT INTO orders(id,product_id,email,amount,currency,state,mode,created) "
                       "VALUES('order','guide','creator@example.com',9900,'USD','paid','live',1)")
            db.execute("INSERT INTO mail(id,recipient,subject,body,state,evidence,due) "
                       "VALUES('delivery_order','creator@example.com','Product','Expired old link','approved','paid order',1)")

    def test_opt_out_during_login_prevents_smtp_handoff(self):
        mid = self.approved_outreach()
        with patch('smtplib.SMTP') as smtp:
            client = smtp.return_value.__enter__.return_value
            client.login.side_effect = lambda *_: mail.suppress(self.store, 'creator@example.com')
            self.assertEqual(mail.send_one(self.store), {'id': mid, 'state': 'cancelled'})
            client.send_message.assert_not_called()
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT state FROM mail WHERE id=?', (mid,)).fetchone()[0], 'cancelled')

    def test_correlated_reply_during_login_prevents_smtp_handoff(self):
        mid = self.approved_outreach()
        def reply(*_):
            with self.store.connect() as db:
                reference = db.execute('SELECT message_id FROM mail_headers WHERE mail_id=?', (mid,)).fetchone()[0]
            raw = ('From: creator@example.com\r\nIn-Reply-To: ' + reference +
                   '\r\nContent-Type: text/plain\r\n\r\nPlease stop.').encode()
            self.assertTrue(campaigns.record_reply(self.store, raw, 'fixture-account', '1', '1'))
        with patch('smtplib.SMTP') as smtp:
            client = smtp.return_value.__enter__.return_value
            client.login.side_effect = reply
            self.assertEqual(mail.send_one(self.store)['state'], 'cancelled')
            client.send_message.assert_not_called()

    def test_followup_delay_starts_after_successful_initial_delivery(self):
        ids = self.campaign()
        delivered_at = 1_000_000
        with patch('smtplib.SMTP') as smtp:
            with patch('open_service_agents.mail.time.time', return_value=delivered_at):
                self.assertEqual(mail.send_one(self.store), {'id': ids['A'], 'state': 'sent'})
                self.assertIsNone(mail.send_one(self.store))
            with patch('open_service_agents.mail.time.time', return_value=delivered_at + 72 * 3600 - 1):
                self.assertIsNone(mail.send_one(self.store))
            with patch('open_service_agents.mail.time.time', return_value=delivered_at + 72 * 3600):
                self.assertEqual(mail.send_one(self.store), {'id': ids['A-followup'], 'state': 'sent'})
            self.assertEqual(smtp.return_value.__enter__.return_value.send_message.call_count, 2)

    def test_existing_campaign_without_saved_delay_retains_original_interval(self):
        ids = self.campaign()
        with self.store.connect() as db:
            db.execute('DELETE FROM campaign_followup_delays')
            db.execute("UPDATE mail SET state='sent',sent=1000000 WHERE id=?", (ids['A'],))
        with patch('smtplib.SMTP') as smtp, patch('open_service_agents.mail.time.time', return_value=1_000_001):
            self.assertIsNone(mail.send_one(self.store))
            smtp.assert_not_called()

    def test_old_queued_delivery_gets_fresh_token_even_for_suppressed_recipient(self):
        self.delivery()
        mail.suppress(self.store, 'creator@example.com')
        now = 2_000_000
        with patch('smtplib.SMTP') as smtp, patch('open_service_agents.mail.time.time', return_value=now):
            self.assertEqual(mail.send_one(self.store)['state'], 'sent')
            message = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
            self.assertIn('/download/order.' + str(now + 604800) + '.', message.get_content())
            self.assertNotIn('Expired old link', message.get_content())

    def test_refund_during_login_prevents_delivery_handoff(self):
        self.delivery()
        def refund(*_):
            with self.store.connect() as db:
                db.execute("UPDATE orders SET state='refunded' WHERE id='order'")
        with patch('smtplib.SMTP') as smtp:
            client = smtp.return_value.__enter__.return_value
            client.login.side_effect = refund
            self.assertEqual(mail.send_one(self.store)['state'], 'cancelled')
            client.send_message.assert_not_called()

    def test_revoked_queued_delivery_does_not_block_other_approved_mail(self):
        self.delivery()
        mid = self.approved_outreach()
        with self.store.connect() as db:
            db.execute("UPDATE orders SET state='refunded' WHERE id='order'")
            db.execute("UPDATE mail SET due=0 WHERE id='delivery_order'")
        with patch('smtplib.SMTP') as smtp:
            self.assertEqual(mail.send_one(self.store), {'id': mid, 'state': 'sent'})
            self.assertEqual(smtp.return_value.__enter__.return_value.send_message.call_count, 1)
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT state FROM mail WHERE id='delivery_order'").fetchone()[0], 'cancelled')

    def test_preexisting_recipient_list_is_cancelled_without_smtp(self):
        mid = self.approved_outreach()
        with self.store.connect() as db:
            db.execute('UPDATE mail SET recipient=? WHERE id=?', ('a,b@example.com', mid))
        with patch('smtplib.SMTP') as smtp:
            self.assertIsNone(mail.send_one(self.store))
            smtp.assert_not_called()
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT state FROM mail WHERE id=?', (mid,)).fetchone()[0], 'cancelled')


class SingleRecipientTests(unittest.TestCase):
    def test_recipient_lists_header_syntax_and_controls_are_rejected(self):
        for value in ('a,b@example.com', 'a;b@example.com', 'group:a@example.com;',
                      'Name<a@example.com>', 'a(comment)@example.com', 'a\\b@example.com',
                      'a@example.com\r\nBcc:b@example.com', 'a..b@example.com',
                      '.a@example.com', 'a@-example.com', 'a@exam_ple.com',
                      'a' * 65 + '@example.com', 'a@' + 'b' * 64 + '.com'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                models.email(value)

    def test_valid_single_mailboxes_keep_tags_and_have_one_smtp_recipient(self):
        for value in ('Creator@Example.COM', 'creator+product@sub.example.com', "o'connor@example.com"):
            with self.subTest(value=value):
                clean = models.email(value)
                self.assertEqual(clean, value.lower())
                self.assertEqual(getaddresses([clean]), [('', clean)])


if __name__ == '__main__':
    unittest.main()
