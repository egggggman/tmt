"""DECKDAEMON Gate B read-only Windows Tkinter viewer with bounded v0.4 roster.

Launch with: python -m deckdaemon_viewer.gui --snapshot-root PATH
The interface reads only the fixed Gate A evidence APIs and has no gameplay,
file browsing, process, network, archive-write, or workflow controls.
"""

from __future__ import annotations

import argparse
import tkinter as tk
from pathlib import Path
from tkinter import ttk

from .presentation import DISPLAY_ROSTER, ROSTER, InspectionSession, describe
from .reader import BASELINE_PATH, EvidenceReadError

_INK = "#0b151a"
_PANEL = "#16262d"
_RAISED = "#20343b"
_PAPER = "#f4efcf"
_PRIMARY = "#f8f7ea"
_SECONDARY = "#a9c0be"
_OOZE = "#9be543"
_TEAL = "#67d7bc"
_WARNING = "#f6cc54"
_REJECTED = "#ff765f"

_CHARACTERS = {
    "april_oneil": "APRIL O'NEIL",
    "bebop_rocksteady": "BEBOP & ROCKSTEADY",
    "casey_jones": "CASEY JONES",
    "donatello": "DONATELLO",
    "krang": "KRANG",
    "leonardo": "LEONARDO",
    "michelangelo": "MICHELANGELO",
    "raphael": "RAPHAEL",
    "shredder": "SHREDDER",
    "splinter": "SPLINTER",
}


def _asset_file(name: str) -> Path:
    return Path(__file__).resolve().parents[2] / "assets" / "deckdaemon" / "portraits" / name


def _configure_text_read_only(view: tk.Text) -> None:
    """Keep Text navigable/selectable while blocking all keyboard edits."""
    navigation = {
        "Home",
        "End",
        "Left",
        "Right",
        "Up",
        "Down",
        "Prior",
        "Next",
    }

    def guard_key(event: tk.Event[tk.Misc]) -> str | None:
        if event.state & 0x4 and event.keysym.lower() == "c":
            return None
        if event.keysym == "Tab":
            focus_target = view.tk_focusPrev if event.state & 0x1 else view.tk_focusNext
            focus_target().focus_set()
            return "break"
        if event.keysym in navigation:
            return None
        return "break"

    view.bind("<KeyPress>", guard_key)
    for sequence in ("<<Paste>>", "<<Cut>>", "<<Clear>>", "<Button-2>"):
        view.bind(sequence, lambda _event: "break")


def build_window(snapshot_root: Path) -> tk.Tk:
    """Create a visually styled read-only viewer; caller owns the Tk loop."""
    session = InspectionSession(snapshot_root)
    root = tk.Tk()
    root.title("DECKDAEMON / HISTORICAL INSPECTION - NO GAMEPLAY")
    root.configure(background=_INK)
    root.geometry("1320x820")
    root.minsize(980, 650)
    root.option_add("*Font", "{Segoe UI} 10")

    root.grid_columnconfigure(0, weight=1)
    root.grid_rowconfigure(1, weight=1)

    shell = tk.Frame(root, background=_INK, padx=20, pady=16)
    shell.grid(row=0, column=0, rowspan=3, sticky="nsew")
    shell.grid_columnconfigure(0, weight=1)
    shell.grid_rowconfigure(1, weight=1)

    masthead = tk.Frame(
        shell,
        background=_PANEL,
        padx=12,
        pady=7,
        highlightthickness=1,
        highlightbackground="#294047",
    )
    masthead.grid(row=0, column=0, sticky="ew", pady=(0, 16))
    masthead.grid_columnconfigure(0, weight=1)
    tk.Label(
        masthead,
        text="DECKDAEMON  /  HISTORICAL INSPECTION",
        anchor="w",
        background=_PANEL,
        foreground=_OOZE,
        font=("Segoe UI", 19, "bold"),
    ).grid(row=0, column=0, sticky="ew")
    tk.Label(
        masthead,
        text="GATE B READ ONLY  /  NO GAMEPLAY  /  NO DECK EDITING",
        anchor="w",
        background=_PANEL,
        foreground=_WARNING,
        font=("Segoe UI", 9, "bold"),
    ).grid(row=1, column=0, sticky="ew")
    tk.Label(
        masthead,
        text="■  ■  ■  ■",
        background=_PANEL,
        foreground=_TEAL,
        font=("Segoe UI", 12, "bold"),
    ).grid(row=0, column=1, rowspan=2, padx=12)

    workspace = tk.Frame(shell, background=_INK)
    workspace.grid(row=1, column=0, sticky="nsew")
    workspace.grid_columnconfigure(0, minsize=290, weight=0)
    workspace.grid_columnconfigure(1, weight=1)
    workspace.grid_rowconfigure(0, weight=1)

    navigator = tk.Frame(
        workspace,
        background=_PANEL,
        padx=12,
        pady=12,
        highlightthickness=1,
        highlightbackground="#294047",
    )
    navigator.grid(row=0, column=0, sticky="nsew", padx=(0, 16))
    navigator.grid_columnconfigure(0, weight=1)
    navigator.grid_rowconfigure(2, weight=1)
    tk.Label(
        navigator,
        text="THE ROSTER / 10",
        anchor="w",
        padx=10,
        pady=5,
        background=_OOZE,
        foreground=_INK,
        font=("Segoe UI", 12, "bold"),
    ).grid(row=0, column=0, sticky="ew", pady=(0, 5))
    tk.Label(
        navigator,
        text="Preserved Prototype 0.1  /  Fixed allowlist",
        anchor="w",
        background=_PANEL,
        foreground=_SECONDARY,
        font=("Segoe UI", 9),
    ).grid(row=1, column=0, sticky="ew", pady=(0, 7))

    # A bounded viewport keeps Splinter reachable when the window is short.
    # The separate baseline action below never overlaps or scrolls with the roster.
    roster_viewport = tk.Frame(navigator, background=_PANEL)
    roster_viewport.grid(row=2, column=0, sticky="nsew")
    roster_viewport.grid_rowconfigure(0, weight=1)
    roster_viewport.grid_columnconfigure(0, weight=1)
    roster_canvas = tk.Canvas(
        roster_viewport, background=_PANEL, borderwidth=0, highlightthickness=0,
        takefocus=False,
    )
    roster_canvas.grid(row=0, column=0, sticky="nsew")
    roster_scrollbar = ttk.Scrollbar(
        roster_viewport, orient="vertical", command=roster_canvas.yview,
    )
    roster_scrollbar.grid(row=0, column=1, sticky="ns")
    roster_canvas.configure(yscrollcommand=roster_scrollbar.set)
    roster_frame = tk.Frame(roster_canvas, background=_PANEL)
    roster_frame.grid_columnconfigure(0, weight=1)
    roster_window = roster_canvas.create_window((0, 0), window=roster_frame, anchor="nw")

    def resize_roster(_event: tk.Event[tk.Misc] | None = None) -> None:
        roster_canvas.itemconfigure(roster_window, width=roster_canvas.winfo_width())
        roster_canvas.configure(scrollregion=roster_canvas.bbox("all"))

    roster_frame.bind("<Configure>", resize_roster)
    roster_canvas.bind("<Configure>", resize_roster)

    def scroll_to_roster(slug: str) -> None:
        button = roster_buttons[slug]
        roster_canvas.update_idletasks()
        # Scroll just far enough to bring the keyboard-focused row fully into view.
        top = button.winfo_y()
        bottom = top + button.winfo_height()
        visible_top = roster_canvas.canvasy(0)
        visible_bottom = visible_top + roster_canvas.winfo_height()
        content_height = max(roster_frame.winfo_height(), 1)
        if top < visible_top:
            roster_canvas.yview_moveto(top / content_height)
        elif bottom > visible_bottom:
            roster_canvas.yview_moveto((bottom - roster_canvas.winfo_height()) / content_height)

    def focus_roster(slug: str) -> str:
        roster_buttons[slug].focus_set()
        scroll_to_roster(slug)
        return "break"

    def wheel_roster(event: tk.Event[tk.Misc]) -> str:
        if event.delta:
            steps = -int(event.delta / 120) or (-1 if event.delta > 0 else 1)
            roster_canvas.yview_scroll(steps, "units")
        return "break"

    detail = tk.Frame(workspace, background=_INK)
    detail.grid(row=0, column=1, sticky="nsew")
    detail.grid_columnconfigure(0, weight=1)
    detail.grid_rowconfigure(2, weight=1)

    dossier = tk.Frame(
        detail,
        background=_RAISED,
        padx=8,
        pady=8,
        highlightthickness=1,
        highlightbackground="#294047",
    )
    dossier.grid(row=0, column=0, sticky="ew", pady=(0, 12))
    dossier.grid_columnconfigure(1, weight=1)
    dossier.grid_rowconfigure(0, weight=1)
    art_panel = tk.Frame(dossier, background=_PAPER, width=196, height=204)
    art_panel.grid(row=0, column=0, sticky="nsw", padx=(0, 10))
    art_panel.grid_propagate(False)
    art_image = tk.Label(art_panel, background=_PAPER)
    art_image.pack(expand=True, pady=(4, 0))
    tk.Label(
        art_panel,
        text="FIELD GUIDE / v0.3",
        background=_PAPER,
        foreground=_INK,
        font=("Segoe UI", 8, "bold"),
    ).pack(side="bottom", anchor="w", padx=8, pady=5)

    identity = tk.Frame(dossier, background=_RAISED)
    identity.grid(row=0, column=1, sticky="nsew")
    identity.grid_columnconfigure(0, weight=1)
    tk.Label(
        identity,
        text="CHARACTER DOSSIER / 00 OF 10",
        anchor="w",
        padx=10,
        background=_OOZE,
        foreground=_INK,
        font=("Segoe UI", 9, "bold"),
    ).grid(row=0, column=0, sticky="ew", pady=(0, 12))
    character_name = tk.Label(
        identity,
        text="SELECT A PRESERVED DECK",
        anchor="w",
        background=_RAISED,
        foreground=_PRIMARY,
        font=("Segoe UI", 25, "bold"),
    )
    character_name.grid(row=1, column=0, sticky="ew", padx=10)
    document_class = tk.Label(
        identity,
        text="Preserved Prototype 0.1  /  Historical deck document only",
        anchor="w",
        background=_RAISED,
        foreground=_SECONDARY,
        font=("Segoe UI", 10),
    )
    document_class.grid(row=2, column=0, sticky="ew", padx=10, pady=(3, 10))
    trust = tk.Label(
        identity,
        text="LOCAL SNAPSHOT / NOT LOADED",
        anchor="w",
        padx=10,
        pady=6,
        background=_WARNING,
        foreground=_INK,
        font=("Segoe UI", 9, "bold"),
    )
    trust.grid(row=3, column=0, sticky="w", padx=10)
    tk.Label(
        identity,
        text="INSPECTION ONLY  /  NO GAMEPLAY",
        anchor="e",
        background=_RAISED,
        foreground=_TEAL,
        font=("Segoe UI", 8, "bold"),
    ).grid(row=3, column=1, sticky="e", padx=10)

    provenance = tk.Frame(
        detail,
        background=_PANEL,
        padx=12,
        pady=9,
        highlightthickness=1,
        highlightbackground="#294047",
    )
    provenance.grid(row=1, column=0, sticky="ew", pady=(0, 12))
    provenance.grid_columnconfigure(0, weight=1)
    tk.Label(
        provenance,
        text="SOURCE & PROVENANCE",
        anchor="w",
        padx=10,
        pady=4,
        background=_TEAL,
        foreground=_INK,
        font=("Segoe UI", 9, "bold"),
    ).grid(row=0, column=0, sticky="ew")
    requested_source = tk.Label(
        provenance,
        text="Requested source: none",
        anchor="w",
        background=_PANEL,
        foreground=_PRIMARY,
        font=("Segoe UI", 10),
    )
    requested_source.grid(row=1, column=0, sticky="ew", pady=(7, 2))
    inspected_source = tk.Label(
        provenance,
        text="Inspected source: none",
        anchor="w",
        background=_PANEL,
        foreground=_SECONDARY,
        font=("Segoe UI", 9),
    )
    inspected_source.grid(row=2, column=0, sticky="ew")
    root_label = tk.Label(
        provenance,
        text=f"Explicit snapshot root  /  {snapshot_root}",
        anchor="w",
        background=_PANEL,
        foreground=_SECONDARY,
        font=("Segoe UI", 9),
    )
    root_label.grid(row=3, column=0, sticky="ew")
    provenance_note = tk.Label(
        provenance,
        text="Observed SHA-256 and trust classification appear in the reader record below.",
        anchor="w",
        background=_PANEL,
        foreground=_WARNING,
        font=("Segoe UI", 9),
    )
    provenance_note.grid(row=4, column=0, sticky="ew", pady=(2, 0))

    evidence = tk.Frame(
        detail,
        background=_PANEL,
        padx=10,
        pady=8,
        highlightthickness=1,
        highlightbackground="#294047",
    )
    evidence.grid(row=2, column=0, sticky="nsew")
    evidence.grid_columnconfigure(0, weight=1)
    evidence.grid_rowconfigure(1, weight=1)
    evidence_header = tk.Frame(evidence, background=_RAISED, padx=10, pady=6)
    evidence_header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
    evidence_header.grid_columnconfigure(0, weight=1)
    tk.Label(
        evidence_header,
        text="EVIDENCE  /  READ ONLY",
        anchor="w",
        background=_RAISED,
        foreground=_PRIMARY,
        font=("Segoe UI", 10, "bold"),
    ).grid(row=0, column=0, sticky="ew")
    loaded_status = tk.Label(
        evidence_header,
        text="NO SOURCE LOADED",
        anchor="e",
        background=_RAISED,
        foreground=_WARNING,
        font=("Segoe UI", 8, "bold"),
    )
    loaded_status.grid(row=0, column=1, sticky="e")

    text_frame = tk.Frame(evidence, background=_PAPER)
    text_frame.grid(row=1, column=0, sticky="nsew")
    text_frame.grid_columnconfigure(0, weight=1)
    text_frame.grid_rowconfigure(0, weight=1)
    view = tk.Text(
        text_frame,
        wrap="word",
        undo=False,
        padx=12,
        pady=10,
        borderwidth=0,
        background=_PAPER,
        foreground=_INK,
        insertbackground=_INK,
        selectbackground="#c7d879",
        font=("Consolas", 10),
        takefocus=True,
        state="disabled",
    )
    scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=view.yview)
    view.configure(yscrollcommand=scrollbar.set)
    view.grid(row=0, column=0, sticky="nsew")
    scrollbar.grid(row=0, column=1, sticky="ns")
    _configure_text_read_only(view)
    view.configure(state="normal")
    view.insert(
        "1.0",
        "DESIGN PREVIEW - NO LOCAL SNAPSHOT LOADED\n\n"
        "Choose a fixed Prototype 0.1 deck or historical Baseline 005.\n\n"
        "Source text is rendered as inert, scrollable UTF-8.\n\n"
        "Missing, malformed, or disallowed sources are rejected.\n\n"
        "INSPECTION ONLY - NO GAMEPLAY",
    )
    view.edit_modified(False)
    view.configure(state="disabled")

    tk.Label(
        shell,
        text="DESIGN v0.3  /  LOCAL EVIDENCE ONLY  /  READ ONLY",
        anchor="w",
        background=_INK,
        foreground=_SECONDARY,
        font=("Segoe UI", 8),
    ).grid(row=2, column=0, sticky="ew", pady=(8, 0))

    photos: dict[str, tk.PhotoImage] = {}
    for slug in DISPLAY_ROSTER:
        try:
            source = tk.PhotoImage(file=str(_asset_file(f"{slug}.png")))
            # Existing roster files are only 68x68. Nearest-neighbor zoom(4)
            # made blocky 272x272 portraits and oversized/clipped roster rows.
            # Keep the native image in the dossier; the 34x34 icon is reduced.
            photos[f"{slug}_large"] = source
            photos[slug] = source.subsample(2, 2)
        except tk.TclError:
            continue
    try:
        leonardo_master = tk.PhotoImage(file=str(_asset_file("leonardo-field-guide.png")))
        photos["leonardo_master"] = leonardo_master.subsample(2, 2)
    except tk.TclError:
        pass

    selection: dict[str, object] = {"slug": None, "button": None}
    roster_buttons: dict[str, tk.Button] = {}

    def set_text(body: str) -> None:
        view.configure(state="normal")
        try:
            view.delete("1.0", "end")
            view.insert("1.0", body)
            view.edit_modified(False)
            view.yview_moveto(0)
        finally:
            view.configure(state="disabled")

    def show_error(error: EvidenceReadError) -> None:
        set_text(f"REJECTED - EVIDENCE NOT VERIFIED\n\n{error}")
        inspected_source.configure(text="Inspected source: none (reader rejected request)")
        trust.configure(text="REJECTED / NOT VERIFIED", background=_REJECTED)
        loaded_status.configure(text="SOURCE REJECTED", foreground=_REJECTED)
        archive_indicator.configure(text="LOCAL SOURCE / REJECTED", foreground=_REJECTED)
        provenance_note.configure(text="No fallback, repair, or trust promotion was applied.")

    def choose_deck(slug: str) -> None:
        previous = selection["button"]
        if isinstance(previous, tk.Button):
            previous.configure(
                background=_RAISED,
                foreground=_PRIMARY,
                activebackground=_RAISED,
                activeforeground=_PRIMARY,
            )
        button = roster_buttons[slug]
        button.configure(
            background=_OOZE, foreground=_INK, activebackground=_OOZE, activeforeground=_INK
        )
        selection["slug"] = slug
        selection["button"] = button
        index = DISPLAY_ROSTER.index(slug) + 1
        character_name.configure(text=_CHARACTERS[slug])
        document_class.configure(text="Preserved Prototype 0.1  /  Historical deck document only")
        identity.winfo_children()[0].configure(text=f"CHARACTER DOSSIER / {index:02d} OF 10")
        portrait = (
            photos.get("leonardo_master") if slug == "leonardo" else photos.get(f"{slug}_large")
        )
        art_image.configure(image=portrait or "")
        requested_source.configure(text=f"Requested source: decks/{slug}/PROTOTYPE_0.1.txt")
        inspected_source.configure(text="Inspected source: none (waiting for reader)")
        try:
            evidence_record = session.inspect_deck(slug)
        except EvidenceReadError as error:
            show_error(error)
            return
        label, body = describe(evidence_record)
        set_text(body)
        inspected_source.configure(text=f"Inspected source: {evidence_record.relative_path}")
        trust.configure(text=label, background=_WARNING if "UNVERIFIED" in label else _TEAL)
        loaded_status.configure(text="SOURCE LOADED", foreground=_TEAL)
        archive_indicator.configure(text="LOCAL SOURCE / LOADED — UNVERIFIED", foreground=_WARNING)
        provenance_note.configure(text=f"Reader provenance: {evidence_record.provenance}")

    for row, slug in enumerate(DISPLAY_ROSTER):
        photo = photos.get(slug)
        button = tk.Button(
            roster_frame,
            text=f"{_CHARACTERS[slug]}\nPROTOTYPE 0.1  /  HISTORICAL",
            image=photo if photo else "",
            compound="right",
            anchor="w",
            justify="left",
            padx=9,
            pady=3,
            height=36,
            relief="flat",
            bd=0,
            background=_RAISED,
            foreground=_PRIMARY,
            activebackground=_RAISED,
            activeforeground=_PRIMARY,
            disabledforeground=_PRIMARY,
            font=("Segoe UI", 9, "bold"),
            command=lambda selected=slug: choose_deck(selected),
            takefocus=True,
        )
        button.grid(row=row, column=0, sticky="ew", pady=2)
        roster_buttons[slug] = button
        button.bind(
            "<Up>", lambda _event, i=row: focus_roster(DISPLAY_ROSTER[max(i - 1, 0)])
        )
        button.bind(
            "<Down>", lambda _event, i=row: focus_roster(
                DISPLAY_ROSTER[min(i + 1, len(DISPLAY_ROSTER) - 1)]
            ),
        )
        button.bind("<Home>", lambda _event: focus_roster(DISPLAY_ROSTER[0]))
        button.bind("<End>", lambda _event: focus_roster(DISPLAY_ROSTER[-1]))
        button.bind("<FocusIn>", lambda _event, selected=slug: scroll_to_roster(selected))
        button.bind("<MouseWheel>", wheel_roster)
        button.bind("<Return>", lambda _event, selected=slug: choose_deck(selected))
        button.bind("<space>", lambda _event, selected=slug: choose_deck(selected))
    roster_canvas.bind("<MouseWheel>", wheel_roster)
    resize_roster()

    def show_baseline() -> None:
        previous = selection["button"]
        if isinstance(previous, tk.Button):
            previous.configure(
                background=_RAISED,
                foreground=_PRIMARY,
                activebackground=_RAISED,
                activeforeground=_PRIMARY,
            )
        selection["slug"] = None
        selection["button"] = None
        character_name.configure(text="HISTORICAL BASELINE 005")
        document_class.configure(text="Historical Baseline 005  /  Preserved manifest, not live results")
        identity.winfo_children()[0].configure(text="HISTORICAL MANIFEST / NOT LIVE RESULTS")
        requested_source.configure(text=f"Requested source: {BASELINE_PATH}")
        inspected_source.configure(text="Inspected source: none (waiting for reader)")
        art_image.configure(image="")
        try:
            evidence_record = session.inspect_baseline()
        except EvidenceReadError as error:
            show_error(error)
            return
        label, body = describe(evidence_record)
        set_text(body)
        inspected_source.configure(text=f"Inspected source: {evidence_record.relative_path}")
        trust.configure(text=label, background=_WARNING if "UNVERIFIED" in label else _TEAL)
        loaded_status.configure(text="HISTORICAL / NOT LIVE", foreground=_TEAL)
        archive_indicator.configure(text="LOCAL SOURCE / LOADED — UNVERIFIED", foreground=_WARNING)
        provenance_note.configure(text=f"Reader provenance: {evidence_record.provenance}")

    baseline_button = tk.Button(
        navigator,
        text="HISTORICAL BASELINE 005\nExisting manifest  /  not live results",
        anchor="w",
        justify="left",
        padx=10,
        pady=5,
        relief="flat",
        bd=0,
        background=_WARNING,
        foreground=_INK,
        activebackground=_WARNING,
        activeforeground=_INK,
        font=("Segoe UI", 9, "bold"),
        command=show_baseline,
        takefocus=True,
    )
    baseline_button.grid(row=3, column=0, sticky="ew", pady=(8, 0))
    baseline_button.bind("<Return>", lambda _event: show_baseline())
    baseline_button.bind("<space>", lambda _event: show_baseline())

    archive_state = tk.Frame(navigator, background=_INK, padx=9, pady=7)
    archive_state.grid(row=4, column=0, sticky="ew", pady=(10, 0))
    archive_indicator = tk.Label(
        archive_state,
        text="LOCAL SOURCE / NOT LOADED",
        anchor="w",
        background=_INK,
        foreground=_WARNING,
        font=("Segoe UI", 8, "bold"),
    )
    archive_indicator.pack(fill="x")
    tk.Label(
        archive_state,
        text="Explicit snapshot root supplied at launch",
        anchor="w",
        background=_INK,
        foreground=_SECONDARY,
        font=("Segoe UI", 8),
    ).pack(fill="x", pady=(4, 0))

    root._deckdaemon = {  # noqa: SLF001 - focused Windows GUI smoke/test access
        "roster": roster_buttons,
        "baseline": baseline_button,
        "text": view,
        "scrollbar": scrollbar,
        "trust": trust,
        "status": loaded_status,
        "requested_source": requested_source,
        "inspected_source": inspected_source,
        "navigator": navigator,
        "roster_canvas": roster_canvas,
        "roster_scrollbar": roster_scrollbar,
        "scroll_to_roster": scroll_to_roster,
        "detail": detail,
        "selection": selection,
        "photos": photos,
        "archive_indicator": archive_indicator,
        "document_class": document_class,
    }
    if set(DISPLAY_ROSTER) != set(ROSTER):
        root.destroy()
        raise RuntimeError("visual roster no longer matches the frozen Gate A allowlist")
    return root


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
