# Native verification: GUI Design HQ & Roadmap

**Result: passed.** The native file is intact, decodes completely without Figma, and contains every layer recorded in this archive plus the detail the Figma connection could not export.

Verified 2026-12-12 on a read-only copy. The original file was not modified.

## File

| Field | Value |
|---|---|
| Title (from `meta.json`) | Mutants the Gathering — GUI Design HQ & Roadmap |
| Figma file key | `qToGMEZKe2X74Yu6ba0eJ7` |
| Exported from Figma | 2026-12-12T01:23:57.189Z |
| Size | 12,636,002 bytes |
| SHA-256 | `dfe6a954b3c1c4a90769e0a9087c8d8f8ab0f8c6baa010964ca537e348b36bba` |
| Storage | see [`../EXTERNAL_ARCHIVES.md`](../EXTERNAL_ARCHIVES.md) |

## Archive integrity

| Check | Result |
|---|---|
| Container | ZIP, entries stored; 16 entries |
| CRC test of every entry | passed |
| `canvas.fig` | 1,396,180 bytes, CRC `b5ccdbdb`; header `fig-kiwi`, format version 106 |
| Schema chunk | raw deflate; 675 definitions |
| Document chunk | Zstandard; 3,149,148 of 3,149,148 bytes decoded |
| `thumbnail.png` | 400 × 159 |
| `meta.json` | 354 bytes; render area 10,180 × 4,040 |
| `images/` | 12 PNG files; every file's SHA-1 matches its name |

## Pages and layers

| Check | Result |
|---|---|
| Pages | Page 1 (`0:1`); Figma's internal-only canvas (`0:2`) holds no design content |
| Layers | 3,331 nodes: 2,265 ellipses, 376 spec-block parts, 305 text, 139 frames, 123 instances, 39 rectangles, 26 components, 25 brush strokes, 6 vectors, 22 variables, 2 variable collections, 2 canvases, 1 document |
| Against `../metadata/gui-design-hq-and-roadmap.page-1.xml` | all 1,420 archived nodes present; 0 name differences; 0 size differences |
| Not in the archived node tree | 1,860 nodes: 1,756 decorative halftone dots, 55 text layers, 29 frames, 14 rectangles and 6 instances, mostly layers inside components and inside the decorative dot groups, which the connection's node tree did not list |
| Hidden layers | `8:123`, `8:129`, `8:175` (labels inside v0.3 frames) |
| Top-level items | all 24 archived items present: strategy board `1:2`; v0.1 frames `5:33`, `5:134`, `6:48`, `6:124`; v0.3 frames `8:89`, `8:150`; 12 v0.1/v0.3 components; v0.4 frames `37:191`, `37:864`, `37:1537`, kit `37:1901`; spec block `37:5548` |
| Prototype links | none |

Full layer data: [`gui-design-hq.native-layers.json`](gui-design-hq.native-layers.json).

## Components

26 local components, matching [`../DESIGN_SYSTEM.md`](../DESIGN_SYSTEM.md) section 5: `5:26` Deck Selector base and `5:31` Status warning (v0.1); ten Character Avatars `10:171`–`10:225` (v0.3); roster-row variant set `37:1925` with `37:1904` State=Default, `37:1911` State=Selected and `37:1918` State=Focus; `37:1926` Historical baseline navigation; dossiers `37:2042`, `37:2193`, `37:2341`; evidence readers `37:2072`, `37:2223`, `37:2371`; evidence statuses `37:2396`, `37:2399`, `37:2402`, `37:2405`.

Component properties are present in the file (for example `5:26` has text properties Character, default "CHARACTER", and Descriptor, default "COLOR • ARCHETYPE"). Component descriptions on the avatars record the source of each portrait and that its licensing history was not verified by Figma's asset audit.

## Variables, text and type

| Check | Result |
|---|---|
| Variables | 22 in two collections: `DECKDAEMON / primitive v0.1` (10 colours, `space/12`, `radius/12`) and `DECKDAEMON / semantic v0.1` (10 colour aliases). All values in [`VARIABLES_AND_TEXT_STYLES.md`](VARIABLES_AND_TEXT_STYLES.md) |
| Rejected state | `status/rejected` is a Figma variable, an alias of `danger/red` `#d85c4a`, bound to `5:128`, `6:121` and the v0.4 `SOURCE REJECTED` label `37:2403`. The app uses `#ff765f`. See [`../DESIGN_SYSTEM.md`](../DESIGN_SYSTEM.md) |
| Live text | 305 text layers, 171 distinct strings; 98 of those strings were not written anywhere in the archive before this check. All are in [`GUI_DESIGN_HQ_LIVE_TEXT.md`](GUI_DESIGN_HQ_LIVE_TEXT.md) |
| Named styles | none (no colour, text or effect styles) |
| Fonts | Inter Bold (156 layers), Inter Regular (140), Inter Semi Bold (6), Roboto Mono Regular (3). See [`../FONTS.md`](../FONTS.md) |
| Spec block `37:5548` | 90 lines rebuilt from the block's stored text. Identical to [`../specs/DECKDAEMON_V0_4_HANDOFF.md`](../specs/DECKDAEMON_V0_4_HANDOFF.md) except that Figma stores a Markdown escape (`\<`) before `<` in three lines. The heading reads "DECKDAEMON v0.4 — Usability & layout handoff" |

## Embedded artwork

| SHA-1 (name in `.fig`) | Pixels | Used by | Matches |
|---|---|---|---|
| ten files, see [`../ARTWORK_INVENTORY.md`](../ARTWORK_INVENTORY.md) | 1024 × 1024 | one Character Avatar each; Leonardo's also fills the v0.4 dossier artwork `37:2044`, `37:2195`, `37:2343` | byte-identical to `assets/deckdaemon/portraits/originals_1024/` on draft PR #449, each to the same character |
| `144a1ccbae1c8e3494c9eb04998c461d3ea07a82` | 92 × 106 | Leonardo Field Guide art in v0.1 and v0.3 frames (`5:144`, `8:121`, `13:950`) | not in the repository |
| `372467c136a1ac044f0b832961deaf621a7cae76` | 396 × 512 | Figma's preview image of spec block `37:5548` | not artwork |

## Verdict

The file holds enough to continue DECKDAEMON work without a paid Figma plan. With the layer export, live text and variables in this folder, every v0.4 screen, component and state can be rebuilt from the repository alone. The artwork and raw vector geometry stay in the `.fig` and, for the portraits, on draft PR #449.
