# Creator workspace validation — November 16, 2026

Local working-tree validation, not a claim of production deployment or sales.

## Automated checks

- `python -m unittest discover -s tests -v`: **76 tests passed** in 21.4 seconds, including 11 new creator-project tests.
- JavaScript syntax checks passed for `app.js`, `creative.js` and `workspace.js`.
- `git diff --check` passed. Git reported Windows line-ending normalization notices, not whitespace errors.
- Python and JavaScript reviewers reproduced and then verified fixes for stale approvals, opt-outs, refresh, error recovery and pending transcript preservation. Final reviews reported no remaining significant findings in the reviewed scope.

## Browser verification

Headless Microsoft Edge tested the running isolated preview at widths **320, 390, 768, 1024 and 1440** pixels. No page errors, horizontal document overflow or requests to external hosts were observed during these journeys:

- Unlock fictional preview; navigate every Studio section.
- Search the collaboration board and open a saved project.
- Download the completed sample product pack.
- Discard an incomplete new project through confirmation.
- Preserve pending source text when saving collaboration details.
- Add a permitted source and retain it after refresh.
- Recover and save after a generation precondition error.
- Refresh records created outside the current page.
- Open the launch checklist and reload the page without losing saved records.
- Reject unauthenticated access to the creator-project API.

The sample ZIP contains **10 files**, including a PDF, manuscript, HTML, workbook, checklist, Mermaid mind map, SVG chapter map and JSON structure. It is prominently labelled a demonstration fixture, not a saleable product.

## Existing operator data

The existing SQLite database was backed up privately before restarting the local Studio. Rows in all pre-existing tables matched the backup after the schema migration and restart. The authenticated new API and health endpoint responded successfully. Fictional preview records are isolated from the operator database.

## Evidence limits

The initial creator intake accepts supplied text. A subsequent [reader integration](READERS.md) installed Agent Reach, watch-for-me and Claude Eyes and added video evidence tasks; it was validated with web search and original local video, not a third-party Instagram Reel. Browser sessions were not copied. Image generation, creator outreach, live payments and thousand-creator daily operation remain unverified. The normal server was restarted; no commercial sending or payment worker was started by this change.

A separate real-Ollama diagnostic used original example material in isolated state. It saved five stages, including two chapters, before being intentionally stopped at its five-minute budget. Saved checkpoints were retained and the isolated job marked stopped/failed rather than left running. **A complete real-model product did not finish in this diagnostic.** Its result is recorded with the preview artifacts as `local-model-pilot.json`; it must not be confused with the deterministic UI fixture or external commercial validation.
