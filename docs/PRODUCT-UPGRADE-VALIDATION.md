# Creator workspace upgrade — 27 November 2026

Implemented in this checkout and loaded into the local owner Studio. This is verification of local software behavior, not proof of sales, public hosting, provider approval or creator identity.

## Product and workflow checks

- Full Python suite: **137 tests passed**. Targeted checks also cover the final sales-preview sample renderer. Tests use temporary state and synthetic/original QA material; no live payments or external outreach were performed.
- Creator access is scoped to one collaboration, hash-only, expiring and revocable. Tests reject owner API access with a creator token, ignore forged foreign project IDs and exclude private operator notes/agreements from creator responses.
- Extra material invalidates the linked draft/approval. Creator edits preserve the prior edition. Historic approvals lock both manual edits and artwork changes. Creator lineage survives generic and linked forks; sale-product approval requires review of the current exact edition.
- Approved bundles are frozen as actual ZIP bytes. HTTP delivery, owner download, HTML/ZIP CLI export and PDF export use these files. The pre-existing approved product was rendered using the before-upgrade source in a private scratch copy, matched by artifact digest, and cached byte-for-byte before the new runtime was loaded.
- Known workflow FAQs are automated. Substantive model replies are operator-only drafts; price and compound questions remain unresolved for the operator. Answered questions cannot be reopened by a stale failed task. Equal message timestamps preserve insertion order. A project changing during generation discards the stale AI draft.
- Meeting checks cover explicit availability, timezone-aware future dates, optimistic versioning and overlap rejection. Cancellation retains the prior scheduled time in history. Calendar invitations and external calendar availability are not connected.

## Browser and accessibility checks

- Isolated browser workflow: **9 checks passed**, with no recorded page errors or failed responses. Covered edit -> actual saved preview -> exact-edition approval, extra material, creator voice, meeting request -> operator availability confirmation, and authentication separation.
- Additional browser regressions: **6 checks passed**. Confirmed stale form versions cannot advance through chat responses, deliberate refresh recovery, inert submitted forms, private draft clearing when switching collaboration, general-message target preservation, pending-send idempotency across rerenders, and actual custom-colour storefront rendering under normal CSP. The offer/sample preview uses the same renderer without saving/publishing.
- Desktop/tablet/mobile widths: 1440, 768 and 390 pixels; no document overflow in the inspected creator brief/product views.
- **14 axe WCAG-tagged audits** finished with zero reported violations after making the scrollable mobile preview keyboard-focusable. Accessibility injection alone used CSP bypass; ordinary workflow/preview tests retained normal CSP. This is automated coverage plus focused keyboard checks, not a complete screen-reader certification.
- Visual regression has no committed baseline and is **inconclusive** as a regression comparison. New screenshots were inspected directly.
- Three original authored design packs cover filmmaking, pantry planning and study revision. Each has a five-page guide and five-page workbook: **30 rendered PDF pages**. Worked examples are explicitly hypothetical and included in the supplied QA source notes. Samples remain marked as test fixtures rather than commercial creator products. Cover images are not presented as live FLUX results.

Artifacts are private under `.local/upgrade-qa`: gallery, sample packs, PDF contact sheets, screenshots, browser/regression/axe reports and model results. The fixture invitation file belongs only to the temporary preview and is not a real invitation.

## Model and connection checks

- Installed local Granite 4 3B produced a structured chapter in **77.8 seconds**, including source IDs and editable learning blocks. Inspection found vague success-check labels and prose requiring editorial review; successful parsing is not a sellable-quality score. Prompts now request actionable full sentences, and diagnostics flag short success-check labels.
- Installed Gemma 3 4B failed with an HTTP error after **203.2 seconds**. The default model was not changed.
- A real local assistant test produced an operator reply draft in **19.0 seconds**, retained the unresolved operator question and sent nothing outside the workspace. This is one measured run, not a latency guarantee.
- Cloudflare Llama 3.3 70B and FLUX.1 Schnell adapters use documented Workers AI request formats. Mock tests cover validation/no silent fallback and stale-image preflight without provider calls. The connection is **not configured**: actual hosted quality, access and quota remain unverified. The private owner-run setup helper is ready.
- Wheel build succeeded and contains creator UI assets, collaboration/image/text modules and local fonts. The optional artwork extra is included in the Docker installation definition. No Docker runtime or public deployment was performed.

## Runtime and saved work

Before-upgrade source and SQLite copies are under `.local/upgrade-backup-20261127`. After upgrade, the owner database still contains **2 saved jobs, 1 sale product and 0 creator collaborations**; QA creators were not inserted there. Original approved archive bytes match their saved SHA-256. API/static creator surfaces are available on the owner server. API and writing processes were reloaded through the existing supervisor; mailbox and reader processes were left running. Mail remains disabled. Private payment settings were not changed.

## Standards review

Python and JavaScript reviewers reported no remaining blockers after fixes for immutable approvals, cached exports, message ordering, stale/unsaved edits, reply idempotency, cross-project state and exact workflow matching. Syntax checks passed; Ruff, mypy, Black and ESLint were unavailable. Reviews were read-only.

## Spec review

The independent spec reviewer approved the corrected creator edit/approval lifecycle, teaching-block preservation, lineage review guard and actual sales-page preview. Hosted generation and commercial/public readiness remain deliberately unverified.

## Self-evaluation

| Axis | Score | Evidence / remaining limit |
| --- | --- | --- |
| Accuracy | 4/5 | Local tests, browser checks and archive hashes support the reported behavior; hosted models remain untested. |
| Completeness | 4/5 | Creator editing, material, design, conversations, meetings and optional providers are implemented; external account/HTTPS setup remains. |
| Clarity | 4/5 | Four creator tasks and progressive controls reduce visible copy; content itself still needs creator editing. |
| Actionability | 4/5 | Local Studio and setup helper are ready; a remote creator cannot use a localhost invitation. |
| Conciseness | 4/5 | UI guidance is brief and advanced controls are disclosed; this evidence document is intentionally longer. |

Overall **4.0/5**. Next useful checks: connect an owner-controlled free-tier account, judge real artwork/hosted prose against one creator brief, and obtain that creator's review. The user would reasonably expect further quality judgment before calling generated products ready to sell.
