"""Project paths and .env defaults shared by every GUI tab."""

import os
import sys
from pathlib import Path

from dotenv import dotenv_values

# When frozen by PyInstaller, __file__ points inside the temporary bundle, so
# the project root is taken from the folder that holds the .exe instead. main()
# adds this folder to sys.path and chdirs into it, so the files that stay loose
# next to the .exe (.env, mapping_config.py, notUsed_product.txt, rpa_logs)
# resolve the same way they do from source.
if getattr(sys, "frozen", False):
    PROJECT_ROOT = Path(sys.executable).resolve().parent
else:
    PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _bundled_asset(name):
    """An asset that ships *inside* the build (see DeliveryToolbox.spec datas).
    PyInstaller unpacks bundled data files to sys._MEIPASS — the _internal folder
    of a onedir build, or a temp dir of a onefile build — so when frozen the asset
    resolves there, not next to the .exe. From source it sits at the project
    root, so the same path works when running GUI.py directly."""
    base = getattr(sys, "_MEIPASS", None)
    return (Path(base) if base else PROJECT_ROOT) / name


# Loose next to the .exe: .env is user-edited config; the log dir is written at
# runtime (a temp _MEIPASS would be wiped each launch).
ENV_FILE = PROJECT_ROOT / ".env"
RPA_LOG_FILE = PROJECT_ROOT / "rpa_logs" / "rpa-run.log"
ATTACH_LOG_FILE = PROJECT_ROOT / "rpa_logs" / "rpa-attach-only.log"

# Baked into the build. Both are still loaded by file path (spec_from_file_location
# in the adapters) — that path just points inside the bundle now instead of next
# to the .exe. appV6's `import mapping_config` and splitFileProgram's notUsed_product.txt
# still resolve to the loose copies via PROJECT_ROOT on sys.path.
RPA_SCRIPT = _bundled_asset("RPA-v4.py")
# Attachment-only run: uploads the PDFs for deliveries whose form was already
# filed, so it shares RPA-v4's login and attachments page but skips the form.
ATTACH_SCRIPT = _bundled_asset("rpa-attach-only.py")
TRANSFORM_SCRIPT = _bundled_asset("appV6.py")
# The IRPC logo shown top-right in the header — never edited, so baked in too.
LOGO_FILE = _bundled_asset("irpclogo.webp")


def load_env_file(env_path=ENV_FILE):
    """Read .env into os.environ without overwriting variables already set.

    Uses python-dotenv, the same parser appV6 loads its own config with, so the
    values the form is prefilled with are the values the script will see. A
    hand-rolled line splitter cannot do this: MATERIAL_CODE_MAP is a quoted JSON
    object spanning several lines, and it would read only the opening brace.
    """
    env_file = Path(env_path)
    if not env_file.exists():
        return

    for key, value in dotenv_values(env_file, encoding="utf-8").items():
        if value is not None and key not in os.environ:
            os.environ[key] = value


def env_default(name, fallback=""):
    return os.environ.get(name, fallback).strip() or fallback
