# Creator product quality handoff

Updated 30 November 2026, 17:51 IST. User approved CREATOR-PRODUCT-QUALITY-PLAN.md and requested efficient use of quota plus durable catch-up notes.

## Latest status — read this before the historical prototype notes below

The user clarified that the market is **all creator niches**, not just education. User confirmed there is no agreed creator or buyer yet. KYC and bank verification are reported complete; the app still has test payment credentials/live off, mail off, a localhost public URL and Instagram disabled. No sale is verified.

The first shared rollout is now implemented. Read docs/CREATOR-QUALITY-ROLLOUT.md for exact changes and evidence; docs/RAZORPAY-LIVE-NEXT-STEPS.md covers live keys, Dashboard Payment Links as a manual alternative, public hosting/delivery blockers and the deferred Instagram account step.

Files changed beyond the earlier prototype: new reading.py and creator_layout.py; product_design.py (new creator layout, NEW_DEFAULT for new projects while historical DEFAULT stays editorial), projects.py (new-project identity), pipeline.py/gemini.py (niche-specific grounded writing), quality.py (review findings), workspace.js/creator.js/creator.html/index.html (new option and general audience examples). New tests: test_reading.py/test_creator_layout.py and tests/creator_layout.cjs; collaboration tests now explicitly cover new/default/legacy identity behavior.

Final evidence: **250 Python tests passed in 68.862 seconds**; persistent browser regression passed against isolated preview. Actual isolated portal save accepted creator layout. Exported HTML passed 1280px/390px overflow/page-error/font checks. All pages of the new 11-page product and 10-page workbook were rendered and inspected; no clipping/overlaps observed, but sparse continuation pages can still be refined. ECC code/Python/JS/security reviewers approved final fixes. No new model API calls. The new comparison pack is .local/creator-quality-rollout/product.html, workbook.html and product.zip; its render-only snapshot preserves owner data and omits the irrelevant old illustration only in the comparison copy.

Next: complete stable public backend/webhook and delivery configuration for automation; owner obtains live API keys privately and confirms international methods if selling overseas. Do not activate payments/send outreach/publish without the applicable explicit approval. A Dashboard live Payment Link with manual fulfilment may be a separate first-sale route once an agreed product and buyer actually exist. Reuse existing creator intake (voice, method, outcomes, extra notes); real source material is still needed to evaluate product quality. Prompt changes have not been live-tested on a new multi-niche generation. Ask the owner to create/use a separate business Instagram account only when ready for the authorized connection step; Agent Reach web discovery can run without that account. No full Reel understanding or 1,000-creator-per-day capacity is established.

The continuation list below is historical and superseded by this latest status. Do not repeat the completed implementation or recreate credentials.

## Current scope

First deliverable: a concrete three-page design study (cover, lesson, worksheet) from existing original internal notes. No new provider calls, no outreach, no publishing or payment changes. Preserve the existing sample and all unrelated WIP. Implement the shared exporter changes only after validating this direction; do not claim the entire quality plan is finished.

## Starting evidence

- Repo: C:/Users/arinjoy/Documents/earning money/open-service-agents.
- Existing job: 60170822d8954d2faa840fadb3c7bd0c, ready, Gemini; original internal sample, no actual creator agreement.
- Original pack: .local/day2-launch/output; original generation and editorial review: .local/day2-launch/generated-job.json and editorial-review.json.
- Last full test baseline: 233 tests passed. This is historical until rerun after shared changes.
- Studio: http://127.0.0.1:8787/studio. Mail/inbox off; payments test/live off; paid Gemini images off. Public backend remains local.

## Completed this pass

- Added scripts/build_quality_sample.py, an isolated builder. It writes only to the explicit output directory and makes no provider calls or Studio data changes.
- Built .local/quality-design-v1/index.html, sample.css, editable content.json, licensed font assets and README.txt.
- Exported .local/quality-design-v1/design-sample.pdf: exactly three A4 pages. The cover shows the actual Prepare / Publish / Review process and tool names instead of an unrelated generated picture. The lesson is hand-edited from original notes, with one labelled hypothetical example and one source note. The worksheet groups all ten original S1 fields with writing space.
- Preserved the original .local/day2-launch pack and running Studio; no restart or configuration change was needed.
- Produced desktop.png, mobile.png, page-1.png through page-3.png and browser-check.json/content-check.json in the new output directory.
- Playwright with installed Edge: fonts loaded, all print content clears footers, no page errors, no horizontal overflow at 390px. Visually inspected every rendered PDF page and the full mobile screenshot. Poppler confirmed exactly three A4 pages.
- Python compile and content smoke checks passed: edited text is HTML-escaped, all ten fields present, three sections rendered. ECC code and Python reviewers approved with no actionable findings. No new API usage. The historical 233-test result is not a new test run; the shared app was not changed.

## Reproduce without spending provider quota

From the repository:

```
.venv/Scripts/python.exe scripts/build_quality_sample.py --output .local/quality-design-v1
.venv/Scripts/python.exe scripts/build_quality_sample.py --content .local/quality-design-v1/content.json --output .local/quality-design-v1
```

The CSS source of truth is CSS in the builder; direct edits to the generated sample.css are overwritten on rebuild. The script builds HTML/assets, not the PDF. The current PDF was printed from that HTML using installed playwright-core and Edge, with document.fonts.ready, preferCSSPageSize:true and printBackground:true. Reprint after changes and repeat visual/overflow checks. The prototype is a printable worksheet, not an interactive form or an installed editor.

Existing local tooling: playwright-core is at C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright-core; Edge at C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe. Poppler is under the same runtime dependencies/native/poppler/Library/bin. Verify paths before reuse if runtime updates.

## Continue next, in this order

1. Read this file and the approved quality plan; inspect the new three-page preview. Do not regenerate it with paid models or repeat discovery.
2. Port the validated design principles into product_design.py and learning.py for arbitrary creator content. Do not hardcode the sample title/fields into real creator editions. Cover identity, proper worksheet groups, sensible page breaks, source notes and mobile layout need shared implementations. Preserve exact-edition approval/immutability; test on a fork or isolated fixture.
3. Strengthen existing creative_brief / creator notes usage in gemini.py and source intake: actual creator method, voice, permitted examples and desired reader output. Reuse existing fields first; only extend schema/UI where needed. No invented creator stories, testimonials, demand or expertise.
4. Add editorial review findings in quality.py for repetitive prose, missing tools and unresolved editorial placeholders, while retaining legitimate blank reader-answer fields. A source ID or heuristic does not establish factual support. Keep necessary citations/attribution even when reducing visual clutter.
5. Export a complete internal pack through the shared exporter and visually inspect all PDF pages and mobile HTML. Run focused regression tests, then the relevant full suite once shared code changes. Use ECC code/Python and applicable frontend/security reviewers for changed modules.
6. Real creator-specific validation still requires actual permitted material and creator review. No commercial publication, sales, outreach or real payment is established by this prototype.

No fresh approval is needed for routine work within the approved quality plan. Ask only for missing creator material, a paid usage budget or previously unauthorized external actions when those become necessary.

## Plan still pending beyond the prototype

Creator-specific intake and voice mapping; grounded writing improvements; fuller visual identity options; shared HTML/PDF layout improvements; editorial diagnostics; real creator approval. Use existing source/edition approval machinery. No new paid API is required for the proposed first pass.

## Brief self-check

Accuracy 4/5: concrete prototype checks passed; no full creator workflow claim. Completeness 3/5: first deliverable complete, shared rollout explicitly unfinished. Actionability 5/5: preview, editable source and exact continuation steps exist. Clarity 4/5: distinguish sample versus system-wide change. Conciseness 4/5: detailed technical notes stay here. Deliver this increment without calling the whole plan complete.
