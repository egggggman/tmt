"""DECKDAEMON Gate B reader with Figma v0.3 presentation candidate.

Launch with: python -m deckdaemon_viewer.gui --snapshot-root PATH
No gameplay, archive mutation, or trust escalation occurs in this application.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from .gui_v03 import build_window


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DECKDAEMON read-only local inspection viewer")
    parser.add_argument(
        "--snapshot-root",
        type=Path,
        required=True,
        help="Explicit local snapshot root (never automatically discovered)",
    )
    args = parser.parse_args(argv)
    root = build_window(args.snapshot_root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
