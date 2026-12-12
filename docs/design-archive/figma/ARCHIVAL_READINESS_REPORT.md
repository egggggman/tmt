# Figma independence and archival readiness (preliminary)

Prepared 2026-12-12 for HQ review. Preliminary because the Field Guide 0.3 documentation has not yet been integrated into this repository.

## Summary

| File | Native copy | Verified | Repository documentation | Enough to work without paid Figma |
|---|---|---|---|---|
| GUI Design HQ & Roadmap (DECKDAEMON) | Saved; SHA-256 `dfe6a954…6bba` | **Passed** (this PR) | **Complete** in this folder | **Yes** |
| DECKDAEMON Visual Concept v0.1 (HQ Review) | Saved; SHA-256 `965f1276…d087` | **Passed** (this PR) | **Complete** in this folder | **Yes** (historical reference) |
| Field Guide 0.3 (with The Underground Press) | Saved; permanently preserved on CARDCADE | **Passed** on CARDCADE | **Pending integration** into `field-guide-0.3/` | Expected yes, to be confirmed when its reports are integrated |

DECKDAEMON work can continue from GitHub alone: every v0.4 screen, component, state, variable, text string and layer style is now in plain text, and the full-resolution portraits are on draft PR #449. The native `.fig` copies remain the only source of vector geometry and the small Leonardo Field Guide image.

## Status of the designs

| Item | Status |
|---|---|
| DECKDAEMON v0.3 | Accepted and implemented on `main` (PR #444) |
| DECKDAEMON v0.4 visual design | **Accepted as engineering reference** (HQ, Issue #447 comment of 2026-12-01) |
| DECKDAEMON v0.4 engineering work | Authorized only through separately scoped implementation directives |
| PR #449 bounded roster implementation | Draft, unmerged, not independently Windows-validated |
| Complete v0.4 implementation, packaging and release | **Not approved** |

Authority: [`STATUS_REGISTER.md`](STATUS_REGISTER.md).

## What this archive now holds

| Need | Where |
|---|---|
| Native verification reports | [`native/GUI_DESIGN_HQ_VERIFICATION.md`](native/GUI_DESIGN_HQ_VERIFICATION.md), [`native/DECKDAEMON_V0_1_VERIFICATION.md`](native/DECKDAEMON_V0_1_VERIFICATION.md) |
| Recovered layer inventories | [`native/*.native-layers.json`](native/), [`metadata/`](metadata/), [`FILE_AND_FRAME_INVENTORY.md`](FILE_AND_FRAME_INVENTORY.md) |
| Live text | [`native/GUI_DESIGN_HQ_LIVE_TEXT.md`](native/GUI_DESIGN_HQ_LIVE_TEXT.md), [`native/DECKDAEMON_V0_1_LIVE_TEXT.md`](native/DECKDAEMON_V0_1_LIVE_TEXT.md) |
| Variables, colour tokens and text styles | [`native/VARIABLES_AND_TEXT_STYLES.md`](native/VARIABLES_AND_TEXT_STYLES.md), [`design_tokens.json`](design_tokens.json), [`DESIGN_SYSTEM.md`](DESIGN_SYSTEM.md) |
| Layer styling (auto-layout, radii, strokes, fills) | `native/*.native-layers.json` |
| Specifications | [`specs/`](specs/) (v0.4 spec confirmed against the native file) |
| Renders | [`renders/`](renders/) (15 PNG, 1x) |
| Artwork inventory and checksums | [`ARTWORK_INVENTORY.md`](ARTWORK_INVENTORY.md) |
| Fonts and licences | [`FONTS.md`](FONTS.md) |
| Native archive locations and checksums | [`EXTERNAL_ARCHIVES.md`](EXTERNAL_ARCHIVES.md) |
| Reproducible recovery | [`native/README.md`](native/README.md) and [`native/tools/fig_archive_tool.py`](native/tools/fig_archive_tool.py) |

## Corrections made in this update

1. **Rejected-state colour.** The archive said the rejected colour had no Figma variable. The HQ file defines `status/rejected` as an alias of `danger/red` `#d85c4a`, used by the v0.4 `SOURCE REJECTED` label. The app on `main` uses `#ff765f`. Recorded as discrepancy 9 in [`V0_3_VS_V0_4_REVIEW.md`](V0_3_VS_V0_4_REVIEW.md); no code was changed.
2. **Portrait resolution in Figma.** The avatar fills are the 1024 × 1024 originals, not 32 × 32.
3. **Field Guide file title.** Recorded as "Mutants the Gathering — Field Guide 0.3".
4. **Primitive variables and the v0.1 palette** added to the token record.

## Remaining gaps

1. **Field Guide documentation** is pending integration into the reserved `field-guide-0.3/` folder, including its verification report, layer inventory, image checksums and the full SHA-256 of its `.fig`.
2. **Local paths** of the HQ and DECKDAEMON v0.1 `.fig` copies on the owner's machine are not recorded; only the Google Drive copies are.
3. **Missing page renders.** The repository has 1x renders only. The 2x PNG and PDF exports in [`MANUAL_EXPORT_CHECKLIST.md`](MANUAL_EXPORT_CHECKLIST.md) were not made; the 26 components and the hidden Field Guide page 02 have no individual renders here. These need Figma before 2026-12-27 or a later re-import.
4. **Raw vector data.** Icons, halftone dots and brush strokes exist only as Figma geometry inside the `.fig` files; there are no SVGs.
5. **Free Figma re-import** of the `.fig` files has not been tested.
6. **Restricted font.** Turtles (Field Guide cover) has no licence; it must not be bundled. The other Field Guide font licences were reported, not read.
7. **Version history and comments** are not kept in a `.fig` local copy.
8. **Rejected colour decision.** HQ to choose between Figma `#d85c4a` and code `#ff765f` before the v0.4 evidence states are implemented.
9. **Artwork rights** remain unresolved (Issue #450).

## Readiness

The DECKDAEMON part of the archive is ready for HQ's final review. The archive as a whole becomes final once the Field Guide documentation is added to `field-guide-0.3/` and reviewed. PR #452 stays in draft.
