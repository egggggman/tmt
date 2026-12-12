# Figma independence and archival readiness

Prepared 2026-12-12 for HQ's final review. All three native files are now verified and documented in this archive. This report becomes final when HQ accepts PR #452.

## Summary

| File | Native copy | Verified | Repository documentation | Enough to work without paid Figma |
|---|---|---|---|---|
| GUI Design HQ & Roadmap (DECKDAEMON) | Saved; SHA-256 `dfe6a954…6bba` | **Passed** (this PR) | **Complete** in this folder | **Yes** |
| DECKDAEMON Visual Concept v0.1 (HQ Review) | Saved; SHA-256 `965f1276…d087` | **Passed** (this PR) | **Complete** in this folder | **Yes** (historical reference) |
| Field Guide 0.3 (with The Underground Press) | Saved; SHA-256 `2ca0f394…74610ac`; permanently preserved on CARDCADE | **Passed** on CARDCADE; package re-verified here (25 of 25 checksums) | **Complete** in [`field-guide-0.3/`](field-guide-0.3/) | **Yes**, as a source of record (fonts and vectors excepted, below) |

Field Guide work can also continue from GitHub alone for layout, text, components, tokens and styles: every one of the file's 1,449 layers, all live text (including the hidden 02 art pass) and its design system are in `field-guide-0.3/`. Its images are indexed with checksums but kept outside the repository. The Underground Press pages are inventoried as archive material only.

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
| Artwork inventory and checksums | [`ARTWORK_INVENTORY.md`](ARTWORK_INVENTORY.md), [`field-guide-0.3/images/image_index.csv`](field-guide-0.3/images/image_index.csv) |
| Field Guide recovery record | [`field-guide-0.3/`](field-guide-0.3/) and its delivery manifest [`FIELD_GUIDE_0_3_SHA256SUMS.txt`](FIELD_GUIDE_0_3_SHA256SUMS.txt) |
| Fonts and licences | [`FONTS.md`](FONTS.md) |
| Native archive locations and checksums | [`EXTERNAL_ARCHIVES.md`](EXTERNAL_ARCHIVES.md) |
| Reproducible recovery | [`native/README.md`](native/README.md) and [`native/tools/fig_archive_tool.py`](native/tools/fig_archive_tool.py) |

## Corrections made in this update

1. **Rejected-state colour.** The archive said the rejected colour had no Figma variable. The HQ file defines `status/rejected` as an alias of `danger/red` `#d85c4a`, used by the v0.4 `SOURCE REJECTED` label. The app on `main` uses `#ff765f`. Recorded as discrepancy 9 in [`V0_3_VS_V0_4_REVIEW.md`](V0_3_VS_V0_4_REVIEW.md); no code was changed.
2. **Portrait resolution in Figma.** The avatar fills are the 1024 × 1024 originals, not 32 × 32.
3. **Field Guide file title.** Recorded as "Mutants the Gathering — Field Guide 0.3".
4. **Primitive variables and the v0.1 palette** added to the token record.
5. **Field Guide recovery integrated.** The 25-file package from CARDCADE was checked against its manifest and added unchanged, filling the gaps for the hidden 02 art pass, live text, 268 layers the connection missed, the Field Guide design system and its image checksums.

## Remaining gaps

1. **Local paths** of the HQ and DECKDAEMON v0.1 `.fig` copies on the owner's machine are not recorded; only the Google Drive copies are.
2. **Missing page renders.** The repository has 1x renders only. The 2x PNG and PDF exports in [`MANUAL_EXPORT_CHECKLIST.md`](MANUAL_EXPORT_CHECKLIST.md) were not made; the 26 DECKDAEMON components and the hidden Field Guide page 02 have no renders. These need Figma before 2026-12-27 or a later re-import.
3. **Raw vector data.** Icons, halftone dots, brush strokes and ooze shapes exist only as Figma geometry inside the `.fig` files and the CARDCADE archive; there are no SVGs.
4. **Free Figma re-import** of the `.fig` files has not been tested.
5. **Fonts.** Turtles (Field Guide cover) has no licence and must not be bundled. The OFL licence files of the other Field Guide families were referenced, not read.
6. **Version history and comments** are not kept in a `.fig` local copy.
7. **Rejected colour decision.** HQ to choose between Figma `#d85c4a` and code `#ff765f` before the v0.4 evidence states are implemented.
8. **Artwork rights** remain unresolved (Issue #450), including the two Field Guide cover-montage portraits that exist only in the `.fig`.

## Readiness

The archive is ready for HQ's final review. None of the remaining gaps blocks continuing development from GitHub; items 2 to 4 are the last chance to use paid Figma before 2026-12-27. PR #452 stays in draft until HQ decides.
