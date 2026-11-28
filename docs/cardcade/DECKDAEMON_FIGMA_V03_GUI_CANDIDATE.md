# DECKDAEMON — Figma v0.3 Windows GUI candidate (draft)

**Authority:** HQ Issue #442. Design accepted as a **working prototype**, not a final visual freeze.
**Starting source:** `main` commit `3ca09fc53728047a64ead77866660f379c6cea13`.
**Figma reference:** [Full desktop, node 8:89](https://www.figma.com/design/qToGMEZKe2X74Yu6ba0eJ7?node-id=8-89) and [Compact, node 8:150](https://www.figma.com/design/qToGMEZKe2X74Yu6ba0eJ7?node-id=8-150).

## Implementation map

| Accepted Figma motif | Tkinter implementation |
| --- | --- |
| Dark ink command-terminal header | Fixed dark top bar with DECKDAEMON title and inspection-only status |
| Ten historical character selectors | Fixed `ROSTER` buttons; never discover arbitrary deck files |
| Established portraits | Embedded inert PNGs in `gui_portraits.py` from Field Guide 0.3 Figma picker |
| Highlight selected character | Dedicated dossier title/portrait and contrasting selected selector |
| Source and provenance | Displays only the accepted `InspectionSession` output; observed digest never fabricated |
| Cream source document | Disabled, non-editable text view with vertical/horizontal scrollbars |
| Historical Baseline 005 | Existing `InspectionSession.baseline()` only |
| Failure behavior | `EvidenceReadError` produces visible REJECTED status and clears stale source metadata |
| Wide/compact presentation | Resizable Tk window (1180x820 default, 900x700 minimum); Windows DPI and resize validation pending |

## Source and artwork boundaries

The source-of-truth reader remains `src/deckdaemon_viewer/reader.py`. The presentation adapter and fixed allowlist are untouched. `src/deckdaemon_viewer/gui.py` retains its existing `python -m deckdaemon_viewer.gui --snapshot-root PATH` launch interface and delegates to `gui_v03.build_window`.

Portraits are low-resolution **Figma renders of the established Field Guide 0.3 character-picker artwork** (source nodes 43:187–43:196). Embedding them is appropriate for this internal concept-validation candidate. **Do not assert that publication or commercial distribution rights have been cleared**; resolve rights/licensing and asset fidelity separately before EXE distribution.

The color/archetype visual design intentionally does **not** override historic deck data. No live simulator statistics are shown. `VERIFIED AGAINST SUPPLIED DIGEST` appears only if returned by the existing presentation layer, which is not modified here.

## Validation and release gates

**Development status:** Source candidate only. No exact-SHA Windows tests or real Tkinter screenshots have been recorded from this branch. No simulator or calibration activity was run.

On an **isolated Windows checkout at the exact candidate SHA**, run only:

```powershell
git rev-parse HEAD
git status --short
python -m pytest -q tests/test_deckdaemon_reader.py tests/test_deckdaemon_presentation.py tests/test_deckdaemon_gui_v03.py
python -m ruff check src/deckdaemon_viewer/gui.py src/deckdaemon_viewer/gui_v03.py src/deckdaemon_viewer/gui_portraits.py tests/test_deckdaemon_gui_v03.py
python -m ruff format --check src/deckdaemon_viewer/gui.py src/deckdaemon_viewer/gui_v03.py src/deckdaemon_viewer/gui_portraits.py tests/test_deckdaemon_gui_v03.py
git diff --check main...HEAD
python -m deckdaemon_viewer.gui --snapshot-root C:\\projects\\tmt-cardcade-gate-a-validation
```

Replace the example snapshot root with an explicit, existing **read-only historical test snapshot**. Opening the GUI does not certify the data. For manual smoke: check every deck selector, Historical Baseline 005, keyboard Tab/Enter and source scrollbars, resize to compact minimum, missing/malformed input rejection and recovery, and no source-file modifications. Record screenshots and exact SHA.

## Decision boundaries

- No engine, deck, baseline, archives, pilot, trigger, payment, gameplay, or calibration changes.
- No arbitrary file picker, network, subprocess, archive writes, or executable packaging.
- **No merge** until tests, Windows smoke, independent exact-SHA review, and separately recorded HQ integration authorization.
- Preserve Gate B and earlier Figma prototypes for historical comparison.

**Next move:** independently review this draft GUI candidate and run bounded owner Windows checks. Fix only evidence-backed defects; return to HQ for implementation acceptance.
