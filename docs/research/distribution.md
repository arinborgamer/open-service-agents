# Storefront provider decision

The current implementation uses Whop for digital product listings and hosted checkouts. It uses the private workspace ID in `.env`, one-time USD variants, signed server notifications and revocable local downloads.

Whop's affiliate feature can attribute commissions to an eligible creator when a valid affiliate code is attached to checkout. This is different from a universal net-revenue split: eligibility, fees, refunds, terms, attribution and settlement must be verified in the provider dashboard. The app's share ledger is only an estimate.

Provider docs: [Create a product](https://docs.whop.com/api-reference/products/create-product), [create a checkout configuration](https://docs.whop.com/api-reference/checkout-configurations/create-a-checkout-configuration), [webhooks](https://docs.whop.com/developer/guides/webhooks).
