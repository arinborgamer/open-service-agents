# Prepare live Razorpay settings

The operator Studio stays private. A public catalog or new domain purchase is not
required. Customers can use individual creator payment/delivery links; Razorpay
still needs a stable public HTTPS webhook endpoint, and delivery links must be
reachable. A laptop-only address or temporary tunnel is unsuitable for live setup.

This helper does not contact Razorpay, send email, validate credentials, or verify
merchant, KYC, bank, international-payment, tax or business approval. The adult
merchant account operator must confirm the applicable approvals with Razorpay.
It cannot check whether a key ID, API secret and webhook secret actually match.

1. The adult owner obtains a **live** key ID/secret and the secret for the matching
   **live** webhook. Test keys do not collect real money.
2. Run `Set Up Live Payments.cmd`. Hidden prompts stage only those payment settings
   in `.local/live-payment-pending.json`, with live collection disabled. The active
   `.local/runtime.env` is unchanged. Keep `.local`, pending profiles and backups
   private; they contain credentials. Windows folder permissions still matter.
3. Arrange and verify hosting, webhook receipt and delivery email separately.
   Review the email queue before enabling email: its switch also permits already
   approved outgoing messages. This helper never changes the mail switch.
4. Review with `.venv\Scripts\python.exe -m open_service_agents.live_payment_setup preview`.
   The preview hides credentials. It checks setting formats, a stable HTTPS URL,
   and delivery-mail settings; it does not test connectivity or delivery.
5. **Later, only after a separate explicit approval from the adult owner**, run
   `.venv\Scripts\python.exe -m open_service_agents.live_payment_setup activate`.
   Review the preview and type the exact owner confirmation shown. Activation
   writes real collection settings locally and backs up the previous runtime.
   Restart Studio to apply them. This is not part of staging or installation.

Activation merges only payment settings and the public URL. Mail and model settings
are preserved. A payment-setting change requires restaging; any edit after preview
requires a fresh review. Duplicate settings are rejected. A second activation of
the same profile is rejected because the payment baseline has changed. Automatic
creator transfers remain a separate setup and approval.
