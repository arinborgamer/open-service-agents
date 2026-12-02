import unittest
import json
import time
from unittest.mock import Mock, patch

from open_service_agents import whop_client, payments, storefront
from tests.test_workflows import Workflows


class WhopCheckoutTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict("os.environ", {"WHOP_API_KEY": "test-key", "WHOP_ACCOUNT_ID": "biz_Q7Svq5Q5prY27w"})
        self.env.start()
        self.addCleanup(self.env.stop)

    @patch("open_service_agents.whop_client.requests.post")
    def test_creates_product_variant_and_hosted_checkout(self, post):
        post.side_effect = [
            Mock(status_code=200, ok=True, json=lambda: {"id": "prod_1"}),
            Mock(status_code=200, ok=True, json=lambda: {"id": "plan_1"}),
            Mock(status_code=200, ok=True, json=lambda: {"id": "ch_1", "purchase_url": "https://whop.com/checkout/ch_1/"}),
        ]
        result = whop_client.create_creator_checkout("Guide", "Useful guide", 12.345, "@creator", affiliate_code="creator_code")
        self.assertEqual(result, {"product_id": "prod_1", "variant_id": "plan_1", "checkout_id": "ch_1",
                                  "purchase_url": "https://whop.com/checkout/ch_1/"})
        self.assertEqual(post.call_count, 3)
        self.assertEqual(post.call_args_list[0].kwargs["json"]["metadata"], {"creator_handle": "@creator", "split": "60_40"})
        self.assertFalse(post.call_args_list[0].kwargs["json"]["collect_shipping_address"])
        self.assertEqual(post.call_args_list[1].kwargs["json"]["initial_price"], 12.35)
        self.assertEqual(post.call_args_list[1].kwargs["json"]["currency"], "usd")
        self.assertEqual(post.call_args_list[2].kwargs["json"], {"account_id": "biz_Q7Svq5Q5prY27w", "variant_id": "plan_1",
                         "affiliate_code":"creator_code", "metadata":{"creator_handle":"@creator","split":"60_40"}})

    @patch("open_service_agents.whop_client.requests.post")
    def test_existing_product_reuses_variant_and_only_creates_checkout(self, post):
        post.return_value = Mock(status_code=200, ok=True,
                                 json=lambda: {"id": "ch_2", "purchase_url": "https://whop.com/checkout/ch_2/"})
        result = whop_client.create_creator_checkout("Guide", "Useful guide", 12, "creator",
            existing_catalog={"product_id":"prod_2", "variant_id":"plan_2"})
        self.assertEqual(post.call_count, 1)
        self.assertEqual(result["product_id"], "prod_2")
        self.assertEqual(result["variant_id"], "plan_2")

    @patch("open_service_agents.whop_client.requests.post")
    def test_uses_secure_redirect_and_surfaces_whop_error(self, post):
        post.side_effect = [
            Mock(status_code=200, ok=True, json=lambda: {"id": "prod_1"}),
            Mock(status_code=422, ok=False, json=lambda: {"error": {"message": "invalid product"}}),
        ]
        with self.assertRaisesRegex(whop_client.WhopAPIError, "invalid product"):
            whop_client.create_creator_checkout("Guide", "Useful guide", 12, "creator", "https://example.com/thanks")
        self.assertEqual(post.call_count,2)

    def test_rejects_invalid_price_or_redirect_before_network(self):
        with patch("open_service_agents.whop_client.requests.post") as post:
            for price, url in ((0, None), (float("nan"), None), (2, "http://example.com")):
                with self.assertRaises(ValueError):
                    whop_client.create_creator_checkout("Guide", "Useful guide", price, "creator", url)
            post.assert_not_called()

    def test_approved_live_checkout_reuses_catalog_and_attaches_creator_code(self):
        Workflows.setUp(self)
        job_id = Workflows.ready(self)
        with self.store.connect() as db:
            db.execute("UPDATE jobs SET provider='ollama' WHERE id=?", (job_id,))
        payments.approve_product(self.store, job_id, "live-guide", 9900)
        storefront.configure(self.store, {"product_id":"live-guide", "headline":"Creator guide",
            "description":"A creator-approved digital guide.", "sample":"Sample", "support_email":"help@example.com",
            "seller_name":"sW1TE", "refund_policy":"As described in terms", "terms":"Digital delivery",
            "blocks":[{"heading":"Start", "body":"Review"}], "published":False, "reviewed":True})
        with self.store.connect() as db:
            db.execute("INSERT INTO creator_projects VALUES(?,?,?,?)", ("project-1", json.dumps({"name":"Creator", "whop_affiliate_code":"creator_code"}), 1, time.time()))
            db.execute("INSERT INTO creator_editions VALUES(?,?)", (job_id, "project-1"))
        with patch.dict("os.environ", {"OSA_PAYMENT_MODE":"live", "OSA_LIVE_PAYMENTS":"true", "WHOP_WEBHOOK_SECRET":"ws_fixture"}), \
             patch("open_service_agents.whop_client.create_creator_catalog", return_value={"product_id":"prod_1", "variant_id":"plan_1"}) as create_catalog, \
             patch("open_service_agents.whop_client.create_creator_checkout", return_value={"product_id":"prod_1", "variant_id":"plan_1", "checkout_id":"ch_1", "purchase_url":"https://whop.com/checkout/ch_1/"}) as create_checkout:
            order = payments.checkout(self.store, "live-guide", "buyer@example.com", "live")
        self.assertEqual(order["url"], "https://whop.com/checkout/ch_1/")
        create_catalog.assert_called_once()
        self.assertEqual(create_checkout.call_args.kwargs["affiliate_code"], "creator_code")
        self.assertEqual(create_checkout.call_args.kwargs["order_id"], order["id"])
        self.assertEqual(create_checkout.call_args.kwargs["existing_catalog"], {"product_id":"prod_1", "variant_id":"plan_1"})
        with self.store.connect() as db:
            self.assertEqual(db.execute("SELECT affiliate_code FROM order_affiliates WHERE order_id=?", (order["id"],)).fetchone()[0], "creator_code")


if __name__ == "__main__":
    unittest.main()
