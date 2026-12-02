import time
import unittest
from unittest.mock import patch

from open_service_agents import payments
from tests import test_workflows


class ReceiptRegressions(unittest.TestCase):
    setUp = test_workflows.Workflows.setUp
    ready = test_workflows.Workflows.ready
    order = test_workflows.Workflows.order
    payload = test_workflows.Workflows.payload
    event = test_workflows.Workflows.event

    def test_refund_invalidates_prepared_delivery(self):
        order = self.order()
        self.event(self.payload(order))
        self.event({'event': 'refund.created', 'payload': {'payment_id': 'pay_1'}}, 'refund-before-fulfillment')
        with self.store.connect() as db:
            self.assertIsNone(payments.prepare_delivery(db, 'delivery_' + order['id']))

    def test_paid_event_with_refunded_amount_does_not_restore_access(self):
        order = self.order()
        payload = self.payload(order)
        payload['payload']['payment']['entity']['amount_refunded'] = 100
        self.event(payload)
        with self.assertRaises(ValueError):
            payments.download(self.store, payments.token(order['id']))
        self.assertEqual(payments.ledger(self.store)['totals'], [])

    def test_preparing_delayed_delivery_refreshes_expiry(self):
        order = self.order()
        self.event(self.payload(order))
        delayed = time.time() + 8 * 86400
        with patch('open_service_agents.payments.time.time', return_value=delayed):
            with self.store.connect() as db:
                body = payments.prepare_delivery(db, 'delivery_' + order['id'])
            signed = body.split('/download/')[1]
            self.assertGreater(int(signed.split('.')[1]), delayed + 6 * 86400)
            self.assertTrue(payments.download(self.store, signed).startswith(b'PK'))
            with self.store.connect() as db:
                self.assertIsNone(payments.prepare_delivery(db, 'delivery_missing-order'))


if __name__ == '__main__':
    unittest.main()
