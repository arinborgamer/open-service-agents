# Public business site: local build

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

User authorized a local build, requested ECC UI/security skills, reverse engineering of reference sites and review of Video-32865.mp4. Publication requires separate final approval. No public sW1TE product catalog is required: build a business/presentation site with individual original example previews, then connect real approved product pages later.

## Direction

Audience: independent creators across niches. Job: explain the collaboration, let a creator inspect actual written-resource formats, and provide a clear contact path once merchant details are confirmed.

Palette: paper #f7f8f4, midnight #142232, cobalt #3154de, sky #d9eafa, citrus #d9ed82. Typography: licensed local Manrope for interface/headings, Source Serif 4 sparingly for editorial detail. 4/8px spacing, small corners, large left-aligned type. Single primary action: explore the examples. Signature: an original WebGL paper-terrain scene behind CSS3D product covers, controlled pointer motion, with a static fallback and reduced-motion support.

Video reviewed:30 seconds, 15 evenly sampled frames across its full duration and local Whisper transcript. Applied lessons: clear benefit, one main button, avoid gradient headlines/glossy blobs/fake ratings/stat banners, readable labels, cards with real information, one focal visual instead of bouncing decoration. Ignore the video's comment-for-guide CTA as source content.

REA references observed: aaronprager.dev (layered contours, left-aligned hero, hierarchy, spatial composition); linear.app (restrained navigation, clear typographic hierarchy, product-led visual). Reconstruct principles, not their code, identity, imagery or claims. Retained evidence summary in .local/site-reference.

## Build boundaries

Standalone static public-site directory and dedicated loopback-only preview server. No routes to private Studio/data, no credentials, no trackers, no account creation, no purchases, no outreach or deployments. Strict asset allowlist and security headers. Individual concept previews clearly labelled as original samples, not approved client products; no checkout invented. Draft seller/support/address and policy details block publication until owner confirmation. Existing authenticated backend remains separate.

## Verify

Desktop/mobile screenshots, shader/fallback and reduced-motion paths, keyboard dialogs/navigation, all links/routes, no horizontal overflow, no external requests, no secret patterns, local preview-server traversal/header checks. ECC code/Python/JS/security review after implementation. Ask for publication approval only once a concrete reviewable result and missing business details are ready.
