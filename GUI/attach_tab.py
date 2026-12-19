"""Tab 5: attachment-only RPA run for the delivery PDFs (rpa-attach-only.py).

The RPA tab files the form and attaches the PDF in one pass. This tab is the
catch-up run for deliveries that were already filed but whose PDF never went
up: it needs no Excel, only the folder of PDFs.
"""

import os
import tkinter as tk
from tkinter import ttk

from . import theme
from .attach_adapter import AttachSettings, run_attach
from .config import env_default
from .widgets import ProgramTab, browse_row, text_row


class AttachTab(ProgramTab):
    title = "RPA (Attach PDF)"
    icon = "📎"  # paperclip (attachment)
    subtitle = (
        "Upload each <delivery no>.pdf as its attachment on the website. "
        "The folder is scanned recursively; no Excel needed."
    )

    def build_settings(self, parent):
        self.attachment_dir = tk.StringVar(value=env_default("RPA_ATTACHMENT_DIR"))
        self.evidence_dir = tk.StringVar(value=env_default("EVIDENCE_DIR"))
        self.website_url = tk.StringVar(value=env_default("RPA_WEBSITE_URL"))
        self.username = tk.StringVar(value=env_default("RPA_USERNAME"))
        self.password = tk.StringVar(value=env_default("RPA_PASSWORD"))

        self.headless = tk.BooleanVar(value=False)
        self.dry_run = tk.BooleanVar(value=False)

        browse_row(parent, 0, "Attachment folder (PDF):", self.attachment_dir)
        browse_row(parent, 1, "Evidence folder:", self.evidence_dir)
        text_row(parent, 2, "Website URL:", self.website_url)
        text_row(parent, 3, "Username:", self.username)
        text_row(parent, 4, "Password:", self.password, show="*")

        # A rule between the paths above and the run switches below, so the card
        # reads as two groups rather than one long stack of controls.
        ttk.Frame(parent, style="Divider.TFrame", height=1).grid(
            row=5, column=0, columnspan=3, sticky="we", pady=theme.SPACE["lg"]
        )

        options = ttk.Frame(parent, style="Card.TFrame")
        options.grid(row=6, column=0, columnspan=3, sticky="w")
        ttk.Checkbutton(
            options, text="Dry run (select + screenshot, do not submit)",
            variable=self.dry_run,
        ).pack(side="left")
        ttk.Checkbutton(
            options, text="Headless browser", variable=self.headless,
        ).pack(side="left", padx=12)

    def build_job(self):
        settings = AttachSettings(
            attachment_dir=self.attachment_dir.get().strip(),
            evidence_dir=self.evidence_dir.get().strip(),
            website_url=self.website_url.get().strip(),
            username=self.username.get().strip(),
            password=self.password.get(),
            headless=self.headless.get(),
            dry_run=self.dry_run.get(),
        )

        missing = [
            name
            for name, value in (
                ("Attachment folder", settings.attachment_dir),
                ("Evidence folder", settings.evidence_dir),
                ("Website URL", settings.website_url),
                ("Username", settings.username),
                ("Password", settings.password),
            )
            if not value
        ]

        if missing:
            self.log.append(f"Please fill in: {', '.join(missing)}\n")
            return None
        # The PDFs are this job's only input, so even a dry run needs the folder.
        if not os.path.isdir(settings.attachment_dir):
            self.log.append(
                f"Attachment folder not found: {settings.attachment_dir}\n"
            )
            return None

        def job(stop_event):
            run_attach(settings, stop_event)

        return job
