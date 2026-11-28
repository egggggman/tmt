"""Focused native Tk tests for the v0.3 read-only presentation."""

from __future__ import annotations

import tkinter as tk
from contextlib import suppress
from pathlib import Path

import pytest

from deckdaemon_viewer import gui
from deckdaemon_viewer.presentation import DISPLAY_ROSTER, ROSTER
from deckdaemon_viewer.reader import EvidenceReadError


def _build(monkeypatch: pytest.MonkeyPatch, *, broken: bool = False) -> tk.Tk:
    class Session:
        def __init__(self, _snapshot_root):
            pass

        def deck(self, slug: str) -> tuple[str, str]:
            if broken:
                raise EvidenceReadError("evidence cannot be read")
            return "UNVERIFIED LOCAL SNAPSHOT", f"Path: decks/{slug}/PROTOTYPE_0.1.txt\n"

        def baseline(self) -> tuple[str, str]:
            if broken:
                raise EvidenceReadError("baseline cannot be read")
            return "UNVERIFIED LOCAL SNAPSHOT", "Historical Baseline 005 manifest"

    monkeypatch.setattr(gui, "InspectionSession", Session)
    try:
        root = gui.build_window(gui.Path("synthetic-explicit-snapshot"))
        root.withdraw()
        root.update_idletasks()
        return root
    except tk.TclError as error:
        pytest.skip(f"native Tk display unavailable: {error}")


def test_v03_display_order_is_exactly_the_gate_a_allowlist() -> None:
    assert len(DISPLAY_ROSTER) == 10
    assert len(set(DISPLAY_ROSTER)) == 10
    assert set(DISPLAY_ROSTER) == set(ROSTER)
    assert DISPLAY_ROSTER == (
        "april_oneil",
        "bebop_rocksteady",
        "casey_jones",
        "donatello",
        "krang",
        "leonardo",
        "michelangelo",
        "raphael",
        "shredder",
        "splinter",
    )


def test_gui_exposes_only_ten_fixed_decks_and_inspection_action(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _build(monkeypatch)
    try:
        widgets = root._deckdaemon
        assert set(widgets["roster"]) == set(DISPLAY_ROSTER)
        assert len(widgets["roster"]) == 10
        assert "HISTORICAL BASELINE 005" in widgets["baseline"].cget("text")
        assert "NO GAMEPLAY" in root.title()
    finally:
        root.destroy()


def test_deck_and_baseline_render_read_only_metadata_and_rejections(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _build(monkeypatch)
    try:
        widgets = root._deckdaemon
        widgets["roster"]["leonardo"].invoke()
        root.update_idletasks()
        assert "decks/leonardo/PROTOTYPE_0.1.txt" in widgets["source"].cget("text")
        assert "decks/leonardo/PROTOTYPE_0.1.txt" in widgets["text"].get("1.0", "end")
        assert widgets["text"].cget("wrap") == "word"

        widgets["baseline"].invoke()
        root.update_idletasks()
        assert "OBL_BASELINE_005_MANIFEST.json" in widgets["source"].cget("text")
        assert "Historical Baseline 005" in widgets["text"].get("1.0", "end")
        assert widgets["trust"].cget("text") == "UNVERIFIED LOCAL SNAPSHOT"
        assert widgets["status"].cget("text") == "HISTORICAL / NOT LIVE"

        root.destroy()
        root = _build(monkeypatch, broken=True)
        widgets = root._deckdaemon
        widgets["roster"]["casey_jones"].invoke()
        assert "REJECTED" in widgets["text"].get("1.0", "end")
        assert "REJECTED" in widgets["status"].cget("text")
    finally:
        with suppress(tk.TclError):
            root.destroy()


def test_gui_uses_real_gate_a_reader_for_fixed_deck() -> None:
    root = gui.build_window(Path(__file__).resolve().parents[1])
    root.withdraw()
    try:
        widgets = root._deckdaemon
        widgets["roster"]["leonardo"].invoke()
        body = widgets["text"].get("1.0", "end")
        assert "decks/leonardo/PROTOTYPE_0.1.txt" in body
        assert "Observed SHA-256:" in body
        assert "UNVERIFIED LOCAL SNAPSHOT" in body
        assert "NO GAMEPLAY" in root.title()
    finally:
        root.destroy()


def test_evidence_reader_blocks_keyboard_edits(monkeypatch: pytest.MonkeyPatch) -> None:
    root = _build(monkeypatch)
    try:
        view = root._deckdaemon["text"]
        before = view.get("1.0", "end")
        view.focus_force()
        view.event_generate("<KeyPress-a>")
        root.update()
        assert view.get("1.0", "end") == before
    finally:
        root.destroy()


def test_compact_and_full_desktop_layouts_resize_without_losing_panes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _build(monkeypatch)
    try:
        widgets = root._deckdaemon
        root.deiconify()
        root.geometry("1100x720")
        root.update()
        compact_width = widgets["detail"].winfo_width()
        assert widgets["navigator"].winfo_width() >= 270
        assert compact_width >= 500
        assert widgets["scrollbar"].winfo_height() > 0

        root.geometry("1440x987")
        root.update()
        assert widgets["detail"].winfo_width() > compact_width
        assert widgets["text"].winfo_height() > 250
    finally:
        root.destroy()
