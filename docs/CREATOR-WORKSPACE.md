# Creator workspace

The creator board turns a product idea into a tracked collaboration, a source-backed draft and a downloadable review pack. All creator stages are operator records, not externally verified agreements or publication events.

## Local preview

From the repository, run:

```powershell
.venv/Scripts/python.exe scripts/preview_creator_workspace.py
```

Open `http://127.0.0.1:8789/studio?preview=1`, then choose **Open fictional preview**. The preview uses a temporary database, synthetic source material and the deterministic demo writer. It does not load private runtime configuration or start any background workers. Stopping it discards its records. Do not bind this preview to a public interface.

## Working with real material

1. Start the normal authenticated Studio with its existing private configuration.
2. Choose **Creator workspace → New collaboration**. Save the creator, product, reader problem and next action.
3. Add short source notes, captions or supplied transcripts, with their source URLs and usage basis. Plain-text `.txt` / `.md` files can fill the transcript field locally. A Reel URL is only a reference: this feature does not fetch, play or transcribe the video.
4. Record the reference to the actual signed agreement, responsibilities and proposed affiliate commission. The default proposal is 60% creator commission for eligible Whop affiliate checkouts attributed by the creator's code. This is not a guaranteed 60/40 net split on every sale; confirm eligibility, fees, refunds, terms and actual balances in Whop.
5. Move to **Agreement recorded**, then queue a product draft. Production requires sources that can be adapted; research-only notes cannot be used through this workflow. A configured local model and running `osa worker` process are needed for real generation.
6. Review the completed draft and **Download product pack**. It includes the manuscript, HTML, optional PDF, reflection workbook, checklist, SVG chapter map, editable Mermaid mind map and JSON structure. Companions are derived from draft sections, not a second independent source of expertise.
7. Record creator approval of the actual final files. Approval is bound to the linked brief and artifact contents. Changing sources or production details detaches the old edition; queuing a new edition clears approval. Changes to the saved draft require fresh approval before recording a launch.

Save collaboration details before saving a source. Pending source fields survive a collaboration save. **Discard unsaved edits** has a separate confirmation. Conflicting edits from another tab are rejected rather than overwritten.

Declined/do-not-contact stages suppress known email contacts matched through the creator profile and cancel unsent outreach. Equivalent Instagram handle URLs are matched, including a trailing slash, host aliases, case and query variations. This also applies when the contact is imported later. Paid-order delivery is kept separate. Returning a project to another stage does not automatically remove a suppression.

## Prepared, not connected

- The launch checklist reports local configuration presence, not successful API access or provider approval.
- The optional [web/video reader kit](READERS.md) adds key-free search, video evidence tasks and a guarded Instagram profile/post route. Image generation and autonomous negotiation remain unconnected. Third-party Instagram access has not been validated.
- The existing authenticated research, draft review, inbox, Whop checkout and storefront features remain available.
- The existing production Compose file is deployment preparation; no server was purchased or public deployment performed.
- No email volume increase, commercial message, live payment, new provider account or browser-session copy is part of this change.

## Owner handoff

See [OWNER-HANDOFF.md](OWNER-HANDOFF.md) for the account and decision steps that need the owner.
