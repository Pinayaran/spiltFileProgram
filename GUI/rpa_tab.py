"""Tab 2: RPA form filler for the Excel shipment reports (RPA-v4.py)."""

import os
import tkinter as tk
from tkinter import ttk

from . import theme
from .config import env_default
from .rpa_adapter import RpaSettings, run_rpa
from .widgets import ProgramTab, browse_row, text_row


class RpaTab(ProgramTab):
    title = "RPA (Transport Report)"
    icon = "⚙"  # gear (automation)
    subtitle = "Fill the transport report form on the website from the Excel sheet."

    def build_settings(self, parent):
        self.input_path = tk.StringVar(value=env_default("INPUT_DIR"))
        self.evidence_dir = tk.StringVar(value=env_default("EVIDENCE_DIR"))
        self.attachment_dir = tk.StringVar(value=env_default("RPA_ATTACHMENT_DIR"))
        self.website_url = tk.StringVar(value=env_default("RPA_WEBSITE_URL"))
        self.username = tk.StringVar(value=env_default("RPA_USERNAME"))
        self.password = tk.StringVar(value=env_default("RPA_PASSWORD"))
        self.oil_depot_id = tk.StringVar(value=env_default("RPA_OIL_DEPOT_ID", "121"))
        self.excel_sheet = tk.StringVar(value=env_default("RPA_EXCEL_SHEET", "Transport"))

        self.headless = tk.BooleanVar(value=False)
        self.dry_run = tk.BooleanVar(value=False)
        self.test_one_row = tk.BooleanVar(value=False)

        browse_row(parent, 0, "Excel folder:", self.input_path)
        browse_row(parent, 1, "Excel file (optional):", self.input_path, mode="file")
        browse_row(parent, 2, "Evidence folder:", self.evidence_dir)
        browse_row(parent, 3, "Attachment folder (PDF):", self.attachment_dir)
        text_row(parent, 4, "Website URL:", self.website_url)
        text_row(parent, 5, "Username:", self.username)
        text_row(parent, 6, "Password:", self.password, show="*")

        small = ttk.Frame(parent, style="Card.TFrame")
        small.grid(row=7, column=0, columnspan=3, sticky="w", pady=(theme.SPACE["md"], 0))
        ttk.Label(small, text="Oil depot ID:", style="Field.TLabel").pack(side="left")
        ttk.Entry(small, textvariable=self.oil_depot_id, width=10).pack(
            side="left", padx=(theme.SPACE["md"], theme.SPACE["xl"])
        )
        ttk.Label(small, text="Excel sheet:", style="Field.TLabel").pack(side="left")
        ttk.Entry(small, textvariable=self.excel_sheet, width=16).pack(
            side="left", padx=theme.SPACE["md"]
        )

        # A rule between the paths above and the run switches below, so the card
        # reads as two groups rather than one long stack of controls.
        ttk.Frame(parent, style="Divider.TFrame", height=1).grid(
            row=8, column=0, columnspan=3, sticky="we", pady=theme.SPACE["lg"]
        )

        options = ttk.Frame(parent, style="Card.TFrame")
        options.grid(row=9, column=0, columnspan=3, sticky="w")
        ttk.Checkbutton(
            options, text="Dry run (fill + screenshot, do not submit)",
            variable=self.dry_run,
        ).pack(side="left")
        ttk.Checkbutton(
            options, text="Test one row", variable=self.test_one_row,
        ).pack(side="left", padx=12)
        ttk.Checkbutton(
            options, text="Headless browser", variable=self.headless,
        ).pack(side="left")

    def build_job(self):
        settings = RpaSettings(
            input_path=self.input_path.get().strip(),
            evidence_dir=self.evidence_dir.get().strip(),
            attachment_dir=self.attachment_dir.get().strip(),
            website_url=self.website_url.get().strip(),
            username=self.username.get().strip(),
            password=self.password.get(),
            oil_depot_id=self.oil_depot_id.get().strip(),
            excel_sheet=self.excel_sheet.get().strip() or "Transport",
            headless=self.headless.get(),
            dry_run=self.dry_run.get(),
            test_one_row=self.test_one_row.get(),
        )

        missing = [
            name
            for name, value in (
                ("Excel input", settings.input_path),
                ("Evidence folder", settings.evidence_dir),
                ("Website URL", settings.website_url),
                ("Username", settings.username),
                ("Password", settings.password),
            )
            if not value
        ]
        # The attachment PDFs are only uploaded on a real submit.
        if not settings.dry_run and not settings.attachment_dir:
            missing.append("Attachment folder")

        if missing:
            self.log.append(f"Please fill in: {', '.join(missing)}\n")
            return None
        if not os.path.exists(settings.input_path):
            self.log.append(f"Excel input not found: {settings.input_path}\n")
            return None

        def job(stop_event):
            run_rpa(settings, stop_event)

        return job
