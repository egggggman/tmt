# DECKDAEMON v0.3 GUI source map

This implementation candidate adapts the accepted Figma visual prototype to
the existing Gate B Tkinter application. The Figma frames are visual references;
their sample paths, digests, verification messages, and evidence text are not
runtime assertions.

## Design to code

| Figma reference | Local implementation |
| --- | --- |
| [Full desktop v0.3](https://www.figma.com/design/qToGMEZKe2X74Yu6ba0eJ7?node-id=8-89) — 1440 × 987 | `gui.py`: masthead, fixed roster, selected deck dossier, source/provenance panel, inert evidence reader |
| Full desktop fixed navigator, node `8:98` | `DISPLAY_ROSTER`, ten fixed Tk buttons and historical Baseline 005 action |
| Full desktop inspector, node `8:114` | Selected deck identity, status, source path, explicit snapshot root and reader text |
| [Compact desktop v0.3](https://www.figma.com/design/qToGMEZKe2X74Yu6ba0eJ7?node-id=8-150) — 1100 × 720 | Same grid layout contracts at the compact window size; content columns expand with window resizing |
| Character dossier and artwork slot, nodes `8:115` / `8:116` | Per-selection identity view; Leonardo uses the larger approved Field Guide art, other characters use their approved roster portraits |
| Evidence reader | `gui.py` calls `InspectionSession.inspect_deck()` or `.inspect_baseline()` to receive the Gate A `InspectedEvidence` record. It formats status and inert document text with `describe(record)`, and displays the returned `relative_path` and `provenance` in the provenance panel. |

The display order follows the design. The Gate A reader retains its existing
canonical allowlist and fixed reader calls. No visual type, color label, or
sample content is used to classify evidence.

## Local Figma assets

Assets were downloaded from the accepted v0.3 design's `8:98` navigator and
`8:116` artwork slot. Filenames correspond to the ten roster entries and are
loaded only from this repository's `assets/deckdaemon/portraits/` directory.
No temporary Figma URL is used at runtime.

| File | Figma role | SHA-256 |
| --- | --- | --- |
| `april_oneil.png` | April O'Neil roster portrait | `bfc89f208a9f6a8aa9ac478f263f5536ba5285e7058525d663dc0b0d2d070233` |
| `bebop_rocksteady.png` | Bebop & Rocksteady roster portrait | `62db13999c785251cbf7ac78ec2b9c8dc7680a41ef551793a228be1ff37f0e1c` |
| `casey_jones.png` | Casey Jones roster portrait | `a9dfc49fff6d6fc1b5e8fe95897e3b489f926399cae283461fcbff805e845a6f` |
| `donatello.png` | Donatello roster portrait | `71b29b863e20a439f76333ca4bb3bc60cdffa1f57868efb54007488bbc4e91a4` |
| `krang.png` | Krang roster portrait | `7da47408865a497c8159d8367b71e01b83097e15b7fd59002dc298d26696ea34` |
| `leonardo.png` | Leonardo roster portrait | `5c073b52a2553da3ff1c3cd01cb64dc89eeaf6d54f94638ba82bea3b7701fdc6` |
| `michelangelo.png` | Michelangelo roster portrait | `109cfcbd3d394a5de5257c1972537e21be1885b6a406f4f1ab2b6dad4a55105f` |
| `raphael.png` | Raphael roster portrait | `eb6a8118dc9df320d7bbdb8bcf65b3ca7412f3dcc833816be4872a8baa3eb836` |
| `shredder.png` | Shredder roster portrait | `837d10b2dac86febbb78507e2b56425d1ae97b009eb60d58776f47438e503242` |
| `splinter.png` | Splinter roster portrait | `3aa518187bbaaedec5c58d29c78047315b2ece681c6c522e734ced5f37af3734` |
| `leonardo-field-guide.png` | Leonardo established Field Guide artwork for the dossier slot | `47f83f6fef041a96cabdc1377951c9e112c892dce6129d82b79518301740889a` |

This records design provenance, not a license grant. HQ accepted these assets
for the internal implementation candidate. Rights and distribution permission
remain unreviewed and must be established before redistribution or packaging.

## Preserved behavior

- The only local evidence source is the explicitly supplied `--snapshot-root`.
- Deck clicks call Gate B's `read_prototype_01` path through
  `InspectionSession`; the Baseline 005 button calls `read_baseline_005`.
- Evidence text is inert, scrollable, and keyboard-readable. Keyboard editing,
  paste, and cut are blocked. Errors retain the reader's rejected state.
- Trust and observed digest text come from the reader result. The UI does not
  compute, infer, or promote trust itself.
- No gameplay, engine, generic file browser, archive write, subprocess,
  workflow, packaging, or EXE action is present.
