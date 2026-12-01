"""Focused native Tk tests for the v0.3 read-only presentation."""

from __future__ import annotations

import tkinter as tk
from contextlib import suppress
from pathlib import Path

import pytest

from deckdaemon_viewer import gui
from deckdaemon_viewer.presentation import BASELINE_PATH, DISPLAY_ROSTER, ROSTER
from deckdaemon_viewer.reader import EvidenceReadError, InspectedEvidence


def _reader_record(relative_path: str) -> InspectedEvidence:
    return InspectedEvidence(
        relative_path=relative_path,
        content="Reader-returned source contents\n",
        observed_sha256="a" * 64,
        verified=False,
        provenance="unverified local snapshot",
        classification="Preserved Prototype 0.1",
    )


def _build(monkeypatch: pytest.MonkeyPatch, *, broken: bool = False) -> tk.Tk:
    class Session:
        def __init__(self, _snapshot_root):
            pass

        def inspect_deck(self, slug: str) -> InspectedEvidence:
            if broken:
                raise EvidenceReadError("evidence cannot be read")
            return _reader_record(f"reader-returned/{slug}/PROTOTYPE_0.1.txt")

        def inspect_baseline(self) -> InspectedEvidence:
            if broken:
                raise EvidenceReadError("baseline cannot be read")
            return _reader_record("reader-returned/OBL_BASELINE_005_MANIFEST.json")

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
        assert widgets["requested_source"].cget("text") == (
            "Requested source: decks/leonardo/PROTOTYPE_0.1.txt"
        )
        assert "reader-returned/leonardo/PROTOTYPE_0.1.txt" in widgets["inspected_source"].cget(
            "text"
        )
        assert "reader-returned/leonardo/PROTOTYPE_0.1.txt" in widgets["text"].get("1.0", "end")
        assert widgets["text"].cget("wrap") == "word"
        assert widgets["text"].cget("state") == "disabled"

        widgets["baseline"].invoke()
        root.update_idletasks()
        assert f"Requested source: {BASELINE_PATH}" == widgets["requested_source"].cget("text")
        assert "reader-returned/OBL_BASELINE_005_MANIFEST.json" in widgets["inspected_source"].cget(
            "text"
        )
        assert "reader-returned/OBL_BASELINE_005_MANIFEST.json" in widgets["text"].get("1.0", "end")
        assert widgets["text"].cget("state") == "disabled"
        assert widgets["trust"].cget("text") == "UNVERIFIED LOCAL SNAPSHOT"
        assert widgets["status"].cget("text") == "HISTORICAL / NOT LIVE"

        root.destroy()
        root = _build(monkeypatch, broken=True)
        widgets = root._deckdaemon
        widgets["roster"]["casey_jones"].invoke()
        assert "REJECTED" in widgets["text"].get("1.0", "end")
        assert "REJECTED" in widgets["status"].cget("text")
        assert widgets["text"].cget("state") == "disabled"
        assert widgets["requested_source"].cget("text") == (
            "Requested source: decks/casey_jones/PROTOTYPE_0.1.txt"
        )
        assert widgets["inspected_source"].cget("text") == (
            "Inspected source: none (reader rejected request)"
        )
        assert "SOURCE LOADED" not in widgets["status"].cget("text")
        assert widgets["trust"].cget("text") == "REJECTED / NOT VERIFIED"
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
        assert widgets["inspected_source"].cget("text") == (
            "Inspected source: decks/leonardo/PROTOTYPE_0.1.txt"
        )
        assert widgets["requested_source"].cget("text") == (
            "Requested source: decks/leonardo/PROTOTYPE_0.1.txt"
        )
        assert "Observed SHA-256:" in body
        assert "UNVERIFIED LOCAL SNAPSHOT" in body
        assert "NO GAMEPLAY" in root.title()
    finally:
        root.destroy()


def test_evidence_reader_blocks_keyboard_edits(monkeypatch: pytest.MonkeyPatch) -> None:
    root = _build(monkeypatch)
    try:
        view = root._deckdaemon["text"]
        root.deiconify()
        root.update()
        assert view.cget("state") == "disabled"
        view.configure(state="normal")
        view.delete("1.0", "end")
        view.insert("1.0", "\n".join(f"reader line {line}" for line in range(100)))
        view.configure(state="disabled")
        root.update()
        view.tag_add("sel", "1.0", "1.5")
        assert view.tag_ranges("sel")
        view.yview_moveto(1.0)
        assert view.yview()[0] > 0
        view.yview_moveto(0.0)
        view.mark_set("insert", "1.0")
        before = view.get("1.0", "end")
        view.focus_force()
        view.event_generate("<KeyPress-a>")
        view.event_generate("<KeyPress-Down>")
        root.update()
        assert view.get("1.0", "end") == before
        assert view.index("insert") != "1.0"
        assert view.cget("state") == "disabled"
    finally:
        root.destroy()


def test_v04_uses_native_roster_art_and_truthful_loaded_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _build(monkeypatch)
    try:
        widgets = root._deckdaemon
        photos = widgets["photos"]
        for slug in DISPLAY_ROSTER:
            assert slug in photos
            assert f"{slug}_large" in photos
            assert photos[slug].width() == 34
            assert photos[slug].height() == 34
            assert photos[f"{slug}_large"].width() == 176
            assert photos[f"{slug}_large"].height() == 176

        assert widgets["archive_indicator"].cget("text") == "LOCAL SOURCE / NOT LOADED"
        widgets["roster"]["casey_jones"].invoke()
        assert "LOADED" in widgets["archive_indicator"].cget("text")
        assert "UNVERIFIED" in widgets["archive_indicator"].cget("text")
        assert "Prototype 0.1" in widgets["document_class"].cget("text")

        widgets["baseline"].invoke()
        assert widgets["document_class"].cget("text").startswith("Historical Baseline 005")
        assert "NOT LIVE" in widgets["status"].cget("text")
    finally:
        root.destroy()


def test_v04_missing_leonardo_dossier_does_not_block_evidence(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asset_file = gui._asset_file

    def missing_dossier(name: str) -> Path:
        if name == "gui_v04/leonardo_dossier.png":
            return asset_file("gui_v04/nonexistent-leonardo-test.png")
        return asset_file(name)

    monkeypatch.setattr(gui, "_asset_file", missing_dossier)
    root = _build(monkeypatch)
    try:
        widgets = root._deckdaemon
        assert "leonardo_large" not in widgets["photos"]
        widgets["roster"]["leonardo"].invoke()
        assert widgets["selection"]["slug"] == "leonardo"
        assert widgets["status"].cget("text") == "SOURCE LOADED"
        assert "reader-returned/leonardo/PROTOTYPE_0.1.txt" in widgets["text"].get("1.0", "end")
    finally:
        root.destroy()


def test_v04_roster_stays_bounded_and_splinter_can_scroll_into_view(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _build(monkeypatch)
    try:
        widgets = root._deckdaemon
        root.deiconify()
        root.geometry("1100x720")
        root.update()

        canvas = widgets["roster_canvas"]
        baseline = widgets["baseline"]
        splinter = widgets["roster"]["splinter"]
        assert canvas.winfo_height() > 0
        assert canvas.winfo_height() < splinter.winfo_y() + splinter.winfo_height()
        # The footer is separate from the bounded scrolling roster.
        assert baseline.master is widgets["navigator"]
        widgets["scroll_to_roster"]("splinter")
        root.update()
        top = canvas.canvasy(0)
        assert splinter.winfo_y() >= top
        assert splinter.winfo_y() + splinter.winfo_height() <= top + canvas.winfo_height() + 2
        assert baseline.winfo_y() >= canvas.winfo_y() + canvas.winfo_height()
        splinter.invoke()
        assert widgets["selection"]["slug"] == "splinter"

        widgets["scroll_to_roster"](DISPLAY_ROSTER[0])
        root.update()
        assert canvas.canvasy(0) <= 2
        root.geometry("1440x987")
        root.update()
        assert canvas.winfo_height() > 0
        assert baseline.winfo_ismapped()
    finally:
        root.destroy()


def test_v04_roster_keyboard_focus_scrolls_without_selecting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = _build(monkeypatch)
    try:
        widgets = root._deckdaemon
        root.deiconify()
        root.geometry("1100x720")
        root.update()
        leonardo = widgets["roster"]["leonardo"]
        leonardo.focus_force()
        root.update()
        before = widgets["selection"]["slug"]
        leonardo.event_generate("<End>")
        root.update()
        assert root.focus_get() == widgets["roster"]["splinter"]
        assert widgets["selection"]["slug"] == before

        widgets["roster"]["splinter"].event_generate("<Home>")
        root.update()
        assert root.focus_get() == widgets["roster"][DISPLAY_ROSTER[0]]
        assert widgets["selection"]["slug"] == before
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
