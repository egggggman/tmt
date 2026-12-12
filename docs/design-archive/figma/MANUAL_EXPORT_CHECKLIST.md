# Manual Figma export checklist (HQ)

Deadline: the Figma subscription ends **2026-12-27**. Finish every native export by **2026-12-24**, so verification has room before the last day.

**Status on 2026-12-12.** All three native `.fig` copies have been saved by HQ and verified:

- GUI Design HQ & Roadmap and DECKDAEMON v0.1: verified in this PR ([`native/`](native/)).
- Mutants the Gathering — Field Guide 0.3: recovery verified and permanently preserved on CARDCADE; its documentation is in [`field-guide-0.3/`](field-guide-0.3/).

The "Save local copy" steps below are therefore done. The 2x PNG, PDF and SVG exports are still open and still need Figma before 2026-12-27. Checksums and locations are in [`EXTERNAL_ARCHIVES.md`](EXTERNAL_ARCHIVES.md).

These steps need the Figma app signed in to the owner's account. The connection used for this archive is read-only and cannot produce native `.fig` files or full-resolution image downloads.

## Storage rule

Do **not** commit `.fig` files or other binaries to this repository. Repository rule (`docs/hq/EXTERNAL_ARTIFACTS.md` on the HQ continuity audit branch): "Do not copy credentials, temporary asset URLs, local archives or executable binaries into a handoff." Keep the `.fig` files in owner storage (local disk plus one off-machine copy), and record only the host path and SHA-256 in `docs/hq/EXTERNAL_ARTIFACTS.md`.

Suggested owner folder: `C:\projects\tmt-figma-archive\2026-12\`.

## File 1: GUI Design HQ & Roadmap (most important)

| Field | Value |
|---|---|
| Figma link | https://www.figma.com/design/qToGMEZKe2X74Yu6ba0eJ7 |
| File key | `qToGMEZKe2X74Yu6ba0eJ7` |
| Contents | 1 page: GUI Strategy Board; DECKDAEMON v0.1 (desktop, compact, components, HQ spec); v0.3 (accepted, implemented); 10 character avatar components; v0.4 Full / Standard / Compact, shared interface kit and written handoff spec. 26 local components. No comments. |
| Archive filename | `MtG_GUI-Design-HQ-and-Roadmap_2026-12-DD.fig` (an earlier HQ export was named "Mutants the Gathering — GUI Design HQ & Roadmap2.fig") |

Steps:
- [x] Open the file in Figma. Choose **Main menu → File → Save local copy**. Rename to the archive filename. *(Done 2026-12-12; saved as "Mutants the Gathering — GUI Design HQ & Roadmap.fig".)*
- [ ] Select frames `37:191`, `37:864`, `37:1537`, `37:1901`, `8:89`, `8:150`, `1:2` and export each as **PNG at 2x** (Export panel → 2x → Export). Name them as in `renders/` with `-2x` added.
- [ ] Select the same frames and **Export frames to PDF** (Main menu → File → Export frames to PDF) as `MtG_GUI-Design-HQ_frames_2026-12-DD.pdf`.
- [ ] Export the 10 avatar components (`10:171`–`10:225`) as PNG at 4x, in case the `.fig` cannot be reopened later.
- [ ] Optional: export the decorative "Mutagen signal" layer (`13:970`) as SVG; the connection could not export vectors.

## File 2: DECKDAEMON (standalone v0.1, superseded)

| Field | Value |
|---|---|
| Figma link | https://www.figma.com/design/oDbNgNNXyz0xMVNx6kMfwY |
| File key | `oDbNgNNXyz0xMVNx6kMfwY` |
| Contents | 1 page: main desktop 1440 × 900, compact 1024 × 768, deck selector tile component, six-line handoff notes. Fully captured in this archive already (`metadata/`, `specs/`, `renders/`). |
| Archive filename | `MtG_DECKDAEMON-v0.1-standalone_2026-12-DD.fig` |

Steps:
- [x] **File → Save local copy** and rename. *(Done 2026-12-12; saved as "Mutants the Gathering — DECKDAEMON Visual Concept v0.1 (HQ Review).fig".)*
- [x] No further exports needed; the 1x renders and notes are in this folder.

## File 3: Field Guide and Underground Press (shared file)

| Field | Value |
|---|---|
| Figma link | https://www.figma.com/design/4uyw9NxWRCAaP3dD3iO1Wn |
| File key | `4uyw9NxWRCAaP3dD3iO1Wn` |
| File title | Mutants the Gathering — Field Guide 0.3 (from the saved local copy) |
| Contents | Page 1: New Player Field Guide 0.3 (16 pages, 396 × 612 each), a hidden component frame (5 components), two v0.4 art-pass drafts (page 09 visible; page 02 hidden). Pages 00–10: The Underground Press (closed work; archived, not reopened). |
| Archive filename | `MtG_Field-Guide-and-Underground-Press_2026-12-DD.fig` |

Steps:
- [x] **File → Save local copy** and rename. *(Done 2026-12-12; verified on CARDCADE.)* This one copy preserves the Underground Press pages too; no production changes are needed.
- [ ] Export the 16-page board frame `2:2` pages (`2:3` … `2:286`) as **PDF** for print: select the 16 page frames → Export frames to PDF → `MtG_Field-Guide-0.3_16pp_2026-12-DD.pdf`.
- [ ] Export the same 16 page frames as **PNG at 2x** (the archive here has only a 1x render of the whole board).
- [ ] Export both art-pass drafts, `33:185` and `33:256`, as PNG at 2x. `33:256` is **hidden**: turn on its visibility before exporting, then turn it off again (or export from the local copy) so the live file is unchanged.
- [ ] Optional: export the Underground Press pages to PDF as a read-only reference. This is archival only and does not reopen the work.
- [ ] Original artwork: Figma's PNG export re-renders at the chosen scale. If full-resolution source images matter, download them from a session that can reach Figma's image server, or keep the originals already in the repo (`assets/deckdaemon/portraits/`, and the 1024-px originals on draft PR #449).

## Anything else on the dashboard

- [ ] Open the Figma dashboard and check **Drafts**, every team project and **Recently viewed**. The connection cannot list a team's files, so any file not named above is unknown to this archive. Save a local copy of each and add it to the table below.

## Verification (for each `.fig`)

- [ ] Compute SHA-256. Windows PowerShell: `Get-FileHash .\<file>.fig -Algorithm SHA256`. macOS/Linux: `shasum -a 256 <file>.fig`.
- [ ] Re-open the copy: in Figma, **Drafts → Import** (or drag the `.fig` onto the file browser). It opens as a new draft and does not touch the original.
- [ ] Compare against [`figma_inventory.json`](figma_inventory.json): same page count, same top-level frame names and sizes (spot-check `37:191` Full 1440 × 987, `37:1901` kit 3100 × 1640, `2:2` board 1700 × 3860). Node IDs may change on import; match by name and size.
- [ ] Open the v0.4 spec block in the re-imported copy and confirm its heading "DECKDAEMON v0.4 — Usability & layout handoff" matches `specs/DECKDAEMON_V0_4_HANDOFF.md`.
- [ ] Confirm images render (portraits are not blank grey boxes).
- [ ] Delete the imported draft after checking, if draft space is limited.
- [ ] Record each file below, then copy the rows to `docs/hq/EXTERNAL_ARTIFACTS.md`.

| Archive file | Owner path | Size | SHA-256 | Re-import checked (date) |
|---|---|---|---|---|
| Mutants the Gathering — GUI Design HQ & Roadmap.fig | Google Drive `tmnt`; local path not recorded | 12,636,002 | `dfe6a954b3c1c4a90769e0a9087c8d8f8ab0f8c6baa010964ca537e348b36bba` | Not re-imported; decoded and verified without Figma 2026-12-12 |
| Mutants the Gathering — DECKDAEMON Visual Concept v0.1 (HQ Review).fig | Google Drive `tmnt`; local path not recorded | 87,106 | `965f12763daf78047462f4fa3181393da171625a4b6eb377dd2fd5ed3052d087` | Not re-imported; decoded and verified without Figma 2026-12-12 |
| Mutants the Gathering — Field Guide 0.3.fig | CARDCADE archive (see [`EXTERNAL_ARCHIVES.md`](EXTERNAL_ARCHIVES.md)); Google Drive `tmnt` | 34,617,913 | `2ca0f3948267eb86d791b2dd55c7bfc5fe86c6a93663460fb8b57ae2074610ac` | Verified on CARDCADE 2026-12-12; re-import not reported |

## What a local copy does not keep

- Figma **version history** and **comments** are not included in a `.fig` local copy. The HQ file has no comments. If any history matters, use **File → Show version history** and duplicate the versions you need before Dec 27.
- Team library links: none are in use for DECKDAEMON (all components are local to the HQ file).
