# DECKDAEMON v0.1 HQ handoff specification (archived transcription)

> Source: "GUI Design HQ & Roadmap" (`qToGMEZKe2X74Yu6ba0eJ7`), frame `6:124`, "DECKDAEMON v0.1 — HQ handoff specification" (585 × 742). Transcribed on 2026-12-12 from the frame render (`../renders/deckdaemon-v0.1-hq-handoff-spec.png`); text node IDs `6:125`–`6:145` are listed in `../metadata/gui-design-hq-and-roadmap.page-1.xml`.
>
> **Status: superseded.** v0.3 (frames `8:89`, `8:150`) was accepted and implemented on `main` in PR #444. This frame still reads "decision required" because it was never updated in Figma.

---

**VISUAL CONCEPT v0.1**

## DECISION REQUIRED / HQ REVIEW

### 01 Source-of-truth behavior
- Gate B: Tkinter read-only viewer; explicit --snapshot-root.
- Fixed 10 preserved Prototype 0.1 sources and historical Baseline 005 only.
- Missing or malformed evidence must visibly reject. No guessed data.

### 02 Visual system
- Comic-inspired ooze green, ink-black, paper cream and readable accents.
- Reusable deck selector / provenance status; tokenized colors and spacing.
- Existing Field Guide Leonardo portrait has been reused in desktop example.

### 03 Responsive intent
- Desktop wide: 1440px; compact: 1100px. Nav stays fixed, viewer resizes.
- Minimum-window implementation behavior requires separate Windows UX review. *(shown in warning yellow)*

### 04 Implementation constraints
- No changes to engine, decks, baseline, provenance or trust rules.
- No EXE/installer or Gate C authority. No live games or calibration.

### 05 Acceptance checklist
- Readable at normal zoom; keyboard focus; scrollbar; clear reject state.
- All ten fixed roster entries; Historical Baseline 005; inert text viewer.
- Artwork licensed/approved for intended distribution before release.

**NEXT MOVE → HQ accepts/revises concept before Windows implementation.**
