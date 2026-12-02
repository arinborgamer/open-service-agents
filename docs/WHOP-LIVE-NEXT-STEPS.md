# Whop: next steps for a live creator storefront

1. Confirm the private root `.env` contains `WHOP_API_KEY` and `WHOP_ACCOUNT_ID=biz_Q7Svq5Q5prY27w`. The setup scripts only report presence and match; they do not edit the file.
2. Confirm the creator has agreed to the product, compensation, rights, refunds, and responsibilities. Add the creator's actual Whop affiliate code to their project. Never infer it from an Instagram handle.
3. Approve the final creator edition and product page, then set the app to live mode only when the business operator is ready for actual API writes and real charges.
4. Deploy an HTTPS backend. Configure a Whop webhook for payment success, refunds, and disputes at `/webhooks/whop`, pinned to `2026-12-01`. Save the signing secret as `WHOP_WEBHOOK_SECRET` in private runtime configuration.
5. Run one controlled end-to-end sale. Check the checkout URL, event delivery, buyer email, digital download, creator affiliate attribution, and Whop payout records.

The proposed 60% creator share is an affiliate commission on eligible, attributed checkouts. Whop determines attribution and records the actual balance; the app does not promise a net 60/40 split or prove payout. Account API access alone does not establish merchant readiness, successful collection, tax compliance, or settlement.
