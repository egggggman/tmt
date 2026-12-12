# Verification report

## Source file (read only)

- Path: `C:\Users\cowabunga\OneDrive\Desktop\figma file export\Mutants the Gathering — Field Guide 0.3.fig`
- SHA-256 `2CA0F3948267EB86D791B2DD55C7BFC5FE86C6A93663460FB8B57AE2074610AC`, 34,617,913 bytes, last written 2026-12-11 20:23:43.
  The hash and timestamp were the same before the recovery, after the first-pass decode and after this archive was built.
- `original/` holds a byte-identical copy with the same SHA-256.

## Container and decode checks

| Check | Result |
|---|---|
| Zip CRC test (`zipfile.testzip`) | OK, 28 entries |
| Unsafe paths in the zip | none |
| Image files named by their SHA-1 | 24 of 24 match |
| Images used by the design but missing | 0 |
| Images present but unused | 0 |
| `canvas.fig` header / version | `fig-kiwi` / 110 |
| Schema chunk | raw deflate, 675 definitions |
| Data chunk | zstd, decoded to 1,449 nodes and 1,286 blobs with no errors |
| Node IDs compared with PR #452 `field-guide.page-1.xml` | all 521 XML IDs exist in the file; 0 unknown |
| Export determinism | a second independent run of `export.py` reproduced all 29 output files byte for byte |

## Integrity manifest

`SHA256SUMS.txt` lists every file in this folder except itself and `reports/DESTINATION_CHECKSUM_VERIFICATION.txt`.
Each line is `<sha256>  <relative path>`, the `sha256sum` format.

Copying from the staging folder to the permanent folder was checked file by file against the source hashes.
The results are in `reports/DESTINATION_CHECKSUM_VERIFICATION.txt`.
