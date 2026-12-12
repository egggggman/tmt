# Native verification: DECKDAEMON Visual Concept v0.1 (HQ Review)

**Result: passed.** The native file is intact, decodes completely without Figma, and contains every layer recorded in this archive. This is the earlier standalone v0.1 concept, superseded by the designs in the HQ file.

Verified 2026-12-12 on a read-only copy. The original file was not modified.

## File

| Field | Value |
|---|---|
| Title (from `meta.json`) | Mutants the Gathering — DECKDAEMON Visual Concept v0.1 (HQ Review) |
| Figma file key | `oDbNgNNXyz0xMVNx6kMfwY` |
| Exported from Figma | 2026-12-12T01:23:47.160Z |
| Size | 87,106 bytes |
| SHA-256 | `965f12763daf78047462f4fa3181393da171625a4b6eb377dd2fd5ed3052d087` |
| Storage | see [`../EXTERNAL_ARCHIVES.md`](../EXTERNAL_ARCHIVES.md) |

## Archive integrity

| Check | Result |
|---|---|
| Container | ZIP, entries stored; 4 entries |
| CRC test of every entry | passed |
| `canvas.fig` | 77,440 bytes, CRC `934a5a9f`; header `fig-kiwi`, format version 106 |
| Schema chunk | raw deflate; 675 definitions |
| Document chunk | Zstandard; 127,001 of 127,001 bytes decoded |
| `thumbnail.png` | 400 × 211 |
| `meta.json` | 372 bytes; render area 2,524 × 1,330 |
| `images/` | empty; the file embeds no images |

## Pages and layers

| Check | Result |
|---|---|
| Pages | Page 1 (`0:1`); internal-only canvas `0:2` |
| Layers | 107 nodes: 60 text, 15 rectangles, 13 variables, 10 instances, 3 frames, 2 variable collections, 2 canvases, 1 component, 1 document |
| Against `../metadata/deckdaemon-v0.1-standalone.page-1.xml` | all 87 archived nodes present; 0 name differences; 0 size differences |
| Not in the archived node tree | 3 layers inside component `1:17` (`1:18` portrait slot, `1:19` deck name, `1:20` version) |
| Top-level items | `1:17` DD / Deck selector tile (208 × 64), `1:21` main desktop 1440 × 900, `1:105` compact desktop 1024 × 768, `1:128` SPEC / Design handoff notes |
| Prototype links | none |

Full layer data: [`deckdaemon-v0.1.native-layers.json`](deckdaemon-v0.1.native-layers.json).

## Variables, text and type

| Check | Result |
|---|---|
| Variables | 13 in two collections: `DD / Primitive colors` (`ink` `#101a18`, `cream` `#f3ead4`, `mutant-green` `#3adb79`, `forest` `#183b30`, `teal` `#51c7cc`, `yellow` `#f7d656`, `red` `#f16f6d`, `muted` `#a5b3a4`) and `DD / Semantic` (5 aliases). This palette differs from the HQ file's and was not in the archive before this check |
| Live text | 60 text layers, 57 distinct strings; 40 were not written anywhere in the archive before this check. All are in [`DECKDAEMON_V0_1_LIVE_TEXT.md`](DECKDAEMON_V0_1_LIVE_TEXT.md) |
| Named styles | none |
| Fonts | Inter Bold (30 layers), Inter Regular (30) |
| Artwork | none; the portrait is a labelled placeholder rectangle (`1:18`, "Portrait slot (replace with approved art)") |

## Verdict

The file is fully represented in the repository by the layer export, live text, variables and the two 1x renders. No paid Figma plan is needed to keep it as a historical reference.
