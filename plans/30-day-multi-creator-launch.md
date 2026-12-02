# sW1TE multi-creator launch plan

Approved for implementation, 29 November 2026. Updated: no public sW1TE storefront.

## Objective and dates

Build a launch candidate today, attempt the first customer sales tomorrow, and run a 30-day multi-creator campaign from 29 November through 28 December 2026. Creator partnerships proceed in parallel.

The financial target is $4 million. Sales depend on creator participation and customer purchases. This plan measures actual agreements, launches, captured payments and costs.

If the target means $4 million in the business's 40% gross allocation, customer revenue must reach $10 million before refunds, fees, production costs and taxes. At a hypothetical $99 price, that requires 101,011 purchases. Across 50 creators, that averages approximately 2,021 purchases per creator during the month. Prices and conversion rates need validation.

At an illustrative 2% product-page purchase conversion, that order count would require approximately 5.05 million product-page visits. This is arithmetic using a hypothetical rate. The forecast will use observed traffic and conversion once available.

Reconcile captured receipts, refunds/disputes, the creator liability, payment fees, model/production/support costs and taxes before reporting retained business profit. The agreement must say who bears each deduction. The $4 million gross-allocation target and a $4 million net-profit target require different sales volumes.

## Current starting point

- The operator UI, private creator workspaces, editable material and chapters, design controls, review workflow and product exports exist.
- Five study/productivity profiles are saved as review candidates. Zero signed creator projects are recorded.
- Study/productivity is the initial niche assumption. Many creators can participate within that niche.
- Gmail SMTP and IMAP authentication passed. One specifically approved self-test arrived in the configured inbox. Background sending and syncing remain disabled.
- Razorpay test credentials work. An internal INR 1 test checkout is prepared. Provider-to-app payment processing remains unverified.
- The previous temporary webhook hostname no longer resolves. Stable public access is on the critical path.
- Current local writing checks did not establish production quality. Granite missed the worked example; Qwen and Gemma timed out in single-chapter checks.
- Gemini writing and image adapters are implemented. Credentials were entered privately; one writing request succeeded in 3.38 seconds but required editorial corrections. Paid image generation remains off following the operator's Free Tier writing-only choice. See docs/GEMINI-VALIDATION.md for current evidence.
- Live payment activation, international collection approval, creator content rights and commercial agreements require the actual adult operator and relevant providers.

## What today's build must deliver

1. Private operator access, isolated creator access, persistent records and a reachable payment webhook. No public sW1TE storefront or domain purchase is required.
2. A complete multi-creator workflow, with capacity tested against 10 isolated creator fixtures.
3. A working product pipeline with examples, exercises, editable outputs and creator-specific visual identity.
4. A verified test checkout, signed webhook, delivery, refund and 40/60 accounting path.
5. A reviewed outreach queue, inbox correlation, duplicate-contact prevention and global opt-out handling.
6. A simple operator dashboard showing replies to answer, editions to approve, stuck jobs and money needing attention.

Provider approval and credentials are completion dependencies for the corresponding integrations. Each deliverable receives an explicit pass, fail or waiting-on-owner status.

## Parallel workstreams

### A. Stable access and persistence

Owner: engineering; hosting/account actions by the owner when required.

Use the existing Python backend and persistent database for the first pilot. Keep the operator dashboard private. Share individual creator workspace, payment and delivery links as needed, without a public sW1TE catalog. Payment notifications still require a reachable HTTPS backend. A stable hosting address can supply this without buying a domain. A tunnel to the local computer depends on that computer remaining online. For operation independent of that computer, select persistent hosting after reviewing the actual monthly cost, storage and email-provider requirements.

Tasks:
- Select stable HTTPS access for signed webhooks and individual delivery links; do not create a public storefront.
- Keep operator operations authenticated and creator access scoped.
- Back up the database and approved product bundles.
- Restore a backup into an isolated location and verify records and downloads.
- Monitor availability, failed jobs and webhook failures.

Exit criteria: external access works; private endpoints reject unauthenticated requests; saved records survive a restart; a restored backup is usable.

Rollback: retain the existing local workspace and database backup, and remove or revert the new public route.

### B. Multi-creator production and approvals

Owner: engineering and editorial review; each creator approves their own edition.

Preserve the existing project, source and edition model in projects.py, collaboration.py and the creator UI.

Tasks:
- Test 10 distinct creator workspaces with different authorized fixture material and visual identities.
- Exercise simultaneous saves, retries, edition forks, revocation and cross-creator access attempts.
- Check the creator can add original information, edit chapters, request changes and approve exact files.
- Keep meeting confirmations and changes to financial terms with the operator.
- Preserve approved editions while new editions are produced.
- Show the next required action for every collaboration.

Exit criteria: creator data stays isolated, edits survive normal failures, approved downloads stay immutable, and each project can progress independently.

Rollback: retain previous approved editions and disable the affected new workflow while preserving drafts.

### C. Writing and visual production

Owner: engineering and editorial review; provider account actions by the eligible operator.

Use the existing provider interface and exports. Select a provider only after a representative product check. Benchmark outcomes on the current machine are evidence about those runs.

Tasks:
- Resolve provider eligibility and save replacement credentials locally.
- Confirm model access, actual project quota, image pricing and a user-approved usage budget.
- Test one outline, two distinct chapters, a worked example, a workbook and an image before a complete book run.
- Check source fidelity, distinct chapter content, usable exercises and observable success checks.
- Render and inspect the actual PDF, HTML, checklist and editable mind map.
- Apply each creator's voice, examples, cover credit, colours and approved assets.
- Cache approved generations and use bounded retries with visible failure states.

Exit criteria: the product contains the promised material, follows the approved brief, exports correctly and receives creator review.

Rollback: preserve source material and editable drafts; retain the previous provider configuration and approved assets.

### D. Payments and delivery

Owner: engineering; merchant activation, live credentials and financial approvals by the parent operator.

Use the current test checkout and existing payments.py, storefront.py and transfer ledger. The current Set Up Payments helper accepts test keys only.

Tasks:
- Finish the prepared test purchase after stable webhook access is restored.
- Verify exact payment amount and currency, webhook signature and replay handling.
- Verify delivery and revocation after refund or dispute.
- Confirm that the recorded creator allocation matches the saved agreement and totals remain consistent.
- Prepare a guarded live-key setup and separate live-webhook configuration.
- Verify provider approval of the actual selling/revenue-sharing arrangement and applicable international collection capability.
- Present the exact live configuration for final owner approval.
- Perform a separately approved small live purchase and refund.

Exit criteria: the full test flow passes; live activation receives explicit approval; the corresponding live purchase, receipt, delivery and refund are observed.

The recorded 40% business / 60% creator allocation uses the currently implemented gross-sale basis. Automatic payouts require a separately supported payout arrangement. Existing agreements retain their saved terms.

Rollback: disable live collection, retain financial records and reconcile any pending provider outcomes before retries.

### E. Creator acquisition and follow-through

Owner: business development with operator review; creators control their decisions.

Run multiple creator conversations concurrently. Use a relevant, verified shortlist and contact routes intended for business collaboration.

Tasks:
- Review the five saved candidates and expand a ranked research queue.
- Assess audience fit, original expertise, existing products, commercial contact basis and a specific audience problem.
- Prepare a short personalized proposal and an original sample concept for each suitable creator.
- Use the proposed 60% creator share, with responsibilities and the calculation basis stated clearly.
- Collect the actual agreement and authorized material before full production.
- Schedule approved messages within the provider's permitted capacity.
- Correlate replies, stop follow-ups on replies or opt-outs, and assign the next action.
- Support inbound creator interest and referrals as acquisition grows.

Exit criteria: each contacted creator has a reviewed basis and message; replies, agreements and material are recorded; declined or opted-out contacts leave the outreach queue.

Multiple mailboxes may support real business roles and team members. Sending capacity follows provider rules and observed delivery outcomes. Every mailbox shares duplicate-contact and opt-out controls.

Rollback: pause the affected queue and retain drafts and conversation history.

## Dependencies and parallel execution

A, B, C and E can progress concurrently. Test fixtures allow B to progress while real creators review proposals.

D requires stable access from A. A real customer launch requires D, a reviewed product from B/C, and an actual creator agreement and source material from E.

While a provider or owner action is pending, work continues on independent tasks. Approved external actions, credentials, purchases and publication remain scoped to the relevant approval.

## Tomorrow's first-sales attempt — 30 November

Aim for several launch-ready creator slots. Prioritize warm introductions and creators able to provide authorized material and timely review.

For each ready creator:
1. Confirm the agreement, source rights, delivery and promotion responsibilities.
2. Approve the exact product and a useful sample.
3. Review individual product checkout and delivery links with accurate contents, price and policies. A creator-specific public product page is optional and needs separate approval.
4. Have the creator share it with their audience through an agreed launch message.
5. Track visits, completed payments, delivery and refund requests.

Revenue begins when a buyer completes a real purchase. Product readiness and merchant activation determine whether tomorrow's sales attempt can proceed.

### Five independent pilot slots

Pilot slots A–E are open for actual creators who agree to participate. The five researched profiles are candidates for review.

| Requirement in each slot | Responsible person | Required evidence |
| --- | --- | --- |
| Agreement, rights and share | Parent operator and creator | Actual agreement and source permissions |
| Source material and editorial review | Creator and operator | Supplied material and reviewed draft |
| Technical product generation and export | Engineering | Working files and quality check |
| Exact edition approval | Creator | Recorded approval of those files |
| Merchant activation and delivery | Parent operator and engineering | Provider approval and successful checkout/delivery test |
| Audience promotion | Creator | Agreed channel, message and launch time |

Proposed readiness checkpoints are 18:00 IST on Nov 29 and 10:00 IST on Nov 30. At each checkpoint, make a separate launch decision for every slot. A creator whose requirements pass can launch while other collaborations continue.

If no slot is ready on Nov 30, use that day for approved warm partnership proposals, sample feedback and opt-in audience interest. Record the actual number of launches, payments and agreements. Continue the independent engineering tasks.

## Thirty-day operating schedule

| Period | Engineering and operational target | Commercial work |
| --- | --- | --- |
| Today, Nov 29 | Complete the launch-candidate checks above; surface remaining owner/provider dependencies | Research and prepare several creator conversations in parallel |
| Tomorrow, Nov 30 | Run the approved live flow for ready products | Attempt first creator-led launches |
| Days 3–7 | Support 5–10 concurrent creator projects; measure production and review time | Onboard creators as they agree and supply material |
| Days 8–14 | Test capacity for 25 workspaces; resolve observed bottlenecks | Expand the best-performing offer and relevant acquisition channels |
| Days 15–21 | Test capacity for 50 workspaces within provider limits | Launch additional approved products and creator-specific bundles |
| Days 22–30 | Improve reliability, conversion and support efficiency | Expand from actual sales results, referrals and creator participation |

Workspace counts are capacity targets. Actual partner counts depend on agreements and suitable material.

### Staffing and demand budget

Record the operator's available editorial and support hours, the parent's availability for account/financial decisions, and any actual teammates' responsibilities.

Measure review hours per product, support hours per active creator and generation usage per product during the pilots. Use the smallest available capacity across those resources to decide how many production commitments to accept concurrently. Update commitments as capacity improves.

Build the weekly sales forecast from the actual funnel:
- Reviewed collaboration requests and delivered proposals.
- Relevant replies and signed agreements.
- Signed creators who supply material, approve a product and promote it.
- Product-page visits, purchase conversion, captured payments and refunds.

Backsolve how many launched creators and how much traffic are required for the financial target using measured results. Review this forecast weekly and adjust acquisition, product work, staffing and support to the observed bottleneck.

## Measures that drive decisions

Track qualified prospects, reviewed messages, delivered messages, relevant replies, agreements, products approved, products live, captured sales, refunds, creator liabilities, payment fees, production cost and business allocation.

Track time from agreement to creator approval, queue wait time, generation failures, per-product model usage and unanswered support requests.

Use measured results to select product prices, offers, channels and capacity increases. Keep the revenue dashboard separate from estimates and test transactions.

## Increasing output and sales

- Work within a focused niche so research and production improve across many creators.
- Reuse proven production structure while keeping each creator's teaching, examples and visual identity specific.
- Sell complete useful bundles with an accurate sample and clear reader outcome.
- Put the creator's audience promotion into the actual launch agreement.
- Give creators an easy approval and feedback route.
- Generate approved assets once, cache them, and batch only where the provider supports it.
- Review messages and editions in two focused daily batches, with urgent issues surfaced immediately.
- Scale acquisition, production and support together so delivered work keeps up with commitments.

## Owner inputs and approval sequence

Needed inputs are domain/DNS access, an eligible model-provider arrangement, replacement credentials entered privately, actual creator agreements/material, merchant approvals and any hosting/usage budget.

Initial approval authorizes the build and isolated tests described here. Live payments, publishing a creator's product and outbound messages require the corresponding exact approval. Automated public tunnel launch was previously blocked by tool review; an owner may need to start the connector manually if that restriction remains.

No implementation, account changes, outreach, image requests or live activation are authorized by this planning document alone.

## Engineering verification after approval

- Run the existing Python tests, including revenue-share, outreach/delivery, receipt and creator collaboration regressions.
- Run JavaScript syntax checks and exercise the actual creator and operator browser journeys.
- Verify persistence, backup restoration, private access and immutable approved bundles separately.
- Run controlled provider tests under an approved budget.
- Record the final pass/fail evidence and remaining dependencies before declaring the launch candidate complete.

Rollback responsibility belongs to the implementer of each workstream. Preserve the current uncommitted work and settings throughout.

## Current provider references

- Razorpay API key and website approval flow — https://razorpay.com/docs/payments/dashboard/account-settings/api-keys/
- International collection activation — https://razorpay.com/docs/payments/international-payments/
- Google's multiple-account policy — https://support.google.com/accounts/answer/40695
- Gemini Developer API eligibility — https://ai.google.dev/gemini-api/terms
- Google AI Pro developer credits — https://developers.google.com/profile/help/benefits
- Project-level Gemini quotas — https://ai.google.dev/gemini-api/docs/rate-limits
