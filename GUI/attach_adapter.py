"""Adapter around rpa-attach-only.py.

Same shape as rpa_adapter.py: the script keeps its config in module-level
globals that it reads from .env at import time, so we load it by path (its name
has dashes and cannot be imported normally) and write the settings straight onto
its globals before calling its functions.

What this script does, and how it differs from RPA-v4.py: it only uploads
attachments. It scans the attachment folder recursively, takes the delivery no
from each PDF's file name, finds that row on the attachments page and submits
the file. There is no Excel input and no form filling — it is the catch-up run
for deliveries whose form was already filed.
"""

import importlib.util
import sys
from dataclasses import dataclass

from .config import ATTACH_SCRIPT

MODULE_NAME = "rpa_attach_only"


@dataclass
class AttachSettings:
    attachment_dir: str      # scanned recursively for <delivery no>.pdf files
    evidence_dir: str        # screenshots are written here
    website_url: str
    username: str
    password: str
    headless: bool = False
    dry_run: bool = False


def load_attach_module():
    """Load a fresh copy of the script each run so settings never leak between runs."""
    spec = importlib.util.spec_from_file_location(MODULE_NAME, ATTACH_SCRIPT)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load attachment script: {ATTACH_SCRIPT}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


def apply_settings(rpa, settings):
    # The *_VALUE globals are what require_config() checks for emptiness;
    # the resolved Path globals are what the rest of the script actually uses.
    rpa.ATTACHMENT_DIR_VALUE = settings.attachment_dir
    rpa.EVIDENCE_DIR_VALUE = settings.evidence_dir
    rpa.ATTACHMENT_DIR = rpa.resolve_local_path(settings.attachment_dir)
    rpa.EVIDENCE_DIR = rpa.resolve_local_path(settings.evidence_dir)

    rpa.WEBSITE_URL = settings.website_url
    rpa.USERNAME = settings.username
    rpa.PASSWORD = settings.password

    rpa.HEADLESS = settings.headless
    rpa.DRY_RUN = settings.dry_run


def install_stop_check(rpa, stop_event):
    """Make Stop take effect between PDFs.

    process_pdf_files() calls ensure_page_open() at the top of every PDF, and
    the script already knows how to unwind from BrowserSessionClosedError, so
    wrapping that one function gives us a clean cancellation point.
    """
    original = rpa.ensure_page_open

    def ensure_page_open_or_stop(page, error=None):
        if stop_event.is_set():
            raise rpa.BrowserSessionClosedError("ผู้ใช้สั่งหยุดการทำงาน")
        return original(page, error)

    rpa.ensure_page_open = ensure_page_open_or_stop


def run_attach(settings, stop_event):
    """Same flow as the script's main(), minus its builtins.print patching
    (the GUI already captures stdout and writes the log file itself)."""
    rpa = load_attach_module()
    apply_settings(rpa, settings)
    install_stop_check(rpa, stop_event)

    rpa.require_config()
    rpa.print_runtime_config()

    if rpa.DRY_RUN:
        print("DRY RUN enabled: PDFs will be selected and captured, but not submitted")

    pdf_files = rpa.list_pdf_files()
    if not pdf_files:
        print("No PDF files found.")
        return
    print(f"Found {len(pdf_files)} PDF file(s)")

    run_name = "attachment-catchup-" + rpa.datetime.now().strftime("%Y%m%d-%H%M%S")
    evidence_folder = rpa.EVIDENCE_DIR / run_name
    evidence_folder.mkdir(parents=True, exist_ok=True)

    with rpa.sync_playwright() as playwright:
        launch_options = {"headless": rpa.HEADLESS}
        if getattr(rpa, "BROWSER_CHANNEL", ""):
            launch_options["channel"] = rpa.BROWSER_CHANNEL
        browser = playwright.chromium.launch(**launch_options)
        context = browser.new_context()
        page = context.new_page()
        # This script waits on its own polling loops instead of Playwright
        # timeouts, so the default timeout is disabled (WAIT_FOREVER_MS = 0).
        page.set_default_timeout(rpa.WAIT_FOREVER_MS)
        page.set_default_navigation_timeout(rpa.WAIT_FOREVER_MS)

        # Browser alerts and 502/503/504 responses are what the script's
        # gateway-recovery retry keys off, so the monitor has to be attached
        # before any page work starts.
        dialog_monitor = rpa.BrowserDialogMonitor()
        page.on("dialog", dialog_monitor.handle)
        page.on("response", dialog_monitor.handle_response)

        try:
            rpa.login_with_manual_captcha(page)
            rpa.process_pdf_files(
                page,
                pdf_files,
                evidence_folder,
                dialog_monitor,
            )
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
