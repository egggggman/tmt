"""DECKDAEMON v0.3 — Figma-inspired, inspection-only Tkinter presentation.

No dynamic file discovery, network access, writes, simulator imports, or gameplay.
All source material flows through the accepted Gate A/B InspectionSession.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import font as tkfont
from tkinter import ttk

from .gui_portraits import PORTRAIT_PNG_BASE64
from .presentation import ROSTER, TITLE, InspectionSession
from .reader import EvidenceReadError

INK = "#091418"
PANEL = "#14282E"
RAISED = "#20343B"
OOZE = "#96E341"
TEAL = "#61D5BE"
PAPER = "#F4EED0"
YELLOW = "#F6D45A"
RED = "#EE5C4A"
WHITE = "#F8F7EA"
MUTED = "#A8C1C0"

# Visual names only; the reader's frozen roster remains authoritative.
DECK_NAMES = {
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


def _evidence_fields(body: str) -> tuple[str, str]:
    """Display only metadata that the approved presentation adapter actually returned."""
    lines = body.splitlines()
    path = next((s[6:] for s in lines[:8] if s.startswith("Path: ")), "")
    digest = next((s[18:] for s in lines[:8] if s.startswith("Observed SHA-256: ")), "")
    return path, digest


def _portrait(root: tk.Misc, slug: str, *, large: bool = False) -> tk.PhotoImage | None:
    """Use only embedded Field Guide PNGs; absence never affects source trust."""
    data = PORTRAIT_PNG_BASE64.get(slug)
    if not data:
        return None
    try:
        icon = tk.PhotoImage(master=root, data=data)
        return icon.zoom(3, 3) if large else icon
    except tk.TclError:
        return None


def build_window(snapshot_root: Path) -> tk.Tk:
    """Build a responsive read-only historical viewer; caller runs mainloop()."""
    session = InspectionSession(snapshot_root)
    root = tk.Tk()
    root.title(TITLE)
    root.geometry("1180x820")
    root.minsize(900, 700)
    root.configure(bg=INK)

    standard = tkfont.nametofont("TkDefaultFont").copy()
    standard.configure(family="Segoe UI", size=10)
    strong = standard.copy()
    strong.configure(weight="bold")
    heading = standard.copy()
    heading.configure(size=22, weight="bold")
    subheading = standard.copy()
    subheading.configure(size=12, weight="bold")
    mono = tkfont.Font(root=root, family="Consolas", size=10)
    images: dict[str, tk.PhotoImage] = {}
    buttons: dict[str, tk.Button] = {}
    selected: str | None = None

    def label(parent: tk.Misc, value: str, color: str = WHITE, **kwargs) -> tk.Label:
        return tk.Label(parent, text=value, bg=parent.cget("bg"), fg=color, font=standard, **kwargs)

    app = tk.Frame(root, bg=INK, padx=18, pady=14)
    app.pack(fill="both", expand=True)

    top = tk.Frame(app, bg=PANEL, padx=16, pady=11)
    top.pack(fill="x", pady=(0, 12))
    tk.Label(top, text="DECKDAEMON", font=heading, fg=OOZE, bg=PANEL).pack(side="left")
    right = tk.Frame(top, bg=PANEL)
    right.pack(side="right")
    tk.Label(
        right, text="GATE B  /  INSPECTION ONLY", font=strong, fg=YELLOW, bg=PANEL
    ).pack(anchor="e")
    tk.Label(
        right, text="NO GAMEPLAY  •  NO DECK EDITING", font=standard, fg=MUTED, bg=PANEL
    ).pack(anchor="e")

    content = tk.Frame(app, bg=INK)
    content.pack(fill="both", expand=True)
    content.grid_columnconfigure(1, weight=1)
    content.grid_rowconfigure(0, weight=1)
    sidebar = tk.Frame(content, bg=PANEL, width=274, padx=10, pady=10)
    sidebar.grid(row=0, column=0, sticky="ns", padx=(0, 12))
    sidebar.grid_propagate(False)
    tk.Label(
        sidebar, text="THE ROSTER / 10", font=subheading, fg=INK,
        bg=OOZE, padx=9, pady=5
    ).pack(fill="x")
    label(sidebar, "Preserved Prototype 0.1", MUTED).pack(anchor="w", pady=(8, 7))

    main = tk.Frame(content, bg=INK)
    main.grid(row=0, column=1, sticky="nsew")
    main.grid_columnconfigure(0, weight=1)
    main.grid_rowconfigure(2, weight=1)

    dossier = tk.Frame(main, bg=RAISED, padx=12, pady=12)
    dossier.grid(row=0, column=0, sticky="ew", pady=(0, 11))
    portrait_box = tk.Frame(dossier, bg=PAPER, padx=9, pady=9)
    portrait_box.pack(side="left", padx=(0, 14))
    portrait_view = tk.Label(
        portrait_box, text="NO IMAGE", bg=PAPER, fg=INK, font=strong, width=15, height=6
    )
    portrait_view.pack()
    title_box = tk.Frame(dossier, bg=RAISED)
    title_box.pack(side="left", fill="both", expand=True)
    tk.Label(
        title_box, text="CHARACTER DOSSIER / HISTORICAL",
        bg=RAISED, fg=OOZE, font=strong
    ).pack(anchor="w")
    title_var = tk.StringVar(value="CHOOSE YOUR FIGHTER")
    tk.Label(
        title_box, textvariable=title_var, bg=RAISED, fg=WHITE, font=heading, anchor="w"
    ).pack(anchor="w", pady=(7, 3))
    label(
        title_box, "Preserved Prototype 0.1 • Not current legality certification",
        MUTED, wraplength=490, justify="left"
    ).pack(anchor="w")
    trust_var = tk.StringVar(value="NO SOURCE LOADED")
    trust_badge = tk.Label(
        title_box, textvariable=trust_var, bg=YELLOW, fg=INK,
        font=strong, padx=12, pady=6
    )
    trust_badge.pack(anchor="w", pady=(12, 0))

    provenance = tk.Frame(main, bg=PANEL, padx=13, pady=10)
    provenance.grid(row=1, column=0, sticky="ew", pady=(0, 11))
    tk.Label(
        provenance, text="SOURCE & PROVENANCE", bg=TEAL,
        fg=INK, font=strong, padx=8, pady=4
    ).pack(anchor="w")
    path_var = tk.StringVar(value="Choose a preserved deck or Historical Baseline 005.")
    label(provenance, "", WHITE, textvariable=path_var, anchor="w").pack(fill="x", pady=(8, 2))
    digest_var = tk.StringVar(value="Observed SHA-256: not available")
    label(provenance, "", MUTED, textvariable=digest_var, anchor="w").pack(fill="x")
    label(provenance, f"Snapshot root: {snapshot_root}", MUTED, anchor="w").pack(fill="x")

    document = tk.Frame(main, bg=PANEL, padx=10, pady=9)
    document.grid(row=2, column=0, sticky="nsew")
    tk.Label(
        document, text="EVIDENCE  /  READ ONLY",
        bg=PANEL, fg=WHITE, font=subheading
    ).pack(anchor="w")
    tk.Label(
        document, text="UTF-8  /  LOCAL SOURCE  /  INERT TEXT",
        bg=PANEL, fg=TEAL, font=standard
    ).pack(anchor="w", pady=(3, 6))
    text_container = tk.Frame(document, bg=PAPER)
    text_container.pack(fill="both", expand=True)
    text_container.grid_columnconfigure(0, weight=1)
    text_container.grid_rowconfigure(0, weight=1)
    view = tk.Text(
        text_container, wrap="none", state="disabled", background=PAPER,
        foreground=INK, insertbackground=INK, font=mono, relief="flat", padx=12, pady=12,
        takefocus=True, exportselection=False,
    )
    view.grid(row=0, column=0, sticky="nsew")
    vertical = ttk.Scrollbar(text_container, command=view.yview, orient="vertical")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal = ttk.Scrollbar(text_container, command=view.xview, orient="horizontal")
    horizontal.grid(row=1, column=0, sticky="ew")
    view.configure(xscrollcommand=horizontal.set, yscrollcommand=vertical.set)

    foot = tk.Frame(app, bg=RAISED, padx=12, pady=7)
    foot.pack(fill="x", pady=(12, 0))
    tk.Label(
        foot, text="INSPECTION ONLY — NO GAMEPLAY",
        fg=YELLOW, bg=RAISED, font=strong
    ).pack(side="left")
    status_var = tk.StringVar(value="Ready — select a preserved deck or Historical Baseline 005.")
    tk.Label(foot, textvariable=status_var, fg=MUTED, bg=RAISED, font=standard).pack(side="right")

    def set_text(body: str) -> None:
        view.configure(state="normal")
        view.delete("1.0", "end")
        view.insert("1.0", body)
        view.configure(state="disabled")
        view.yview_moveto(0)

    def select_visual(slug: str | None) -> None:
        nonlocal selected
        selected = slug
        for key, control in buttons.items():
            control.configure(bg=OOZE if key == slug else RAISED, fg=INK if key == slug else WHITE)
        title_var.set(DECK_NAMES[slug] if slug else "HISTORICAL BASELINE 005")
        img = images.get(f"{slug}:large") if slug else None
        if slug and img is None:
            img = _portrait(root, slug, large=True)
            if img is not None:
                images[f"{slug}:large"] = img
        if img is not None:
            portrait_view.configure(image=img, text="", width=120, height=120)
        else:
            portrait_view.configure(image="", text="HISTORICAL\nRECORD", fg=INK, font=strong)

    def load_result(action: str) -> None:
        try:
            result = session.baseline() if action == "baseline" else session.deck(action)
        except EvidenceReadError as exc:
            trust_var.set("REJECTED — EVIDENCE NOT VERIFIED")
            trust_badge.configure(bg=RED, fg=WHITE)
            path_var.set("REJECTED / NOT AVAILABLE")
            digest_var.set("Observed SHA-256: not available")
            set_text(f"REJECTED / NOT AVAILABLE\n{exc}")
            status_var.set("Rejected source — see evidence panel")
            return
        status, body = result
        trust_var.set(status)
        trust_badge.configure(
            bg=TEAL if status == "VERIFIED AGAINST SUPPLIED DIGEST" else YELLOW,
            fg=INK,
        )
        path, digest = _evidence_fields(body)
        path_var.set(path or "Source path unavailable")
        digest_var.set("Observed SHA-256: " + (digest or "not available"))
        set_text(body)
        status_var.set(status)

    for slug in ROSTER:
        entry = tk.Frame(sidebar, bg=RAISED, height=37)
        entry.pack(fill="x", pady=1)
        entry.pack_propagate(False)
        icon = _portrait(root, slug)
        if icon is not None:
            images[f"{slug}:small"] = icon
        button = tk.Button(
            entry, text=DECK_NAMES[slug], image=icon or "", compound="right", anchor="w",
            bg=RAISED, fg=WHITE, activebackground=OOZE, activeforeground=INK,
            borderwidth=0, relief="flat", highlightthickness=1,
            highlightbackground=PANEL, font=strong, takefocus=True,
            padx=8, command=lambda s=slug: (select_visual(s), load_result(s)),
        )
        button.pack(fill="both", expand=True)
        button.bind("<Return>", lambda _e, s=slug: (select_visual(s), load_result(s)))
        buttons[slug] = button

    baseline = tk.Button(
        sidebar, text="HISTORICAL BASELINE 005", bg=YELLOW, fg=INK,
        activebackground=OOZE, activeforeground=INK, borderwidth=0,
        font=strong, padx=8, pady=9, takefocus=True,
        command=lambda: (select_visual(None), load_result("baseline")),
    )
    baseline.pack(fill="x", pady=(10, 0))
    baseline.bind("<Return>", lambda _e: (select_visual(None), load_result("baseline")))

    # Preserve photos for the lifetime of the Tk window.
    root._deckdaemon_images = images  # type: ignore[attr-defined]
    next(iter(buttons.values())).focus_set()
    return root
