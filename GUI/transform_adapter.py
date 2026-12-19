"""Adapter around appV6.py.

appV6 checks its config while it is still being imported: require_environment()
runs at module level, and ORIGIN_DEPOT / MATERIAL_CODE_MAP are copied out of the
environment into globals that main() later uses directly. So the GUI's settings
have to be in os.environ *before* the module is executed, and applied again
afterwards -- appV6 calls load_dotenv(override=True) on the way in, which would
otherwise put .env's values back on top of the ones from the form.
"""

import importlib.util
import json
import os
import sys
from dataclasses import dataclass

from .config import TRANSFORM_SCRIPT

MODULE_NAME = "app_v6"


class TransformStopped(Exception):
    """Raised between delivery groups when the user presses Stop."""


@dataclass
class TransformSettings:
    old_file: str           # raw Excel workbook, read from its Sheet1
    output_dir: str         # the filled-in template is written here
    origin_depot: str       # goes in column C of every output row
    material_code_map: str  # JSON object: material code -> product name


def _put_env(settings):
    os.environ["OLD_FILE"] = settings.old_file
    os.environ["OUTPUT_DIR"] = settings.output_dir
    os.environ["ORIGIN_DEPOT"] = settings.origin_depot
    os.environ["MATERIAL_CODE_MAP"] = settings.material_code_map


def load_transform_module(settings):
    """Load a fresh copy of the script each run so settings never leak between runs."""
    _put_env(settings)

    spec = importlib.util.spec_from_file_location(MODULE_NAME, TRANSFORM_SCRIPT)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load transform script: {TRANSFORM_SCRIPT}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[MODULE_NAME] = module
    spec.loader.exec_module(module)
    return module


def apply_settings(app, settings):
    # main() re-reads OLD_FILE and OUTPUT_DIR from the environment through
    # load_settings(), but ORIGIN_DEPOT and MATERIAL_CODE_MAP are only read at
    # import time, so those two have to be written onto the globals as well.
    _put_env(settings)

    app.ORIGIN_DEPOT = settings.origin_depot
    app.MATERIAL_CODE_MAP = json.loads(settings.material_code_map)


def install_stop_check(app, stop_event):
    """Make Stop take effect between delivery groups.

    main() maps exactly one delivery group per call to map_row(), so that is the
    natural cancellation point. main() already deletes the half-written workbook
    when a row raises, so stopping leaves no partial output behind.
    """
    original = app.map_row

    def map_row_or_stop(ws, excel_row, row, group_df):
        if stop_event.is_set():
            raise TransformStopped("ผู้ใช้สั่งหยุดการทำงาน")
        return original(ws, excel_row, row, group_df)

    app.map_row = map_row_or_stop


def run_transform(settings, stop_event):
    app = load_transform_module(settings)
    apply_settings(app, settings)
    install_stop_check(app, stop_event)

    try:
        app.main()
    except TransformStopped as exc:
        print(f"หยุดโปรแกรม: {exc}")
