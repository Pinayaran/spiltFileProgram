"""The GUI's stylesheet.

Tkinter has no CSS, so this module stands in for one. Design tokens sit at the
top; apply_theme() binds them to *named* ttk styles. Everything else in the
package only ever names a style ("Accent.TButton") the way markup names a
class, and never hard-codes a colour — so a palette change happens here alone.

The ttk equivalents of the CSS ideas:

    .accent-button { ... }      ->  style.configure("Accent.TButton", ...)
    .accent-button:hover { }    ->  style.map("Accent.TButton", background=[("active", ...)])
    :root { --accent: ... }     ->  COLOR["accent"]

ttk's own theme engines differ per platform, and the Windows default ("vista")
draws most widgets from native bitmaps that ignore -background. "clam" is the
one built-in theme that honours the options set below, so the look is identical
on every machine.
"""

from tkinter import font as tkfont
from tkinter import ttk


# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------

COLOR = {
    "bg": "#eef1f7",           # window behind the cards
    "surface": "#ffffff",      # cards, entries, selected tab
    "surface_alt": "#f4f6fb",  # hover fill, progress trough
    "border": "#dde2ec",
    "border_hover": "#c3cad9",
    "text": "#1b2333",
    "text_muted": "#69718a",
    "text_on_accent": "#ffffff",
    "accent": "#4f46e5",
    "accent_hover": "#4338ca",
    "accent_active": "#3730a3",
    "accent_soft": "#eef0fe",   # tinted fill for pills and focus rings
    "danger": "#dc2626",
    "danger_hover": "#b91c1c",
    "danger_soft": "#fdeaea",
    "success": "#15803d",
    "success_soft": "#e8f6ed",
    "warning": "#b45309",
    "warning_soft": "#fdf3e3",
    "disabled_bg": "#e6e9f0",
    "disabled_text": "#a5abbd",
    "console_bg": "#171b24",
    "console_text": "#cfd5e3",
    "console_border": "#2a3040",
}

# The console is a dark panel, so its text needs the brighter end of each hue —
# the on-card colours above go muddy against near-black.
CONSOLE_COLOR = {
    "info": "#cfd5e3",
    "muted": "#7b849c",
    "success": "#6ee7a8",
    "error": "#ff8f8f",
    "warn": "#f3c969",
    "accent": "#9aa6ff",
    "heading": "#ffffff",
}

# Spacing scale — one number per step, used instead of ad-hoc padding.
SPACE = {"xs": 3, "sm": 6, "md": 10, "lg": 14, "xl": 20}

_UI_FAMILIES = ("Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue")
_MONO_FAMILIES = ("Cascadia Mono", "Cascadia Code", "Consolas", "JetBrains Mono")

# Filled in by apply_theme(); tkfont needs a live root before it can be asked
# which families exist, so the real objects cannot be built at import time.
FONT = {}


def enable_dpi_awareness():
    """Ask Windows to stop bitmap-stretching the window.

    Without this, Tk reports 96 DPI on a high-DPI display and Windows scales the
    finished window up, which is why unstyled Tk apps look soft. Must run before
    the first Tk() call. apply_theme() then sets Tk's scaling to the real DPI so
    point sizes still land at the size the user asked for.
    """
    try:
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        # Not Windows, or an older build without shcore: the app still runs,
        # it just renders the way it did before.
        pass


def _pick_family(candidates, fallback):
    available = {name.lower() for name in tkfont.families()}
    for name in candidates:
        if name.lower() in available:
            return name
    return fallback


def _build_fonts(root):
    ui = _pick_family(_UI_FAMILIES, fallback="TkDefaultFont")
    mono = _pick_family(_MONO_FAMILIES, fallback="TkFixedFont")

    FONT.update(
        {
            "title": tkfont.Font(root=root, family=ui, size=15, weight="bold"),
            "subtitle": tkfont.Font(root=root, family=ui, size=9),
            "section": tkfont.Font(root=root, family=ui, size=10, weight="bold"),
            "body": tkfont.Font(root=root, family=ui, size=10),
            "small": tkfont.Font(root=root, family=ui, size=9),
            "pill": tkfont.Font(root=root, family=ui, size=9, weight="bold"),
            "mono": tkfont.Font(root=root, family=mono, size=10),
        }
    )

    # Tk's own named fonts back the menus, dialogs and anything that predates
    # ttk, so point them at the same family instead of leaving them on Tk's
    # 1990s default.
    tkfont.nametofont("TkDefaultFont").configure(family=ui, size=10)
    tkfont.nametofont("TkTextFont").configure(family=ui, size=10)
    tkfont.nametofont("TkMenuFont").configure(family=ui, size=10)
    return FONT


# ---------------------------------------------------------------------------
# apply_theme
# ---------------------------------------------------------------------------

def apply_theme(root):
    """Install the stylesheet on `root`. Call once, right after Tk()."""
    root.tk.call("tk", "scaling", root.winfo_fpixels("1i") / 72.0)
    _build_fonts(root)

    style = ttk.Style(root)
    style.theme_use("clam")
    root.configure(background=COLOR["bg"])
    root.option_add("*tearOff", False)

    # The list a combobox drops down is a classic Tk Listbox living in its own
    # toplevel, so no ttk style reaches it — the option database is the only
    # way in.
    root.option_add("*TCombobox*Listbox.background", COLOR["surface"])
    root.option_add("*TCombobox*Listbox.foreground", COLOR["text"])
    root.option_add("*TCombobox*Listbox.selectBackground", COLOR["accent"])
    root.option_add("*TCombobox*Listbox.selectForeground", COLOR["text_on_accent"])
    root.option_add("*TCombobox*Listbox.borderWidth", 0)
    root.option_add("*TCombobox*Listbox.font", FONT["body"])

    _frames(style)
    _labels(style)
    _buttons(style)
    _inputs(style)
    _notebook(style)
    _progress(style)
    _scrollbar(style)
    return style


def _frames(style):
    style.configure("TFrame", background=COLOR["bg"])
    style.configure("Card.TFrame", background=COLOR["surface"])
    style.configure("Header.TFrame", background=COLOR["surface"])

    # A 1px rule. Tk has no border-bottom, so a frame one pixel tall stands in.
    style.configure("Divider.TFrame", background=COLOR["border"])


def _labels(style):
    style.configure(
        "TLabel",
        background=COLOR["surface"],
        foreground=COLOR["text"],
        font=FONT["body"],
    )
    style.configure("Title.TLabel", font=FONT["title"])
    style.configure("Subtitle.TLabel", foreground=COLOR["text_muted"], font=FONT["subtitle"])
    style.configure("Field.TLabel", foreground=COLOR["text_muted"], font=FONT["small"])
    style.configure("Error.TLabel", foreground=COLOR["danger"], font=FONT["small"])
    style.configure("Success.TLabel", foreground=COLOR["success"], font=FONT["small"])

    # Status pills. Same shape, three palettes — padding plus a tinted
    # background is as close to border-radius as Tk gets.
    for name, fg, bg in (
        ("Idle", COLOR["text_muted"], COLOR["surface_alt"]),
        ("Running", COLOR["accent"], COLOR["accent_soft"]),
        ("Stopping", COLOR["warning"], COLOR["warning_soft"]),
    ):
        style.configure(
            f"Pill{name}.TLabel",
            background=bg,
            foreground=fg,
            font=FONT["pill"],
            padding=(SPACE["md"], SPACE["xs"]),
            anchor="center",
        )


def _buttons(style):
    def button(name, bg, fg, hover, pressed, border, relief):
        # clam's Button.border only paints -bordercolor when the relief is one it
        # actually strokes: "flat" draws nothing at all. So a filled button asks
        # for "flat" and lets the background carry it, while an outline button
        # asks for "solid" and gets a real 1px edge. The relief is deliberately
        # NOT in the state map — swapping it on hover makes the button flicker.
        style.configure(
            name,
            background=bg,
            foreground=fg,
            bordercolor=border,
            lightcolor=bg,   # clam's bevel highlights; matching them to the
            darkcolor=bg,    # fill is what keeps the button flat, not beveled
            borderwidth=1,
            focusthickness=0,
            focuscolor="",
            relief=relief,
            padding=(SPACE["lg"], SPACE["xs"] + 1),
            font=FONT["body"],
            anchor="center",
        )
        style.map(
            name,
            background=[("disabled", COLOR["disabled_bg"]), ("pressed", pressed), ("active", hover)],
            foreground=[("disabled", COLOR["disabled_text"])],
            lightcolor=[("disabled", COLOR["disabled_bg"]), ("pressed", pressed), ("active", hover)],
            darkcolor=[("disabled", COLOR["disabled_bg"]), ("pressed", pressed), ("active", hover)],
            bordercolor=[("disabled", COLOR["disabled_bg"]), ("active", COLOR["border_hover"])],
        )

    # Default: quiet outline button (Browse, Clear log).
    button(
        "TButton",
        bg=COLOR["surface_alt"],
        fg=COLOR["text"],
        hover=COLOR["surface"],
        pressed=COLOR["border"],
        border=COLOR["border_hover"],
        relief="solid",
    )
    button(
        "Accent.TButton",
        bg=COLOR["accent"],
        fg=COLOR["text_on_accent"],
        hover=COLOR["accent_hover"],
        pressed=COLOR["accent_active"],
        border=COLOR["accent"],
        relief="flat",
    )
    button(
        "Danger.TButton",
        bg=COLOR["danger_soft"],
        fg=COLOR["danger"],
        hover="#fbdada",
        pressed="#f7caca",
        border="#f3c6c6",
        relief="flat",
    )
    style.configure("Accent.TButton", font=FONT["section"])
    style.configure("Danger.TButton", font=FONT["section"])


def _inputs(style):
    style.configure(
        "TEntry",
        fieldbackground=COLOR["surface"],
        background=COLOR["surface"],
        foreground=COLOR["text"],
        bordercolor=COLOR["border"],
        lightcolor=COLOR["border"],
        darkcolor=COLOR["border"],
        insertcolor=COLOR["accent"],
        selectbackground=COLOR["accent"],
        selectforeground=COLOR["text_on_accent"],
        borderwidth=1,
        relief="flat",
        padding=(SPACE["md"], SPACE["xs"] + 1),
    )
    # The focus ring: three edge colours swapped together on :focus.
    style.map(
        "TEntry",
        bordercolor=[("focus", COLOR["accent"]), ("hover", COLOR["border_hover"])],
        lightcolor=[("focus", COLOR["accent"])],
        darkcolor=[("focus", COLOR["accent"])],
        fieldbackground=[("disabled", COLOR["surface_alt"])],
        foreground=[("disabled", COLOR["disabled_text"])],
    )

    style.configure(
        "TCombobox",
        fieldbackground=COLOR["surface"],
        background=COLOR["surface"],
        foreground=COLOR["text"],
        arrowcolor=COLOR["text_muted"],
        bordercolor=COLOR["border"],
        lightcolor=COLOR["border"],
        darkcolor=COLOR["border"],
        borderwidth=1,
        relief="flat",
        arrowsize=14,
        padding=(SPACE["md"], SPACE["xs"] + 1),
    )
    style.map(
        "TCombobox",
        bordercolor=[("focus", COLOR["accent"]), ("hover", COLOR["border_hover"])],
        lightcolor=[("focus", COLOR["accent"])],
        darkcolor=[("focus", COLOR["accent"])],
        arrowcolor=[("hover", COLOR["accent"]), ("focus", COLOR["accent"])],
        # A readonly combobox keeps its text "selected", so without these it
        # renders as a blue highlight bar the moment it takes focus.
        fieldbackground=[("readonly", COLOR["surface"])],
        selectbackground=[("readonly", COLOR["surface"])],
        selectforeground=[("readonly", COLOR["text"])],
    )

    style.configure(
        "TCheckbutton",
        background=COLOR["surface"],
        foreground=COLOR["text"],
        font=FONT["body"],
        focuscolor="",
        indicatorbackground=COLOR["surface"],
        indicatorforeground=COLOR["text_on_accent"],
        indicatormargin=(0, 0, SPACE["sm"], 0),  # gap between the box and its label
        bordercolor=COLOR["border_hover"],
        padding=(0, SPACE["xs"]),
    )
    style.map(
        "TCheckbutton",
        background=[("active", COLOR["surface"])],
        indicatorbackground=[
            ("selected", COLOR["accent"]),
            ("active", COLOR["surface_alt"]),
        ],
        bordercolor=[("selected", COLOR["accent"]), ("active", COLOR["border_hover"])],
    )


def _notebook(style):
    style.configure(
        "TNotebook",
        background=COLOR["bg"],
        bordercolor=COLOR["bg"],
        borderwidth=0,
        tabmargins=(0, 0, 0, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=COLOR["bg"],
        foreground=COLOR["text_muted"],
        bordercolor=COLOR["bg"],
        lightcolor=COLOR["bg"],
        darkcolor=COLOR["bg"],
        borderwidth=0,
        padding=(SPACE["lg"], SPACE["md"] - 2),
        font=FONT["body"],
        focuscolor="",
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLOR["surface"]), ("active", COLOR["surface_alt"])],
        foreground=[("selected", COLOR["accent"]), ("active", COLOR["text"])],
        lightcolor=[("selected", COLOR["surface"])],
        # clam grows the selected tab by a few pixels, which makes the row jog
        # every time you switch. Pinning expand keeps the strip still.
        expand=[("selected", (0, 0, 0, 0))],
    )
    style.configure("TNotebook.Tab", font=FONT["body"])


def _progress(style):
    style.configure(
        "Thin.Horizontal.TProgressbar",
        background=COLOR["accent"],
        troughcolor=COLOR["surface_alt"],
        bordercolor=COLOR["surface_alt"],
        lightcolor=COLOR["accent"],
        darkcolor=COLOR["accent"],
        borderwidth=0,
        thickness=4,
    )


def _scrollbar(style):
    # The stock clam scrollbar ships with stepper arrows top and bottom. This
    # layout keeps only trough + thumb, which is what every modern app shows.
    thumb_only = [
        (
            "Vertical.Scrollbar.trough",
            {
                "sticky": "ns",
                "children": [
                    ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})
                ],
            },
        )
    ]

    for name, thumb, trough, hover, pressed in (
        ("Console", COLOR["console_border"], COLOR["console_bg"], "#404859", "#4a5366"),
        ("Light", COLOR["border_hover"], COLOR["surface"], COLOR["text_muted"], COLOR["text"]),
    ):
        full_name = f"{name}.Vertical.TScrollbar"
        style.layout(full_name, thumb_only)
        style.configure(
            full_name,
            background=thumb,
            troughcolor=trough,
            bordercolor=trough,
            lightcolor=trough,
            darkcolor=trough,
            arrowcolor=trough,
            borderwidth=0,
            relief="flat",
            width=10,
        )
        style.map(full_name, background=[("active", hover), ("pressed", pressed)])


def hairline(parent, side="top"):
    """A 1px divider — Tk's stand-in for border-bottom."""
    rule = ttk.Frame(parent, style="Divider.TFrame", height=1)
    rule.pack(side=side, fill="x")
    return rule
