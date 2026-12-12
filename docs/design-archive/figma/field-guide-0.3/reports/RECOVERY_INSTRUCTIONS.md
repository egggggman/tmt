# Reproducing the recovery

All steps only read the source `.fig`. Work on a copy anyway.

## Environment used

- Windows 11, Python 3.12.10 (`python -I` isolated mode)
- `zstandard` 0.26.0 (`pip install --target <libdir> -r requirements.txt`), needed for the zstd-compressed data chunk
- Decoder: `figkiwi.py` / `decode.py` (this folder), a minimal reader for Figma's `fig-kiwi` format. No Figma app, account, API or plugin is needed.
- Format facts observed: zip container (stored, not compressed); `canvas.fig` header `fig-kiwi`, version 110;
  chunk 1 = Kiwi schema (raw deflate, 675 definitions); chunk 2 = data message (zstd), root type `Message`, `type = NODE_CHANGES`.

## Steps (PowerShell; `$T` = this tools folder, `$W` = an empty work folder, `$L` = a lib folder)

```powershell
python -m pip install --target $L -r "$T\requirements.txt"
Copy-Item "<path>\Mutants the Gathering — Field Guide 0.3.fig" "$W\fieldguide.fig"
# 1. zip integrity, safe extraction, image SHA-1 name check
python -I "$T\zipcheck.py" "$W\fieldguide.fig" "$W\extract"
# 2. first-pass decode and readable tree (working_files/)
python -I "$T\decode.py"  "$W\extract\canvas.fig" "$W\decoded.json" $L
python -I "$T\analyze.py" "$W\decoded.json" "$W\extract\images" "$W\report.txt"
python -I "$T\extra.py"   "$W\decoded.json" "$W\extract\images" "$W\texts.json"
# 3. full structured export (everything except original/, zip_contents/, reports/, tools/)
python -I "$T\export.py"  "$W\extract\canvas.fig" "$W\extract\images" "$W\out" $L $T
```

`export.py` is deterministic for a given input. Re-running it should reproduce the files in `decoded/`, `inventory/`,
`text/`, `design_system/`, `vectors/`, `field_guide_art_passes/`, `images/` and `underground_press_ARCHIVE_ONLY/`
byte for byte. The JSON uses UTF-8 and `\n`; the CSVs use UTF-8 with a BOM.

`compare.py` and `c2.py` compared the decoded file with `metadata/field-guide.page-1.xml` from draft PR #452
(branch `docs/figma-archive-v04-handoff`). That XML isn't part of this archive. `c3.py`, `inspect.py`, `inspect2.py`
and `fontname.py` are the one-off inspection scripts used during the recovery, kept for traceability.

## Reading the data

- Node IDs are `sessionID:localID` and match Figma's node IDs (for example `33:256`).
- Parent/child order: `parentIndex.position` strings sort siblings (`order_key` in the inventory).
- Images: paint `image.hash` (SHA-1) = file name in `zip_contents/images/`.
- Instance text lives in `componentPropAssignments[].value.textValue.characters`. The property name comes from the main
  component's `componentPropDefs`. Both kinds of text are in `text/live_text_all.*`.
- Vector geometry: `vectorData.vectorNetworkBlob` and `fillGeometry[]/strokeGeometry[].commandsBlob` index into
  `vectors/vector_blobs.json`. The command blobs are Figma's binary path encoding; they were **not** converted to SVG.
- Re-opening in Figma: a free Figma account can import the original `.fig` (Drafts → Import). This wasn't tested here.
