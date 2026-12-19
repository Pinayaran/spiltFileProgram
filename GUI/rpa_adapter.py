"""Adapter around RPA-v4.py.

The script keeps its config in module-level globals that it reads from .env at
import time. The GUI collects the same values in a form, so here we load the
script by path (its name has dashes and cannot be imported normally) and write
the settings straight onto its globals before calling its functions.
"""

import importlib.util
import sys
from dataclasses import dataclass
from pathlib import Path

from .config import RPA_SCRIPT

MODULE_NAME = "rpa_v4"


@dataclass
class RpaSettings:
    input_path: str          # Excel file or a folder of Excel files
    evidence_dir: str        # screenshots are written here
    attachment_dir: str      # <delivery no>.pdf files live here
    website_url: str
    username: str
    password: str
    oil_depot_id: str = "121"
    excel_sheet: str = "Transport"
    headless: bool = False
    dry_run: bool = False
    test_one_row: bool = False


def load_rpa_module():
    """Load a fresh copy of the script each run so settings never leak between runs."""
    spec = importlib.util.spec_from_file_location(MODULE_NAME, RPA_SCRIPT)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load RPA script: {RPA_SCRIPT}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


def apply_settings(rpa, settings):
    # The *_VALUE globals are what require_config() checks for emptiness;
    # the resolved Path globals are what the rest of the script actually uses.
    rpa.INPUT_DIR_VALUE = settings.input_path
    rpa.EVIDENCE_DIR_VALUE = settings.evidence_dir
    rpa.ATTACHMENT_DIR_VALUE = settings.attachment_dir
    rpa.INPUT_DIR = rpa.resolve_local_path(settings.input_path)
    rpa.EVIDENCE_DIR = rpa.resolve_local_path(settings.evidence_dir)
    rpa.ATTACHMENT_DIR = rpa.resolve_local_path(settings.attachment_dir)

    rpa.WEBSITE_URL = settings.website_url
    rpa.USERNAME = settings.username
    rpa.PASSWORD = settings.password
    rpa.OIL_DEPOT_ID = settings.oil_depot_id
    rpa.EXCEL_SHEET_NAME = settings.excel_sheet

    rpa.HEADLESS = settings.headless
    rpa.DRY_RUN = settings.dry_run
    rpa.TEST_ONE_ROW = settings.test_one_row


def install_stop_check(rpa, stop_event):
    """Make Stop take effect between rows.

    process_excel_file() calls ensure_page_open() at the top of every row, and
    the script already knows how to unwind from BrowserSessionClosedError, so
    wrapping that one function gives us a clean cancellation point.
    """
    original = rpa.ensure_page_open

    def ensure_page_open_or_stop(page, error=None):
        if stop_event.is_set():
            raise rpa.BrowserSessionClosedError("ผู้ใช้สั่งหยุดการทำงาน")
        return original(page, error)

    rpa.ensure_page_open = ensure_page_open_or_stop


def run_rpa(settings, stop_event):
    """Same flow as the script's main(), minus its builtins.print patching
    (the GUI already captures stdout and writes the log file itself)."""
    rpa = load_rpa_module()
    apply_settings(rpa, settings)
    install_stop_check(rpa, stop_event)

    rpa.require_config()
    rpa.print_runtime_config()

    if rpa.DRY_RUN:
        print("DRY RUN enabled: forms will be filled and captured, but not submitted")

    excel_files = rpa.list_input_excel_files()
    if not excel_files:
        print("No local Excel files found.")
        return

    with rpa.sync_playwright() as playwright:
        launch_options = {"headless": rpa.HEADLESS}
        if getattr(rpa, "BROWSER_CHANNEL", ""):
            launch_options["channel"] = rpa.BROWSER_CHANNEL
        browser = playwright.chromium.launch(**launch_options)
        context = browser.new_context()
        page = context.new_page()

        try:
            form_url = rpa.login_with_manual_captcha(page)
            for excel_path in excel_files:
                if stop_event.is_set():
                    print("หยุดโปรแกรมตามคำสั่งผู้ใช้")
                    break
                rpa.ensure_page_open(page)
                rpa.process_excel_file(page, form_url, excel_path)
        except rpa.BrowserSessionClosedError as exc:
            print(f"หยุดโปรแกรม: {exc}")
        finally:
            try:
                context.close()
            except rpa.PlaywrightError:
                pass
            try:
                browser.close()
            except rpa.PlaywrightError:
                pass

    print("\nDone!")
