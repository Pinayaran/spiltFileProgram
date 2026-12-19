# Fuel DM Key In: GUI + PDF Splitter

A Tkinter desktop app for IRPC's delivery-note work. Every step of the process
is a tab in one window, launched from `GUI.py`.

---

## What this repo contains, and who wrote what

This repo holds **only my part of the project**:

1. **The whole GUI** (`GUI.py` + the `GUI/` package): the main window, all five
   tabs, form fields, log consoles, background job runner, and the `.exe`
   build setup.
2. **`splitFileProgram.py`**: the PDF delivery-note splitter behind Tab 1,
   written from scratch.

For **Tabs 2–5** I built **only the GUI around the scripts**. The scripts that
do the actual work belong to **Sea** and are not in this repo.

| Tab | What it does | GUI | Backing script |
|---|---|---|---|
| 1 ✂ PDF Splitter | Splits scanned PDFs page by page, reads each page with an LLM, files pages into folders | me | **`splitFileProgram.py`: me ✅ in this repo** |
| 2 ✓ Verify Data | Cross-checks Excel delivery numbers against the split PDF filenames | me | `verify_data.py`: Sea ❌ |
| 3 ⇄ Excel Transform | Reshapes the raw Excel into the department template | me | `appV6.py` (+ `mapping_config.py`, `data-template.xlsx`): Sea ❌ |
| 4 ⚙ RPA (Transport Report) | Playwright bot that fills the web form and uploads attachments | me | `RPA-v4.py`: Sea ❌ |
| 5 📎 RPA (Attach PDF) | Uploads attachments only, for deliveries whose form is already filed | me | `rpa-attach-only.py`: Sea ❌ |

For Tabs 2–5, my code is the `*_tab.py` files (the screens) and the
`*_adapter.py` files (the glue). The adapters exist because Sea's scripts read
their config at import time. Each adapter sets the environment from the form
first and only then loads the script, so the values shown in the form are the
values the script actually runs with, without changing Sea's code.

---

## What works if you only clone this repo

- ✅ **The GUI opens normally.**
- ✅ **Tab 1 (PDF Splitter) works fully.**
- ❌ **Tabs 2–5** open, but pressing Run shows an error in that tab's log,
  because Sea's scripts are missing. To use them, get these files from Sea and
  drop them in the repo root. They are already listed in `.gitignore`, so they
  will not be committed by accident:

  ```
  verify_data.py   appV6.py   RPA-v4.py   rpa-attach-only.py
  mapping_config.py   data-template.xlsx
  ```

- ❌ **Building the `.exe` fails** without Sea's files, because
  `DeliveryToolbox.spec` bundles `appV6.py`, `RPA-v4.py`, `rpa-attach-only.py`
  and `data-template.xlsx` into the `.exe`.
- ℹ️ **The IRPC logo (`irpclogo.webp`) is not in this repo.** Without it the
  header simply shows no logo. If you have a copy, put it in the repo root and
  both the GUI and the build will pick it up.

---

## Install and run from source

Requirements:

- **Python 3.10+** on Windows (the standard installer includes `tkinter`)
- Access to IRPC's LiteLLM gateway, which the splitter uses to read pages

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

copy .env.example .env      # then open .env and fill in real values
python GUI.py               # or: python -m GUI
```

### The `.env` file

Every value in `.env` is only a **prefill** for the matching GUI field. You can
always change it in the window before pressing Run. `.env` is git-ignored
because it holds passwords and API keys. **Never commit it.**

Values Tab 1 needs:

| Variable | Meaning |
|---|---|
| `LITELLM_PROXY_API_KEY` | API key for the LiteLLM gateway |
| `Folder` | Folder containing the scanned PDFs |
| `OUTPUT` | Destination folder |
| `Cost_input` / `Cost_cached` / `Cost_output` | Price per 1 million tokens, used for the running cost total |

> ⚠️ The three `Cost_*` values have no default. If any is missing, the splitter
> crashes on startup ([splitFileProgram.py:27-29](splitFileProgram.py#L27-L29)).
> If you don't care about cost tracking, set them to `0`.

---

## Tab 1: how splitFileProgram.py works

1. Splits the scanned PDF into one file per page, in a temporary folder
   `temp_<uuid>`. The random name lets several people run it on a shared drive
   at the same time without collisions.
2. Crops each page into 4 regions and sends them to the LLM (`gpt-5.2` through
   IRPC's gateway) **in parallel**:
   - whole page: background colour (green / yellow / pink = cancelled) and the
     large number in the bottom-right corner
   - top-right header: shipment date
   - Delivery No. column, zoomed to 700 dpi: the 10-digit delivery number
   - table: product code
3. Moves each page to `OUTPUT\<date>\<category>\<number>.pdf`:
   - `canceled`: cancelled notes, named after the bottom-right number
   - `unused_product`: product is listed in `notUsed_product.txt`
   - `ok`: normal notes, named after the delivery number
4. Deletes the temporary folder and prints token usage and total cost.

The list of unwanted products is in `notUsed_product.txt` (the first line is a
header and is skipped). You can edit it without rebuilding.

`splitFileProgram.py` also runs on its own, without the GUI:
`python splitFileProgram.py` (uses `Folder` and `OUTPUT` from `.env`).

---

## Building the `.exe`

The `.exe` is **not in this repo**. It is about 140 MB, too large for git
(GitHub rejects files over 100 MB), and it contains Sea's scripts. Build it
yourself with the steps below.

### Step 1: Gather the files

In the repo root you need everything from this repo **plus**:

| File | Required? | From |
|---|---|---|
| `verify_data.py`, `appV6.py`, `RPA-v4.py`, `rpa-attach-only.py` | **Required** | Sea |
| `mapping_config.py`, `data-template.xlsx` | **Required** | Sea |
| `.env` | **Required** (copied next to the `.exe`) | `copy .env.example .env`, then fill it in |
| `irpclogo.webp` | Optional (no logo in the header without it) | Project owner |

### Step 2: Install the build dependencies

With the virtual environment active:

```powershell
pip install -r requirements.txt
pip install pyinstaller pandas openpyxl playwright
```

`pandas`, `openpyxl` and `playwright` are used only by Sea's scripts, but
PyInstaller has to find them so it can bundle them.

### Step 3: Build

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

`build.ps1` runs PyInstaller with `DeliveryToolbox.spec`, then copies the
runtime files next to the `.exe`. A build takes a few minutes. When it finishes,
`dist\` looks like this:

```
dist\
  DeliveryToolbox.exe     the app (one file, no _internal folder)
  .env                    config + credentials (edit without rebuilding)
  notUsed_product.txt     unwanted product list (edit without rebuilding)
  mapping_config.py       material/depot maps for Tab 3 (edit without rebuilding)
```

### Step 4: Test it

Double-click `dist\DeliveryToolbox.exe`. The window should open with the
fields prefilled from `dist\.env`. Run Tab 1 on a small PDF to confirm the
splitter works.

### Step 5: Share it

Send **the whole `dist\` folder**, not just the `.exe`. The app reads `.env`,
`notUsed_product.txt` and `mapping_config.py` from the folder it sits in. The
target PC also needs **Google Chrome** installed, because the RPA tabs drive
the installed Chrome instead of a bundled Chromium.

> ⚠️ `dist\.env` contains real credentials. Only send the folder to people who
> should have them, and never commit it.

### If the build fails

| Symptom | Cause / fix |
|---|---|
| `Unable to find '...appV6.py'` (or another of Sea's files) | Sea's files are missing from the repo root. See step 1. |
| `pyinstaller` is not recognized | PyInstaller is not installed in the active venv. Run step 2. |
| `build.ps1 cannot be loaded because running scripts is disabled` | Run it exactly as shown, with `-ExecutionPolicy Bypass`. |
| The `.exe` closes before the window appears | Set `console=True` in `DeliveryToolbox.spec`, rebuild, and read the error in the console window. Set it back to `False` afterwards. |
| The `.exe` is several hundred MB | The `excludes` list in the spec was changed. It drops `torch`, `scipy`, `transformers` and similar packages that litellm pulls in but this app never uses. **Do not remove it.** |

Before editing `DeliveryToolbox.spec`, note that Sea's scripts are loaded by
file path, not with a normal `import`. PyInstaller therefore cannot see what
libraries they use, so every package only they need must be listed by hand in
`hiddenimports` or `collect_all`.

---

## Repo layout

```
GUI.py                 entry point
GUI/
  app.py               main window, header, tab wiring
  config.py            project paths, .env loading, source vs. .exe paths
  theme.py             colours, fonts, DPI
  widgets.py           log console, form rows, shared tab base class
  runner.py            background thread + per-tab log streaming
  splitter_tab.py      Tab 1
  verify_tab.py        Tab 2
  transform_tab.py     Tab 3  + transform_adapter.py
  rpa_tab.py           Tab 4  + rpa_adapter.py
  attach_tab.py        Tab 5  + attach_adapter.py
splitFileProgram.py    PDF splitter (Tab 1)
notUsed_product.txt    product codes to set aside
DeliveryToolbox.spec   PyInstaller build definition
build.ps1              build the .exe + copy runtime files beside it
requirements.txt       Python dependencies
.env.example           .env template (no real values)
dist/                  .env.example + notUsed_product.txt to place next to the .exe
```

---

## Good to know

- **Different tabs can run at the same time.** The only guard is against
  starting the same tab twice. Each job's output goes to its own tab's log.
  Closing the window while a job is running asks for confirmation first.
- **Tab 1 hands off to Tab 2.** When splitting finishes, the `ok` folder it
  produced is filled into Tab 2's folder field automatically.
- **You can launch from any directory.** `main()` switches to the project root
  (or the `.exe`'s folder) itself, so `.env` and `notUsed_product.txt` must live
  there.
