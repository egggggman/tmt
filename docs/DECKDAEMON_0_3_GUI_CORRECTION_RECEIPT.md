# DECKDAEMON v0.3 local GUI acceptance correction receipt

**Starting commit:** `c1a68a54c9adcc45e4f27a814e784a41339d2b51`
**Branch:** `review/deckdaemon-v03-gui`
**Run date:** 2026-11-28
**Host:** Windows 11 `10.0.26300-SP0`, CPython 3.12.10, Tk 8.6

## Corrections

- The provenance panel now labels the selected relative path as the **requested
  source** and displays the **inspected source** from the `InspectedEvidence`
  record returned by the existing Gate A reader. Reader provenance and the
  content view also use that returned record. On rejection, the requested path
  remains visible while the inspected source explicitly says none; the reader
  error and rejected/unverified status replace any previous content.
- The evidence `Text` widget is disabled except during application-controlled
  content replacement, when it is immediately returned to disabled state.
  Selection, vertical scrolling, copy, and navigation remain available.

The original [v0.3 Windows validation receipt](DECKDAEMON_0_3_GUI_WINDOWS_VALIDATION.md)
is preserved unchanged.

## Focused validation

Commands:

```powershell
uv run python -m pytest -q -rs tests/test_deckdaemon_gui.py tests/test_deckdaemon_presentation.py tests/test_deckdaemon_reader.py
uv run ruff check src/deckdaemon_viewer tests/test_deckdaemon_gui.py tests/test_deckdaemon_reader.py tests/test_deckdaemon_presentation.py
uv run ruff format --check src/deckdaemon_viewer tests/test_deckdaemon_gui.py tests/test_deckdaemon_reader.py tests/test_deckdaemon_presentation.py
git diff --check
```

GUI regressions verify requested versus reader-returned paths for successful
deck and Baseline reads, rejection without an inspected source, disabled Text
state after updates, blocked editing, selection, scrolling, and keyboard
navigation. Results: **31 passed, 1 skipped** (the existing symlink test; this
host does not permit symlink creation); Ruff lint, Ruff format, and
`git diff --check` **passed**. Checks are limited to the focused DECKDAEMON
suite; no workflow was run.
