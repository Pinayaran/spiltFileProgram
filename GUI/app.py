"""Main window: one tab per program."""

import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

# Pillow reads the .webp logo (tk.PhotoImage only speaks PNG/GIF). A missing
# Pillow shouldn't sink the whole toolbox, so a failed import just drops the
# logo — _load_logo() checks for None.
try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None

from . import theme
from .attach_tab import AttachTab
from .config import (
    ATTACH_LOG_FILE,
    LOGO_FILE,
    PROJECT_ROOT,
    RPA_LOG_FILE,
    load_env_file,
)
from .rpa_tab import RpaTab
from .splitter_tab import SplitterTab
from .transform_tab import TransformTab
from .verify_tab import VerifyTab


class PipelineApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Fuel DM Key In")
        # Width is set by the longest origin depot line on the Excel Transform
        # tab: 944px of text, which needs ~1280 of window before the dropdown
        # stops clipping it. Height is set by the longest form (RPA, eight rows)
        # still leaving room for a usable console beneath it. The console is
        # packed last, so shrinking past the minimum takes height from the
        # console and leaves the settings and the Run row on screen.
        self.geometry("1320x940")
        self.minsize(1000, 700)

        theme.apply_theme(self)
        self._build_header()

        notebook = ttk.Notebook(self)
        notebook.pack(
            fill="both",
            expand=True,
            padx=theme.SPACE["lg"],
            pady=(theme.SPACE["md"], theme.SPACE["lg"]),
        )

        self.tabs = [
            SplitterTab(notebook, app=self),
            VerifyTab(notebook, app=self),
            TransformTab(notebook, app=self),
            RpaTab(notebook, app=self, log_file=RPA_LOG_FILE),
            AttachTab(notebook, app=self, log_file=ATTACH_LOG_FILE),
        ]
        for tab in self.tabs:
            label = f"{tab.icon}  {tab.title}" if tab.icon else tab.title
            notebook.add(tab, text=label)

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._center()

    def _center(self):
        """Tk drops a new window near the top-left by default, which leaves a
        window this tall hanging behind the taskbar."""
        self.update_idletasks()
        width, height = self.winfo_width(), self.winfo_height()
        x = (self.winfo_screenwidth() - width) // 2
        y = max(0, (self.winfo_screenheight() - height) // 2 - 40)
        self.geometry(f"+{x}+{y}")

    def _build_header(self):
        header = ttk.Frame(self, style="Header.TFrame", padding=(theme.SPACE["xl"], theme.SPACE["lg"]))
        header.pack(fill="x")

        # IRPC logo, top-right. Packed first with side="right" so it claims the
        # right edge and the title/subtitle below fill the space left of it.
        logo = self._load_logo()
        if logo is not None:
            self._logo_image = logo  # keep a ref — a GC'd PhotoImage blanks out
            ttk.Label(header, image=logo).pack(side="right", padx=(theme.SPACE["md"], 0))

        ttk.Label(header, text="Fuel DM Key In", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Split, verify, transform and file IRPC delivery notes",
            style="Subtitle.TLabel",
        ).pack(anchor="w", pady=(2, 0))
        theme.hairline(self)

    def _load_logo(self):
        """The IRPC logo scaled to the header text height, or None if it can't
        load (Pillow missing, or the .webp not shipped alongside the app).

        Height is taken from the two stacked header lines rather than a fixed
        pixel count, so the logo tracks the fonts — and therefore the DPI —
        instead of turning tiny on a high-DPI screen.
        """
        if Image is None:
            return None
        try:
            source = Image.open(LOGO_FILE)
        except (FileNotFoundError, OSError):
            return None

        height = (
            theme.FONT["title"].metrics("linespace")
            + theme.FONT["subtitle"].metrics("linespace")
            + 2  # the 2px gap between the two labels
        )
        width = round(height * source.width / source.height)
        return ImageTk.PhotoImage(source.resize((width, height), Image.LANCZOS))

    def running_tab(self):
        """The tab currently running a job, if any."""
        for tab in self.tabs:
            if tab.runner.is_running():
                return tab
        return None

    def tab_of(self, tab_type):
        """The instance of a given tab class, so one tab can hand work to another
        (the splitter fills the Verify tab's folder with the ok folder it made)."""
        for tab in self.tabs:
            if isinstance(tab, tab_type):
                return tab
        return None

    def _on_close(self):
        busy = self.running_tab()
        if busy is not None:
            keep_open = not messagebox.askokcancel(
                "Quit",
                f"'{busy.title}' is still running. Quit anyway?",
            )
            if keep_open:
                return
        self.destroy()


def main():
    # A windowed PyInstaller build (console=False) sets sys.stdout / sys.stderr
    # to None. The log console captures each job's output itself, but the stdout
    # dispatcher in runner.py and any library still expect a real stream, so hand
    # them a throwaway one — otherwise the first flush() raises on None.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = sys.stdout

    # Before the first Tk(): once a window exists the process's DPI mode is
    # fixed, and asking afterwards does nothing.
    theme.enable_dpi_awareness()

    # splitFileProgram and the RPA script both resolve .env and other files relative
    # to the project root, so run from there no matter where the GUI is started.
    os.chdir(PROJECT_ROOT)
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

    load_env_file()
    PipelineApp().mainloop()
