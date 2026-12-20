"""Rules-faithful independent Cardcade matchup entry point."""

from __future__ import annotations

from pathlib import Path

from tmnt_design_studio.stage002 import DeckSpec, GameSpec, run_game


def run_engine_match(
    root: Path,
    deck_a: Path,
    deck_b: Path,
    deck_a_id: str,
    deck_b_id: str,
    seed: int,
) -> dict[str, object]:
    """Run one arbitrary two-deck match through the rules-faithful engine."""
    relative_a = deck_a.relative_to(root).as_posix()
    relative_b = deck_b.relative_to(root).as_posix()
    spec = GameSpec(
        game_id=f"independent-{deck_a_id}-vs-{deck_b_id}-{seed}",
        pairing_id=f"{deck_a_id}/{deck_b_id}",
        seed=seed,
        orientation=f"{deck_a_id}-first",
        seats=(DeckSpec(deck_a_id, relative_a), DeckSpec(deck_b_id, relative_b)),
    )
    snapshot = run_game(root, spec)
    snapshot["independent_matchup"] = {
        "deck_a": deck_a_id,
        "deck_b": deck_b_id,
        "seed": seed,
        "evidence_status": "diagnostic_only_not_balance_evidence",
    }
    return snapshot
