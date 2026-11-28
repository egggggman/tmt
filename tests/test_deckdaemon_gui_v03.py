"""Focused DECKDAEMON v0.3 presentation/asset tests; no display or gameplay."""

from __future__ import annotations

import base64

import pytest

from deckdaemon_viewer.gui_portraits import PORTRAIT_PNG_BASE64
from deckdaemon_viewer.presentation import ROSTER
from deckdaemon_viewer.reader import DECK_SLUGS


def _gui():
    pytest.importorskip("tkinter")
    from deckdaemon_viewer import gui_v03

    return gui_v03


def test_visual_roster_stays_within_gate_a_fixed_allowlist() -> None:
    assert set(_gui().DECK_NAMES) == set(ROSTER) == DECK_SLUGS
    assert len(_gui().DECK_NAMES) == 10


def test_all_embedded_character_portraits_are_inert_pngs() -> None:
    assert set(PORTRAIT_PNG_BASE64) == DECK_SLUGS
    for slug, encoded in PORTRAIT_PNG_BASE64.items():
        png = base64.b64decode(encoded, validate=True)
        assert png.startswith(b"\x89PNG\r\n\x1a\n"), slug


def test_metadata_only_displays_observed_reader_output() -> None:
    body = (
        "Preserved Prototype 0.1\n"
        "Path: decks/leonardo/PROTOTYPE_0.1.txt\n"
        "Provenance: unverified local snapshot\n"
        "Observed SHA-256: " + "a" * 64 + "\n"
        "Trust: UNVERIFIED LOCAL SNAPSHOT\n\n"
        "4 Real Card\n"
    )
    assert _gui()._evidence_fields(body) == (
        "decks/leonardo/PROTOTYPE_0.1.txt",
        "a" * 64,
    )


def test_no_missing_source_metadata_is_invented() -> None:
    assert _gui()._evidence_fields("REJECTED / NOT AVAILABLE\nmissing") == ("", "")
    assert _gui()._evidence_fields("nothing here") == ("", "")
