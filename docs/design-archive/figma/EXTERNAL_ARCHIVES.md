# External archives

Native Figma files, recovered images and fonts are kept **outside** this repository. This file records where they are and how to check them. Repository rule: do not copy credentials, temporary asset URLs, local archives or executable binaries into a handoff, and keep `.fig`, image and font binaries out of this archive.

## Native Figma files

| File | Bytes | SHA-256 | Exported from Figma | Where it is kept | Verification |
|---|---|---|---|---|---|
| Mutants the Gathering — GUI Design HQ & Roadmap.fig | 12,636,002 | `dfe6a954b3c1c4a90769e0a9087c8d8f8ab0f8c6baa010964ca537e348b36bba` | 2026-12-12T01:23:57Z | Owner's Google Drive, folder `tmnt` (same size); owner's local copy, path not yet recorded | Passed, [`native/GUI_DESIGN_HQ_VERIFICATION.md`](native/GUI_DESIGN_HQ_VERIFICATION.md) |
| Mutants the Gathering — DECKDAEMON Visual Concept v0.1 (HQ Review).fig | 87,106 | `965f12763daf78047462f4fa3181393da171625a4b6eb377dd2fd5ed3052d087` | 2026-12-12T01:23:47Z | Owner's Google Drive, folder `tmnt` (same size); owner's local copy, path not yet recorded | Passed, [`native/DECKDAEMON_V0_1_VERIFICATION.md`](native/DECKDAEMON_V0_1_VERIFICATION.md) |
| Mutants the Gathering — Field Guide 0.3.fig | 34,617,913 (Drive copy) | begins `2CA0F394`, ends `4610AC` (full value to be recorded with the Field Guide reports) | 2026-12-12 | Owner's Google Drive, folder `tmnt`; CARDCADE recovery archive below | Passed on CARDCADE; repository documentation pending integration |

The Google Drive sizes were compared with the verified copies on 2026-12-12; the Drive copies were not downloaded or hashed. An earlier HQ export, "Mutants the Gathering — GUI Design HQ & Roadmap2.fig", is mentioned in Issue #447; it is not recorded here.

## Field Guide recovery on CARDCADE

| Item | Value |
|---|---|
| Permanent archive | `C:\projects\tmt-figma-archive\2026-12\field-guide-0.3-recovery\` |
| Contents | 81 files, 121,765,064 bytes (116.1 MiB) |
| Checks reported | all 80 copied files verified by SHA-256; 79-entry `SHA256SUMS.txt` validated; a repeated export was byte-identical; the original `.fig` and the temporary recovery folder were unchanged |
| Decoded content | 28 ZIP entries passed CRC; 1,449 layers; 24 images (12 Field Guide, 12 Underground Press); 11 Underground Press pages kept as archive only; both v0.4 art-pass drafts recovered (page 09 `33:185` and hidden page 02 `33:256`) |
| Staged repository package (not pushed) | `C:\projects\tmt-figma-staging\2026-12\pr452-fieldguide\`: 25 text files, 850,719 bytes; manifest SHA-256 `382c0d2d3ee32ed148fd8054882f176858cda91f5175e35cd343c38a273287c5` |
| Repository location | reserved: `docs/design-archive/figma/field-guide-0.3/` (not created yet) |

These values are as reported by the recovery session on CARDCADE. CARDCADE is on hold: no clone, push or repository synchronisation from that machine is authorised at this stage.

## Portrait originals

The ten 1024 × 1024 portrait originals are on draft PR #449, branch `agent/deckdaemon-v04-roster-448`, under `assets/deckdaemon/portraits/originals_1024/`, with checksums in `V04_SOURCE_SHA256_MANIFEST.json`. They are identical to the images inside the HQ `.fig` (see [`ARTWORK_INVENTORY.md`](ARTWORK_INVENTORY.md)).

## Checking a copy

Windows PowerShell: `Get-FileHash .\<file> -Algorithm SHA256`. macOS or Linux: `shasum -a 256 <file>`. For a `.fig`, also run the verify step in [`native/README.md`](native/README.md).
