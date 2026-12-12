# Font inventory and licences

No font files are stored in this archive or anywhere under `docs/design-archive/figma/`. This file records which fonts the Figma designs use and where each licence can be checked. Bundling any font with the application is a separate decision (see open question 1 in [`V0_3_VS_V0_4_REVIEW.md`](V0_3_VS_V0_4_REVIEW.md)).

## DECKDAEMON designs (GUI Design HQ & Roadmap; DECKDAEMON v0.1)

| Font | Styles used | Layers | Licence | Licence reference | Checked |
|---|---|---|---|---|---|
| Inter | Bold, Regular, Semi Bold | HQ 302; v0.1 60 | SIL Open Font License 1.1 | Inter project, `LICENSE.txt`: https://github.com/rsms/inter | Project page states "Inter is licensed under the SIL Open Font License" (read 2026-12-12) |
| Roboto Mono | Regular (12/19 and 14/22, evidence reader) | HQ 3 | SIL Open Font License 1.1 for current releases | Fontsource listing: https://fontsource.org/fonts/roboto-mono/about | Listing states "licensed under the SIL Open Font License, Version 1.1" (read 2026-12-12). Older Roboto releases were published under Apache 2.0; keep the licence file that comes with whichever release is bundled |

The application on `main` uses Segoe UI and Consolas, which are Windows system fonts. They are used as installed and must not be bundled or redistributed.

## Field Guide 0.3 and The Underground Press (from the CARDCADE recovery)

The recovery found 12 families in 20 family and style combinations. The full table, with a licence reference for each family, is [`field-guide-0.3/FONTS.md`](field-guide-0.3/FONTS.md); per-area counts are in [`field-guide-0.3/design_system/fonts_used.json`](field-guide-0.3/design_system/fonts_used.json). The OFL licence files were not read during the recovery or in this review, so confirm each one before bundling.

| Font | Used in | Licence as reported | Status |
|---|---|---|---|
| **Turtles** (cover wordmark) | Field Guide | "© Neale Davidson 2011–2014, All Rights Reserved", Pixel Sagas; no licence text found | **Restricted.** Do not bundle, embed or redistribute without documented permission from the rights holder |
| Bangers | Field Guide | SIL OFL 1.1 (Google Fonts) | Licence file not read |
| Comic Neue | Field Guide | SIL OFL 1.1 (Google Fonts) | Licence file not read |
| Bebas Neue | Field Guide | SIL OFL 1.1 (Google Fonts) | Licence file not read |
| Archivo | Field Guide | SIL OFL 1.1 (Google Fonts) | Licence file not read |
| Cormorant Unicase | Field Guide | SIL OFL 1.1 (Google Fonts) | Licence file not read |
| Inter | Field Guide | SIL OFL 1.1 | Confirmed above |
| IBM Plex Mono | Underground Press only | SIL OFL 1.1 (Google Fonts) | Licence file not read |
| Libre Baskerville | Underground Press only | SIL OFL 1.1 (Google Fonts) | Licence file not read |
| Source Serif 4 | Underground Press only | SIL OFL 1.1 (Google Fonts) | Licence file not read |
| PT Serif | Underground Press only | SIL OFL 1.1 (Google Fonts) | Licence file not read |
| PT Sans Narrow | Underground Press only | SIL OFL 1.1 (Google Fonts) | Licence file not read |

The Underground Press entries are recorded for completeness only; that work stays closed.

## Rules

- Do not commit font binaries to this archive.
- Do not bundle the Turtles font without documented permission.
- If an OFL font is bundled later, ship its `OFL.txt` (or `LICENSE.txt`) next to it and keep the reserved font name rules.
