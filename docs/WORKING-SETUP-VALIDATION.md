# Working setup — 16 November 2026

The persistent local workspace is usable for creator records, permitted source intake, product drafting and exports. The separate sample URL has been retired in this session and redirects to the owner workspace on port 8787. It has not been relabelled as real data.

Production audit: **64/100, risky for public commerce** until owner accounts, public hosting, permitted Instagram access and commercial launch details are completed. This is an engineering triage score, not legal clearance or an income forecast. Local authoring has stronger evidence than live selling.

## Completed and verified

- Server-owned workspace mode: `?preview=1` cannot activate sample mode or its fixture token in an owner workspace. The explicit testing server retains its truthful sample label. Health reports owner/preview mode.
- Three short account steps under More → Connections, with optional instructions and technical status. Presence of keys is never presented as provider approval.
- `Open Studio.cmd` opens the real workspace. Windows launch prefers the project Python environment; the supervisor runs API, writer, mailbox and video workers. Stop handles child processes and reports failures.
- Windows PowerShell 5 entry successfully relaunched the stop operation under PowerShell 7. Stop/start returned the actual owner service. Repeated start kept the same supervisor. A deliberately stopped idle video worker was automatically replaced within the supervisor polling interval.
- The existing current-user sign-in task still references the checkout supervisor and Python environment. This task was inspected; a full sign-out/reboot was not performed.
- `Set Up Payments.cmd` prepares an owner-run Razorpay test-key workflow: hidden input, explicit SAVE, private backup and atomic configuration replacement. Unit tests confirm unrelated settings survive, invalid/live keys and newline injection are rejected, and no provider request occurs. It was not run with actual merchant keys.
- **107 Python tests passed** in 30.807 seconds. JavaScript syntax and PowerShell parser checks passed. Scoped Python, JavaScript and lifecycle reviews approved the fixes.
- Edge checked the actual owner workspace and its Connections page at 320, 390, 768, 1024 and 1440 pixels, without document overflow or page errors. The retired URL redirects correctly. The owner page has no fictional banner or fixture unlock button, even with the old query parameter. Help preferences survive refresh. The actual-workspace browser journey made no POST requests.
- The separate fictional QA journey passed navigation, wizard validation, material retention, palette/Escape, preferences, creator saving and a fresh API persistence read. One earlier run timed out during unlock under concurrent model load; a diagnostic found no page errors or failed API responses, and the subsequent complete journey passed.
- An online SQLite backup was made before service migration. All 28 tables retained matching row counts/content digests after final checks. The private configuration hash was unchanged.

## Real model verification

Original project-journal notes were processed in an isolated database using the installed Ollama model, with no paid API, real creator, message or payment.

The first complete run took 400.3 seconds and exposed a repeated chapter. The trusted stage/task is now explicit in the model input; chapter prompts carry bounded excerpts of prior work. A normalized duplicate real-model chapter is rejected before checkpointing. Existing checkpoints survive retries. Aggregate prompt size and near-full model context are guarded; oversized projects need smaller source sets. A resumed twelve-chapter regression confirms chapters ten and eleven are selected numerically as the most recent context.

The second complete run took **593.0 seconds** and saved all ten stages. Its three distinct chapters contained **561, 581 and 544 words**, and the structural quality report had no findings. Its ten-file pack includes PDF, HTML, Markdown, workbook, checklist, editable Mermaid/JSON mind map and SVG map. Files are in the task's `outputs/ready-workspace/revised` folder outside the operator database.

The real rerun exercised the improved task prompt and duplicate guard. The subsequent aggregate-budget and numeric-order guards were covered by focused regressions and the final suite. No structural warnings is not proof of factual accuracy, demand or saleable quality; creator/editorial review remains necessary.

## Remaining owner and deployment work

1. Adult merchant onboarding, bank/KYC details, the appropriate international collection approval and private test keys. Verify real checkout/webhook/delivery/refund behavior before live mode.
2. Business mailbox selection, private connection and an authorized test message/inbox check. Mail and inbox flags remain off.
3. Instagram identity and permitted access. A separate identity is optional. Meta OAuth is not implemented in this app; an Instagram account alone does not finish automatic content access. Creator-supplied material works now.
4. Actual creator agreement/content permissions, seller and product policies, accounting/tax treatment, and a public API/store/webhook hosting deployment. Existing Compose files are a starting point, not a deployed host or a validated container build with the private Windows reader tools.

The computer must remain awake and Ollama available for local background generation. No new paid service, public deployment, merchant application, email delivery, creator outreach or live transaction was performed. Payment mode remains test; live payments, Route, live transfers, mail, inbox and Instagram session access were not enabled.

Owner instructions: [START-TOMORROW.md](START-TOMORROW.md). Current provider references: [Razorpay API keys](https://razorpay.com/docs/payments/dashboard/account-settings/api-keys/), [international payments](https://razorpay.com/docs/payments/international-payments/), [Meta Instagram Login](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login).

## Self-evaluation

| Axis | Score | Evidence and limit |
| --- | --- | --- |
| Accuracy | 4/5 | Live local checks and persistence comparisons support the claims; external provider readiness remains unverified. |
| Completeness | 4/5 | Independent local setup is complete; identity, approval and hosting decisions need their real owner. |
| Clarity | 4/5 | Three account cards replace a long status list; provider terminology remains in optional instructions. |
| Actionability | 4/5 | One-click launch, private test-key helper and short owner guide are available; Meta OAuth is still a separate integration task. |
| Conciseness | 4/5 | Main UI is short; this evidence report is deliberately detailed for future review. |

Overall 4.0/5. The next highest-value checks are a parent-operated provider test, one real creator's reviewed product and a public deployment with a defined hosting budget. The owner's first session is still needed to judge whether the simplified layout helps them personally.
