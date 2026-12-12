# Recovery report: Mutants the Gathering — Field Guide 0.3.fig

Date: 2026-12-11 (local). Method: read-only decoding of a copy of the native `.fig`, with no Figma involved. The original was never modified.

## File

- Title (from `meta.json` `file_name`): **Mutants the Gathering — Field Guide 0.3**
- Exported 2026-12-12T01:23:41.993Z; thumbnail 176 × 400; render area 1700 × 3860 at (718, −534)
- Zip: 28 entries (`canvas.fig` 1,609,060 B, `thumbnail.png`, `meta.json`, `images/` folder entry, 24 images); CRC test OK
- `canvas.fig`: `fig-kiwi` version 110; schema 675 definitions; 1,449 nodes; 1,286 blobs; decoded with no errors
- Node types: FRAME 326, TEXT 449, ELLIPSE 209, ROUNDED_RECTANGLE 186, VECTOR 137, INSTANCE 81, SYMBOL 22,
  VARIABLE 20, CANVAS 13, LINE 3, VARIABLE_SET 2, DOCUMENT 1

## Pages

| ID | Page | Area | Layers | Text | Image fills | Hidden |
|---|---|---|---|---|---|---|
| `0:1` | Page 1 (New Player Field Guide) | Field Guide | 788 | 140 | 34 | 2 |
| `0:2` | Internal Only Canvas (variables and styles) | shared | 59 | 16 | 0 | 0 |
| `69:187` | 00 — Design HQ and Review Board | Underground Press (archive only) | 24 | 14 | 0 | 0 |
| `69:189` | 01 — Golden Image and Visual References | Underground Press (archive only) | 25 | 14 | 1 | 0 |
| `69:191` | 02 — Existing Issue 001 | Underground Press (archive only) | 41 | 21 | 11 | 0 |
| `69:193` | 03 — Visual Audit | Underground Press (archive only) | 53 | 36 | 0 | 0 |
| `69:195` | 04 — Revised Issue 001 | Underground Press (archive only) | 153 | 49 | 2 | 0 |
| `69:197` | 05 — Typography and Design System | Underground Press (archive only) | 147 | 73 | 0 | 0 |
| `69:199` | 06 — Advertisements and Classifieds | Underground Press (archive only) | 24 | 14 | 0 | 0 |
| `69:201` | 07 — Puzzle Dojo | Underground Press (archive only) | 24 | 14 | 0 | 0 |
| `69:203` | 08 — Art Desk | Underground Press (archive only) | 49 | 30 | 0 | 0 |
| `69:205` | 09 — Sewer Cap Collector's File | Underground Press (archive only) | 20 | 11 | 0 | 0 |
| `69:207` | 10 — Production Handoff | Underground Press (archive only) | 28 | 17 | 0 | 0 |

All 11 Underground Press pages are present and decode completely, and all 12 of their images are present. Their content was not reviewed or redesigned.

## Field Guide (page `0:1`)

- `1:36` — COMPONENTS — (hidden): Page Header `1:37`, Comic Panel `1:40`, Speech Bubble `1:44`, Burst Badge `1:46`, Deck Profile `1:48`
- `2:2` FIELD GUIDE 0.3 — 16 PAGE BOARD (1700 × 3860): 16 pages of 396 × 612, from 01 Cover to 16 Feedback
- `33:185` 09 — CHOOSE YOUR FIGHTER — ART PASS v0.4 DRAFT (visible)
- `33:256` 02 — WELCOME TO THE SEWER — ART PASS v0.4 DRAFT (**hidden**; it is a hidden frame, not a hidden page).
  Fully recovered: 37 layers. Its text is "WELCOME TO THE SEWER" / "No Magic experience required."; a "3-MINUTE VERSION — THE WHOLE GAME" panel;
  the speech bubble "If a card says something more specific than this guide, the card wins."; a "FIRST GAME — KEEP IT SIMPLE" panel; and a "START!" badge.
  It also has four turtle portrait stickers (image fills), a halftone paper vector, bandana accents, spell cards, mutagen bubbles and ooze.
- 12 Field Guide images (1024 × 1024 PNG character portraits); the hidden 02 stickers reuse four of them
- Live text: 140 text layers plus 185 text values set on component instances
- Variables "Field Guide Tokens": cream #fff3d0, ink #151515, mutagen-green #6ed32f, sewer-green #173a29, comic-red #e83c2e,
  blue #2688d8, purple #7242aa, orange #f38a27, yellow #ffd63d, white #ffffff, radius 8 and 12
- Text styles: Field Guide/Display (Bebas Neue 28/29), Heading (Archivo Bold 15), Body (Archivo Regular 11), Caption (Archivo Bold 9)
- Component use: Comic Panel 37, Page Header 18, Speech Bubble 10, Deck Profile 10, Burst Badge 3

## Underground Press (archive only)

17 provisional v0.1 components, the "Underground Press — Provisional" variables (Stock #f3ead8, Proof #fbf6eb, Rule #afa28c, Space 4/8/12/24/36)
and 10 "Underground Press /" text styles were preserved as found.

## Compared with the PR #452 archive (`docs/design-archive/figma`, branch `docs/figma-archive-v04-handoff`)

These are in this recovery but missing from the PR archive:

1. The file's title (the archive says it was "not exposed by the connection").
2. The hidden 02 art pass. The archive has only its first layer and no render; here all 37 layers, its text and its images are recovered.
3. All live text. The archive's XML has no text content.
4. 268 of 788 Field Guide layers that the archive's XML lacks (174 ellipses, 51 rounded rectangles, 32 vectors, 11 text).
5. All 24 full-resolution embedded images. The archive couldn't fetch any because the asset server returned HTTP 403.
6. Vector geometry data (raw; not converted).
7. The Field Guide design system: its variables, the 4 Field Guide text styles and the Field Guide fonts. `design_tokens.json` covers only DECKDAEMON.
8. Contents of the Underground Press pages (archive only; listed by name only in the PR).

Neither this file nor the PR archive includes version history or comments.

## Corrections to the first-pass verification

- Underground Press images: **12**, not 14 (golden image, 10 UP-012A page proofs and the contact sheet; the City Beat
  before/after reuses the page 02 proof). Field Guide images: 12. Total 24.
- Fonts: 20 family/style combinations, including PT Sans Narrow Bold. The first pass listed 19 because it counted only each text layer's main font.
- Live text: besides the 449 text layers, 200 text values are set on component instances. The first-pass `texts.json` misses them;
  `text/live_text_all.*` includes them.

## Fit for development without a paid Figma subscription

**Yes, as a source of record.** Layout geometry, all text, components, tokens, styles and full-resolution images are readable without Figma.
Remaining limitations:

- Fonts must be obtained separately, and Turtles needs a confirmed licence (see `FONTS.md`).
- Vectors are kept as raw Figma geometry. Turning them into SVG needs a converter that hasn't been built.
- No renders were produced. The only visual reference in the file is `zip_contents/thumbnail.png` (176 × 400).
- No version history or comments.
- Re-opening in a free Figma account is expected to work but was not tested.
