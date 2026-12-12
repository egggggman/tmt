# Field Guide 0.3: native file recovery (text-only record)

This is a text-only record of the native Figma file **Mutants the Gathering — Field Guide 0.3** (file key `4uyw9NxWRCAaP3dD3iO1Wn`),
recovered by decoding the native `.fig` without Figma. It fills the gaps noted in this archive's `FILE_AND_FRAME_INVENTORY.md`:
the file title, the hidden 02 art pass, live text, images and the Field Guide design system.

- Native file: `Mutants the Gathering — Field Guide 0.3.fig`, 34,617,913 bytes,
  SHA-256 `2ca0f3948267eb86d791b2dd55c7bfc5fe86c6a93663460fb8b57ae2074610ac`, exported 2026-12-12T01:23:41.993Z.
- Permanent archive (offline, on the CARDCADE PC): `C:\projects\tmt-figma-archive\2026-12\field-guide-0.3-recovery\`.
  It holds 81 files (121,765,064 bytes): the native file, the 24 embedded images, the full decoded canvas, raw vector data,
  tools and reports. All 80 copied files were verified by SHA-256; the 79-line manifest is `reports/PERMANENT_ARCHIVE_SHA256SUMS.txt`.
- The Underground Press pages in the same file are **archive material only**. They were inventoried, not reviewed, reopened or redesigned.

## Contents

| Path | Contents |
|---|---|
| `reports/RECOVERY_REPORT.md` | Findings, page table, comparison with this archive, corrections, readiness |
| `reports/VERIFICATION_REPORT.md`, `reports/DESTINATION_CHECKSUM_VERIFICATION.txt` | Integrity and checksum results |
| `reports/RECOVERY_INSTRUCTIONS.md`, `reports/requirements.txt` | Decoder version and reproducible steps |
| `reports/PERMANENT_ARCHIVE_SHA256SUMS.txt` | SHA-256 of every file in the permanent archive |
| `decode_summary.json` | Node, blob, page, text, variable, style and image counts |
| `inventory/` | All 1,449 layers (`layer_inventory_all_1449.csv`), frame inventory, page inventory, readable page and frame inventory |
| `text/` | All live text (449 text layers plus 200 text values set on component instances), and the Field Guide text in readable form |
| `design_system/` | Variables, colour and number tokens, text styles, components, font usage |
| `images/image_index.csv` | All 24 embedded images: SHA-1, SHA-256, format, pixel size, use, archive-only flag (no image files) |
| `art_passes/` | Both v0.4 art-pass drafts, including the **hidden** 02 Welcome to the Sewer: layer lists and readable summaries |
| `FONTS.md` | Font inventory with a licence reference per font; **Turtles is restricted** |

Image paths such as `zip_contents/images/<sha1>` refer to the permanent archive, not to this repository.

## Known limitations

- No binaries are in the repository. The native `.fig`, image files and fonts stay in the permanent archive only, and fonts are not archived at all.
- Vectors exist only as raw Figma geometry in the permanent archive (`vectors/`, about 13.5 MB). They haven't been converted to SVG.
- The full decoded canvas (about 26 MB) and the per-layer raw node data are in the permanent archive only.
- No page renders were made from the native file. Its only image of the pages is a 176 × 400 thumbnail. The 1x renders already in `../renders/` came from Figma.
- Turtles (the cover wordmark) has no documented licence. Don't bundle it without permission.
- The native file has no version history or comments.
- Re-opening the `.fig` in a free Figma account is expected to work but hasn't been tested.
