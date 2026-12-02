# sW1TE interaction upgrade — Phase 0 complete
2026-12-01. Local-only scope; no pricing, publication, payment or mail changes. Implementation has NOT begun at this checkpoint.

## Observed reference evidence
REA controlled browser visual/accessibility captures at1280x900:
- Teenage Engineering ev_cab5a9b4fe4b2ba25cd6a72686cd717ca5046f70dbf3d5a43f774f93c1ac7809 — instrument-like editorial hierarchy, isolated product focal point; sampled navigation16px/24px weight100, no shadow. No h1/h2 matched; display ratios unknown.
- Linear ev_36ea2742638f063a434756d787a434eeab33bf5c1b6fea557c1237bb9823b669 — sampled h1 64/64px, tracking-1.408px=-.022em; h2 40/44px; nav color/background100ms cubic-bezier(.25,.46,.45,.94).
- Vercel ev_f6ce250c5475f57e309fea1e7dfe2048f9ae0b40db55e0747d675b23f9438850 — h1 64/64px and h2 56/56px, both tracking-.06em. Border color rgb235,235,235, no sampled control shadow.
- Stripe ev_09fa44dd2308296869999c91a595e65a19b2954434fe0ca87e9abdd265961f0f — h1 48/55.2px tracking-.02em; h2 32/35.2px; navigation240ms cubic-bezier(.45,.05,.55,.95), no sampled shadows. These are current viewport-specific computed values, not universal brand tokens.
- Rauno craft ev_2b6342ddb0508605d7f929b7be9b9c103e27f7579b84ebcdf2b8bc757fc9df9e; public essay https://rauno.me/craft/interaction-design CSS snappy(.2,.8,.2,1), spatial origin continuity and interruptibility.
- Emil ev_da9737d110a267918042e09dd407e3b40c005a730bf3afd04398437fc3e7b347; https://animations.dev/learn/animation-theory/the-easing-blueprint : linear hold timeline; press .97/150ms; ease-out for arrivals, ease-in-out for morphs. Public tutorial reset spring m.75/k100/c10 is example-specific, not a universal preset.
- Shader demo https://stegu.github.io/webgl-noise/webdemo/ ev_7e9d832b3ffdf508b22642a1b1c97bc66237b2a7b0e3377119b2a8d8e486d3ef ; simplex triangular lattice reference https://github.com/ashima/webgl-noise ; fBm octave math https://thebookofshaders.com/13/ .
- Exact proprietary Bonfire shader/springs were not identified; no gated code accessed or claimed recovered. Build our own math, not a branded clone. No evidence supports claiming all references use the requested burn/ASCII mechanics.
Computed samples saved in .local/site-reference/phase0-computed.json.

## Chosen sW1TE engineering spec (design decisions, not extracted values)
- Preserve all current copy/routes/core sections and concept previews; retain ordinary Let's talk contact path. Add Hold to ignite and a reversible Studio mode dialog, not actual private Studio access.
- Paper #F8FAFC, ink #0F172A, cobalt #2563EB, obsidian #060A0F; cyan #06B6D4 confined to thermal rim. Hairline rgba15,23,42,.08, inset white hairline, no ambient blurry shadows. Local Manrope/SourceSerif; display tracking-.06em, heading line-height1.0–1.12, numeric readouts tabular. SVG grain .025 opacity. Keep hero visual dedicated on right.
- Motion critical springs m1/k400/c40 (zeta1), detent .985/150ms, Expo-out(.16,1,.3,1), wake decay tau.22s. Springs analytical/time-based, no layout-property animation. ResizeObserver measures nav children after font load.
- Hold idle→holding→returning or opening→dark→closing→idle.1500ms linear fill; statuses at0/.35/.75. Pointer capture, Space/Enter repeat guard; early release, pointercancel, lost capture, blur/visibility cancel; no late timer can open after cancellation. Release uses critical spring to0. Vibration only optional supported touch at80%, no fallback prompts.
- Burn: transient full-viewport WebGL2 alpha overlay over live dark dialog, origin at trigger center in normalized coordinates. Own 2D simplex gradient implementation, four fBm octaves, frequency4.8, lacunarity2, gain.5, amplitude.075; aspect-correct radial field. Stable spatial noise for exact reverse.1500ms hold then1100ms burn; paper outside; char width.032, white ridge.005, cobalt/cyan inner glow width.055; alpha0 interior. The overlay represents procedural paper, not a claimed pixel snapshot of the DOM. No CSS circle clip. Reverse same field1→0; destroy transient canvases/buffers/programs/context, pointer-events:none always. CPU contour samples drive capped96 embers, exponential air drag/updraft/alpha decay. WebGL unavailable/lost: instant safe theme switch. Never require animation for contact.
- ASCII: shared JS simplex/fBm3octaves, ramp ' .:-=+*#%@', ~11px cells; Canvas2D/DPR<=2, cached glyph atlas; quantized luminance, cursor-vx/vy wake exponential decay/directional ripple. Fixed bounded cell count and pause offscreen/hidden. Light slate→cobalt, dark cobalt→cyan plus sparse dust. Render static frame under reduced motion; no DOM grid.
- Reels: word wrappers preserve natural line breaking; original full word is invisible width/kerning reference, absolute per-character slots overlay with invisible glyph references. Six deterministic curated glyphs ending at target; transform-only expo650ms+<=120ms total stagger. Parent aria-label plain text; visuals aria-hidden. IntersectionObserver one-shot; rapid scroll cancels to final readable state; reduced motion always plain/final. No reshuffle on every scroll.
- Magnetic visual contents max3px, mouse only, never move hitbox; focus-visible retained.

## Architecture and ownership
- motion-math.js: deterministic noise/fBm and critically damped spring; runtime tokens, testable pure hold state machine.
- ascii-field.js: lifecycle-managed hero/dark Canvas2D field; no network.
- editorial-motion.js: reels and measured spring nav/magnetic mechanics.
- burn-portal.js: hold controller, shader/embers, modal/focus/reverse/disposal.
- interactions.js: initialize modules; existing site.js retains concept/modal/deck behavior.
- New assets explicitly allowlisted in preview/export, strict CSP unchanged. Generated business pages still use site.css only.
- Reuse existing local font assets; no new runtime dependencies, APIs, credentials or external requests.

## Phase 2 gates
Existing Python and browser suites; pure math/hold cancellation/repeat/completion tests; trusted pointer and keyboard holds, early cancel/blur/pagehide/visibility, touch; reverse/focus restoration, no blocking/lingering overlay/context. Reduced motion and WebGL2 failure/contextloss safe. Nav measure afterresize/fonts, zero horizontaloverflow at320–1440, readable reel final and preserved wordwidth, no layoutshift instrumentation. Screenshot review light/midburn/dark/mobile. Measure rAF frame intervals AND renderer CPU cost; target60fps but report observed host/software-renderer limits honestly. Refresh whitelist ZIP and handoff; ask before publication.

Phase 0 status: COMPLETE. Required references inspected; observed/inferred/chosen mechanics separated. Proceed to Phase 1.

