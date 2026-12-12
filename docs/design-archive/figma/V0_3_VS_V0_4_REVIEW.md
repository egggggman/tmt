# DECKDAEMON v0.3 versus v0.4: review package

Prepared 2026-12-12 for HQ review; status corrected after HQ's review of PR #452. The v0.4 **visual design is accepted as an engineering reference** (HQ, Issue #447, 2026-12-01). v0.4 engineering work is authorized only through separately scoped implementation directives, and complete v0.4 implementation, packaging and release are **not approved**. Partial code on draft PR #449 does not change that. Authoritative record: [`STATUS_REGISTER.md`](STATUS_REGISTER.md).

## 1. Implementation baseline

| Item | Value |
|---|---|
| Accepted app | DECKDAEMON v0.3, Python Tkinter read-only viewer, `src/deckdaemon_viewer/` |
| `main` at capture | `ee9bafed8f0e665713b0486278220a25eb91e523` (merge of PR #444, 2026-11-28) |
| v0.3 PR | #444 "DECKDAEMON v0.3 — Accepted Windows GUI Prototype", merged; branch `review/deckdaemon-v03-gui`, head `4a43b859d8dece0d237d29d9affd5e268702eeb8` |
| v0.3 Windows validation | `docs/DECKDAEMON_0_3_GUI_WINDOWS_VALIDATION.md`: Windows 11, CPython 3.12.10, Tk 8.6, 31 passed and 1 skipped, Ruff passed |
| v0.3 design-to-code map | `docs/DECKDAEMON_0_3_GUI_SOURCE_MAP.md` (Figma nodes `8:89`, `8:98`, `8:114`, `8:115`/`8:116`, `8:150` → `gui.py`) |
| Earlier PRs | #438 Gate B viewer (merged 2026-11-27, head `08d28ee3`); #443 closed unmerged v0.3 draft (`feature/deckdaemon-v03-figma-windows-gui`, head `4dfa91d4`) |
| v0.4 work in progress | Draft PR #449 "DECKDAEMON v0.4: bounded scrollable roster (Issue #448)", branch `agent/deckdaemon-v04-roster-448`, head `8da97544c430dc1981e37c05259eee0f86a88759` (2026-12-01). Not merged; preserved untouched by this archive. |
| v0.4 issues | #447 design review gate (visual design accepted 2026-12-01); #448 bounded layout directive; #450 portrait resolution and rights gate |
| v0.4 status | Visual design ACCEPTED as engineering reference (#447 comment, 2026-12-01). Engineering work only through separately scoped directives. PR #449 draft, unmerged, not independently Windows-validated. Complete implementation, packaging and release NOT APPROVED. |

## 2. Side-by-side renders

All renders are 1x PNG screenshots taken through the Figma connection.

| Size | v0.3 (accepted, implemented) | v0.4 (visual design accepted as engineering reference) |
|---|---|---|
| Full 1440 × 987 | ![v0.3 full](renders/deckdaemon-v0.3-full-1440x987.png) `8:89` | ![v0.4 full](renders/deckdaemon-v0.4-full-1440x987.png) `37:191` |
| Standard 1320 × 820 | no v0.3 frame (the app's default window is 1320 × 820) | ![v0.4 standard](renders/deckdaemon-v0.4-standard-1320x820.png) `37:864` |
| Compact | ![v0.3 compact](renders/deckdaemon-v0.3-compact-1100x749.png) `8:150`, 1100 × 749 | ![v0.4 compact](renders/deckdaemon-v0.4-compact-1100x720.png) `37:1537`, 1100 × 720 |

Shared kit: ![v0.4 kit](renders/deckdaemon-v0.4-interface-kit.png) (`37:1901`)

## 3. Redesign decisions and their purpose

Taken from the v0.4 spec (`specs/DECKDAEMON_V0_4_HANDOFF.md`), with the problem each one answers.

| Decision | Purpose |
|---|---|
| Bounded roster region with its own scrollbar | In the tested Windows build Splinter was partly hidden behind the Baseline control. All ten rows must stay reachable at any height. |
| Baseline 005 as a fixed 284 × 56 footer outside the scroll area | Stops Baseline competing with the character list for height, and keeps it clearly separate from the ten decks. |
| Three exact client-area layouts (1100 × 720, 1320 × 820, 1440 × 987) | v0.3 compact was drawn at 1100 × 749 while the Windows build was tested at 1100 × 720, which caused a fixed-height collision. |
| Smaller dossier (144 / 172 / 208 instead of 258) | Frees height for the roster and the evidence reader at smaller sizes. |
| Leonardo index corrected to "06 of 10" | The v0.3 mockup numbering did not match the alphabetical roster order the app already uses. |
| Separate Requested, Inspected and Snapshot root rows | Keeps what was asked for, what was actually opened and the launch root visibly distinct, so they cannot be mistaken for each other. |
| Cream monospaced reader with heading, load status and read-only label that stay visible while scrolling | Makes the evidence read as an inert document and keeps its provenance visible. |
| Evidence state contract (not loaded, loaded/unverified, rejected, verified only if established, historical) | Makes "loaded" and "trusted" separate states, so a successful read never implies certification. |
| Per-monitor DPI, breakpoints, drawer below 1000 DIPs, details scroll below 650 DIPs | Keeps the layout usable at Windows 125% and 150% scaling without shrinking fonts. |
| Size-specific dossier and reader components and a roster row with Default / Selected / Focus | Gives engineering exact layout references and makes keyboard focus visible and independent of selection. |

## 4. v0.4 implementation matrix

"Main" is `ee9bafed` (v0.3). "#449" is branch `agent/deckdaemon-v04-roster-448` at `8da97544`. States: **Implemented** (in accepted code), **Partial** (some of it in code; that code is not merged or approved), **Design-only** (in Figma, no code), **Spec-only** (in words, not drawn).

| v0.4 item | Main (v0.3) | Draft #449 | State |
|---|---|---|---|
| Alphabetical roster order, 10 decks + separate Baseline | Yes (`DISPLAY_ROSTER`) | Yes | Implemented |
| Bounded roster with own scrollbar, Baseline outside it | No | Canvas roster + scrollbar, mouse wheel | Partial (not Windows-validated) |
| Up/Down, Home/End roster keys | Up/Down only | Up/Down, Home/End | Partial |
| Single roving tab stop; Tab order roster → Baseline → evidence | Not checked | Not checked | Needs verification |
| 2-DIP teal outside focus outline; ooze selection | Not checked line by line | Not checked line by line | Needs verification |
| Three size layouts with breakpoints | No (one layout, 1320 × 820 default, 980 × 650 minimum) | No | Design-only |
| Per-monitor DPI awareness, 125% / 150% behaviour | No | No | Design-only |
| "Characters / 10" drawer below 1000 DIPs | No | No | Spec-only (not drawn) |
| Details scroll region below 650 DIPs; 733 × 480 fallback | No | No | Spec-only |
| Inter / Roboto Mono typography and v0.4 sizes | No (Segoe UI, Consolas) | No | Design-only, font decision open |
| Requested / Inspected / Snapshot root provenance rows | Yes (labels exist) | Yes | Implemented in v0.3; v0.4 visual treatment not applied |
| State labels: NO SOURCE LOADED, SOURCE LOADED, UNVERIFIED, REJECTED — EVIDENCE NOT VERIFIED | Yes | Yes | Implemented; full contract (stale hash clearing, wording) needs a line-by-line check |
| Cream reader with persistent heading and read-only label | Reader exists; persistent heading not checked | Not checked | Partial / unverified |
| Reader Page Up/Down, Home/End, copy, no edits | Yes: read-only guard allows Home, End, arrows, Prior, Next and Ctrl+C, blocks edits | Same | Implemented in v0.3 |
| v0.4 portrait crops and 1024-px originals | 11 portraits at v0.3 size | Staged (`originals_1024/`, `gui_v04/`, manifest) | Partial; rights gate open (#450) |
| Windows tests, Ruff, DPI checks for v0.4 | n/a | Not run (stated in the #449 description) | Not validated |

## 5. Discrepancies found

1. **Acceptance wording (resolved).** The Figma spec still says "DESIGN REVIEW CANDIDATE — not approved for implementation". HQ ruled on 2026-12-12 that the #447 comment of 2026-12-01 is authoritative: the visual design is accepted as an engineering reference. The original Figma line is kept verbatim in the transcription; the corrected status is in `STATUS_REGISTER.md`.
2. **v0.3 compact height.** The v0.3 Figma compact frame is 1100 × 749; the Windows tests and v0.4 use 1100 × 720.
3. **Stale status bar label.** The v0.3 full frame's status bar text node `8:149` still reads "DESIGN v0.1 • 1440 × 90…".
4. **Fonts.** Figma uses Inter and Roboto Mono; the app on `main` and on #449 uses Segoe UI and Consolas.
5. **Minimum window.** The app's minimum of 980 × 650 is below v0.4's 1000-DIP drawer threshold, but no drawer exists in code.
6. **Portrait resolution (corrected from the native file).** An earlier version of this list said Figma's avatar fills were 32 × 32. The native HQ file shows each avatar holds the full 1024 × 1024 original, byte-identical to the #449 `originals_1024/` files, displayed at 34 × 34. The v0.1 and v0.3 Leonardo dossier uses a separate 92 × 106 image that is not in the repository. See [`ARTWORK_INVENTORY.md`](ARTWORK_INVENTORY.md).
7. **Repository name typo.** The GUI Strategy Board (`1:45`) says `eggggggman/tmt`. The real repository is `egggggman/tmt`. HQ's #447 comment also reported a typo in the written handoff; the spec text read on 2026-12-12 already shows `egggggman/tmt`.
8. **Drawer not drawn.** The narrow-window drawer is described in the spec but has no Figma frame.
9. **Rejected-state colour (found in the native file).** Figma's `status/rejected` variable is an alias of `danger/red` `#d85c4a`; it colours the v0.4 "SOURCE REJECTED" label `37:2403` and `5:128`, `6:121`. The app on `main` uses `_REJECTED = "#ff765f"`. Earlier versions of this archive wrongly said the rejected colour existed only in code.

## 6. Open design questions for HQ

1. Keep Segoe UI and Consolas, or bundle Inter and Roboto Mono (licence and packaging impact)?
2. Is "Standard 1320 × 820" the default launch size, matching the current app?
3. Should the minimum window stay at 980 × 650, or rise to avoid the drawer case?
4. Does the drawer need a drawn design before implementation, or is the written spec enough?
5. Can "VERIFIED — ONLY IF ESTABLISHED" ever appear with the current trust model, or should it be left out of the build?
6. Which portraits are cleared for use, and at what resolution (#450)?
7. Optional: update the Figma spec status line to match #447 before the subscription ends. Not required, because `STATUS_REGISTER.md` now records the decision.
8. Which rejected-state colour should v0.4 use: Figma's `#d85c4a` or the shipped `#ff765f`?

## 7. Not covered here

The Sewer Board and the Cardcade Viewer have roadmap cards only (strategy board `1:19`, `1:27`); no screens exist. The Underground Press pages were not opened.
