# Payment integration notes

Whop checkout is created through product, one-time USD variant and checkout-configuration API calls. The application stores provider IDs and reuses the catalog variant across orders. Requests use idempotency keys, and ambiguous results are marked uncertain so they are not blindly repeated.

Creator affiliate attribution is added to the checkout only after the creator supplies a valid code. The provider's affiliate eligibility, commission, transaction status and actual balance require confirmation in the Whop dashboard. App ledger totals remain estimates.

Webhooks are verified against the raw request using the official Whop SDK, with event deduplication, account/order/amount/currency matching and conservative access revocation on refunds or disputes. See [Whop API documentation](https://docs.whop.com/api-reference/checkout-configurations/create-a-checkout-configuration) and [webhook guidance](https://docs.whop.com/developer/guides/webhooks).
