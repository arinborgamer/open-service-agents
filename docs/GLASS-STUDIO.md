# Glass Studio — design and validation

Updated 16 November 2026. This is an original visual shell around the existing Studio workflows.

## What changed

- Five main destinations: Home, Creators, Make, Inbox and More. Secondary tools remain in More and the keyboard launcher (Ctrl/Cmd+K).
- Home presents one next action, three starting paths and three recent collaborations.
- Product creation uses Idea → Material → Create. Inputs and model/workflow choices remain available; secondary options sit in disclosures.
- Glass panels use readable, mostly opaque surfaces. The original CSS 3D sculpture is decorative and static. Less decoration is available under More; system reduced-motion, reduced-transparency and high-contrast preferences are respected.
- Short labels and optional help reduce the amount of text shown at once. Saved work, source editing, creator agreements, approvals, readers, drafts, store and inbox functions are retained.
- Browser storage holds only decoration/help preferences. It does not store the workspace key or drafts.

These choices follow focus and clear-content guidance; they are not a clinical assessment of ADHD or a claim that one layout suits everyone. Useful references: [W3C Help users focus](https://www.w3.org/WAI/WCAG2/supplemental/objectives/o5-user-focus/) and [W3C Use clear content](https://www.w3.org/WAI/WCAG2/supplemental/objectives/o3-clear-content/).

## Reverse-engineering evidence

The requested reverse-engineer-anything skill was used with REA against an owned headless Edge browser on debugging port 9331. Only public pages were inspected, without login or interaction with a private app. The observations below come from rendered screenshots and passive page/accessibility inspection; no private implementation, app source or design assets were copied.

| Public reference | Observed pattern | Applied interpretation |
| --- | --- | --- |
| [Raycast for Windows](https://www.raycast.com/windows) | Compact launcher hierarchy and translucent layered surfaces in the rendered marketing page | A contained searchable tool dialog, restrained glass and concise labels |
| [Linear UI refresh](https://linear.app/changelog/2026-03-12-ui-refresh) | Consistent navigation/header hierarchy and quieter secondary information in the public refresh presentation | Stable five-item navigation, progressive disclosure and clear destination headings |

REA evidence identifiers:

- Browser target inventory: `ev_6643c2e756930c4ebb5880e2d939ae37808751bc833e279859f2f99929a424b7`
- Raycast passive inspection: `ev_6fc394ec784d043d703a198360291c63ef63510571fbdf7713b7bba4a8984900`
- Raycast screenshot: `ev_9648e6cf9adcfe57fa017e988c8eeb8b63725d3178ec7ca28f875f2733b163f7`
- Linear passive inspection: `ev_79298cb99fb7e61f896becb8e1533841cc2d738ec4a4c7ba72d2b599e8d420b8`
- Linear screenshot: `ev_99a86aa45f3723d54ca1187002736d691e71fd1057c1f4d50a9db030897d5a0e`

Reference captures and new Studio screenshots are in the task's `outputs/glass-studio` folder, outside the repository. These observations concern the public pages, not a reverse-engineered full Linear or Raycast application.

## Verification

- All 96 Python tests passed during this UI change. They cover the local backend; they do not prove live third-party operations.
- Edge browser checks passed at widths 1440, 1024, 768, 390 and 320 with no document overflow or page errors.
- Tested five-item navigation, nested icon clicks, More destinations, three-step progression, invalid Enter handling, retained material after Back, preference persistence and command-palette Escape.
- A creator was saved and edited in a temporary fictional preview. The old form was replaced, and a fresh API read confirmed the saved value. No real creator records were edited for these tests.
- Separate review reproduced preservation of another modal's unsaved edits when Ctrl/Cmd+K is pressed, repeated palette invocation, and accessible heading/dialog focus.
- Accessibility review checked visible validation, disclosure opening for invalid hidden controls, reduced motion, navigation state and decorative 3D semantics. Form-control borders were increased to `#858da6` (at least 3:1 against their light field backgrounds).
- JavaScript syntax checks and final code review passed. This was a scoped accessibility review, not a complete WCAG certification.
- The actual Studio on port 8787 and clean fictional preview on port 8789 were restarted and checked in Edge. The actual workspace unlocked successfully with the new Home and five-item navigation; mail and inbox remained off, payment mode remained test, and Instagram session access remained off. All 28 database tables matched the online SQLite backup by row count/content digest, and the private runtime configuration hash was unchanged.

Instagram account access was not enabled by the redesign. A separate business identity is optional; account login and permission to automate access are separate requirements. This work does not establish live Instagram reading, outreach capacity, payment approval or revenue.

## Self-evaluation

| Axis | Score | Evidence and next improvement |
| --- | --- | --- |
| Accuracy | 4/5 | Browser behavior and API persistence were checked; third-party operations remain outside the evidence. |
| Completeness | 4/5 | Navigation, glass, static 3D, text reduction and guided creation are implemented; a personal usability session is still needed. |
| Clarity | 4/5 | Main choices and next actions are short; optional legacy workflow forms still contain technical detail. |
| Actionability | 4/5 | The local preview and actual Studio serve the new UI; hosting and integrations are separate tasks. |
| Conciseness | 4/5 | Home reveals only a few paths; advanced disclosures retain necessary longer guidance. |

Overall: 4.0/5. Highest-value next improvements are observing the owner's first session, shortening any specific legacy panel that causes friction, and expanding assistive-technology testing. The owner's own experience is the deciding evidence for whether the layout helps.
