"""Run one deterministic independent matchup through the rules-faithful Cardcade engine."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tmnt_design_studio.independent_engine import run_engine_match


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deck-a", type=Path, required=True)
    parser.add_argument("--deck-b", type=Path, required=True)
    parser.add_argument("--deck-a-id", required=True)
    parser.add_argument("--deck-b-id", required=True)
    parser.add_argument("--seed", type=int, default=7231)
    parser.add_argument("--output", type=Path, default=Path("cardcade/runs/engine-independent"))
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    deck_a = (root / args.deck_a).resolve() if not args.deck_a.is_absolute() else args.deck_a
    deck_b = (root / args.deck_b).resolve() if not args.deck_b.is_absolute() else args.deck_b
    snapshot = run_engine_match(root, deck_a, deck_b, args.deck_a_id, args.deck_b_id, args.seed)
    output = (root / args.output).resolve() if not args.output.is_absolute() else args.output
    output.mkdir(parents=True, exist_ok=True)
    (output / "engine-snapshot.json").write_text(
        json.dumps(snapshot, indent=2, sort_keys=True), encoding="utf-8"
    )
    print(
        f"Wrote engine diagnostic: {args.deck_a_id} vs {args.deck_b_id}; "
        f"winner={snapshot.get('winner')}; turn={snapshot.get('turn')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
