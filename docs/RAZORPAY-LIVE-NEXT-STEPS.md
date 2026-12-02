# Razorpay: next steps after KYC and bank verification

30 November 2026. The user reports KYC and bank verification complete. Local inspection still shows test credentials, `OSA_PAYMENT_MODE=test`, `OSA_LIVE_PAYMENTS=false`, email/inbox off and a localhost public URL. The provider Dashboard was not opened or changed in this pass.

## Obtain working live API credentials

1. The merchant account owner signs into Razorpay and selects **Live Mode**.
2. Open **Account & Settings → API Keys** (under Website & App Settings), then **Generate Key**. The live key ID begins `rzp_live_`.
3. If generating live API keys is locked, check **Business website details**: KYC/bank verification does not replace the website/app approval required for live API keys. Submit the actual business/payment site, not localhost. A public sW1TE catalog is not required, but the business/payment details must truthfully match the operation.
4. Save the key ID and secret privately. Do not put secrets in chat, screenshots, frontend JavaScript or Git. `Set Up Live Payments.cmd` can stage the keys locally; staging does not activate collection or prove that the credentials work.
5. For the automated app: establish stable public HTTPS delivery/webhook hosting, configure the matching live-mode webhook and its secret, review delivery email settings and queue, then use the existing live-profile preview and separately authorized merchant activation. A test-mode webhook/key cannot be treated as live setup. Verify a controlled real payment, delivery and refund before wider release.
6. Mostly overseas buyers: confirm international payment methods are enabled for this merchant account. Domestic KYC completion does not by itself establish international-payment approval.

See LIVE-PAYMENTS.md for the exact staging/preview/activation commands. None were executed in this pass.

## A first sale before the automated backend is ready

Razorpay states that merchants can use Dashboard-generated Payment Links or Invoices even while website approval for API keys is outstanding. If Live Mode and the appropriate payment methods are available for the account, the owner can create a **live Payment Link** for an agreed, finished product. Check payment status in the Dashboard and deliver/reconcile it manually. The local app does not automatically fulfil or book a Dashboard-created sale; do not imply automatic delivery or creator transfers are active.

This requires an actual product, a creator agreement/permission where applicable and a buyer. The user confirmed none are lined up yet. A sale today is a target, not an observed result.

## Instagram status and next owner step

Agent Reach, watch-for-me and Claude Eyes are installed. `OSA_INSTAGRAM_ENABLED=false`; no connected Instagram session was established. Agent Reach web discovery does not require creating an Instagram account. Do not copy a personal browser session or ask for its password in chat. Once the remaining launch setup is ready and an authorized Instagram access route has been selected, prompt the owner to create/use a separate business account rather than connect a personal one by default. Account creation alone does not establish permission for automated collection or Reel transcription.

## Official references checked

- API keys: https://razorpay.com/docs/payments/dashboard/account-settings/api-keys/
- Business website details and Dashboard Payment Links alternative: https://razorpay.com/docs/payments/dashboard/account-settings/business-website-details/
- International payments: https://razorpay.com/docs/payments/international-payments/
