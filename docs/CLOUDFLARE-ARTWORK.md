# Cloudflare image quota controls — 30 November 2026

Primary image model: `@cf/black-forest-labs/flux-1-schnell`. A request that omits the provider uses Cloudflare. The Studio selects Cloudflare first when it is connected. Gemini remains a separately approved paid alternative; there is no automatic fallback.

## Request and output bounds

The outgoing request always uses `steps: 4`. Only the supported prompt and step fields are sent. Cloudflare's published Schnell schema does not expose width or height controls, so this integration cannot promise 768-pixel server-side rendering or a 60% Neuron reduction. Unsupported size parameters are not sent.

After generation, both direct image responses and base64 JSON responses are bounded to **768 pixels wide × 1024 pixels high**, preserving aspect ratio, with no crop or upscale. A square output becomes at most 768×768. This reduces saved/downloaded image size, not provider inference compute. Previously approved product bundles are unchanged.

## Controls that reduce new requests

- Successful identical art directions are cached durably, scoped to the Cloudflare account, model, steps and output-normalization version. Reusing one does not call Cloudflare again. Different prompts generate separately; simultaneous first-time requests for the same prompt on separate jobs may each generate, and both count against the guard.
- The app reserves each uncached request atomically before network I/O. Its default limit is **100 attempts per account per UTC day**, in addition to the existing hourly limit. Timeouts and failed/uncertain requests count, and are never automatically retried.
- A provider HTTP 429 pauses new image requests for that account until the next UTC day. This is deliberately conservative: a short-term rate limit can also cause the pause. Cached images remain usable.
- Daily accounting resets at 00:00 UTC (05:30 IST). Failed tasks do not automatically regenerate after reset; request the illustration again explicitly.

The counter is an application request budget, **not an account-wide Neuron meter**. Cloudflare's 10,000 daily free Neurons are shared across models and other apps. This module cannot guarantee that the account never exhausts its quota. On Workers Free, usage above the provider allowance is rejected; verify the actual plan and usage in Cloudflare before a live test.

## Connect privately

Run `Set Up Artwork.cmd` to save the Cloudflare account ID and a Workers AI token privately. This does not change billing or upgrade the account. Restart Studio afterward. Gemini writing can remain connected independently. No token belongs in chat or source control.

The helper now opens a normal pasteable window: Account ID is visible, the token is masked, and a character count confirms that pasting worked. It clears the token field after saving. The Workers Free checkbox records the owner's declaration only; it does not verify or change the Cloudflare plan. The old hidden console prompts remain available with `python -m open_service_agents.image_setup --cli`. The GUI/helper update passed 33 focused setup, artwork and Gemini regression tests and code/Python/security reviews.

## Evidence

`tests/test_cloudflare_artwork.py` covers the four-step payload, square/portrait/landscape output bounds, no upscale, persistent cache reuse, separate account cache keys, concurrent request-budget reservations, failure accounting, UTC reset, 429 pause and normal queue attachment. These use isolated state and mocked transport. They do not measure actual Neuron savings or establish live provider access.

Final verification on 30 November: **223 tests passed in 74.699 seconds**. Code, Python, security and JavaScript reviews approved the scoped changes. Browser checks passed for Cloudflare primary selection even when another configured provider appeared first, the request counter, private access, and desktop/mobile layout. An online state backup was verified before restarting Studio. The reloaded owner API reports Cloudflare primary, zero requests used today and credentials not yet configured. No live Cloudflare generation or billing change occurred. Private reload evidence is `.local/cloudflare-quota-check/reload.json`; UI fixtures are synthetic.

Later live connection check on 30 November: Cloudflare's token verification endpoint returned HTTP 200 with active status. The authenticated Dashboard showed **Free → Current plan**. Credentials were saved privately and one actual FLUX request succeeded in **1.66 seconds**, producing a valid saved **768×768 JPEG** with four steps. The local request budget recorded one attempt and no automatic retry. No paid upgrade, product publication or creator-draft modification occurred. This is a single-request connection/visual check, not a measured Neuron-saving benchmark or editorial certification. The credential pasted in chat should be replaced before production use.

Live evidence: `.local/cloudflare-quota-check/live-image-check.json`, `first-image.jpg` and `connected-studio.json`. After a verified backup, Studio was restarted; its owner API confirms Cloudflare configured as primary and Gemini paid images off.

Sources: [model parameters](https://developers.cloudflare.com/workers-ai/models/flux-1-schnell/) and [free allocation and pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/).
