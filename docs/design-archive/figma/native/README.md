# Native `.fig` verification and portable exports

This folder records what the native Figma files contain, checked without Figma, and turns the parts engineering needs into plain text. The `.fig` files themselves are **not** stored in this repository; see [`../EXTERNAL_ARCHIVES.md`](../EXTERNAL_ARCHIVES.md) for where they are kept and their checksums.

| Path | What it is |
|---|---|
| [`GUI_DESIGN_HQ_VERIFICATION.md`](GUI_DESIGN_HQ_VERIFICATION.md) | Verification report for "Mutants the Gathering — GUI Design HQ & Roadmap" |
| [`DECKDAEMON_V0_1_VERIFICATION.md`](DECKDAEMON_V0_1_VERIFICATION.md) | Verification report for "Mutants the Gathering — DECKDAEMON Visual Concept v0.1 (HQ Review)" |
| [`gui-design-hq.native-layers.json`](gui-design-hq.native-layers.json) | Every layer of the HQ file: parent, order, position, size, fills and strokes (with variable names and resolved colours), radii, auto-layout, effects, text and font, component links and properties; plus all 22 variables |
| [`deckdaemon-v0.1.native-layers.json`](deckdaemon-v0.1.native-layers.json) | The same for the DECKDAEMON v0.1 file (94 layers, 13 variables) |
| [`GUI_DESIGN_HQ_LIVE_TEXT.md`](GUI_DESIGN_HQ_LIVE_TEXT.md) | All 305 text layers of the HQ file, grouped by top-level frame |
| [`DECKDAEMON_V0_1_LIVE_TEXT.md`](DECKDAEMON_V0_1_LIVE_TEXT.md) | All 60 text layers of the DECKDAEMON v0.1 file |
| [`VARIABLES_AND_TEXT_STYLES.md`](VARIABLES_AND_TEXT_STYLES.md) | Both files' variables (primitives and aliases) and every font, size and line-height combination in use |
| [`tools/fig_archive_tool.py`](tools/fig_archive_tool.py) | The read-only decoder used to produce everything above |

The Field Guide 0.3 file (shared with The Underground Press) was verified and preserved separately on the owner's machine (CARDCADE). Its documentation is in [`../field-guide-0.3/`](../field-guide-0.3/), which also gives its own recovery method; see [`../STATUS_REGISTER.md`](../STATUS_REGISTER.md).

## Method

No `.fig` recovery method is written down in `egggggman/underground-press` (main, branches, tags, issues and pull requests were searched on 2026-12-12). This method extends the check HQ recorded in Issue #447 on 2026-12-01 (unpack the ZIP structure, confirm `canvas.fig`, `thumbnail.png` and the embedded images, compare against the live frames) with a full decode of the document:

1. A `.fig` file is a ZIP archive (entries stored, not compressed) holding `canvas.fig`, `thumbnail.png`, `meta.json` and `images/<sha1>`.
2. `canvas.fig` starts with `fig-kiwi` and a little-endian format version (106 for both files here), followed by length-prefixed chunks: chunk 0 is the binary schema (raw deflate), chunk 1 is the document (Zstandard). The schema and document use the open Kiwi encoding (github.com/evanw/kiwi).
3. Each embedded image is named by its own SHA-1, so every image can be checked against its name.
4. The decoded document is compared layer by layer with the node trees captured through the Figma connection (`../metadata/*.xml`).

## Reproducing the verification

The tool only reads the `.fig`. Work on a copy anyway, and keep the original read-only.

1. Copy the `.fig` into a new, empty working folder and record its SHA-256:
   - Windows PowerShell: `Get-FileHash .\<file>.fig -Algorithm SHA256`
   - macOS or Linux: `shasum -a 256 <file>.fig` or `sha256sum <file>.fig`
2. Install Python 3.12 or later and the Zstandard library: `python -m pip install zstandard`.
3. Check the file and compare it with the archived node tree:

   ```
   python -I tools/fig_archive_tool.py verify <copy>.fig --metadata ../metadata/gui-design-hq-and-roadmap.page-1.xml
   ```

   For the DECKDAEMON v0.1 file use `../metadata/deckdaemon-v0.1-standalone.page-1.xml`. The JSON report gives the SHA-256, the ZIP test result (`null` means every entry passed its CRC check), each image's SHA-1 check, how much of the document decoded and the layer comparison.
4. Regenerate the portable exports:

   ```
   python -I tools/fig_archive_tool.py export <copy>.fig <name>.native-layers.json <NAME>_LIVE_TEXT.md
   ```

5. Compare with the expected values in the two verification reports. Running the export twice on the same file gives identical output.

To see the designs rather than read them, import the `.fig` into Figma (Drafts → Import). Whether a free Figma account can open these files has not been tested.

## What the exports do not include

- Vector geometry (paths of icons, brush strokes and halftone dots). It stays in the `.fig` as raw Figma geometry data; the exports only flag layers that have it (`hasVectorGeometry`).
- Image bytes. Images are listed by checksum in [`../ARTWORK_INVENTORY.md`](../ARTWORK_INVENTORY.md).
- Renders. The tool does not draw anything; the repository's renders are the 1x PNGs in `../renders/`.
- Version history and comments, which a `.fig` local copy does not keep.
