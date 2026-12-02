# Creator product design

Use **Creators → open a creator → Look & colours**. Choose a palette and reading layout, then save the collaboration. The same controls are under **Make → Create → Look & colours** for a standalone brief.

## Visual identities

- Six palettes: Ocean blue, Forest green, Warm terracotta, Orchid violet, Golden amber and Slate blue.
- Two layouts: Editorial guide (serif reading text and a full-colour cover) and Field notes (sans-serif text, a light notebook cover and an accent rail).
- Automatic suggestions use the creator's profile URL, or the topic for a brief without a creator. Suggestions are deterministic and can repeat; choose a palette manually when needed.
- The preview uses the same automatic seed as generation, including when creator context is added or removed.
- Covers, reading backgrounds, section headings, linked contents, workbook editions, SVG chapter maps and the product page share the saved identity.

This is visual presentation, not access control or a way to conceal the software behind a product. No retention or sales improvement has been measured. Authentication and creator permissions remain separate.

## Editions and approvals

Design settings are validated against fixed choices and saved into the generation brief as a versioned snapshot. Arbitrary CSS is not accepted. Changing a creator's saved design clears its linked edition and recorded approval, so a new edition must be produced and reviewed. An existing approved product continues to use its own original snapshot.

Legacy jobs without a design snapshot keep the previous export format. Merely saving an old collaboration with the default automatic option does not silently restyle its existing edition. Choose an explicit palette to adopt the new design on its next edition.

## Fonts and portable files

Manrope and Source Serif 4 are bundled locally, including their SIL Open Font License files. The static fonts are built from a pinned Google Fonts revision; source URLs, hashes and build version are in `open_service_agents/assets/fonts/PROVENANCE.json`. `scripts/vendor_product_fonts.py` requires FontTools 4.68.0 to reproduce the static assets. FontTools is only a build tool; it is not required to generate products.

Styled product ZIPs include the font files and licences, `design.json`, readable HTML and PDF editions, plus HTML/PDF workbook editions when PDF support is installed. A portable storefront ZIP includes the matching stylesheet and fonts. No font API, image-generation key, image model, tracking code or third-party font request is used by these designs. PDF generation remains an optional installation feature and reports an actionable error if missing.

## Verification — 17 November 2026

- All **113 Python tests** passed. Six design tests cover edition snapshots, approval invalidation, input rejection, contrasts, themed outputs, optional PDF errors and legacy preservation.
- Edge checked palette/layout saving and reopening, automatic context changes, local fonts, actual owner asset routes and portable product/workbook/store pages at 320, 390 and 1440 pixels. No page errors, failed responses or horizontal document overflow were recorded.
- Separate JavaScript and Python reviewers approved the fixes. Body text against paper and white cover text against every accent meet a 4.5:1 contrast ratio. This is not a full accessibility certification.
- Blue Editorial and terracotta Field notes samples reuse the same original-material local AI QA draft, not a real creator's private material. Four PDFs were rendered with Poppler and visually checked. Each product sample has 11 pages and each workbook has 5; no page contains only orphaned references. Extracted text confirms the source references remain, and font resources confirm embedding.
- A wheel build includes all four static fonts, both licences and provenance metadata. No accounts were connected, messages sent, payments made or public deployment performed by this change.
- Saved operator records and private runtime settings were backed up and preserved. Sample generation and UI writes used isolated state.

The task's `outputs/creator-design` folder contains two sample packs, a visual comparison, PDF page contact sheets, browser results and the test log.

## Self-review

Accuracy 4/5: output and snapshot behavior are verified; retention remains unmeasured. Completeness 4/5: product identities are implemented, with custom artwork still separate. Clarity 4/5: the main choice is two controls inside one disclosure; optional edition guidance remains longer. Actionability 4/5: controls and downloadable samples are available, though each creator still needs review. Conciseness 4/5: shared theme settings replace per-format configuration. Overall 4.0/5. The next useful check is a real creator's feedback on a completed edition.
