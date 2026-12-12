# Mutants the Gathering: GUI Strategy Board (archived transcription)

> Source: "GUI Design HQ & Roadmap" (`qToGMEZKe2X74Yu6ba0eJ7`), frame `1:2` (1104 × 1157). Copied word for word from text node names on 2026-12-12; render in `../renders/gui-strategy-board.png`.
>
> Note: the board's GitHub line spells the owner `eggggggman`. The real repository is `egggggman/tmt`. The typo is preserved below as it appears in Figma.

---

## 01 — Design Mission (`1:3`)
**MUTANTS THE GATHERING / GUI DESIGN HQ**
One visual language. Three distinct products.
Think big. Build small. Prove everything. • Cowabunga!
Figma owns editable interface concepts, reusable visual patterns, and interaction prototypes. GitHub remains authoritative for accepted specs, code, deck data, simulator evidence, and gates.

## 02 — Product Roadmap (`1:8`)
Product priorities

| Card | Phase | Summary | Points |
|---|---|---|---|
| DECKDAEMON (`1:11`) | PHASE 1 / FIRST | Start from the existing Windows GUI foundation. Design, then compare with working behavior. | Deck browser & search; Character identity & deck list; Prototype version history; No unapproved deck edits |
| THE SEWER BOARD (`1:19`) | PHASE 2 / HQ | Central status surface with an unmistakable Next Move. | Departments and status gates; Blockers, milestones, ownership; Accessible neon treatment; Status text remains legible |
| CARDCade VIEWER (`1:27`) | PHASE 3 / LATER | A read-only visual window into trusted simulator evidence. | Battlefield, hand and Stack; Mana, turn steps and event history; Playback once engine is ready; Never bypass gameplay gates |

## 03 — Shared Foundations (`1:35`)
**Shared visual system — proposed, not yet approved**
- Design tokens: background, surface, text, emphasis, error/warning/success, spacing, radius, typography and density.
- Reusable patterns: navigation, character header, deck row, card preview, status line, milestone, gate indicator, event timeline and empty/loading/error states.
- Product identity: TMNT-inspired neon sewer aesthetic with crisp hierarchy, readable dense tables, accessible contrast and no dependency on character art to understand the UI.
- Interaction first: desktop keyboard and mouse, responsive resizing, clear selection/focus, provenance labels, and explicit source/version indicators.

## 04 — Engineering Boundary (`1:41`)
**IMPORTANT / DESIGN IS NOT ENGINE AUTHORIZATION**
- Cardcade transaction integrity is blocked pending independent acceptance. Figma designs may proceed without changing gameplay, legal actions, engine semantics or simulation baselines.
- The viewer must consume validated, read-only data contracts. It must not write to the simulator or claim that an unverified test result is accepted.
- GitHub: eggggggman/tmt • HQ Issue #387 • Cardcade PRs #434 and #440 (draft)

## 05 — Next Move (`1:46`)
**NEXT MOVE → DECKDAEMON CONCEPT V0.1**
Audit the existing GUI/screens and data fields. Produce one editable desktop wireframe and a small visual language proposal before building the rest.
Acceptance: readable, responsive, keyboard-friendly, grounded in existing app capabilities, reusable patterns documented, and no backend changes implied.

Footer (`1:50`): DESIGN BRIEF v0.1 • Work in Figma → Accept specs in GitHub → Implement with separate validation
