# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for the Delivery Note Toolbox GUI.
# Build with:   pyinstaller DeliveryToolbox.spec      (or run build.ps1)
#
# Layout notes -- read before changing anything:
#
#  * onefile build. The result is a single dist/DeliveryToolbox.exe with no
#    _internal/ folder; at runtime it unpacks itself to a temp dir (sys._MEIPASS).
#
#  * appV6.py, RPA-v4.py, rpa-attach-only.py, data-template.xlsx and
#    irpclogo.webp (only if present -- it is not tracked in git) ARE bundled below.
#    appV6.resource_path() / GUI.config._bundled_asset() read them through
#    sys._MEIPASS, i.e. from inside the unpacked exe. The three scripts are still
#    loaded by file path (spec_from_file_location) -- that path just points into
#    _MEIPASS now (see GUI/config.py).
#
#  * mapping_config.py, notUsed_product.txt and .env stay LOOSE next to the .exe;
#    build.ps1 copies them there. mapping_config.py (imported by appV6) and
#    notUsed_product.txt (read by splitFileProgram) resolve via PROJECT_ROOT on
#    sys.path; .env is user-edited config. Keeping these loose means the product
#    list and material/depot maps can be tweaked without a rebuild.
#
#  * RPA-v4.py, rpa-attach-only.py and appV6.py are loaded by file path at
#    runtime, so PyInstaller
#    never scans THEIR imports. Every third-party package only they use is named
#    explicitly (hiddenimports) or collected whole (collect_all) below.
#    splitFileProgram.py and verify_data.py use ordinary `import`, so their deps
#    (pymupdf, litellm, ...) are found automatically.
#
#  * Playwright launches with channel="chrome" (RPA_BROWSER_CHANNEL default), so
#    the heavy chromium download is NOT bundled -- the TARGET PC must have Google
#    Chrome installed.

import os

from PyInstaller.utils.hooks import collect_all

# Baked into the bundle, read via sys._MEIPASS. appV6.py, RPA-v4.py and
# rpa-attach-only.py are still
# loaded by file path at runtime (the adapters use spec_from_file_location) --
# that path just points into _MEIPASS now. Their loose helpers stay loose:
# mapping_config.py + notUsed_product.txt resolve via PROJECT_ROOT on sys.path,
# and .env is user-edited config next to the .exe.
datas = [
    ('data-template.xlsx', '.'),
    ('appV6.py', '.'),
    ('RPA-v4.py', '.'),
    ('rpa-attach-only.py', '.'),
]
# The logo is not tracked in git. Bundle it only if a local copy is present;
# without it the GUI simply shows no logo in the header (GUI/app.py _load_logo).
if os.path.exists('irpclogo.webp'):
    datas.append(('irpclogo.webp', '.'))
binaries = []

# Used only by the path-loaded scripts (RPA-v4.py, rpa-attach-only.py,
# appV6.py). Naming them here
# makes PyInstaller run its own hooks for them (which pull in their data files).
hiddenimports = ['pandas', 'openpyxl', 'pydantic', 'dotenv', 'pymupdf', 'fitz']

# litellm has lazy per-provider imports; playwright ships a node driver folder.
# collect_all grabs submodules + data + binaries for both.
for pkg in ('litellm', 'playwright'):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

# litellm's collect_all drags in these for LOCAL-model features (embeddings,
# local tokenizers, faiss cache) that this app never touches -- it only makes
# HTTP calls to the gateway. torch alone is ~500 MB. Dropping them takes the
# build from ~360 MB to well under 100 MB and turns the onefile launch from a
# ~1-minute unpack into a quick one. Verified safe: `from litellm import
# completion` still imports with every one of these absent.
excludes = [
    'torch', 'torchvision', 'torchaudio',
    'scipy',
    'transformers',
    'sympy',
    'faiss',
    'IPython', 'jedi', 'parso',
    'tensorboard',
    'matplotlib',
]


a = Analysis(
    ['GUI.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)

# onefile: binaries + datas go INTO the exe (no COLLECT, no _internal folder).
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='DeliveryToolbox',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    # console=False -> no terminal window (the GUI shows output in its own log).
    # Flip to True for the first build or when debugging a startup crash: a real
    # console then shows tracebacks before the window appears.
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
