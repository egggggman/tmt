# Live text: Mutants the Gathering — GUI Design HQ & Roadmap

Generated from the native .fig by `tools/fig_archive_tool.py export`.
Text is copied exactly as stored; line breaks inside a layer appear as ` / `.
This is a historical transcription. Status words in the layers (such as "Review candidate") are the original Figma text; current status is in `../STATUS_REGISTER.md`.

## `1:2` Mutants the Gathering — GUI Strategy Board

| Layer | Text |
|---|---|
| `1:4` | MUTANTS THE GATHERING  /  GUI DESIGN HQ |
| `1:5` | One visual language. Three distinct products. |
| `1:6` | Think big. Build small. Prove everything.  •  Cowabunga! |
| `1:7` | Figma owns editable interface concepts, reusable visual patterns, and interaction prototypes. GitHub remains authoritative for accepted specs, code, deck data, simulator evidence, and gates. |
| `1:9` | Product priorities |
| `1:12` | PHASE 1  /  FIRST |
| `1:13` | DECKDAEMON |
| `1:14` | Start from the existing Windows GUI foundation. Design, then compare with working behavior. |
| `1:15` | • Deck browser & search |
| `1:16` | • Character identity & deck list |
| `1:17` | • Prototype version history |
| `1:18` | • No unapproved deck edits |
| `1:20` | PHASE 2  /  HQ |
| `1:21` | THE SEWER BOARD |
| `1:22` | Central status surface with an unmistakable Next Move. |
| `1:23` | • Departments and status gates |
| `1:24` | • Blockers, milestones, ownership |
| `1:25` | • Accessible neon treatment |
| `1:26` | • Status text remains legible |
| `1:28` | PHASE 3  /  LATER |
| `1:29` | CARDCade VIEWER |
| `1:30` | A read-only visual window into trusted simulator evidence. |
| `1:31` | • Battlefield, hand and Stack |
| `1:32` | • Mana, turn steps and event history |
| `1:33` | • Playback once engine is ready |
| `1:34` | • Never bypass gameplay gates |
| `1:36` | Shared visual system — proposed, not yet approved |
| `1:37` | Design tokens: background, surface, text, emphasis, error/warning/success, spacing, radius, typography and density. |
| `1:38` | Reusable patterns: navigation, character header, deck row, card preview, status line, milestone, gate indicator, event timeline and empty/loading/error states. |
| `1:39` | Product identity: TMNT-inspired neon sewer aesthetic with crisp hierarchy, readable dense tables, accessible contrast and no dependency on character art to understand the UI. |
| `1:40` | Interaction first: desktop keyboard and mouse, responsive resizing, clear selection/focus, provenance labels, and explicit source/version indicators. |
| `1:42` | IMPORTANT  /  DESIGN IS NOT ENGINE AUTHORIZATION |
| `1:43` | Cardcade transaction integrity is blocked pending independent acceptance. Figma designs may proceed without changing gameplay, legal actions, engine semantics or simulation baselines. |
| `1:44` | The viewer must consume validated, read-only data contracts. It must not write to the simulator or claim that an unverified test result is accepted. |
| `1:45` | GitHub: eggggggman/tmt   •   HQ Issue #387   •   Cardcade PRs #434 and #440 (draft) |
| `1:47` | NEXT MOVE  →  DECKDAEMON CONCEPT V0.1 |
| `1:48` | Audit the existing GUI/screens and data fields. Produce one editable desktop wireframe and a small visual language proposal before building the rest. |
| `1:49` | Acceptance: readable, responsive, keyboard-friendly, grounded in existing app capabilities, reusable patterns documented, and no backend changes implied. |
| `1:50` | DESIGN BRIEF v0.1  •  Work in Figma  →  Accept specs in GitHub  →  Implement with separate validation |

## `5:26` DECKDAEMON / Deck Selector / base

| Layer | Text |
|---|---|
| `5:29` | CHARACTER |
| `5:30` | COLOR • ARCHETYPE |

## `5:31` DECKDAEMON / Status / warning

| Layer | Text |
|---|---|
| `5:32` | UNVERIFIED LOCAL SNAPSHOT |

## `5:33` DECKDAEMON — Visual Concept v0.1 / Desktop 1440

| Layer | Text |
|---|---|
| `5:36` | DECKDAEMON |
| `5:37` | MUTANTS THE GATHERING   /   HISTORICAL INSPECTION TERMINAL |
| `5:39` | GATE B  •  READ-ONLY CONCEPT |
| `5:40` | NO GAMEPLAY  /  NO DECK EDITING  /  NO NEW CALIBRATION |
| `5:43` | THE ROSTER |
| `5:44` | Preserved Prototype 0.1 • Fixed allowlist |
| `5:96` | HISTORICAL BASELINE 005 |
| `5:97` | Existing manifest • not live results |
| `5:101` | LEONARDO |
| `5:102` | PORTRAIT ART |
| `5:103` | Source: Field Guide 0.3 |
| `5:104` | Art reference / editable slot |
| `5:106` | SELECTED DECK  /  01 OF 10 |
| `5:107` | LEONARDO |
| `5:108` | WHITE   •   TEAMWORK / COUNTERS / SNEAK |
| `5:109` | Preserved Prototype 0.1  •  Historical deck document only |
| `5:113` | SOURCE & PROVENANCE |
| `5:114` | Relative file  decks/leonardo/PROTOTYPE_0.1.txt |
| `5:115` | Snapshot root  Explicitly chosen local directory (required on launch) |
| `5:116` | Observed SHA-256  Displayed only after a real file read; no digest fabricated for this mockup |
| `5:117` | Verification  No independent trusted digest supplied in this design preview |
| `5:120` | EVIDENCE   /   READ ONLY |
| `5:121` | INERT TEXT ONLY |
| `5:123` | DESIGN PREVIEW  —  NO LOCAL EVIDENCE LOADED |
| `5:124` | When launched with an explicit snapshot root, this pane renders the |
| `5:125` | selected Prototype 0.1 source as inert, scrollable UTF-8 text. |
| `5:126` | There is no editing, game execution, report generation or hidden file picker. |
| `5:127` | Missing, malformed or disallowed sources display: |
| `5:128` | REJECTED — EVIDENCE NOT VERIFIED |
| `5:129` | Example source path and labels are UI specification, not a verified loaded snapshot. |
| `5:131` | INSPECTION ONLY — NO GAMEPLAY |
| `5:132` | SOURCE CLASS: HISTORICAL / PROTOTYPE 0.1 |
| `5:133` | DESIGN v0.1  •  1440 × 900 DESKTOP |

## `5:134` DECKDAEMON / Reusable components v0.1

| Layer | Text |
|---|---|
| `5:135` | LOCAL COMPONENTS |
| `5:136` | Selector row • Status label |

## `6:48` DECKDAEMON — Visual Concept v0.1 / Compact Desktop

| Layer | Text |
|---|---|
| `6:50` | DECKDAEMON  /  HISTORICAL INSPECTION |
| `6:51` | COMPACT DESKTOP  •  GATE B READ ONLY  •  NO GAMEPLAY |
| `6:54` | TEN HISTORICAL DECKS |
| `6:106` | HISTORICAL BASELINE 005 |
| `6:109` | LEONARDO |
| `6:110` | Preserved Prototype 0.1 / White • Teamwork |
| `6:114` | SOURCE & PROVENANCE |
| `6:115` | decks/leonardo/PROTOTYPE_0.1.txt |
| `6:116` | Explicit snapshot root • No independent digest supplied |
| `6:118` | EVIDENCE — READ ONLY |
| `6:119` | DESIGN PREVIEW: NO LOCAL SNAPSHOT LOADED |
| `6:120` | Original source text is shown here when opened. |
| `6:121` | Invalid sources → REJECTED — EVIDENCE NOT VERIFIED |
| `6:122` | Scrollable, inert text. No gameplay or editing controls. |
| `6:123` | DESIGN INTENT  •  1100px compact layout  •  no new functionality |

## `6:124` DECKDAEMON v0.1 — HQ handoff specification

| Layer | Text |
|---|---|
| `6:125` | VISUAL CONCEPT v0.1 |
| `6:126` | DECISION REQUIRED  /  HQ REVIEW |
| `6:127` | 01  Source-of-truth behavior |
| `6:128` | Gate B: Tkinter read-only viewer; explicit --snapshot-root. |
| `6:129` | Fixed 10 preserved Prototype 0.1 sources and historical Baseline 005 only. |
| `6:130` | Missing or malformed evidence must visibly reject. No guessed data. |
| `6:131` | 02  Visual system |
| `6:132` | Comic-inspired ooze green, ink-black, paper cream and readable accents. |
| `6:133` | Reusable deck selector / provenance status; tokenized colors and spacing. |
| `6:134` | Existing Field Guide Leonardo portrait has been reused in desktop example. |
| `6:135` | 03  Responsive intent |
| `6:136` | Desktop wide: 1440px; compact: 1100px. Nav stays fixed, viewer resizes. |
| `6:137` | Minimum-window implementation behavior requires separate Windows UX review. |
| `6:138` | 04  Implementation constraints |
| `6:139` | No changes to engine, decks, baseline, provenance or trust rules. |
| `6:140` | No EXE/installer or Gate C authority. No live games or calibration. |
| `6:141` | 05  Acceptance checklist |
| `6:142` | Readable at normal zoom; keyboard focus; scrollbar; clear reject state. |
| `6:143` | All ten fixed roster entries; Historical Baseline 005; inert text viewer. |
| `6:144` | Artwork licensed/approved for intended distribution before release. |
| `6:145` | NEXT MOVE  →  HQ accepts/revises concept before Windows implementation. |

## `8:89` DECKDAEMON — Visual Concept v0.3 / Desktop 1440

| Layer | Text |
|---|---|
| `8:92` | DECKDAEMON |
| `8:93` | MUTANTS THE GATHERING   /   HISTORICAL INSPECTION TERMINAL |
| `8:95` | GATE B  •  READ-ONLY CONCEPT |
| `8:96` | NO GAMEPLAY  /  NO DECK EDITING  /  NO NEW CALIBRATION |
| `8:99` | THE ROSTER |
| `8:100` | Preserved Prototype 0.1 • Fixed allowlist |
| `8:112` | HISTORICAL BASELINE 005 |
| `8:113` | Existing manifest • not live results |
| `13:193` | THE ROSTER |
| `14:206` | LOCAL ARCHIVE / NOT LOADED |
| `14:207` | Explicit snapshot root required |
| `8:117` | LEONARDO |
| `8:118` | FIELD GUIDE ART |
| `8:119` | Approved portrait • v0.3 |
| `8:120` | Reusable character identity |
| `8:123` | SELECTED DECK  /  01 OF 10 |
| `8:124` | LEONARDO |
| `8:125` | WHITE   •   TEAMWORK / COUNTERS / SNEAK |
| `8:126` | Preserved Prototype 0.1  •  Historical deck document only |
| `13:706` | CHARACTER DOSSIER / 01 OF 10 |
| `13:707` | HISTORICAL DECK / PROTOTYPE 0.1 |
| `8:129` | SOURCE & PROVENANCE |
| `8:130` | Relative file  decks/leonardo/PROTOTYPE_0.1.txt |
| `8:131` | Snapshot root  Explicitly chosen local directory (required on launch) |
| `8:132` | Observed SHA-256  Displayed only after a real file read; no digest fabricated for this mockup |
| `8:133` | Verification  No independent trusted digest supplied in this design preview |
| `13:711` | SOURCE & PROVENANCE |
| `8:136` | EVIDENCE   /   READ ONLY |
| `8:137` | INERT TEXT ONLY |
| `8:139` | DESIGN PREVIEW  —  NO LOCAL EVIDENCE LOADED |
| `8:140` | When launched with an explicit snapshot root, this pane renders the |
| `8:141` | selected Prototype 0.1 source as inert, scrollable UTF-8 text. |
| `8:142` | There is no editing, game execution, report generation or hidden file picker. |
| `8:143` | Missing, malformed or disallowed sources display: |
| `8:144` | REJECTED — EVIDENCE NOT VERIFIED |
| `13:715` | 01 |
| `13:716` | 02 |
| `13:717` | 03 |
| `13:718` | 04 |
| `13:719` | 05 |
| `13:720` | 06 |
| `8:145` | Example source path and labels are UI specification, not a verified loaded snapshot. |
| `13:713` | UTF-8  /  LOCAL SOURCE  /  READ ONLY |
| `13:722` | PREVIEW / NOT A VERIFIED SNAPSHOT |
| `13:712` | PROTOTYPE_0.1.txt |
| `14:209` | NO SOURCE LOADED |
| `8:147` | INSPECTION ONLY — NO GAMEPLAY |
| `8:148` | SOURCE CLASS: HISTORICAL / PROTOTYPE 0.1 |
| `8:149` | DESIGN v0.3 • 1440px WIDE |

## `8:150` DECKDAEMON — Visual Concept v0.3 / Compact Desktop

| Layer | Text |
|---|---|
| `8:152` | DECKDAEMON  /  HISTORICAL INSPECTION |
| `8:153` | COMPACT DESKTOP  •  GATE B READ ONLY  •  NO GAMEPLAY |
| `8:156` | TEN HISTORICAL DECKS |
| `8:168` | HISTORICAL BASELINE 005 |
| `13:196` | THE ROSTER / 10 |
| `8:171` | LEONARDO |
| `8:172` | Preserved Prototype 0.1 / White • Teamwork |
| `13:951` | FIELD GUIDE / v0.3 |
| `13:954` | CHARACTER DOSSIER / 01 OF 10 |
| `13:955` | WHITE / TEAMWORK |
| `8:175` | SOURCE & PROVENANCE |
| `8:176` | decks/leonardo/PROTOTYPE_0.1.txt |
| `8:177` | Explicit snapshot root • No independent digest supplied |
| `13:958` | SOURCE & PROVENANCE |
| `8:179` | EVIDENCE — READ ONLY |
| `13:961` | UTF-8 / INERT TEXT |
| `8:180` | DESIGN PREVIEW: NO LOCAL SNAPSHOT LOADED |
| `13:964` | 01 |
| `8:181` | Original source text is shown here when opened. |
| `13:965` | 02 |
| `8:182` | Invalid sources → REJECTED — EVIDENCE NOT VERIFIED |
| `13:966` | 03 |
| `8:183` | Scrollable, inert text. No gameplay or editing controls. |
| `13:967` | 04 |
| `13:968` | DESIGN PREVIEW / NO VERIFIED SNAPSHOT |
| `13:969` | READ ONLY |
| `13:960` | PROTOTYPE_0.1.txt |
| `14:212` | NO SOURCE LOADED |
| `8:184` | DESIGN v0.3 • 1100px COMPACT • READ ONLY |

## `37:191` DECKDAEMON v0.4 / Full / 1440 × 987

| Layer | Text |
|---|---|
| `37:1945` | DECKDAEMON / HISTORICAL INSPECTION |
| `37:1946` | MUTANTS THE GATHERING   /   GATE B READ ONLY |
| `37:1947` | NO GAMEPLAY / NO DECK EDITING |
| `37:1949` | THE ROSTER / 10 |
| `37:1950` | Preserved Prototype 0.1 / Fixed allowlist |
| `37:2037` | LOCAL ARCHIVE / NOT LOADED |
| `37:2038` | Explicit snapshot root required at launch |
| `37:2064` | SOURCE & PROVENANCE |
| `37:2065` | REQUESTED |
| `37:2066` | decks/leonardo/PROTOTYPE_0.1.txt |
| `37:2067` | INSPECTED |
| `37:2068` | None — no local source loaded in this design preview |
| `37:2069` | SNAPSHOT ROOT |
| `37:2070` | Explicit local directory required at launch |
| `37:2071` | No independent trusted digest supplied. No verification is implied. |
| `37:2039` | INSPECTION ONLY — NO GAMEPLAY |
| `37:2040` | HISTORICAL / PROTOTYPE 0.1 |
| `37:2041` | v0.4 REVIEW • 1440 × 987 |

## `37:864` DECKDAEMON v0.4 / Standard / 1320 × 820

| Layer | Text |
|---|---|
| `37:2096` | DECKDAEMON / HISTORICAL INSPECTION |
| `37:2097` | MUTANTS THE GATHERING   /   GATE B READ ONLY |
| `37:2098` | NO GAMEPLAY / NO DECK EDITING |
| `37:2100` | THE ROSTER / 10 |
| `37:2101` | Preserved Prototype 0.1 / Fixed allowlist |
| `37:2188` | LOCAL ARCHIVE / NOT LOADED |
| `37:2189` | Explicit snapshot root required at launch |
| `37:2215` | SOURCE & PROVENANCE |
| `37:2216` | REQUESTED |
| `37:2217` | decks/leonardo/PROTOTYPE_0.1.txt |
| `37:2218` | INSPECTED |
| `37:2219` | None — no local source loaded in this design preview |
| `37:2220` | SNAPSHOT ROOT |
| `37:2221` | Explicit local directory required at launch |
| `37:2222` | No independent trusted digest supplied. No verification is implied. |
| `37:2190` | INSPECTION ONLY — NO GAMEPLAY |
| `37:2191` | HISTORICAL / PROTOTYPE 0.1 |
| `37:2192` | v0.4 REVIEW • 1320 × 820 |

## `37:1537` DECKDAEMON v0.4 / Compact / 1100 × 720

| Layer | Text |
|---|---|
| `37:2247` | DECKDAEMON / HISTORICAL INSPECTION |
| `37:2248` | MUTANTS THE GATHERING   /   GATE B READ ONLY |
| `37:2249` | NO GAMEPLAY / NO DECK EDITING |
| `37:2251` | THE ROSTER / 10 |
| `37:2252` | Preserved Prototype 0.1 / Fixed allowlist |
| `37:2363` | SOURCE & PROVENANCE |
| `37:2364` | REQUESTED |
| `37:2365` | decks/leonardo/PROTOTYPE_0.1.txt |
| `37:2366` | INSPECTED |
| `37:2367` | None — no local source loaded in this design preview |
| `37:2368` | SNAPSHOT ROOT |
| `37:2369` | Explicit local directory required at launch |
| `37:2370` | No independent trusted digest supplied. No verification is implied. |
| `37:2338` | INSPECTION ONLY — NO GAMEPLAY |
| `37:2339` | HISTORICAL / PROTOTYPE 0.1 |
| `37:2340` | v0.4 REVIEW • 1100 × 720 |

## `37:1901` DECKDAEMON v0.4 — Reusable interface components

| Layer | Text |
|---|---|
| `37:1902` | DECKDAEMON / SHARED INTERFACE KIT |
| `37:1903` | v0.4 • Review candidate • DECKDAEMON, Sewer Board & future viewer reuse |
| `37:1907` | LEONARDO |
| `37:1908` | PROTOTYPE 0.1 / HISTORICAL |
| `37:1914` | LEONARDO |
| `37:1915` | PROTOTYPE 0.1 / HISTORICAL |
| `37:1921` | LEONARDO |
| `37:1922` | PROTOTYPE 0.1 / HISTORICAL |
| `37:1927` | HISTORICAL BASELINE 005 |
| `37:1928` | Existing manifest / not live results |
| `37:1931` | LOAD RESULT ≠ TRUST |
| `37:1932` | Loaded does not mean independently verified. |
| `37:2045` | FIELD GUIDE ART / v0.3 |
| `37:2047` | CHARACTER DOSSIER / 06 OF 10 |
| `37:2048` | LEONARDO |
| `37:2049` | Preserved Prototype 0.1 / Historical deck document only |
| `37:2915` | WHITE • TEAMWORK / COUNTERS / SNEAK |
| `37:2073` | EVIDENCE / READ ONLY |
| `37:2074` | NO SOURCE LOADED |
| `37:2076` | PROTOTYPE_0.1.txt |
| `37:2077` | UTF-8 / INERT TEXT |
| `37:2079` | DESIGN PREVIEW — NO LOCAL EVIDENCE LOADED /  / Choose a fixed Prototype 0.1 deck or Historical Baseline 005. /  / Source text is rendered as inert, scrollable UTF-8. / No editing, gameplay, report generation or hidden file picker. /  / Missing, malformed or disallowed sources are rejected. / REJECTED — EVIDENCE NOT VERIFIED / No fallback, repair or trust promotion is applied. |
| `37:2082` | DESIGN PREVIEW / NOT A VERIFIED SNAPSHOT |
| `37:2083` | READ ONLY |
| `37:2196` | FIELD GUIDE ART / v0.3 |
| `37:2198` | CHARACTER DOSSIER / 06 OF 10 |
| `37:2199` | LEONARDO |
| `37:2200` | Preserved Prototype 0.1 / Historical deck document only |
| `37:3423` | WHITE • TEAMWORK / COUNTERS / SNEAK |
| `37:2224` | EVIDENCE / READ ONLY |
| `37:2225` | NO SOURCE LOADED |
| `37:2227` | PROTOTYPE_0.1.txt |
| `37:2228` | UTF-8 / INERT TEXT |
| `37:2230` | DESIGN PREVIEW — NO LOCAL EVIDENCE LOADED /  / Choose a fixed Prototype 0.1 deck or Historical Baseline 005. /  / Source text is rendered as inert, scrollable UTF-8. / No editing, gameplay, report generation or hidden file picker. /  / Missing, malformed or disallowed sources are rejected. / REJECTED — EVIDENCE NOT VERIFIED / No fallback, repair or trust promotion is applied. |
| `37:2233` | DESIGN PREVIEW / NOT A VERIFIED SNAPSHOT |
| `37:2234` | READ ONLY |
| `37:2344` | FIELD GUIDE ART / v0.3 |
| `37:2346` | CHARACTER DOSSIER / 06 OF 10 |
| `37:2347` | LEONARDO |
| `37:2348` | Preserved Prototype 0.1 / Historical deck document only |
| `37:3931` | WHITE • TEAMWORK / COUNTERS / SNEAK |
| `37:2372` | EVIDENCE / READ ONLY |
| `37:2373` | NO SOURCE LOADED |
| `37:2375` | PROTOTYPE_0.1.txt |
| `37:2376` | UTF-8 / INERT TEXT |
| `37:2378` | DESIGN PREVIEW — NO LOCAL EVIDENCE LOADED /  / Choose a fixed Prototype 0.1 deck or Historical Baseline 005. /  / Source text is rendered as inert, scrollable UTF-8. / No editing, gameplay, report generation or hidden file picker. /  / Missing, malformed or disallowed sources are rejected. / REJECTED — EVIDENCE NOT VERIFIED / No fallback, repair or trust promotion is applied. |
| `37:2381` | DESIGN PREVIEW / NOT A VERIFIED SNAPSHOT |
| `37:2382` | READ ONLY |
| `37:2395` | STATE CONTRACT / LOAD RESULT AND TRUST ARE SEPARATE |
| `37:2397` | NOT LOADED |
| `37:2398` | No source inspected. No hash or trust claim. |
| `37:2400` | SOURCE LOADED |
| `37:2401` | Unverified local snapshot. Loaded ≠ certified. |
| `37:2403` | SOURCE REJECTED |
| `37:2404` | Inspected source: none. No fallback or trust promotion. |
| `37:2406` | VERIFIED — ONLY IF ESTABLISHED |
| `37:2407` | Never infer verification from load success or an observed hash. |
| `37:3932` | REDUCED-HEIGHT ROSTER / SCROLLED TO END |
| `37:3933` | Scaling fallback • pinned Baseline • focus remains visible |
| `37:3935` | THE ROSTER / 10 |
| `37:3936` | END POSITION / CHARACTERS 05–10 |
| `37:4023` | ↑ ↓ / Home / End reveal the focused character. Baseline is outside the roster scroll area. |

## `37:5548` DECKDAEMON v0.4 — Review & developer handoff

| Layer | Text |
|---|---|
| `37:5548` | (spec block; see specs/) |
