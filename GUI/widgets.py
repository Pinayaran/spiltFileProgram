"""Reusable widgets: the log console and the base tab that every program shares.

Nothing here picks a colour or a font of its own — the look comes from the
named styles in theme.py, and these widgets only reference them.
"""

import re
import tkinter as tk
from tkinter import filedialog, ttk

from . import theme
from .runner import DONE, TaskRunner


class LogConsole(ttk.Frame):
    """Read-only, auto-scrolling console with syntax-coloured lines.

    tk.Text + a styled ttk.Scrollbar rather than scrolledtext.ScrolledText: the
    latter bundles a tk.Scrollbar, which no ttk style can reach.
    """

    # Line -> tag. First pattern that matches wins, so the specific ones lead.
    RULES = (
        (re.compile(r"^\s*(ERROR|Traceback|Exception|.*not found|.*must be)", re.I), "error"),
        (re.compile(r"(stopped by user|stop requested|please fill in|please select)", re.I), "warn"),
        (re.compile(r"^\s*(done!|split done!|.*success)", re.I), "success"),
        (re.compile(r"^\s*(processing|analyzing|splitting)", re.I), "heading"),
        (re.compile(r"^\s*(→|->)"), "accent"),
        (re.compile(r"^(─|═|-{5,}|=|.*Summary)", re.I), "muted"),
        (re.compile(r"^\s{2,}\S+\s*:"), "muted"),
    )

    def __init__(self, master):
        super().__init__(master, style="TFrame")

        # One flat frame in the border colour with the text inset by a pixel —
        # Tk has no border property that draws a clean hairline on a tk.Text.
        shell = tk.Frame(self, background=theme.COLOR["console_border"], bd=0)
        shell.pack(fill="both", expand=True)

        self.box = tk.Text(
            shell,
            state="disabled",
            wrap="word",
            # tk.Text asks for 24 lines by default, which is taller than some of
            # the settings forms. pack() hands out requested sizes in packing
            # order, so an oversized console would push Run/Stop off the bottom
            # of the window. Ask small and grow via expand=True instead.
            height=8,
            width=60,
            background=theme.COLOR["console_bg"],
            foreground=theme.COLOR["console_text"],
            insertbackground=theme.COLOR["console_text"],
            selectbackground=theme.COLOR["accent"],
            selectforeground=theme.COLOR["text_on_accent"],
            font=theme.FONT["mono"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=theme.SPACE["md"],
            pady=theme.SPACE["sm"],
            spacing1=1,     # a little air between lines, like line-height
            spacing3=1,
        )
        self.box.pack(side="left", fill="both", expand=True, padx=1, pady=1)

        bar = ttk.Scrollbar(
            shell,
            orient="vertical",
            command=self.box.yview,
            style="Console.Vertical.TScrollbar",
        )
        bar.pack(side="right", fill="y", padx=(0, 1), pady=1)
        self.box.configure(yscrollcommand=bar.set)

        for name, colour in theme.CONSOLE_COLOR.items():
            self.box.tag_configure(name, foreground=colour)
        self.box.tag_configure("heading", font=theme.FONT["mono"])

    def _classify(self, line):
        for pattern, tag in self.RULES:
            if pattern.search(line):
                return tag
        return "info"

    def append(self, text):
        self.box.configure(state="normal")
        # Insert line by line so each one can carry its own tag. keepends keeps
        # the newline attached, so a bare "\n" from print() still breaks the line.
        for line in text.splitlines(keepends=True):
            self.box.insert("end", line, self._classify(line))
        self.box.see("end")
        self.box.configure(state="disabled")

    def clear(self):
        self.box.configure(state="normal")
        self.box.delete("1.0", "end")
        self.box.configure(state="disabled")


class CollapsibleCard(ttk.Frame):
    """A titled card whose body folds away when the header is clicked.

    The RPA settings form is eight rows tall and leaves its console almost no
    room; folding the form away hands that height back while a job runs.

    The header is built from plain tk widgets rather than ttk ones on purpose:
    the hover tint has to repaint the strip and every label sitting on it at
    once, and `widget.configure(background=...)` does that in one line, where
    ttk would need a parallel :hover style registered per widget class.
    """

    OPEN, CLOSED = "▾", "▸"

    def __init__(self, master, title, padding):
        super().__init__(master, style="TFrame")
        self.collapsed = False

        # Same hairline trick as the console: a frame in the border colour with
        # the content inset by one pixel.
        shell = tk.Frame(self, background=theme.COLOR["border"])
        shell.pack(fill="x")
        inner = tk.Frame(shell, background=theme.COLOR["surface"])
        inner.pack(fill="x", padx=1, pady=1)

        self._header = tk.Frame(inner, background=theme.COLOR["surface"])
        self._header.pack(fill="x")
        self._chevron = tk.Label(
            self._header,
            text=self.OPEN,
            font=theme.FONT["body"],
            foreground=theme.COLOR["text_muted"],
            background=theme.COLOR["surface"],
            padx=theme.SPACE["md"],
            pady=theme.SPACE["sm"],
        )
        self._chevron.pack(side="left")
        self._title = tk.Label(
            self._header,
            text=title,
            font=theme.FONT["section"],
            foreground=theme.COLOR["text"],
            background=theme.COLOR["surface"],
        )
        self._title.pack(side="left")

        self.body = ttk.Frame(inner, style="Card.TFrame", padding=padding)
        self.body.pack(fill="x")

        for widget in (self._header, self._chevron, self._title):
            widget.configure(cursor="hand2")
            widget.bind("<Button-1>", lambda _event: self.toggle())
            widget.bind("<Enter>", lambda _event: self._tint(theme.COLOR["surface_alt"]))
            widget.bind("<Leave>", lambda _event: self._tint(theme.COLOR["surface"]))

    def _tint(self, colour):
        for widget in (self._header, self._chevron, self._title):
            widget.configure(background=colour)

    def toggle(self):
        self.collapsed = not self.collapsed
        if self.collapsed:
            self.body.pack_forget()
        else:
            self.body.pack(fill="x")
        self._chevron.configure(text=self.CLOSED if self.collapsed else self.OPEN)


def browse_row(parent, row, label, variable, mode="directory", width=58, stretch=False):
    """One line of the settings form: label + entry + Browse button.

    stretch=True makes Browse fill its grid column instead of hugging its text.
    That column (column 2) is shared with the input row's File+Folder button
    group, so a stretched Browse ends up exactly as wide as those two buttons
    plus the gap between them.
    """
    ttk.Label(parent, text=label, style="Field.TLabel").grid(
        row=row, column=0, sticky="w", pady=theme.SPACE["xs"]
    )
    ttk.Entry(parent, textvariable=variable, width=width).grid(
        row=row, column=1, sticky="we", padx=theme.SPACE["md"], pady=theme.SPACE["xs"]
    )

    def browse():
        if mode == "file":
            chosen = filedialog.askopenfilename(
                title=label, filetypes=[("Excel", "*.xlsx *.xls"), ("All", "*.*")]
            )
        elif mode == "savefile":
            # The output file usually does not exist yet, so ask for a save
            # target instead of an existing one.
            chosen = filedialog.asksaveasfilename(
                title=label,
                defaultextension=".xlsx",
                filetypes=[("Excel", "*.xlsx"), ("All", "*.*")],
            )
        else:
            chosen = filedialog.askdirectory(title=label)
        if chosen:
            variable.set(chosen)

    ttk.Button(parent, text="Browse", command=browse).grid(
        row=row, column=2, sticky="ew" if stretch else "", pady=theme.SPACE["xs"]
    )


def browse_input_row(parent, row, label, variable, file_types=None, width=58):
    """Label + entry + two buttons — pick a File or a Folder into one variable.

    The splitter reads either a single PDF or a whole folder of them, so this
    field has to take both. filedialog can't offer files and folders in one
    dialog, so the row carries a button for each; either one writes the chosen
    path to `variable`, and the path can also just be typed in.
    """
    ttk.Label(parent, text=label, style="Field.TLabel").grid(
        row=row, column=0, sticky="w", pady=theme.SPACE["xs"]
    )
    ttk.Entry(parent, textvariable=variable, width=width).grid(
        row=row, column=1, sticky="we", padx=theme.SPACE["md"], pady=theme.SPACE["xs"]
    )

    buttons = ttk.Frame(parent, style="Card.TFrame")
    buttons.grid(row=row, column=2, pady=theme.SPACE["xs"])

    def pick_file():
        chosen = filedialog.askopenfilename(
            title=label, filetypes=file_types or [("PDF", "*.pdf"), ("All", "*.*")]
        )
        if chosen:
            variable.set(chosen)

    def pick_dir():
        chosen = filedialog.askdirectory(title=label)
        if chosen:
            variable.set(chosen)

    ttk.Button(buttons, text="File", command=pick_file, width=6).pack(side="left")
    ttk.Button(buttons, text="Folder", command=pick_dir, width=7).pack(
        side="left", padx=(theme.SPACE["sm"], 0)
    )


def text_row(parent, row, label, variable, show=None, width=58):
    ttk.Label(parent, text=label, style="Field.TLabel").grid(
        row=row, column=0, sticky="w", pady=theme.SPACE["xs"]
    )
    ttk.Entry(parent, textvariable=variable, width=width, show=show).grid(
        row=row, column=1, sticky="we", padx=theme.SPACE["md"], pady=theme.SPACE["xs"]
    )


def choice_row(parent, row, label, variable, values, width=58):
    """One line of the form: label + read-only dropdown.

    Read-only rather than free-text: every accepted value is in `values`, and a
    typo in one of these would only surface much later, in the output file.
    """
    ttk.Label(parent, text=label, style="Field.TLabel").grid(
        row=row, column=0, sticky="w", pady=theme.SPACE["xs"]
    )
    box = ttk.Combobox(
        parent,
        textvariable=variable,
        values=list(values),
        width=width,
        state="readonly",
    )
    box.grid(
        row=row,
        column=1,
        columnspan=2,
        sticky="we",
        padx=theme.SPACE["md"],
        pady=theme.SPACE["xs"],
    )
    return box


class ProgramTab(ttk.Frame):
    """Base tab: settings card on top, Run/Stop + progress, log console below.

    Subclasses implement build_settings() and build_job().
    """

    title = "Program"
    icon = ""      # a glyph shown before the title in the notebook tab
    subtitle = ""

    def __init__(self, master, app, log_file=None):
        super().__init__(master, style="Card.TFrame", padding=theme.SPACE["xl"])
        self.app = app
        self.runner = TaskRunner(log_file=log_file)

        if self.subtitle:
            ttk.Label(self, text=self.subtitle, style="Subtitle.TLabel").pack(
                anchor="w", pady=(0, theme.SPACE["md"])
            )

        self.card = CollapsibleCard(self, title="Settings", padding=theme.SPACE["lg"])
        self.card.pack(fill="x")

        # Subclasses grid straight into `settings`, so it stays the name they
        # know — it is just the card's body now rather than a LabelFrame.
        self.settings = self.card.body
        self.settings.columnconfigure(1, weight=1)
        self.build_settings(self.settings)

        controls = ttk.Frame(self, style="Card.TFrame", padding=(0, theme.SPACE["lg"]))
        controls.pack(fill="x")

        self.run_btn = ttk.Button(
            controls, text="Run", command=self.start, style="Accent.TButton"
        )
        self.run_btn.pack(side="left")
        self.stop_btn = ttk.Button(
            controls,
            text="Stop",
            command=self.stop,
            state="disabled",
            style="Danger.TButton",
        )
        self.stop_btn.pack(side="left", padx=theme.SPACE["sm"])
        ttk.Button(controls, text="Clear log", command=lambda: self.log.clear()).pack(
            side="left"
        )

        # Right-aligned status pill, the way a toolbar puts state opposite the
        # actions.
        self.status = ttk.Label(controls, text="IDLE", style="PillIdle.TLabel", width=10)
        self.status.pack(side="right")

        self.progress = ttk.Progressbar(
            self, mode="indeterminate", style="Thin.Horizontal.TProgressbar"
        )
        self.progress.pack(fill="x")

        self.log = LogConsole(self)
        self.log.pack(fill="both", expand=True, pady=(theme.SPACE["lg"], 0))

        self.after(100, self._poll_log_queue)

    def _set_status(self, text, variant):
        self.status.configure(text=text, style=f"Pill{variant}.TLabel")

    # --- to be provided by each program tab ---------------------------------

    def build_settings(self, parent):
        raise NotImplementedError

    def build_job(self):
        """Return job(stop_event), or None to cancel the run (after logging why)."""
        raise NotImplementedError

    # --- run lifecycle ------------------------------------------------------

    def start(self):
        # Only guard against double-starting THIS tab. Different tabs may now run
        # at the same time: each job's print() is routed to its own log by the
        # stdout dispatcher in runner.py, so their output no longer collides.
        if self.runner.is_running():
            return

        job = self.build_job()
        if job is None:
            return

        self.run_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        self._set_status("RUNNING", "Running")
        self.progress.start(10)
        self.runner.start(job)

    def stop(self):
        if not self.runner.is_running():
            return
        self.runner.request_stop()
        self.stop_btn.configure(state="disabled")
        self._set_status("STOPPING", "Stopping")
        self.log.append("\nStop requested; finishing the current item...\n")

    def _finish(self):
        self.run_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self._set_status("IDLE", "Idle")
        self.progress.stop()

    def _poll_log_queue(self):
        while not self.runner.log_queue.empty():
            item = self.runner.log_queue.get_nowait()
            if item == DONE:
                self._finish()
            else:
                self.log.append(item)
        self.after(100, self._poll_log_queue)
