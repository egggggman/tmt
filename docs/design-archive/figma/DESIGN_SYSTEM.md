# DECKDAEMON design system (Figma-independent record)

Captured 2026-12-12 through the read-only Figma connection and corrected the same day from the native `.fig` files (see [`native/`](native/)). Machine-readable values are in [`design_tokens.json`](design_tokens.json). Node IDs refer to "GUI Design HQ & Roadmap" (`qToGMEZKe2X74Yu6ba0eJ7`) unless stated.

**Status.** Colour and radius tokens are accepted (they shipped in v0.3 on `main` and match the code exactly). Everything marked *v0.4* is an accepted visual design reference (HQ, Issue #447, 2026-12-01). Implementing it is authorized only through separately scoped directives, and complete v0.4 implementation, packaging and release are not approved. See [`STATUS_REGISTER.md`](STATUS_REGISTER.md).

## 1. Colour tokens

| Figma variable | Value | `gui.py` constant on `main` | Use |
|---|---|---|---|
| `surface/window` | `#0b151a` | `_INK` | Window background |
| `ink/deep` | `#0b151a` | `_INK` | Ink on paper, dark text on ooze |
| `surface/panel` | `#16262d` | `_PANEL` | Navigator and inspector panels |
| `surface/raised` | `#20343b` | `_RAISED` | Rows, controls, raised cards |
| `surface/paper` | `#f4efcf` | `_PAPER` | Cream evidence reader |
| `text/primary` | `#f8f7ea` | `_PRIMARY` | Main text |
| `text/secondary` | `#a9c0be` | `_SECONDARY` | Supporting text |
| `accent/ooze` | `#9be543` | `_OOZE` | Brand, selection background |
| `accent/teal` | `#67d7bc` | `_TEAL` | Focus outline, loaded status |
| `status/warning` | `#f6cc54` | `_WARNING` | UNVERIFIED trust banner |
| `status/rejected` | `#d85c4a` | `_REJECTED` = `#ff765f` | Rejected state. **Discrepancy:** Figma and code differ (see below) |
| *(none)* | `#294047` | literal | Panel border (code only) |
| *(none)* | `#c7d879` | literal | Text selection in reader (code only) |

Radius: `radius/12` = 12.

**Rejected-state colour (corrected).** Earlier versions of this file said the rejected colour existed only in code. The native HQ file defines `status/rejected` as an alias of the primitive `danger/red` `#d85c4a`, bound to `5:128`, `6:121` and the v0.4 evidence-status label `37:2403` ("SOURCE REJECTED"). The app on `main` uses `_REJECTED = "#ff765f"`. Which value v0.4 should use is an open HQ decision; no code was changed.

**Primitive layer.** The semantic variables above alias a primitive collection, `DECKDAEMON / primitive v0.1`: `ink/deep`, `ink/surface`, `ink/surface-raised`, `paper/cream`, `text/white`, `text/muted`, `ooze/green`, `warning/yellow`, `danger/red`, `accent/teal`, `space/12`, `radius/12`. The superseded standalone v0.1 file uses its own palette. Both are listed in [`native/VARIABLES_AND_TEXT_STYLES.md`](native/VARIABLES_AND_TEXT_STYLES.md).

## 2. Typography

| Role | Figma (v0.3 and v0.4) | App on `main` (v0.3) |
|---|---|---|
| Brand heading | Inter Bold 33 (v0.3); 22 compact / 26 standard-full (v0.4) | Segoe UI 19 bold |
| Character name | Inter Bold 28 / 32 / 36 (v0.4) | Segoe UI 25 bold |
| Roster name / descriptor | Inter Bold 12 / Inter Regular 10 | Segoe UI 9–10 |
| Section title | Inter Bold 12–14 | Segoe UI 12 bold |
| Provenance value | Inter Regular 12, wrap and grow | Segoe UI 9 |
| Supporting / trust | Inter Regular 11–13 | Segoe UI 8–9 |
| Evidence source | Roboto Mono 12/19 compact, 14/22 standard-full | Consolas 10 |

Neither Figma file defines named text styles. Every font, size and line-height combination in use is listed in [`native/VARIABLES_AND_TEXT_STYLES.md`](native/VARIABLES_AND_TEXT_STYLES.md). Font licences: [`FONTS.md`](FONTS.md).

Open decision: Inter and Roboto Mono do not ship with Windows. Either keep Segoe UI and Consolas (current app) or bundle the two fonts with their licences.

Spacing rhythm (v0.4): 4, 8, 12, 16, 24. Inner panel padding 12–16.

## 3. Window sizing and responsive behaviour

| | Compact | Standard | Full |
|---|---|---|---|
| v0.3 Figma frames | 1100 × 749 (`8:150`) | none | 1440 × 987 (`8:89`) |
| v0.3 app on `main` | default 1320 × 820, minimum 980 × 650 | | |
| v0.4 Figma frames | 1100 × 720 (`37:1537`) | 1320 × 820 (`37:864`) | 1440 × 987 (`37:191`) |

v0.4 rules (full numbers in `design_tokens.json` → `layout_v0_4`):
- Sizes are logical client-area DIPs, excluding the Windows title bar and borders.
- Breakpoints: full at ≥1400 × 900, standard at ≥1200 × 800, otherwise compact.
- Per-monitor DPI awareness; never shrink fonts to compensate for scaling.
- Below 1000 DIPs wide: a "Characters / 10" button opens a 308-DIP roster drawer with Baseline pinned in its footer. Specified in words only; not drawn in Figma.
- Below 650 DIPs high: the dossier and provenance area scrolls; the reader keeps at least a 160-DIP viewport.
- At 733 × 480 effective: 48 masthead, 12 margins, 32 nav rows, 24 footer.
- Provenance reflows to stacked label/value rows below 620 DIPs of content width.

## 4. Screen structure and navigation

Masthead → body (navigator | inspector) → status bar. The inspector stacks dossier → provenance → evidence reader.

- **Roster order:** April O’Neil, Bebop & Rocksteady, Casey Jones, Donatello, Krang, Leonardo, Michelangelo, Raphael, Shredder, Splinter. This matches `DISPLAY_ROSTER` in `src/deckdaemon_viewer/presentation.py` on `main`. Baseline 005 is a separate action, not an eleventh character.
- **Keyboard (v0.4):** Up/Down move focus; Home/End jump to the first and last character; Enter/Space selects; focus never triggers a read by itself. The list has one roving tab stop. Tab goes to Baseline, then the evidence reader. Shift+Tab reverses. In the reader, Page Up/Down and Home/End scroll. In the drawer, Escape returns focus to the opener.
- **Selection versus focus:** selection uses an ooze background; focus is a 2-DIP teal outline aligned outside. They are independent.

## 5. Reusable components

| Node | Component | Size | Version |
|---|---|---|---|
| `5:26` | DECKDAEMON / Deck Selector / base | 272 × 42 | v0.1, reused |
| `5:31` | DECKDAEMON / Status / warning | 232 × 34 | v0.1, reused in v0.4 kit |
| `10:171`–`10:225` | DECKDAEMON / Character Avatar / *ten characters* | 34 × 34 | v0.3 |
| `37:1925` | DECKDAEMON v0.4 / Roster row (variant group) | | v0.4 |
| `37:1904` | Roster row State=Default | 284 × 40 | v0.4 |
| `37:1911` | Roster row State=Selected | 284 × 40 | v0.4 |
| `37:1918` | Roster row State=Focus | 284 × 40 | v0.4 |
| `37:1926` | Historical baseline navigation | 284 × 56 | v0.4 |
| `37:2042` / `37:2193` / `37:2341` | Dossier Full / Standard / Compact | 1068 × 208 / 964 × 172 / 744 × 144 | v0.4 |
| `37:2072` / `37:2223` / `37:2371` | Evidence reader Full / Standard / Compact | 1068 × 431 / 964 × 316 / 744 × 252 | v0.4 |
| `37:2396` | Evidence status / NOT LOADED | 1060 × 78 | v0.4 |
| `37:2399` | Evidence status / SOURCE LOADED | 1060 × 78 | v0.4 |
| `37:2402` | Evidence status / SOURCE REJECTED | 1060 × 78 | v0.4 |
| `37:2405` | Evidence status / VERIFIED — ONLY IF ESTABLISHED | 1060 × 78 | v0.4 |
| `37:3934` | Reduced-height roster, end position (illustration) | | v0.4 |

Component properties (v0.4): roster rows expose Character and Descriptor text and a Portrait instance swap; dossiers expose Character name. Size-specific components are layout references, not separate runtime data models. No DECKDAEMON components are published to the team library; they exist only inside the HQ file.

Field Guide components (file `4uyw9NxWRCAaP3dD3iO1Wn`, hidden frame `1:36`): Page Header `1:37` (360 × 66), Comic Panel `1:40` (360 × 88), Speech Bubble `1:44` (320 × 47), Burst Badge `1:46` (128 × 54), Deck Profile `1:48` (170 × 251).

## 6. Component and evidence states

| State | Presentation | Must not imply |
|---|---|---|
| No source loaded | Inspected: none; snapshot not loaded; no hash | That a read happened |
| Source loaded / unverified | SOURCE LOADED + UNVERIFIED LOCAL SNAPSHOT; real requested and inspected sources; real observed SHA-256 | Certification |
| Source rejected | REJECTED — EVIDENCE NOT VERIFIED; inspected none; stale text and hash cleared | Fallback, repair or substitution |
| Independently verified | Only if the existing trust model establishes it | Any new trust mechanism |
| Historical / Baseline 005 | "Preserved Prototype 0.1" or "Historical Baseline 005"; "not live results" | Live, calibrated or legal-deck claims |

Kit label (`37:1931`, `37:1932`): "LOAD RESULT ≠ TRUST. Loaded does not mean independently verified."

## 7. Artwork, icons and graphics

- **Character portraits** are already in the repo, so they do not depend on Figma:
  - `assets/deckdaemon/portraits/*.png` on `main`: ten roster portraits plus `leonardo-field-guide.png`. SHA-256s are in `docs/DECKDAEMON_0_3_GUI_SOURCE_MAP.md`.
  - Draft PR #449 (branch `agent/deckdaemon-v04-roster-448`) adds `originals_1024/` (ten 1024-px originals), `gui_v04/*_roster.png` and `*_dossier.png` crops and `V04_SOURCE_SHA256_MANIFEST.json`. Artwork rights are unresolved (Issue #450).
- **Corrected from the native file:** each Figma avatar component holds the full 1024 × 1024 original (byte-identical to the #449 `originals_1024/` files), displayed at 34 × 34. The v0.1 and v0.3 Leonardo dossier uses a separate 92 × 106 image that exists only in the `.fig`. Checksums: [`ARTWORK_INVENTORY.md`](ARTWORK_INVENTORY.md).
- **Decorative graphics:** the v0.3 "Mutagen signal / decorative" frame (`13:970`) and Field Guide halftone and ooze vectors exist only as Figma vectors. They could not be exported as SVG through the connection; the native `.fig` files keep them only as raw Figma geometry (see [`ARTWORK_INVENTORY.md`](ARTWORK_INVENTORY.md)).
- **Icons:** no icon set exists. Status markers are text labels plus colour.
