# Figma design archive: DECKDAEMON, Field Guide and shared design system

**Purpose.** Make Figma optional for future development. The team's Figma subscription ends on 2026-12-27. This folder holds everything that could be read from Figma through a read-only connection on 2026-12-12, in plain, portable formats, so engineering can continue from GitHub alone.

**Scope.** Documentation, design specifications, portable renders and archival records only. Nothing here changes the production application, the Cardcade engine, deck lists, Baseline 005 or simulation behaviour. Nothing in Figma was edited. The v0.4 implementation branch (`agent/deckdaemon-v04-roster-448`, draft PR #449) was left untouched.

## Acceptance status

The authoritative record is [`STATUS_REGISTER.md`](STATUS_REGISTER.md). Original Figma wording in `specs/` is kept as written, even where the register supersedes it.

| Design | Status |
|---|---|
| DECKDAEMON v0.3 | **Accepted and implemented** on `main` (`ee9bafed8f0e665713b0486278220a25eb91e523`, PR #444, 2026-11-28) |
| DECKDAEMON v0.4 visual design | **Accepted as engineering reference** (HQ, Issue #447, 2026-12-01) |
| DECKDAEMON v0.4 engineering work | Authorized only through separately scoped implementation directives |
| PR #449 bounded roster | Draft, unmerged, not independently Windows-validated |
| Complete v0.4 implementation, packaging and release | **Not approved** |
| DECKDAEMON v0.1 (both files) | Superseded |
| New Player Field Guide 0.3 | Board complete in Figma; v0.4 art pass is a draft for two pages |
| The Underground Press | Integration closed. Page names listed only; contents not opened or exported. |
| Sewer Board, Cardcade Viewer | Roadmap cards only; no screens drawn |

## Contents

| Path | What it is | Format |
|---|---|---|
| [`STATUS_REGISTER.md`](STATUS_REGISTER.md) | Authoritative acceptance status for every design in this archive | Markdown |
| [`FILE_AND_FRAME_INVENTORY.md`](FILE_AND_FRAME_INVENTORY.md) | Every Figma file, page, top-level frame and component with node IDs and sizes | Markdown |
| [`figma_inventory.json`](figma_inventory.json) | The same inventory, machine-readable | JSON |
| [`metadata/`](metadata/) | Full node trees (every layer: ID, type, name, position, size) for the three inspected pages | XML |
| [`DESIGN_SYSTEM.md`](DESIGN_SYSTEM.md) | Colours, typography, spacing, window sizing, navigation, components, states, artwork | Markdown |
| [`design_tokens.json`](design_tokens.json) | Colour, radius, type, spacing and per-size layout tokens | JSON (W3C design tokens style) |
| [`specs/DECKDAEMON_V0_4_HANDOFF.md`](specs/DECKDAEMON_V0_4_HANDOFF.md) | v0.4 handoff spec, word for word | Markdown |
| [`specs/DECKDAEMON_V0_1_HQ_HANDOFF.md`](specs/DECKDAEMON_V0_1_HQ_HANDOFF.md) | v0.1 HQ handoff frame | Markdown |
| [`specs/DECKDAEMON_V0_1_STANDALONE_NOTES.md`](specs/DECKDAEMON_V0_1_STANDALONE_NOTES.md) | Standalone v0.1 file's handoff notes | Markdown |
| [`specs/GUI_STRATEGY_BOARD.md`](specs/GUI_STRATEGY_BOARD.md) | GUI strategy board text | Markdown |
| [`V0_3_VS_V0_4_REVIEW.md`](V0_3_VS_V0_4_REVIEW.md) | Baseline SHAs and PRs, side-by-side renders, decision purposes, implementation matrix, discrepancies, open questions | Markdown |
| [`MANUAL_EXPORT_CHECKLIST.md`](MANUAL_EXPORT_CHECKLIST.md) | What HQ must export natively before Dec 27, and how to verify it | Markdown |
| [`renders/`](renders/) | 15 PNG renders of frames, with [`SHA256SUMS`](renders/SHA256SUMS) | PNG, 1x |

## Figma files and how they relate

| File | Link | Holds |
|---|---|---|
| GUI Design HQ & Roadmap | https://www.figma.com/design/qToGMEZKe2X74Yu6ba0eJ7 | DECKDAEMON (the repo's "Cardcade GUI") v0.1, v0.3, v0.4, strategy board, all DECKDAEMON components |
| DECKDAEMON | https://www.figma.com/design/oDbNgNNXyz0xMVNx6kMfwY | Earlier standalone v0.1 concept |
| Field Guide / Underground Press | https://www.figma.com/design/4uyw9NxWRCAaP3dD3iO1Wn | Field Guide 0.3 board, its components and art-pass drafts; Underground Press pages 00–10 |

There is no separate Cardcade GUI file. Components are local to each file; nothing is published to the team library. Opening these links needs access to the owner's Figma team, and they stop being editable after the subscription ends.

## What could not be exported through the connection

These are reported, not worked around:

1. **Native `.fig` files.** The connection has no export for them. HQ must use File → Save local copy; see the checklist.
2. **Full-resolution images and SVG vectors.** The connection returns temporary download links on Figma's asset server, which this session's network could not reach (HTTP 403). No original image fills, SVGs or 2x/4x renders are included. Temporary asset links were deliberately not recorded.
3. **Render resolution.** All renders are 1x screenshots. The Field Guide is captured only as one 1x image of the whole 16-page board, which is not print quality.
4. **Hidden draft.** Field Guide art-pass page 02 (`33:256`) is hidden in Figma and rendered as an empty image, so no render is included. Its layer tree is in `metadata/field-guide.page-1.xml`.
5. **Field Guide file title.** The connection does not expose it; HQ should record it in the checklist.
6. **Version history and comments.** Not available through the connection (the HQ file has no comments).
7. **Underground Press pages.** Deliberately not opened, per the directive that this work stays closed.
8. **Other files.** The connection cannot list a team's files, so any file not linked from the three above is not covered.

## Regenerating or extending

Node IDs stay valid while the Figma files exist. After Dec 27, use the native `.fig` copies (import into Figma drafts) or the archived renders and specs. `FILE_AND_FRAME_INVENTORY.md` was generated from `figma_inventory.json`, and the JSON from the XML files in `metadata/`.

## Validation for this change

Documentation and static assets only: no runtime code, schema, migrations, tests, workflows or licence changed. Application tests and Ruff were not run, because no Python changed.
