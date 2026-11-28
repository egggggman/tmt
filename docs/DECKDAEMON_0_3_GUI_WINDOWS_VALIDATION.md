# DECKDAEMON v0.3 Windows validation receipt

**Candidate base:** `3ca09fc53728047a64ead77866660f379c6cea13` (verified `origin/main`, Gate B merge)
**Run date:** 2026-11-28
**Host:** Windows 11 `10.0.26300-SP0`, CPython 3.12.10, Tk 8.6

## Selected checks

Commands were run in the isolated `review/deckdaemon-v03-gui` worktree:

```powershell
uv run python -m pytest -q -rs tests/test_deckdaemon_gui.py tests/test_deckdaemon_reader.py tests/test_deckdaemon_presentation.py
uv run ruff check src/deckdaemon_viewer tests/test_deckdaemon_gui.py tests/test_deckdaemon_reader.py tests/test_deckdaemon_presentation.py
uv run ruff format --check src/deckdaemon_viewer tests/test_deckdaemon_gui.py tests/test_deckdaemon_reader.py tests/test_deckdaemon_presentation.py
git diff --check
```

**Results:** pytest **31 passed, 1 skipped**; Ruff lint **passed**; Ruff format
**passed** (7 files already formatted); `git diff --check` **passed**. The skip
is the existing real-symlink reader case because symlink creation is not
permitted on this host.

The GUI tests instantiate native Tk windows, exercise all ten fixed selectors,
the historical Baseline 005 action, real Gate A reading of a preserved deck,
reader rejection display, keyboard edit blocking, and resizing at the compact
1100 × 720 and full 1440 × 987 design sizes. The text widget and vertical
scrollbar remain present at both sizes.

This receipt does not establish screen-reader behavior, high-DPI scaling on
other Windows configurations, or character-art redistribution rights. No
workflow was dispatched or run. GitHub's default `Test` workflow is configured
for every `push` and `pull_request`; publishing this branch or creating its PR
would start that workflow, so the candidate remains local pending direction on
that conflict.
