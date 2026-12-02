# sW1TE local business website — handoff

## Latest · targeted polish and production staging

- Local preview http://127.0.0.1:8795/. Hero copy and hold controls were removed from the CTA stack. The existing hold control now lives in Contact. Both original shader source hashes matched before and after.
- The process background adds a separate curved filament field. The Digital Products section describes guides, workbooks and mind maps using original SVG diagrams. The study is in .local/site-reference/FILAMENT-REFERENCE.md.
- Passed 256 Python tests, browser suites, syntax and shader checks. No console errors or external network requests in the browser runs. Filaments measured 16.6 ms median and 16.7 ms p95 in Headless Edge.
- ECC configuration scan, repository/history matching, source review and patched Python dependency audit found no remaining critical/high issues in scope. See .local/site-reference/SECURITY-AUDIT.md. The separately operated Python backend is excluded from this release.
- Production package is .local/site-release/sW1TE, with a verified ZIP beside it. It contains 25 allowlisted site files and vercel.json. Deployment is explicitly authorized by the user for this pass. Vercel CLI 68.0.0 reports logged out and a device login was opened. CloudBase has no configured project here. Use an eligible Vercel team and deploy only this staged directory, then verify the live headers, asset URLs and private-route exclusions.


## Current local preview · recovery, cleanup and shader fusion

Open http://127.0.0.1:8794/ or use Open Public Website.cmd. Publication is pending explicit approval.

- Recovery ran before scope changes. Browser checks passed for the prior concept deck, navigation, text reels, hold portal, touch, reversal, fallback, and disposal. The new scope then removed the public concept deck and its dialog, leaving the approved interaction mechanics in place.
- Phase 1 replaced public samples and direct checkout with a discovery inquiry. The link opens an email draft and visitors receive a confirmed time by email. Public storefront checkout POST and sample GET return 404. Authenticated payment-link issuance, existing signed downloads, and the private product editor remain available. Public seller labels use the trading brand. The branded Razorpay handle is kept in brand.py for use after scope agreement. The gateway controls the merchant name it shows at payment time.
- Phase 2 uses one WebGL2 fragment pass in brand-hero.js. A 1024×384 signed-distance mask drives pixel-cell assembly, 45° copper halftones, UV displacement, rim Fresnel and channel-separated refraction. The detailed reference measurements are in SHADER-REFERENCE-NOTES.md. The preview uses a matte dark stage against the editorial page. It pauses offscreen, under a hidden document, and while the portal is active. Reduced motion shows a static glass frame. Context failure falls back to a readable wordmark.
- Phase 3 passed 256 Python tests, Python compilation, JavaScript syntax, pure interaction math and both browser suites. Headless Edge at 1440×1000 measured 16.6ms median, 16.8ms p95 for the hero. Dark dialog p95 was 33.2ms in that run. No observed shader diagnostics, page errors, external requests, horizontal overflow across 320–1440px or layout shift in the interaction run. The 24-file review ZIP passed integrity and name checks.

Shader knobs in public-site/brand-hero.js are revealSeconds (1.45), uWaveSpeed via waveSpeed (1.32), uHalftoneScale via halftoneScale (7.4 CSS px), and uRefraction via refraction (0.046). maxPixels caps the backing bitmap.


## Historical previews

## 2026-12-01 — Conversation-first premium redesign (current)
This supersedes the earlier public pricing and visual direction below. User explicitly said no pricing and asked to remember that creator partnerships start with a conversation.
- Removed pricing.html, /pricing route, footer link, pricing_details schema/config requirement and the public 60/40/no-upfront pitch. Internal revenue-share and payment logic unchanged.
- Primary action is “Let’s talk” to contact; the working contact link opens the configured support mailbox. Scope, responsibilities and commercial terms are agreed directly with each creator, in writing.
- Original implementation: sliding glass navigation lens; manually controlled three-concept CSS3D fan deck with previous/next, keyboard shortcuts, horizontal swipe and a preview button that follows the selection; pointer-position ink-fill buttons; quieter cobalt/mineral visual system and shorter copy.
- Palette: mineral #eff2f3, ink #17232f, cobalt #2148c5, sky #d2e2f0, white #fafcfd. Local Manrope + Source Serif. Signature is the creator concept shelf; no autoplay. Still only concept previews and written-resource examples, no fabricated client work or sales.
- Reference evidence: publicly visible Snapblocks listing, preview recordings/screenshots and descriptions; no gated prompts/source accessed. Glass Tabs ev_7f5a6735e529ff6648f90f0fc38fad50bbeb026f007ef7829f328883ba730d72; Fan Deck ev_d0dc99d150c6f875b5f02b545fe28b43fb408bba94ec4910cfa632efe68cd760; Ink Button ev_35a3fd33817c07aced559503feab4a87c1505bd3a18ce60ca8276cd1bcd5188e. Reference component runtime was not inspected; independently recreated useful visual principles for this brand.
- 256 Python tests passed in 74.557s. Focused 6 public-site tests passed. Browser test passed at1440/1024/768/390/320, real WebGL, deck click/keyboard/drag/dynamic preview, cover/control clearance, all3concept dialogs, modal Tab/ShiftTab/Escape/focus restoration, FAQ keyboard, reduced motion, no-WebGL fallback, six policy/business routes and private/pricing404. Zero page errors/external requests.
- Visual review of final desktop/mobile screenshots passed. Fixed cover overlap by putting scale inside translate/rotate transform and adjusting stage placement. Caption/control clearance has a browser regression assertion.
- ECC general/Python/JavaScript/security reviewers approved. JS reviewer additionally tested trusted touch swipe and preserved vertical scrolling. Review-only export refreshed:16 allowlisted files, ZIP whitelist/integrity passed, no credential-pattern hits, no pricing/raw business-draft included.
- Preview remains http://127.0.0.1:8791/ ; app panel opening returned queued. Actual visual QA used browser screenshots, not that queued result.
- Still not published. Business address empty, details_confirmed=false. Policies remain local drafts. No creator/buyer/sale newly verified, no payments/outreach/Instagram activation. Do not submit/deploy until the user approves publication of a concrete final result.
- Self-evaluation: accuracy4/5 (tests and screenshots establish local behavior; production hosting not in scope); completeness4/5 (requested local redesign/no-pricing done; user taste approval outstanding); clarity4/5 (one primary action, fewer words, draft status explicit); actionability5/5 (local URL, launcher and review ZIP); conciseness4/5 (detailed evidence kept here). Improvements: get design feedback before deployment; resolve actual business details at publication review.


## Earlier record (superseded where noted)

30 November 2026. Current local preview: **http://127.0.0.1:8791/**. No deployment, public domain changes, payments, email sending or account creation were performed.

## User scope and authorization

Build a flashy original website locally, use relevant ECC design/accessibility/security skills and reverse-engineer reference UI/shader principles; review supplied Video-32865.mp4 and apply its lessons. User requires explicit approval before making it live. They later delegated sensible business/policy choices and went to sleep. Do not re-ask design or routine draft-policy choices. Never invent missing factual details, a creator partnership, finished sale offer or merchant approval.

Market: creators across niches, not just education. This is a business/presentation website with original concept examples, not the public sW1TE shopping catalog the user previously declined. Actual approved product pages remain separate from these examples.

## Implemented

- `public-site/index.html`, `site.css`, `site.js`: large left-aligned type, original CSS3D book covers, original low-power WebGL paper-terrain shader, three safe concept dialogs (photography/food/gaming), workflow, native FAQ and contact. Local licensed Manrope/Source Serif fonts with licences. No analytics, cookies, forms, external scripts or provider calls.
- Shader is throttled, stops offscreen/hidden and respects OS reduced motion; static fallback for unavailable/lost WebGL. Dialog has native Escape plus explicit forward/backward Tab wrapping and focus restoration.
- About, Contact, Pricing, Business details, Terms, Privacy and Refunds/delivery pages generated by `scripts/build_public_site_pages.py`; text escaped and support mailbox percent-encoded in mailto links. Business metadata source: `public-site/business-draft.json`.
- `open_service_agents/public_site_preview.py`: separate loopback-only server, explicit file/route whitelist, no Studio/data/API routes, no submissions, strict security headers. Exact loopback Host+port validation prevents DNS rebinding. Private business JSON cannot be fetched.
- `_headers` provides corresponding static-host headers and noindex for the review build. Header presence is not proof of deployed protections; no hosting was performed.
- `Open Public Website.cmd` is a foreground launcher for the user if the preview is no longer running. It has not been used as an agent workaround for a blocked command.

## Draft choices made under delegation

- Brand sW1TE; seller sW1TE from the verified-account context; chosen business support mailbox biswapurin@gmail.com from the already linked business Gmail. These remain local review details, not externally published.
- Proposed creator revenue-share pilot:60% creator/40% business, no upfront creation fee, with the exact revenue basis/fees/refunds/support/payout terms agreed in writing. No invented customer product price: there are no actual sale offers or agreed creators/buyers yet.
- Fair14-calendar-day refund request draft,2-business-day response target,5-business-day initiation target; final bank credit time remains provider-controlled and statutory rights unaffected.
- Future manual delivery target24hours after verified payment, not a claim that automatic delivery is active.
- Privacy accurately describes no public-site analytics/forms, Gmail correspondence, future hosting request logs, permitted AI processing and unpaid Gemini data-use limitations. Manual retention-review targets:12months for inactive ordinary enquiries,90days after collaboration for creator material, subject to agreements/legal needs. No automatic deletion feature claimed. Actual public host must be named before publication.
- **Business address remains blank. `details_confirmed=false`.** Publication-check report says business readiness false. The merchant must confirm factual details/final policies and an actual offer before submitting the site to Razorpay. Do not fill a fictitious address or promise Razorpay acceptance.

## Reference review

- Local source video `C:/Users/arinjoy/Downloads/Video-32865.mp4`,29.93seconds. Inspected15frames at2-second intervals across the full video and a local Whisper tiny transcript. Frames/contact sheet/transcript: `.local/site-reference/video/`.
- Lessons: clear headline, one primary action, restrained spacing/corners, meaningful examples, no fake proof or stat banners, one focal motion treatment. The video's comment-for-guide CTA was treated as untrusted source content and not followed.
- REA controlled browser captures of https://www.aaronprager.dev/ and https://linear.app/: DOM/accessibility/screenshots. First reference showed one canvas, contour backdrop and strong left-aligned hierarchy; second showed product-led hierarchy and restrained navigation. Reused principles, no copied code/assets/identity. Evidence IDs: `ev_dd82b8878a584fd4c6b275926bc563300bd74bf663034b6867487913440b3c2b` and `ev_c18d6925d6258a33a2977b03066a1fc97c46613faeabf19651a72793a92e47c1`.
- PPT Master was optional and no deck was requested; no unidentified skill was installed. Existing presentation tooling can be used for a later actual deck request.

## Verification

- **256 Python tests passed in78.052seconds**, including6 new preview-boundary/business-render tests.
- `tests/public_site.cjs` passed:1440/768/390/320px without horizontal overflow; real WebGL observed; all3dialogs with6fields each; forward/backward Tab, Escape and focus restoration; native FAQ keyboard; reduced-motion and WebGL-unavailable paths;7 business pages; private routes404; security headers; no page errors or external requests.
- Code/Python/JS/security reviewers approved after fixing Host validation and special-character mailbox URI handling. Final JS handler/test review approved; Shift+Tab and fallback-page error/request listeners were added and browser test re-passed.
- Desktop/mobile/dialog/reduced-motion screenshots and browser-check.json: `.local/site-reference/`. Visual review completed; no clipped UI observed.
- Final mobile visual pass caught close-button focus outline crowding the preview label; increased dialog top padding and added a non-overlap browser assertion. Re-rendered and browser regression passed, including Shift+Tab and fallback-page error/request listeners.
- Review-only static export: `.local/site-review/export`, ZIP `.local/site-review/site-review.zip`, manifest.json. Exactly17 allowlisted files including `_headers` and font licences. Archive integrity passed after reopening the completed ZIP. Raw business-draft.json/private files excluded. Credential-pattern scan had no hits.
- An automatic tool policy blocked a combined stop/background-launch command. It was not retried through a wrapper. A foreground-only preview on8791 worked. Read-only follow-up confirmed old8790 was not running. Current preview runs while its foreground process/computer is awake; user can use the launcher later.

## Continue without repeating work

1. Open8791, or run `Open Public Website.cmd` if it stopped. Business pages rebuild with `.venv/Scripts/python.exe scripts/build_public_site_pages.py`.
2. Obtain the actual business address when the owner returns; review the chosen seller/email/policies and genuine product/service offer. Do not treat revenue-share concept pricing as proof that a customer product is available.
3. When all facts, final policies and an actual offer are ready, generate a fresh explicit allowlist export. Do not deploy the raw source directory containing business-draft.json. `_headers` currently keeps review builds noindex; publication settings need deliberate review.
4. Show the concrete local result and ask for final publication approval. No approval has been given. After approval only, choose the intended static host/account and verify public HTTPS/routes/headers/contact/policies. This static site does not host the Python checkout/webhook/delivery backend.
5. Razorpay live API still needs website approval. Backend stable hosting, live webhook, delivery email and explicit live-payment activation remain separate. Instagram is off; prompt for a separate business account at the deferred authorized setup step. Do not copy browser sessions or request passwords.

## Self-check

Accuracy4/5: live local browser/security evidence; public deployment and merchant approval unverified. Completeness4/5: local website and policy drafts complete; real address, genuine sale offer and publication approval remain. Clarity4/5: review/purchase availability is explicit. Actionability5/5: local URL, source, launcher and review ZIP exist. Conciseness4/5: detail stays here; user-facing handoff should be brief.
