# Work together on a product

Open Studio, choose **Creators**, open a collaboration, then **Invite creator**. The 14-day link is shown once. Copy it privately to the intended creator; replacing or revoking it stops the old link. Nothing is emailed automatically. A localhost link opens only on the same computer; a public HTTPS deployment is required for remote creators.

The creator can:

- **Your direction:** set audience, outcome, voice, signature teaching method, exclusions, visual direction, cover credit, colour family/custom accent and one of four page compositions.
- **Your material:** add extra original information or load a `.txt`/`.md` document, with permission to adapt it. This is independent of Instagram access. Adding material requests a new draft; it does not claim that the old book already contains it.
- **Your product:** edit a completed chapter and its assignment, steps, success checks and concepts, preview the actual saved HTML, download the pack and approve the exact edition. Edits copy the prior edition; approved content and frozen delivery archives remain immutable.
- **Conversation:** send questions or ask for a meeting, including topic, timezone and preferred times. A pending request is not a booking.

The operator sees pending questions and meeting requests on Home and **More → Creator requests**. Open the collaboration to answer in its workspace. Reply drafts stay in tab memory across project switches; closing the tab can discard them. Choose the question being answered or **General message** explicitly. No message is sent through Instagram or email by this feature.

Routine workflow questions receive application-owned automated answers. Substantive questions can receive local AI reply drafts for operator review; the model cannot grant itself authority to send business terms. In the collaboration, choose **Review assistant reply draft**, edit it if needed and **Send in workspace**. Model failure leaves the question with the operator. This is intentionally separate from email outreach automation.

For a meeting, the operator checks availability, chooses a future start/duration and meeting link/location, and confirms the slot explicitly. Confirmed slots cannot overlap other meetings recorded here. Existing external calendar events are not imported; calendar invitations are not sent. Creators see the confirmed time in their submitted timezone. The operator can decline or cancel with a response.

Before product/sale approval, tracked creator editions must have approval of their exact current artifact digest. This requirement survives generic and linked forks. Use **Create editable edition** to revise an approved collaboration without regenerating its entire manuscript. Published shop pages and live payment processing remain separate actions.

## Optional hosted writing and artwork

Local writing remains available. The optional Cloudflare writer is Llama 3.3 70B; the cover illustrator is FLUX.1 Schnell. Neither is silently substituted for another model. The Cloudflare account owner can run **Set Up Artwork.cmd** to enter the account ID and a scoped Workers AI API token privately, then restart Studio. The helper only saves credentials; it makes no provider calls, upgrades no plan and changes no payment settings. Keep the account on the Free plan if you require provider-side enforcement of the free allocation; an existing paid account may bill usage above its included allocation.

For hosted writing, explicitly choose **Cloudflare Llama 70B · account quota** when queuing a draft or outline. For images, open a completed unapproved product draft, expand **Cover illustration**, enter the art direction and acknowledge quota use. The worker checks that the edition is still eligible before contacting the provider, and checks again before attaching the result. Image timeouts are not automatically retried. Failed/stale images are not replaced with fake artwork. Titles remain editable text. Hosted requests send the supplied brief/material to the selected provider; use only appropriately authorized material.

Install `.[pdf,artwork]` for PDF/image support on a fresh machine. Text and image requests share Cloudflare's current [free compute allocation](https://developers.cloudflare.com/workers-ai/platform/pricing/), not unlimited requests. Actual provider access, quota and visual quality still need testing after connection. [Writer model](https://developers.cloudflare.com/workers-ai/models/llama-3.3-70b-instruct-fp8-fast/), [JSON mode](https://developers.cloudflare.com/workers-ai/features/json-mode/), [image model](https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/).

## Privacy and recovery

Creator capabilities stay in tab memory; they are removed from the address bar. Only hashes are stored on the server. A creator cannot use their invitation as an operator key or choose another project ID. Private operator notes, commercial account settings, agreements and other collaborations are excluded from the creator response. If a stale edit is rejected, the typed text stays visible: copy anything you need, then Refresh and explicitly confirm reloading saved work. Opening a different collaboration clears prior private drafts after confirmation.

For isolated samples, run `python scripts/upgrade_preview.py`. Its three authored fixtures demonstrate design and collaboration; they do not establish AI quality, creator permission or commercial readiness. No live credentials are loaded. Never share its fixture access file as a real invitation.
