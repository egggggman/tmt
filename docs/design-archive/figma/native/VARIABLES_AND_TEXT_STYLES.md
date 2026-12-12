# Design variables and text styles (native files)

Decoded from the native `.fig` copies of GUI Design HQ & Roadmap and DECKDAEMON v0.1 (HQ Review). Machine-readable copies are in each file's `*.native-layers.json` (`variables`) and, for the tokens the app uses, in [`../design_tokens.json`](../design_tokens.json).

Neither file defines named colour styles, text styles or effect styles. Colours are Figma variables; type is set per layer. The text-style tables below are the font, size and line-height combinations actually used, so they can be rebuilt as styles in any tool.

## GUI Design HQ & Roadmap

### Variables

| ID | Variable | Type | Value | Alias of | Scopes |
|---|---|---|---|---|---|
| `5:3` | `ink/deep` | color | `#0b151a` |  |  |
| `5:4` | `ink/surface` | color | `#16262d` |  |  |
| `5:5` | `ink/surface-raised` | color | `#20343b` |  |  |
| `5:6` | `paper/cream` | color | `#f4efcf` |  |  |
| `5:7` | `text/white` | color | `#f8f7ea` |  |  |
| `5:8` | `text/muted` | color | `#a9c0be` |  |  |
| `5:9` | `ooze/green` | color | `#9be543` |  |  |
| `5:10` | `warning/yellow` | color | `#f6cc54` |  |  |
| `5:11` | `danger/red` | color | `#d85c4a` |  |  |
| `5:12` | `accent/teal` | color | `#67d7bc` |  |  |
| `5:13` | `space/12` | float | 12 |  |  |
| `5:14` | `radius/12` | float | 12 |  |  |
| `5:16` | `surface/window` | color | `#0b151a` | `ink/deep` | frame fill |
| `5:17` | `surface/panel` | color | `#16262d` | `ink/surface` | frame fill, shape fill |
| `5:18` | `surface/raised` | color | `#20343b` | `ink/surface-raised` | frame fill, shape fill |
| `5:19` | `surface/paper` | color | `#f4efcf` | `paper/cream` | frame fill, shape fill |
| `5:20` | `text/primary` | color | `#f8f7ea` | `text/white` | text fill |
| `5:21` | `text/secondary` | color | `#a9c0be` | `text/muted` | text fill |
| `5:22` | `accent/ooze` | color | `#9be543` | `ooze/green` | frame fill, shape fill, text fill |
| `5:23` | `status/warning` | color | `#f6cc54` | `warning/yellow` | frame fill, shape fill, text fill |
| `5:24` | `status/rejected` | color | `#d85c4a` | `danger/red` | frame fill, shape fill, text fill |
| `5:25` | `accent/teal` | color | `#67d7bc` | `accent/teal` | frame fill, shape fill, text fill |

### Text style combinations (305 text layers)

| Family | Style | Size | Line height | Layers |
|---|---|---|---|---|
| Inter | Bold | 9 | 13 px | 1 |
| Inter | Bold | 9 | 14 px | 1 |
| Inter | Bold | 10 | 100 % | 1 |
| Inter | Bold | 10 | 15 px | 23 |
| Inter | Bold | 10 | 16 px | 1 |
| Inter | Bold | 11 | 100 % | 5 |
| Inter | Bold | 11 | 16 px | 12 |
| Inter | Bold | 11 | 17 px | 1 |
| Inter | Bold | 12 | 100 % | 9 |
| Inter | Bold | 12 | 17 px | 15 |
| Inter | Bold | 12 | 18 px | 4 |
| Inter | Bold | 13 | 100 % | 9 |
| Inter | Bold | 13 | 20 px | 2 |
| Inter | Bold | 14 | 100 % | 9 |
| Inter | Bold | 14 | 20 px | 8 |
| Inter | Bold | 14 | 21 px | 3 |
| Inter | Bold | 15 | 100 % | 2 |
| Inter | Bold | 15 | 22 px | 2 |
| Inter | Bold | 15 | 23 px | 1 |
| Inter | Bold | 16 | 100 % | 2 |
| Inter | Bold | 16 | 24 px | 2 |
| Inter | Bold | 17 | 100 % | 5 |
| Inter | Bold | 18 | 100 % | 9 |
| Inter | Bold | 18 | 26 px | 3 |
| Inter | Bold | 20 | 100 % | 2 |
| Inter | Bold | 20 | 29 px | 1 |
| Inter | Bold | 22 | 32 px | 1 |
| Inter | Bold | 22 | 33 px | 1 |
| Inter | Bold | 23 | 100 % | 2 |
| Inter | Bold | 24 | 100 % | 2 |
| Inter | Bold | 25 | 100 % | 4 |
| Inter | Bold | 26 | 100 % | 2 |
| Inter | Bold | 26 | 38 px | 2 |
| Inter | Bold | 28 | 41 px | 1 |
| Inter | Bold | 32 | 100 % | 1 |
| Inter | Bold | 32 | 52 px | 1 |
| Inter | Bold | 33 | 100 % | 2 |
| Inter | Bold | 34 | 100 % | 1 |
| Inter | Bold | 36 | 52 px | 2 |
| Inter | Bold | 52 | 75 px | 1 |
| Inter | Regular | 8 | 12 px | 1 |
| Inter | Regular | 9 | 100 % | 1 |
| Inter | Regular | 9 | 14 px | 1 |
| Inter | Regular | 10 | 100 % | 7 |
| Inter | Regular | 10 | 15 px | 4 |
| Inter | Regular | 11 | 100 % | 7 |
| Inter | Regular | 11 | 16 px | 17 |
| Inter | Regular | 11 | 17 px | 1 |
| Inter | Regular | 12 | 100 % | 15 |
| Inter | Regular | 12 | 17 px | 10 |
| Inter | Regular | 12 | 18 px | 4 |
| Inter | Regular | 12 | 20 px | 1 |
| Inter | Regular | 12 | 21 px | 1 |
| Inter | Regular | 13 | 100 % | 33 |
| Inter | Regular | 13 | 19 px | 9 |
| Inter | Regular | 13 | 20 px | 7 |
| Inter | Regular | 14 | 100 % | 10 |
| Inter | Regular | 14 | 21 px | 3 |
| Inter | Regular | 15 | 100 % | 4 |
| Inter | Regular | 15 | 23 px | 4 |
| Inter | Semi Bold | 12 | 100 % | 3 |
| Inter | Semi Bold | 16 | 100 % | 1 |
| Inter | Semi Bold | 17 | 100 % | 1 |
| Inter | Semi Bold | 18 | 100 % | 1 |
| Roboto Mono | Regular | 12 | 19 px | 1 |
| Roboto Mono | Regular | 14 | 22 px | 2 |

Letter spacing is 0 % on every text layer in this file.

## DECKDAEMON Visual Concept v0.1 (HQ Review)

### Variables

| ID | Variable | Type | Value | Alias of | Scopes |
|---|---|---|---|---|---|
| `1:3` | `ink` | color | `#101a18` |  |  |
| `1:4` | `cream` | color | `#f3ead4` |  |  |
| `1:5` | `mutant-green` | color | `#3adb79` |  |  |
| `1:6` | `forest` | color | `#183b30` |  |  |
| `1:7` | `teal` | color | `#51c7cc` |  |  |
| `1:8` | `yellow` | color | `#f7d656` |  |  |
| `1:9` | `red` | color | `#f16f6d` |  |  |
| `1:10` | `muted` | color | `#a5b3a4` |  |  |
| `1:12` | `surface/app` | color | `#101a18` | `ink` | frame fill, shape fill |
| `1:13` | `surface/panel` | color | `#183b30` | `forest` | frame fill, shape fill |
| `1:14` | `text/primary` | color | `#f3ead4` | `cream` | text fill |
| `1:15` | `accent/active` | color | `#3adb79` | `mutant-green` | frame fill, text fill |
| `1:16` | `status/unverified` | color | `#f7d656` | `yellow` | frame fill, text fill |

### Text style combinations (60 text layers)

| Family | Style | Size | Line height | Layers |
|---|---|---|---|---|
| Inter | Bold | 11 | 100 % | 11 |
| Inter | Bold | 12 | 100 % | 3 |
| Inter | Bold | 13 | 100 % | 3 |
| Inter | Bold | 14 | 100 % | 1 |
| Inter | Bold | 15 | 100 % | 3 |
| Inter | Bold | 16 | 100 % | 1 |
| Inter | Bold | 18 | 100 % | 2 |
| Inter | Bold | 19 | 100 % | 1 |
| Inter | Bold | 22 | 100 % | 1 |
| Inter | Bold | 23 | 100 % | 1 |
| Inter | Bold | 25 | 100 % | 1 |
| Inter | Bold | 28 | 100 % | 1 |
| Inter | Bold | 34 | 100 % | 1 |
| Inter | Regular | 10 | 100 % | 1 |
| Inter | Regular | 12 | 100 % | 4 |
| Inter | Regular | 13 | 100 % | 15 |
| Inter | Regular | 14 | 100 % | 2 |
| Inter | Regular | 15 | 100 % | 2 |
| Inter | Regular | 17 | 100 % | 6 |

Letter spacing is 0 % on every text layer in this file.
