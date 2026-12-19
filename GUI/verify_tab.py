"""Tab: verify Excel delivery numbers against split PDF filenames (verify_data.py).

Compares the 'เลขที่ใบกำกับการขนส่ง' column in the Excel workbook against the
delivery numbers in the PDF filenames produced by the splitter, and writes an
annotated copy of the workbook (with a success/result summary sheet) into the
output folder. verify_data names that file verify-<invoice date>.xlsx itself, so
the form asks for a folder, not a filename.
"""

import os
import tkinter as tk

from .config import env_default
from .widgets import ProgramTab, browse_row


class VerifyTab(ProgramTab):
    title = "Verify Data"
    icon = "✓"  # check mark
    subtitle = "Check the Excel delivery numbers against the split PDF filenames."

    def build_settings(self, parent):
        self.excel_file = tk.StringVar(value=env_default("EXCEL_FILE"))
        self.pdf_folder = tk.StringVar(value=env_default("PDF_FOLDER"))
        self.output_dir = tk.StringVar(value=env_default("OUTPUT_DIR"))

        browse_row(parent, 0, "Excel file:", self.excel_file, mode="file")
        browse_row(parent, 1, "PDF folder:", self.pdf_folder)
        browse_row(parent, 2, "Output folder:", self.output_dir)

    def build_job(self):
        excel_file = self.excel_file.get().strip()
        pdf_folder = self.pdf_folder.get().strip()
        output_dir = self.output_dir.get().strip()

        missing = [
            name
            for name, value in (
                ("Excel file", excel_file),
                ("PDF folder", pdf_folder),
                ("Output folder", output_dir),
            )
            if not value
        ]
        if missing:
            self.log.append(f"Please fill in: {', '.join(missing)}\n")
            return None

        if not os.path.isfile(excel_file):
            self.log.append(f"Excel file not found: {excel_file}\n")
            return None
        if os.path.splitext(excel_file)[1].lower() != ".xlsx":
            self.log.append("Excel file must be .xlsx\n")
            return None
        if not os.path.isdir(pdf_folder):
            self.log.append(f"PDF folder not found: {pdf_folder}\n")
            return None
        # No filename to check: verify_data builds verify-<date>.xlsx inside this
        # folder and creates the folder if it doesn't exist yet.
        if os.path.isfile(output_dir):
            self.log.append(f"Output folder is a file, not a folder: {output_dir}\n")
            return None

        def job(stop_event):
            run_verify(excel_file, pdf_folder, output_dir)

        return job


def run_verify(excel_file, pdf_folder, output_dir):
    # Imported here, not at startup: keep the other tabs usable even if
    # verify_data's dependencies or config are missing. verify_data.main() reads
    # its three inputs from the environment at call time, so set them here — the
    # module import already ran load_dotenv, and these values must win over .env.
    import verify_data

    os.environ["EXCEL_FILE"] = excel_file
    os.environ["PDF_FOLDER"] = pdf_folder
    os.environ["OUTPUT_DIR"] = output_dir

    # verify_data runs a single, fast pass with no per-item cancellation point,
    # so there is nothing meaningful to check stop_event against here.
    verify_data.main()
