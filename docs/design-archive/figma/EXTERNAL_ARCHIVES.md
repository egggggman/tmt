# External archives

Native Figma files, recovered images and fonts are kept **outside** this repository. This file records where they are and how to check them. Repository rule: do not copy credentials, temporary asset URLs, local archives or executable binaries into a handoff, and keep `.fig`, image and font binaries out of this archive.

## Native Figma files

| File | Bytes | SHA-256 | Exported from Figma | Where it is kept | Verification |
|---|---|---|---|---|---|
| Mutants the Gathering — GUI Design HQ & Roadmap.fig | 12,636,002 | `dfe6a954b3c1c4a90769e0a9087c8d8f8ab0f8c6baa010964ca537e348b36bba` | 2026-12-12T01:23:57Z | Owner's Google Drive, folder `tmnt` (same size); owner's local copy, path not yet recorded | Passed, [`native/GUI_DESIGN_HQ_VERIFICATION.md`](native/GUI_DESIGN_HQ_VERIFICATION.md) |
| Mutants the Gathering — DECKDAEMON Visual Concept v0.1 (HQ Review).fig | 87,106 | `965f12763daf78047462f4fa3181393da171625a4b6eb377dd2fd5ed3052d087` | 2026-12-12T01:23:47Z | Owner's Google Drive, folder `tmnt` (same size); owner's local copy, path not yet recorded | Passed, [`native/DECKDAEMON_V0_1_VERIFICATION.md`](native/DECKDAEMON_V0_1_VERIFICATION.md) |
| Mutants the Gathering — Field Guide 0.3.fig | 34,617,913 | `2ca0f3948267eb86d791b2dd55c7bfc5fe86c6a93663460fb8b57ae2074610ac` | 2026-12-12T01:23:41Z | Owner's Google Drive, folder `tmnt`; CARDCADE recovery archive below | Passed on CARDCADE, [`field-guide-0.3/reports/VERIFICATION_REPORT.md`](field-guide-0.3/reports/VERIFICATION_REPORT.md) |

The Google Drive sizes were compared with the verified copies on 2026-12-12; the Drive copies were not downloaded or hashed. An earlier HQ export, "Mutants the Gathering — GUI Design HQ & Roadmap2.fig", is mentioned in Issue #447; it is not recorded here.

## Field Guide recovery on CARDCADE

| Item | Value |
|---|---|
| Permanent archive | `C:\projects\tmt-figma-archive\2026-12\field-guide-0.3-recovery\` |
| Contents | 81 files, 121,765,064 bytes (116.1 MiB) |
| Checks reported | all 80 copied files verified by SHA-256; 79-entry `SHA256SUMS.txt` validated; a repeated export was byte-identical; the original `.fig` and the temporary recovery folder were unchanged |
| Decoded content | 28 ZIP entries passed CRC; 1,449 layers; 24 images (12 Field Guide, 12 Underground Press); 11 Underground Press pages kept as archive only; both v0.4 art-pass drafts recovered (page 09 `33:185` and hidden page 02 `33:256`) |
| Staged repository package (not pushed) | `C:\projects\tmt-figma-staging\2026-12\pr452-fieldguide\`: 25 text files, 850,719 bytes; manifest SHA-256 `382c0d2d3ee32ed148fd8054882f176858cda91f5175e35cd343c38a273287c5` |
| Repository location | [`field-guide-0.3/`](field-guide-0.3/): the 25 staged files, integrated 2026-12-12 unchanged. Every file in the permanent archive is listed with its SHA-256 in [`field-guide-0.3/reports/PERMANENT_ARCHIVE_SHA256SUMS.txt`](field-guide-0.3/reports/PERMANENT_ARCHIVE_SHA256SUMS.txt) |

These values are as reported by the recovery session on CARDCADE. CARDCADE is on hold: no clone, push or repository synchronisation from that machine is authorised at this stage.

### How the package reached the repository

HQ uploaded `PR452_Field_Guide_Documentation.zip` (124,189 bytes, SHA-256 `cde52bd42023516ce84e1be344532b009b893edc8d1e251b3b64363b86ade7bd`) to the owner's Google Drive folder `tmnt` on 2026-12-12. It was downloaded read-only, extracted into isolated temporary storage outside the repository and checked before integration:

| Check | Result |
|---|---|
| ZIP CRC test | passed, 27 entries (1 folder entry, 25 documentation files, 1 manifest) |
| Unsafe paths | none (Windows `\` separators converted; no absolute or `..` paths) |
| Documentation files | 25, all text (Markdown, CSV, JSON, plain text); no binaries |
| Combined size | 850,719 bytes |
| Manifest `SHA256SUMS.txt` | SHA-256 `382c0d2d3ee32ed148fd8054882f176858cda91f5175e35cd343c38a273287c5`, as expected |
| File checksums | 25 of 25 match; no missing or unexpected files |

The manifest is kept byte for byte as [`FIELD_GUIDE_0_3_SHA256SUMS.txt`](FIELD_GUIDE_0_3_SHA256SUMS.txt). It uses Windows line endings, so on Linux or macOS check it from this folder with `tr -d '\r' < FIELD_GUIDE_0_3_SHA256SUMS.txt | sha256sum -c`. [`.gitattributes`](.gitattributes) stops Git from changing the line endings of these files.

## Portrait originals

The ten 1024 × 1024 portrait originals are on draft PR #449, branch `agent/deckdaemon-v04-roster-448`, under `assets/deckdaemon/portraits/originals_1024/`, with checksums in `V04_SOURCE_SHA256_MANIFEST.json`. They are identical to the images inside the HQ `.fig` (see [`ARTWORK_INVENTORY.md`](ARTWORK_INVENTORY.md)).

## Checking a copy

Windows PowerShell: `Get-FileHash .\<file> -Algorithm SHA256`. macOS or Linux: `shasum -a 256 <file>`. For a `.fig`, also run the verify step in [`native/README.md`](native/README.md).
