# Status register

This register is the authoritative status record for this archive. Where a transcribed Figma text (in `specs/`) or a Figma frame says something different, this register wins. The original Figma wording is kept unchanged as a historical transcription.

Last updated 2026-12-12, following HQ's review of PR #452.

## DECKDAEMON v0.4

| Item | Status | Authority |
|---|---|---|
| v0.4 visual design | **ACCEPTED as engineering reference** | HQ decision, Issue #447 comment of 2026-12-01: "VISUAL DESIGN v0.4 ACCEPTED for handoff to engineering" (https://github.com/egggggman/tmt/issues/447#issuecomment-7296341556) |
| v0.4 engineering work | **Authorized only through separately scoped implementation directives** | Same comment: "Separate, exact-SHA isolated implementation task with tests and stop conditions, followed by independent review" |
| PR #449 bounded roster implementation | **DRAFT, unmerged, not independently Windows-validated** | PR #449 (branch `agent/deckdaemon-v04-roster-448`, head `8da97544c430dc1981e37c05259eee0f86a88759`) |
| Complete v0.4 implementation, packaging and release | **NOT APPROVED** | Same comment: "No source change, merge, executable rebuild, installer, release or Cardcade workflow authorization is implied by approving the design." |

The Figma spec block `37:5548` still reads "Status: DESIGN REVIEW CANDIDATE — not approved for implementation." That line predates the 2026-12-01 decision and is superseded by this register. It is kept verbatim in `specs/DECKDAEMON_V0_4_HANDOFF.md`.

HQ's acceptance comment also listed non-blocking caveats for implementation: 125% and 150% DPI behaviour, per-monitor tracking, accessibility announcements, keyboard roving focus, the 733 × 480 drawer fallback and reader scrolling are not proven by the mockups and need implementation tests.

## Other designs

| Design | Status |
|---|---|
| DECKDAEMON v0.3 | Accepted and implemented on `main` (`ee9bafed8f0e665713b0486278220a25eb91e523`, PR #444, 2026-11-28) |
| DECKDAEMON v0.1 (HQ file frames and standalone file) | Superseded |
| GUI Strategy Board shared visual system | Marked "proposed, not yet approved" on the board; no later decision recorded here |
| New Player Field Guide 0.3 | Board complete in Figma; v0.4 art pass is a draft for pages 02 and 09 |
| The Underground Press | Integration closed; archived by page name only |
| Sewer Board, Cardcade Viewer | Roadmap cards only; no screens drawn |
