"""Tab 1: PDF delivery-note splitter (splitFileProgram.py)."""

import os
import time
import tkinter as tk

from .config import env_default
from .verify_tab import VerifyTab
from .widgets import ProgramTab, browse_input_row, browse_row


class SplitterTab(ProgramTab):
    title = "PDF Splitter"
    icon = "✂"  # scissors
    subtitle = "Split each PDF into single pages, read them, and file them by date and status."

    def build_settings(self, parent):
        # One field, either kind of input: a single PDF or a folder of them.
        self.input_path = tk.StringVar(value=env_default("Folder"))
        self.output_folder = tk.StringVar(value=env_default("OUTPUT"))

        browse_input_row(parent, 0, "Input (PDF file or folder):", self.input_path)
        # Browse fills column 2 to match the File + Folder button group (plus the
        # gap between them) on the row above.
        browse_row(parent, 1, "Output folder:", self.output_folder, stretch=True)

    def build_job(self):
        in_path = self.input_path.get().strip()
        out_folder = self.output_folder.get().strip()

        if not in_path or not out_folder:
            self.log.append("Please select both an input (file or folder) and an output folder.\n")
            return None
        if not os.path.exists(in_path):
            self.log.append(f"Input not found: {in_path}\n")
            return None
        if os.path.isfile(in_path) and not in_path.lower().endswith(".pdf"):
            self.log.append("Input file must be a .pdf\n")
            return None

        # Filled by the worker with the ok folder(s) this run wrote to; read back
        # on the GUI thread in _finish() to hand them to the Verify Data tab.
        self._ok_folders = []

        def job(stop_event):
            run_splitter(in_path, out_folder, stop_event, self._ok_folders)

        return job

    def _finish(self):
        # DONE was drained from the queue before this runs, so the worker has
        # already finished writing self._ok_folders — reading it here is safe.
        super()._finish()
        self._send_ok_folder_to_verify()

    def _send_ok_folder_to_verify(self):
        """Drop the ok folder this run produced into the Verify Data tab's PDF
        folder field, so verifying is a tab-switch away rather than a hand-copy
        of a nested output\\<date>\\ok path. verify_data reads one flat folder, so
        when a run spans several dates we fill the first and name the rest."""
        folders = getattr(self, "_ok_folders", [])
        if not folders:
            return

        verify = self.app.tab_of(VerifyTab)
        if verify is None:
            return

        verify.pdf_folder.set(folders[0])
        if len(folders) == 1:
            self.log.append(f"\n→ Filled the Verify Data tab's PDF folder:\n    {folders[0]}\n")
        else:
            rest = "\n".join(f"    {path}" for path in folders[1:])
            self.log.append(
                f"\n→ {len(folders)} ok folders were produced (one per date). "
                "Put the first in the Verify Data tab; verify the others one at a time:\n"
                f"    {folders[0]}\n{rest}\n"
            )


def _resolve_pdf_paths(in_path):
    """The PDFs to process: just that file if in_path is a file, otherwise every
    PDF sitting directly in the folder. Sorted so a folder run is deterministic."""
    if os.path.isfile(in_path):
        return [in_path]
    names = sorted(f for f in os.listdir(in_path) if f.lower().endswith(".pdf"))
    return [os.path.join(in_path, name) for name in names]


def _ok_folders_touched_since(out_folder, since):
    """Every output\\<date>\\ok folder holding a PDF written at/after `since` — the
    ok folders this run filed pages into. Keyed on file mtime, not a before/after
    count, because the splitter writes each page fresh every run: re-splitting the
    same input into the same output still counts (a count diff would see no change
    and miss it), while ok folders left from an earlier run stay excluded."""
    touched = []
    if not os.path.isdir(out_folder):
        return touched
    for date_name in sorted(os.listdir(out_folder)):
        ok_dir = os.path.join(out_folder, date_name, "ok")
        if not os.path.isdir(ok_dir):
            continue
        for name in os.listdir(ok_dir):
            if not name.lower().endswith(".pdf"):
                continue
            try:
                if os.path.getmtime(os.path.join(ok_dir, name)) >= since:
                    touched.append(ok_dir)
                    break
            except OSError:
                continue
    return touched


def run_splitter(in_path, out_folder, stop_event, ok_folders_out=None):
    # Imported here, not at startup: it pulls in langchain/Azure and needs its
    # own .env keys, and the RPA tab should still work if that config is missing.
    import splitFileProgram as pipeline

    pipeline.token_usage.update({
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "total_tokens": 0,
        "total_cost": 0.0,
    })

    # Stamp the run's start before any page is written, so afterwards we can tell
    # this run's ok folders from older ones by file mtime. The 2s margin absorbs
    # coarse filesystem timestamp resolution, so a just-written file is never
    # judged "too old" to count.
    run_start = time.time() - 2

    pdf_paths = _resolve_pdf_paths(in_path)

    if not pdf_paths:
        print(f"No PDF files found in {in_path}")
        return

    for pdf_path in pdf_paths:
        if stop_event.is_set():
            print("\nStopped by user.")
            break

        file_name = os.path.basename(pdf_path)
        print(f"\nProcessing: {file_name}")

        file_start = time.time()
        temp_folder = pipeline.create_folders(out_folder)
        pipeline.split_to_temp(pdf_path, temp_folder)
        pipeline.categorize_pages(out_folder, temp_folder, stop_event)
        pipeline.cleanup_temp(temp_folder)
        elapsed = time.time() - file_start
        print(f"  Time for {file_name}: {elapsed:.2f}s")

    pipeline.print_token_summary()

    # The ok folders this run filed pages into — handed to the GUI thread via
    # ok_folders_out so the Verify Data tab can be pointed straight at them.
    if ok_folders_out is not None:
        ok_folders_out.extend(_ok_folders_touched_since(out_folder, run_start))

    print("\nDone!")
