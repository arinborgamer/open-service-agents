# Gemini integration verification — 29 November 2026

Gemini is implemented and available in the private Studio after restart. Choose **Gemini · project quota** under Make → Create your draft → Writing options, or use the writing-model field in a creator workspace.

- Credentials were entered in the masked local setup and saved privately. No key is included in source, tests or this report. This does not verify whether a previously exposed key was revoked.
- Real GET model-access checks succeeded for `gemini-3.5-flash-lite` and `gemini-3.1-flash-lite-image`. These checks alone do not prove inference quota.
- The operator confirmed Free Tier and authorized writing only. Exactly one sample chapter request completed in **3.38 seconds**, returning **352 body words**, a worked example, worksheet and valid learning metadata. No automatic retry or fallback occurred.
- Editorial inspection found fabricated attribution to RFC 7807, absent from the supplied source, and missing worksheet fields required by the learning checks. This was a successful API connection test, not editorial approval. The prompt was tightened; no second request was made. A separate local corrected sample removes the reference and adds the fields while preserving the raw output.
- Gemini image generation remains disabled. No real image request was made. Its adapter and queue were tested with isolated fixtures; no free image availability is claimed.
- Writing failures, creative-task failures and expired Gemini leases now become terminal until explicit retry. Completed checkpoints remain available. This fixes the review finding that the older worker could repeat a timed-out or quota-limited request three times.
- Non-string artwork-provider values now return handled validation errors. This fixes the Python review finding for list/object inputs.
- **215 tests passed in 73.821 seconds**. After the final prompt-only clarification, **13 Gemini tests passed again**. ECC code, Python, security and JavaScript reviews approved the scoped integration with both findings closed.
- Browser checks passed for private status access, payment/email switches, Gemini writing selection, Connections navigation, desktop/mobile layout and no page errors. The first added selector check tried to interact with a collapsed wizard step; the test now opens that step and disclosure first.
- Studio health reports owner mode and OK. There are no active tasks, failed tasks or failed mail. Live payments, mail sending, inbox syncing and paid Gemini images remain off. No public product page was published. An online data backup was verified before restart.

Private evidence under `.local/gemini-check/`: `access.json`, `writing-check.json`, `chapter.json` (raw), `editorial-review.json`, `chapter-corrected.json`, `sample.md` and `studio-reload.json`. The corrected sample is not creator-approved or published. UI screenshots use synthetic preview data.

The adapter follows the existing provider and artwork queues. Model-specific schemas, source IDs, editable drafts, edition locks and creator approvals remain in place. Successful single-chapter timing is not a full-book, throughput, factuality or revenue guarantee. Current Free Tier limits still apply. See `GEMINI-SETUP.md` for billing and configuration details.
