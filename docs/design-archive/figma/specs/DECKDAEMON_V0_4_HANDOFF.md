# DECKDAEMON v0.4 handoff spec (archived transcription)

> **Archive header (added 2026-12-12, not part of the Figma text).**
> Source: Figma file "GUI Design HQ & Roadmap" (`qToGMEZKe2X74Yu6ba0eJ7`), spec block node `37:5548`, "DECKDAEMON v0.4 — Review & developer handoff". Read through the Figma connection as written text and copied below without edits.
>
> **Current status (editorial; supersedes the status line in the transcription below).** See [`../STATUS_REGISTER.md`](../STATUS_REGISTER.md).
> - v0.4 visual design: **ACCEPTED as engineering reference** (HQ, Issue #447, 2026-12-01).
> - v0.4 engineering work: authorized only through separately scoped implementation directives.
> - PR #449 bounded roster implementation: DRAFT, unmerged, not independently Windows-validated.
> - Complete v0.4 implementation, packaging and release: **NOT APPROVED**.
>
> The line "Status: DESIGN REVIEW CANDIDATE — not approved for implementation." below is the original Figma text, written before the 2026-12-01 decision. It is kept verbatim as a historical transcription.

---

# DECKDAEMON v0.4 — Usability & layout handoff

**Status: DESIGN REVIEW CANDIDATE — not approved for implementation.**

Department: GUI Design · Mutants the Gathering · Repository: egggggman/tmt

## Scope and invariants

Refine the accepted v0.3 historical inspection terminal; do not redesign the product. Preserve all ten accepted Field Guide portraits, the roster → dossier → provenance → evidence structure, comic-book cream/ink/ooze identity and read-only operation. v0.3 originals remain untouched beside these revisions. No deck lists or Baseline 005 contents have been changed. No gameplay, deck editing, Cardcade changes, packaging or distribution work is included.

## Review artifacts

- Full: 1440 × 987 — DECKDAEMON v0.4 / Full.
- Standard: 1320 × 820 — DECKDAEMON v0.4 / Standard.
- Compact: 1100 × 720 — DECKDAEMON v0.4 / Compact.
- Shared interface kit: roster default/selected/focus, portrait swaps, baseline control, dossier and reader size-specific components, evidence-status patterns, and reduced-height roster at its end position.

The screens intentionally show **design preview / no local evidence loaded**. The requested path is an illustrative UI target carried over from v0.3; inspected source is none. They do not assert that a source was read or certified.

## Differences from v0.3

| **Area** | **v0.3 / tested behavior** | **v0.4 proposal** |
|---|---|---|
| Roster | Splinter partially obscured by Baseline at tested height | Dedicated bounded roster area; all ten rows fit at each target size; separate Baseline footer |
| Baseline | Competes with character list for height | Fixed 284 × 56 control outside character scroll area; explicit historical/not-live label |
| Responsive layout | Compact draft 1100 × 749; fixed-height collision in Windows build | Exact 1100 × 720, 1320 × 820 and 1440 × 987 client-area layouts |
| Dossier | 258 px high full-size panel | 144 / 172 / 208 px compact-to-full; same artwork and historical identity; corrected Leonardo index 06 of 10 |
| Provenance | Relative path and source details share visual weight | Explicit Requested, Inspected and Snapshot root rows, with independent verification caveat |
| Evidence | Read-only scrollable viewer works | Cream monospaced reader, distinct document heading/load status, persistent read-only label |
| Reuse | Selector, warning and portrait primitives | New local navigation variants, portrait swap property, size-specific dossier/reader components and status patterns |

## Layout dimensions — logical client-area units

Treat Figma units as device-independent pixels (DIPs), excluding native Windows title bar and non-client borders. Use actual available client size, never a screenshot outer size.

| **Metric** | **Compact 1100 × 720** | **Standard 1320 × 820** | **Full 1440 × 987** |
|---|---|---|---|
| Outer margin | 16 | 16 | 24 |
| Masthead height | 72 | 72 | 72 |
| Masthead → body gap | 16 | 16 | 16 |
| Body origin Y | 104 | 104 | 112 |
| Body height | 568 | 668 | 819 |
| Navigator width | 308 | 308 | 308 |
| Navigator → inspector gap | 16 | 16 | 16 |
| Inspector width | 744 | 964 | 1068 |
| Dossier height | 144 | 172 | 208 |
| Artwork column / portrait diameter | 128 / 96 | 156 / 124 | 192 / 160 |
| Dossier → provenance gap | 12 | 12 | 12 |
| Provenance height | 148 | 156 | 156 |
| Provenance → reader gap | 12 | 12 | 12 |
| Evidence reader height | 252 | 316 | 431 |
| Cream reader viewport height | 158 | 222 | 337 |
| Bottom status bar height | 24 | 24 | 24 |

Body uses two columns: fixed 308-DIP navigation and minmax(0, 1fr) inspector. Inspector assigns fixed dossier/provenance heights and minmax(0, 1fr) to reader. Root and nested flex/grid containers must allow shrinkage (min-height: 0 and min-width: 0 or toolkit equivalents). Never use absolute overlay positioning for Baseline.

## Roster and navigation contract

- Accepted order: April O’Neil, Bebop & Rocksteady, Casey Jones, Donatello, Krang, Leonardo, Michelangelo, Raphael, Shredder, Splinter. Ten deck options; Baseline 005 is a separate action, not an eleventh character.
- Navigator inner inset: 12. Row: 284 × 40; portrait: 34 × 34, trailing at x244/y3. The name/descriptor starts at x28. Row gaps: compact 2, standard 4, full 8. Total ten-row content: 418 / 436 / 472.
- Roster top: y64 inside navigator. Bounded viewport heights: 418 / 448 / 599. Baseline top: y500 / 524 / 675. Clearance from viewport bottom to Baseline: 18 / 12 / 12. All ten entries are fully visible in all three target mockups.
- Layout navigator as heading + minmax(0, 1fr) scroll viewport + separated non-scrolling footer. Baseline never overlays the list. When height contracts, shrink the viewport and enable a visible vertical scrollbar. Do not hide or compress away the last character.
- Archive status is present in standard/full footers. At compact size, its launch-root requirement remains visible in provenance; redundant archive footer is omitted.
- Arrow Up/Down moves focus; Home/End reaches first/last character; focus is scrolled fully into view. Enter/Space activates selection. Focus does not silently trigger a read. Use a single roving tab stop for the list; Tab proceeds to Baseline, then evidence. Shift+Tab reverses.
- Selection uses ooze background; keyboard focus uses a 2-DIP teal outline with stroke alignment outside so inner geometry does not jump. Name and portrait remain readable. Selection and focus are independent. Announce character, index of ten and historical class to assistive technology.

## Windows 125% and 150% display scaling

**Do not shrink fonts to compensate for display scaling.** Enable per-monitor DPI awareness and remeasure on DPI/window changes. The three primary designs describe logical client sizes, not guaranteed physical pixel budgets.

If the supplied window sizes instead mean physical client pixels, effective space is approximately:

| **Physical client pixels** | **125% effective DIPs** | **150% effective DIPs** |
|---|---|---|
| 1100 × 720 | 880 × 576 | 733 × 480 |
| 1320 × 820 | 1056 × 656 | 880 × 547 |
| 1440 × 987 | 1152 × 790 | 960 × 658 |

Breakpoint selection uses effective DIPs: full at width ≥1400 and height ≥900; standard at width ≥1200 and height ≥800; otherwise compact density. Keep 40-DIP roster targets and readable type. At width <1000 DIPs, replace the permanent left column with an explicit “Characters / 10” navigation button that opens a 308-DIP roster drawer. Baseline stays pinned inside that drawer footer, separated from the scrollable character list. This is a specified scaling fallback, not a fourth implemented application screen.

At heights <650 DIPs, preserve header and evidence controls; allow the dossier/provenance area to scroll vertically above a reader with at least 160-DIP viewport. Avoid two simultaneous full-page scroll surfaces; the roster and evidence reader are independent regions. For a 733 × 480 effective client area, use a 48-DIP masthead, 12-DIP margins, 32-DIP navigation row, 24-DIP footer and at least 160-DIP evidence viewport. Dossier/provenance details remain reachable in their own upper scroll region; source labels and read-only status never disappear. Drawer Escape returns focus to its opener. The shared kit includes a reduced-height roster end-position illustration with Splinter focused and Baseline unobstructed.

Paths wrap at separators without changing the underlying string. Provide full-path copy/selection and an accessible full-value description; do not use ambiguous ellipses for requested/inspected paths. Reflow provenance into stacked label/value rows when its content width is <620. If zoom or larger user text causes wrapping, grow metadata rows and use the upper details scroll region rather than clipping labels or shrinking text.

## Typography and visual system

Use existing DECKDAEMON semantic variables for window/panel/raised/paper surfaces, primary/secondary text, ooze/teal accents, warning and rejected states. Portrait artwork is reused unchanged. Halftone texture is confined to artwork; never place texture behind source text.

| **Role** | **Specification** |
|---|---|
| Brand heading | Inter Bold, 22 compact / 26 standard-full |
| Character name | Inter Bold, 28 / 32 / 36; responsive line-height |
| Roster name / descriptor | Inter Bold 12 / Inter Regular 10 |
| Section title | Inter Bold 12–14 |
| Provenance value | Inter Regular 12; wrap and grow |
| Supporting / trust text | Inter Regular 11–13 |
| Evidence source | Roboto Mono Regular, 12/19 compact, 14/22 standard-full; allow user text enlargement |
| Spacing rhythm | 4, 8, 12, 16, 24; inner panel padding 12–16 |

Roster variants expose Character and Descriptor text properties and Portrait instance swap. Dossier components expose Character name; portrait and associated deck identity must change atomically in implementation. Size-specific Figma components are layout references, not three separate runtime data models. Reuse the visual primitives for Sewer Board and future viewer work without changing Cardcade in this directive.

## Evidence and provenance state contract

| **State** | **Required presentation** | **Forbidden implication** |
|---|---|---|
| No source loaded | Inspected: none; local snapshot not loaded; no observed hash | Do not imply a read occurred |
| Source loaded / unverified | “SOURCE LOADED” plus “UNVERIFIED LOCAL SNAPSHOT”; show actual requested and inspected sources and actual observed SHA-256 after read | Loaded is not certified; observed hash alone is not verification |
| Source rejected | “REJECTED — EVIDENCE NOT VERIFIED”; inspected source none; clear stale content and stale hashes | No fallback, repair, hidden source substitution or trust promotion |
| Independently verified | Use only if the existing trust model actually establishes it against an independent trusted reference | v0.4 adds no trust mechanism and must never fabricate certification |
| Historical document / Baseline 005 | Preserve “Preserved Prototype 0.1” or “Historical Baseline 005”; “not live results” | No live/calibrated/legal-deck inference |

Requested source is the target that was asked for; inspected source is what was actually opened. Never overwrite one with the other merely to make them match. Preserve explicit snapshot root and actual observed provenance. Baseline 005 continues to show the original historical manifest, never a regenerated result. No actual deck contents or hashes are invented in these design previews.

Evidence stays inert, selectable/copyable UTF-8 text, never an editable form or executable content. Keep its heading, document path, load result and read-only label visible while text scrolls. Page Up/Down, Home/End and standard keyboard scrolling operate when reader is focused. Use native scrollbars with visible thumbs. Default source presentation may wrap long lines without changing bytes; if exact unwrapped formatting is necessary, provide horizontal scrolling with full keyboard access. Do not add gameplay or editing affordances.

## Developer acceptance / review checklist

- [ ] Review and accept the visual proposal before implementation.
- [ ] At each logical target size, all ten characters are visible and independently selectable; Splinter never intersects Baseline.
- [ ] Resize continuously, including short windows; reach every character with mouse wheel, keyboard and scrollbar.
- [ ] Test 125% and 150% on Windows, including moving between monitors and larger user text; confirm fallback drawer/details scrolling works at 733 × 480 effective client space.
- [ ] Confirm selected portrait, character name, requested path and document update atomically.
- [ ] Test not-loaded, loaded/unverified, rejected and historical Baseline states. A successful load never changes trust by itself.
- [ ] Rejected reads clear stale text/hash, show inspected source none and perform no fallback.
- [ ] Verify exact deck lists and Baseline 005 bytes remain unchanged.
- [ ] Evidence cannot be edited and keyboard scrolling/copying still works.

**Validation boundary:** This is a Figma design and handoff. Windows DPI behavior, keyboard focus, scrolling and source handling still require implementation testing; no new executable was built or packaged.
