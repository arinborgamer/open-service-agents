# Whop live payments

The local app creates Whop products, USD one-time variants, and a hosted checkout configuration for each order. Product and checkout records are created in the configured Whop workspace. Only use this after a creator-approved offer and product page are ready.

## Private configuration

Keep the root `.env` ignored and private. The app reads `WHOP_API_KEY` and `WHOP_ACCOUNT_ID`; the expected account is `biz_Q7Svq5Q5prY27w`. `Set Up Payments.cmd` and `Set Up Live Payments.cmd` are read-only checks. Neither edits `.env` nor reveals a key.

Live collection also requires `OSA_PAYMENT_MODE=live` and `OSA_LIVE_PAYMENTS=true` in the private runtime environment. The Whop API key and account check alone do not switch live collection on.

## Webhook and fulfillment

Deploy the app at a stable HTTPS address and register `/webhooks/whop` in Whop. Subscribe to `payment.succeeded`, `refund.created`, `refund.updated`, and `dispute.created`; pin API version `2026-12-01`. Store the returned signing secret as `WHOP_WEBHOOK_SECRET` in the private runtime environment. The webhook verifies Whop's Standard Webhooks signature and timestamp before recording payment, fulfillment, refund, or dispute events.

Test the webhook delivery from Whop and complete a small real checkout before enabling general sale. Confirm payment status, digital delivery, refunds, and the creator affiliate attribution in Whop. This app's allocation view is an estimate, not proof of a Whop balance or payout.

## Creator compensation

The proposed terms are $0 upfront and a 60% creator affiliate commission on eligible sales attributed with the creator's Whop affiliate code. The code must be supplied by the creator; a social handle is not a Whop affiliate code. The product's global affiliate percentage is configured at 60%. Whop attribution, refund adjustments, fees, taxes, and creator eligibility remain subject to Whop's actual records and current terms. The remaining 40% is not a guaranteed net margin.

Whop's affiliate feature can credit an eligible, attributed referral. It does not establish that every order is attributed or settle the operator's tax and contract obligations. Record the responsibilities, materials rights, cancellation, refunds, tax treatment, and reporting in a signed creator agreement before launch.

## Safety notes

- Product, variant, and checkout creation are live provider writes. Test with a single approved creator and buyer before wider use.
- An API timeout can leave a provider-side product or checkout created. Inspect Whop before retrying.
- Never put provider keys in chat, screenshots, source files, or public client code.
- Account verification is not proof of successful checkout, webhook delivery, fulfillment, or bank payout.
