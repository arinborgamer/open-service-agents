# Validation notes

Payment adapter tests use mocked HTTP responses and local signed fixtures. They verify request construction, webhook matching, deduplication and fulfillment behavior; they do not represent a live purchase, provider approval, settlement or creator payout.

Live account status was checked separately using a read-only account request. No product, variant, checkout or transaction was created during that check. Public hosting, email delivery, legal/tax compliance and customer acquisition remain distinct tasks.
