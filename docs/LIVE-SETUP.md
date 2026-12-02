# Live setup

The root `.env` is private and ignored by Git. Do not paste credentials into chat or commit them. `Set Up Payments.cmd` only reports whether the existing Whop key and workspace are configured; it does not change `.env` or contact Whop.

1. Confirm the business workspace and product are approved in Whop.
2. Configure `WHOP_API_KEY` and `WHOP_ACCOUNT_ID=biz_Q7Svq5Q5prY27w` in the private local environment.
3. Keep `OSA_PAYMENT_MODE=demo` and live payments off while reviewing product copy and permissions.
4. For an explicitly approved live checkout, provide the creator's real Whop affiliate code, then enable the live flags only after owner review.
5. Host the service behind HTTPS and register `https://YOUR-HOST/webhooks/whop` in Whop. Store the signing secret as `WHOP_WEBHOOK_SECRET` outside the repository.
6. Subscribe to `payment.succeeded`, refund and dispute events. Test event verification, duplicate delivery, amount/currency matching, delivery, refund revocation and reconciliation before accepting customers.

Affiliate commission is not a guaranteed net split: the creator must be eligible, the code must be valid, and the purchase must be attributed. App ledger values are estimates until checked against Whop transaction and balance records. Email delivery, public hosting, taxes, refunds and legal agreements are separate responsibilities.
