# Start tomorrow

**Creator workspace upgrade:** use **Creators → open a collaboration → Invite creator**. See [the creator workspace guide](CREATOR-PORTAL.md) for editable editions, extra material, text replies, meeting requests and optional hosted writing/artwork. Razorpay connection can wait while you review the product.

**Open `Open Studio.cmd` in the project folder**, or visit [your Studio](http://127.0.0.1:8787/studio). This is your persistent workspace. The old sample URL now redirects here during this session.

Use **More → Connections** for three short account steps. Your workspace key is in the private `.local/runtime.env` file; keep it out of chat and public files.

1. **Parent's payments:** your parent completes Razorpay merchant/bank checks directly with Razorpay. After receiving test API keys, run `Set Up Payments.cmd`. The helper hides the keys, makes a private backup, and saves test configuration only. Restart Studio after saving. Then verify checkout, the matching webhook secret, delivery and refund handling before any live activation. [Official key setup](https://razorpay.com/docs/payments/dashboard/account-settings/api-keys/), [international payments](https://razorpay.com/docs/payments/international-payments/).
2. **Business email:** choose a sender with your parent. Personal Outlook uses the [existing browser sign-in setup](OUTLOOK.md); another supported SMTP mailbox needs private sender/server/auth configuration. Sending remains off in the current setup. Test an authorized message and inbox correlation before enabling it.
3. **Instagram:** a separate identity is optional; a dedicated business identity can keep work separate. The [Meta Instagram Login API](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login) is for professional accounts. This app does not yet implement Meta OAuth. An account login alone does not connect arbitrary creator content. You can begin with creator-supplied notes, captions and transcripts while account/API permissions are arranged. Do not copy browser sessions into chat.

**Start a real collaboration:** Creators → Add creator → save details → record the actual creator agreement → add permitted material → create a draft → review the exported product with the creator. No Instagram login is needed for supplied text. AI output remains an editorial draft.

**Before sales:** finalize the real seller identity, creator license/share agreement, product/refund/privacy policies and accounting/tax treatment with the adult operator. Bank connection is only one step. Use the [launch checklist](LAUNCH-CHECKLIST.md).

**Running overnight:** the API, writing worker, mailbox worker and video worker are supervised locally. The existing sign-in task starts them at login. Keep the computer awake and Ollama running; this is not an independently hosted server. The public store and webhooks still need a suitable server/domain deployment. No paid hosting or account applications were purchased/submitted in this work.

**Restart:** run `scripts/stop-local.ps1`, then `Open Studio.cmd`. Saved records remain in `.local/data`. Private backups and service logs are under `.local`.
