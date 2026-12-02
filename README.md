# Open Service Agents

Original, open-source agents for researching a digital product, creating a draft, preparing creator partnerships, and fulfilling paid orders. Python 3.11+, SQLite, optional local Ollama. No Whop account required.

**Status: v0.3 engineering preview.** Includes a local dashboard, research and creator discovery, three selectable AI outlines, editable product drafts, reviewable AI revisions, chapter/evidence diagnostics, original product-page templates, campaign review and inbox sync, checkout/delivery, analytics and explicitly approved partner-transfer submission. It is not a turnkey income system. Live payment, email, search and public hosting require your own accounts and verification. Model-written drafts require editorial review. Test/demo transactions are separated from actual receipts.

For local setup and the Studio workflow, read the [v0.3 product workflow](docs/V0.3.md) and [account/hosting setup guide](docs/V0.2.md).

Personal Outlook.com users: the optional [Microsoft OAuth connector](docs/OUTLOOK.md) uses browser sign-in and encrypted token storage, not a mailbox password. Registration and owner consent are required; installation does not enable sending.

## What it does

| Workflow | Implemented behavior |
|---|---|
| Opportunity agent | Suggests three evidence-linked product directions and a validation experiment |
| Creator analyst | Analyzes supplied creator notes/content; produces sourcing criteria if none are supplied |
| Product planner | Three selectable outlines with before/after outcome and exercises; the selected plan is preserved during generation |
| Product writer | 3-12 checkpointed chapters; reviewable AI revisions, manual editing, stale-edit protection and separate new editions of approved products |
| Editorial review | Chapter counts/word counts, missing or duplicate chapters, placeholder checks and source-to-chapter map; not a fact-checking guarantee |
| Brand agent | Original name, voice and visual direction |
| Storefront copy agent | Offer copy, FAQs and pricing hypotheses |
| Partnership agent | Two email variants per supplied creator, proposed partnership discussion |
| Launch agent | Funnel brief, ten-story sequence, feedback and measurement plan |
| Independent adviser | Answers a question using a supplied evidence brief; does not impersonate anyone |
| Research discovery | Agent Reach web search (Brave optional), bounded robots-aware website imports and optional public English caption imports; evidence type and truncation labels |
| Exports | Markdown, readable HTML, product ZIP with edition manifest, funnel graph/brief ZIP; PDF download and inclusion in buyer ZIP when PDF support is installed |
| Automation | Persistent worker, bounded retries, per-stage checkpoints, authenticated local API |
| Outreach | Qualified creator shortlist, A/B draft campaigns, per-message review, SMTP scheduling, read-only correlated IMAP replies and directional metrics |
| Payments | Razorpay Payment Links, raw-body HMAC verification, amount/currency matching, deduplication |
| Delivery/accounting | Signed downloads; automatic live delivery email queue; refund/dispute revocation; gross shares and separately approved Route transfer submission |
| Store builder | Three original templates populated from product content. Edit and preview privately, then publish an inquiry page for an approved product. Payment links are issued separately after agreement. |

## Quick start: no account or API key needed

```sh
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e .
osa init
osa submit examples/brief.json --provider demo --key first-demo
osa worker --once
osa jobs
```

Copy the returned job ID:

```sh
osa show JOB_ID
osa export JOB_ID --out .local/exports/demo
osa serve
```

The API listens on `http://127.0.0.1:8787`. `/health` is public. Administrative requests need `Authorization: Bearer OSA_API_TOKEN`, generated privately in `.local/runtime.env`. Run `osa doctor` to check configuration without displaying secrets. `osa --help` lists all commands.

**Demo is a deterministic fixture, not AI output or a saleable product.** It performs no network requests. Its outputs are visibly labeled and cannot be sold through the provider checkout adapter.

## Run real AI

Install [Ollama](https://ollama.com/), pull a tool-independent instruction model, and start its service:

```sh
ollama pull granite4:3b
osa submit examples/brief.json --provider ollama --key first-real-draft
osa worker
```

The default adapter uses Ollama's native `/api/chat`, schema-constrained JSON output, an explicit 8k context and 1,600 output tokens per stage. The schema requires citations from supplied source IDs; this checks structure, not whether every claim is supported. There is no generated tool-call parser. Set `OSA_MODEL` and `OSA_OLLAMA_URL` in `.local/runtime.env` to choose another installed model. Small models may need shorter briefs or a stronger replacement. A failed real call is never silently converted to a demo success.

Create your own brief using `examples/brief.json`. Supply actual source excerpts/notes and URLs, a topic, audience and problem, optional creator records and `chapter_count` from 3 to 12. Brief URLs are citation metadata, not silently scraped pages; the dashboard's explicit import action fetches bounded permitted excerpts. Use owned/licensed/permissioned content when adapting a creator's material. Public references support original paraphrasing, not republishing their text.

`osa discover "your niche query"` uses the installed Agent Reach search adapter by default; no Brave key is required. Brave remains an optional provider. The [reader setup guide](docs/READERS.md) covers pinned Agent Reach, watch-for-me and Claude Eyes installations, permission-recorded video tasks and local speech. Discovery results need review; they do not establish buyer intent or contact permission. `osa ask examples/brief.json "What evidence should I collect before pricing this?"` runs the independent adviser.

## Product and funnel exports

```sh
osa export JOB_ID --out .local/exports/my-product
python -m pip install -e .[pdf]
osa pdf JOB_ID --out .local/output/pdf/my-product.pdf
```

Operator exports include all generated drafts and the legacy `funnel-brief.zip` planning bundle. Customer ZIPs contain the product's Markdown/HTML editions, references, edition manifest, and a PDF when the optional PDF dependency is installed. Raw source notes, creator contacts and outreach drafts are excluded. The dashboard also provides a direct PDF download, three original page templates, working server-backed offer/sample/confirmation pages and static page-preview exports. Three to twelve chapters are supported; no particular page count or editorial quality is guaranteed.

## Checkout and automated delivery without Whop

Razorpay is the first adapter for an eligible Indian seller. The owner must complete provider verification privately and connect a bank account. Source-code distribution remains free on GitHub. See [alternatives and payout constraints](docs/research/distribution.md) and [live setup](docs/LIVE-SETUP.md).

```sh
# Editorial approval also sets an immutable price snapshot in minor units.
osa approve-product JOB_ID my-guide --amount 9900 --currency INR --partner-bps 3000
osa checkout my-guide buyer@example.com --demo
osa simulate-payment ORDER_ID
osa delivery-link ORDER_ID
osa ledger
```

The above is a local simulation. For actual provider **test mode**, use a real generated draft and set Razorpay test credentials; omit `--demo`. For **live mode**, use matching live credentials, `OSA_PAYMENT_MODE=live`, and `OSA_LIVE_PAYMENTS=true` after provider onboarding and end-to-end sandbox testing.

Configure Razorpay's webhook at `https://YOUR-HOST/webhooks/razorpay` with the same private `RAZORPAY_WEBHOOK_SECRET`. Subscribe to `payment_link.paid`, refund events, `payment.refunded`, and `payment.dispute.created`. Full captured payment must match the recorded link, amount, currency and provider order. Redirect/query parameters never unlock access.

After a verified live payment, a delivery email is queued automatically. Enable SMTP delivery to send it. Download URLs expire after seven days and stop working after refunds/disputes. Any refund currently suspends the whole entitlement pending manual reconciliation. An operator can issue a fresh link with `delivery-link` for an eligible order.

The ledger records gross receipts and accrued partner shares in minor currency units. **It is not a wallet, net profit or bank settlement.** v0.2 can submit an explicitly approved INR share to a verified Razorpay Linked Account when Route and live/test enable flags are configured. Submitted does not mean settled; refunds, reversals, fees, taxes and payout reconciliation still require provider records. See [transfer safeguards](docs/V0.2.md#partner-transfers-are-not-a-wallet).

## Creator outreach

Review the generated `outreach.md`, personalize a message, and save its body in a private file:

```sh
osa draft-mail creator@example.com "A resource idea for your audience" .local/message.txt --basis "Creator requested a sample"
osa mail-queue
osa approve-mail MAIL_ID
osa mail-worker
osa record-reply creator@example.com --status interested
```

`--delay-hours 48` schedules an individual draft. The dashboard campaign flow creates paired initial/follow-up drafts and prevents campaign follow-ups before the initial message is sent. Set SMTP variables and `OSA_MAIL_ENABLED=true` to deliver reviewed messages. Optional IMAP synchronization requires your explicitly configured mailbox and imports only correlated replies. Every recorded reply stops outstanding outreach follow-ups, not paid product delivery. SMTP failures with uncertain delivery are not automatically retried. Confirm sender identity, recipient suitability and required contact details. Variant metrics are directional; campaigns are never silently rewritten or optimized.

## Automation and deployment

Windows: open `Open Studio.cmd`, or run `pwsh -NoProfile -File scripts/start-local.ps1`. The project virtual environment is preferred automatically. This starts hidden API, generation, mailbox and video workers. `scripts/install-autostart.ps1` registers the supervisor at your next sign-in. Use `scripts/stop-local.ps1` to stop these process trees. Runtime records/logs live under ignored `.local/`. The computer must remain awake, and Ollama must be running separately. See [Start tomorrow](docs/START-TOMORROW.md) for the remaining owner account steps.

Linux/container:

```sh
osa init
docker compose up --build -d
docker compose logs --tail=50
```

The development container port binds to loopback. A separate `compose.production.yaml` and `Caddyfile` provide a TLS-hosting template; they still require a server, domain, reachable model endpoint and private account configuration. Restrict administrative access and add edge rate limits. Do not expose Ollama publicly. The built-in HTTP server remains a small single-operator engineering preview, not a hardened multi-tenant SaaS. Docker deployment has not been validated on this workstation. See [hosting instructions](docs/V0.2.md#public-hosting).

## Privacy and open source

Maintainer identity: `arinborgamer`. Commits use GitHub's noreply address. Secrets, downloaded captions, logs, data, generated drafts and customer records are ignored. Payment KYC still uses the owner's real details privately, and a processor may expose verified business details on checkout/receipts. See [privacy boundaries](docs/PRIVACY.md).

This project is an independent implementation informed by publicly narrated workflows in four videos. It contains no proprietary code, private prompts, branding, paid lead lists, swipe files, coaching service or training data from Monetize/Synthesize/ListKit/Whop. It is not affiliated with those products or presenters. [Study of videos 1–2](docs/research/videos-1-2.md), [study of videos 3–4](docs/research/videos-3-4.md), [feature mapping](docs/FEATURES.md), [current public-suite comparison](docs/research/suite-upgrade.md).

## Development

```sh
python -m unittest discover -s tests -v
python -m compileall -q open_service_agents
```

Core runtime/tests use the standard library. GitHub Actions runs Windows and Linux on Python 3.11/3.12. See [contributing](CONTRIBUTING.md), [security](SECURITY.md), and [MIT license](LICENSE).
