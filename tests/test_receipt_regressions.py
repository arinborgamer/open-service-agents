import time
import unittest
from unittest.mock import patch

from open_service_agents import payments, studio, transfers
from tests import test_workflows


class ReceiptRegressions(unittest.TestCase):
    setUp = test_workflows.Workflows.setUp
    ready = test_workflows.Workflows.ready
    order = test_workflows.Workflows.order
    payload = test_workflows.Workflows.payload
    event = test_workflows.Workflows.event

    def test_refund_cancels_unsent_delivery_and_invalidates_preparation(self):
        order = self.order('live')
        self.event(self.payload(order), mode='live')
        self.event({'event': 'refund.processed', 'payload': {'refund': {'entity': {'payment_id': 'pay_1'}}}},
                   'refund-before-fulfillment', 'live')
        with self.store.connect() as db:
            row = db.execute('SELECT state FROM mail WHERE id=?', ('delivery_' + order['id'],)).fetchone()
            self.assertEqual(row['state'], 'cancelled')
            self.assertIsNone(payments.prepare_delivery(db, 'delivery_' + order['id']))

    def test_paid_event_with_refunded_amount_cancels_unsent_delivery(self):
        order = self.order('live')
        self.event(self.payload(order), mode='live')
        payload = self.payload(order)
        payload['payload']['payment']['entity']['amount_refunded'] = 100
        self.event(payload, 'paid-after-refund', 'live')
        with self.store.connect() as db:
            self.assertEqual(db.execute('SELECT state FROM mail WHERE id=?',
                                       ('delivery_' + order['id'],)).fetchone()['state'], 'cancelled')

    def test_preparing_delayed_delivery_refreshes_expiry(self):
        order = self.order('live')
        self.event(self.payload(order), mode='live')
        delayed = time.time() + 8 * 86400
        with patch('open_service_agents.payments.time.time', return_value=delayed):
            with self.store.connect() as db:
                body = payments.prepare_delivery(db, 'delivery_' + order['id'])
            signed = body.split('/download/')[1]
            self.assertGreater(int(signed.split('.')[1]), delayed + 6 * 86400)
            self.assertTrue(payments.download(self.store, signed).startswith(b'PK'))
            with self.store.connect() as db:
                self.assertIsNone(payments.prepare_delivery(db, 'delivery_missing-order'))

    def test_draft_recipient_can_be_corrected_then_requires_exact_approval(self):
        order = self.order('test')
        self.event(self.payload(order), mode='test')
        draft = transfers.plan(self.store, order['id'], 'acct_mistaken123')
        revised = studio.post(self.store, '/v1/transfers/revise',
                              {'id': draft['id'], 'account': 'acct_correct123'})
        self.assertEqual(revised['state'], 'draft')
        self.assertEqual(revised['amount'], draft['amount'])
        with self.assertRaisesRegex(ValueError, 'exact draft'):
            transfers.approve(self.store, draft['id'], draft['amount'], draft['account'])
        transfers.approve(self.store, draft['id'], draft['amount'], revised['account'])
        with self.assertRaisesRegex(ValueError, 'unapproved'):
            transfers.revise(self.store, draft['id'], 'acct_another123')

    def test_refunded_transfer_draft_cannot_be_revised(self):
        order = self.order('test')
        self.event(self.payload(order), mode='test')
        draft = transfers.plan(self.store, order['id'], 'acct_mistaken123')
        self.event({'event': 'refund.created', 'payload': {'refund': {'entity': {'payment_id': 'pay_1'}}}},
                   'refund-before-revision', 'test')
        with self.assertRaisesRegex(ValueError, 'unapproved'):
            transfers.revise(self.store, draft['id'], 'acct_correct123')
