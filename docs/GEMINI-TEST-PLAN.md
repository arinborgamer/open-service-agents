# Bounded live generation check

No generation is authorized just by saving a key. The following two calls are prepared for explicit usage approval.

1. One sample chapter with `gemini-3.5-flash-lite`, using only the original nonsensitive publication-checklist fixture in `examples/brief.json`. Request a completed worked example, fillable worksheet and learning checks. Output limit 4,096 tokens. Validate the returned schema and inspect the actual writing. This creates a sample file, not an approved commercial product.
2. One 1K illustration with `gemini-3.1-flash-lite-image`. Prompt: “An original editorial illustration of a paper checklist and three abstract workflow steps, blue and violet on warm white. No text, logos or real people.” One candidate, 1K resolution, maximum 1,536 output tokens. Validate/canonicalize the image and inspect it visually.

At the published rates checked on 29 November 2026, the combined requests are expected to cost less than $0.10. Actual project billing applies. No automatic retry, new billing setup, paid subscription, fallback model, creator data upload, product publication or email send is included. If writing fails, stop and report before attempting another generation request. The persistent image-enable switch stays off; a separately approved one-off image check enables it only in that test process.

Google AI Pro does not establish that these API calls are free. If the operator confirms the project is Free Tier and authorizes writing only, run only the sample chapter and leave image generation off. Metadata access checks already passed for both model IDs, but do not establish inference quota or successful generation.
