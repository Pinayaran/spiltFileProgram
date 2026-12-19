"""Tab 3: raw Excel -> department template (appV6.py)."""

import json
import os
import tkinter as tk
from tkinter import ttk

from . import theme
from .config import env_default
from .transform_adapter import TransformSettings, run_transform
from .widgets import ProgramTab, browse_row, choice_row

# The depots appV6 can stamp into column C. A typo in one of these would slip
# through to the output file, where nobody would notice it until the report was
# filed, so the form offers these ready-made — but the last dropdown entry,
# OTHER_DEPOT, opens a free-text box for a depot that isn't on the list.
ORIGIN_DEPOTS = (
    "บริษัท น้ำมัน ไออาร์พีซี จำกัด - 99 หมู่ 1 ต.โพธิ์เอน อ.ท่าเรือ จ.พระนครศรีอยุธยา 13130",
    "บริษัท กรุงเทพขนส่งเชื้อเพลิงทางท่อและโลจิสติกส์ จำกัด - 30 หมู่ 10 ต.บางกระสั้น อ.บางปะอิน จ.พระนครศรีอยุธยา 13160",
    "บริษัท ไออาร์พีซี จำกัด (มหาชน) - 299 หมู่ 5 ถนนสุขุมวิท ต.เชิงเนิน อ.เมืองระยอง จ.ระยอง 21000",
    "บริษัท น้ำมัน ไออาร์พีซี จำกัด - 169 หมู่ 9 ถนนสุขุมวิท ต.บางครุ อ.พระประแดง จ.สมุทรปราการ 10130",
    "บริษัท เชลล์แห่งประเทศไทย จำกัด - 171 หมู่ 1 ถนนวิธานวิถี ต.บางจะเกร็ง อ.เมืองสมุทรสงคราม จ.สมุทรสงคราม 75000",
    "บริษัท พีทีจี เอ็นเนอยี จำกัด (มหาชน) - 88 ถนนบางจะเกร็งซอย ต.บางจะเกร็ง อ.เมืองสมุทรสงคราม จ.สมุทรสงคราม 75000",
    "บริษัท น้ำมัน ไออาร์พีซี จำกัด - 40/2 หมู่ 4 ต.ปากน้ำ อ.เมืองชุมพร จ.ชุมพร 86120",
    "บริษัท พี.ซี.สยามปิโตรเลียม จำกัด - 121 หมู่ 3 ต.บางกุ้ง อ.เมืองสุราษฎร์ธานี จ.สุราษฎร์ธานี 84000",
)

# Sentinel dropdown entry: choosing it swaps the read-only list for a free-text
# box, for a depot that isn't one of the eight above. Kept distinct from every
# real depot string so the selection is never ambiguous.
OTHER_DEPOT = "อื่น ๆ"


def read_material_code_map():
    """The code -> product-name table as .env has it. Returns (raw_json, error)."""
    raw = env_default("MATERIAL_CODE_MAP")
    if not raw:
        return "", "MATERIAL_CODE_MAP is not set in .env"

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as error:
        return raw, f"MATERIAL_CODE_MAP in .env is not valid JSON: {error}"

    if not isinstance(parsed, dict):
        return raw, "MATERIAL_CODE_MAP in .env must be a JSON object"

    return raw, ""


def _body(raw):
    """The map as editable lines: the JSON object without its outer braces.

    The braces carry no information — this table is always an object — so the
    box only shows the rows that matter. _wrap() puts them back before anything
    parses the text, and because "{" goes on the same line as the first row, the
    line numbers json reports still point at the row the user is looking at.
    """
    try:
        pairs = json.loads(raw)
    except json.JSONDecodeError:
        # .env holds something unparseable. Show it as it stands so the user can
        # see what broke, minus any braces, since _wrap() adds its own back.
        text = raw.strip().removeprefix("{").removesuffix("}")
        return text.strip("\n")

    rows = json.dumps(pairs, ensure_ascii=False, indent=2).splitlines()[1:-1]
    return "\n".join(row.removeprefix("  ") for row in rows)


def _wrap(body):
    return "{" + body + "}"


class MaterialCodeEditor(ttk.Frame):
    """The material code table, editable as JSON, checked as you type.

    The table is a per-run input like any other, so it belongs in the form. It
    stays JSON rather than becoming a grid of key/value rows because appV6 wants
    a JSON string anyway, and validating on every keystroke means a stray comma
    is reported here rather than on the next Run.
    """

    def __init__(self, master, initial):
        super().__init__(master, style="Card.TFrame")
        self._initial = initial

        shell = tk.Frame(self, background=theme.COLOR["border"])
        shell.pack(fill="both", expand=True)
        inner = tk.Frame(shell, background=theme.COLOR["surface"])
        inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.box = tk.Text(
            inner,
            height=9,
            # Wrap rather than scroll sideways: the product names are long
            # enough to run off the edge, and a hidden tail in a box you are
            # meant to proof-read is worse than a wrapped line.
            wrap="word",
            font=theme.FONT["mono"],
            background=theme.COLOR["surface"],
            foreground=theme.COLOR["text"],
            insertbackground=theme.COLOR["accent"],
            selectbackground=theme.COLOR["accent"],
            selectforeground=theme.COLOR["text_on_accent"],
            relief="flat",
            bd=0,
            highlightthickness=0,
            padx=theme.SPACE["md"],
            pady=theme.SPACE["sm"],
        )
        self.box.pack(side="left", fill="both", expand=True)

        bar = ttk.Scrollbar(
            inner,
            orient="vertical",
            command=self.box.yview,
            style="Light.Vertical.TScrollbar",
        )
        bar.pack(side="right", fill="y")
        self.box.configure(yscrollcommand=bar.set)

        # reset() -> validate() repaints this to Success/Error straight away.
        self.status = ttk.Label(self, text="", style="Field.TLabel")
        self.status.pack(anchor="w", pady=(theme.SPACE["xs"], 0))

        self.box.bind("<KeyRelease>", lambda _event: self.validate())
        self.reset()

    def text(self):
        """The rows exactly as typed — no braces, that is the whole point."""
        return self.box.get("1.0", "end").strip()

    def reset(self):
        self.box.delete("1.0", "end")
        self.box.insert("1.0", _body(self._initial))
        self.validate()

    def validate(self):
        """Returns (json_text, error) — the rows braced back into an object for
        appV6, plus the verdict, which also lands in the status label."""
        body = self.text()
        if not body:
            error = "Material code map is empty"
            self.status.configure(text=error, style="Error.TLabel")
            return "", error

        # Braced text either parses as an object or raises, so unlike the old
        # free-form box there is no "valid JSON but not a dict" case left.
        raw = _wrap(body)
        try:
            pairs = json.loads(raw)
        except json.JSONDecodeError as exc:
            error = f"Invalid JSON: {exc.msg} (line {exc.lineno})"
            self.status.configure(text=error, style="Error.TLabel")
            return raw, error

        self.status.configure(text=f"{len(pairs)} codes", style="Success.TLabel")
        return raw, ""


class TransformTab(ProgramTab):
    title = "Excel Transform"
    icon = "⇄"  # left-right arrows (reshape)
    subtitle = "Reshape the raw Excel export into the department's template."

    def build_settings(self, parent):
        self.old_file = tk.StringVar(value=env_default("OLD_FILE"))
        self.output_dir = tk.StringVar(value=env_default("OUTPUT_DIR"))

        # .env's depot may be one of the offered eight (select it in the list),
        # empty (default to the first), or something else the user typed once
        # (reselect OTHER_DEPOT and put that text back in the free-text box).
        depot = env_default("ORIGIN_DEPOT")
        if depot in ORIGIN_DEPOTS:
            selected, custom = depot, ""
        elif depot:
            selected, custom = OTHER_DEPOT, depot
        else:
            selected, custom = ORIGIN_DEPOTS[0], ""
        self.origin_depot = tk.StringVar(value=selected)
        self.custom_depot = tk.StringVar(value=custom)

        browse_row(parent, 0, "Raw Excel file:", self.old_file, mode="file")
        browse_row(parent, 1, "Output folder:", self.output_dir)
        # The window is sized so the longest depot line fits this dropdown whole
        # (see PipelineApp.geometry). Choosing "อื่น ๆ" reveals the free-text
        # entry on the row below; any real depot hides it again.
        box = choice_row(
            parent, 2, "Origin depot:", self.origin_depot, (*ORIGIN_DEPOTS, OTHER_DEPOT)
        )
        box.bind("<<ComboboxSelected>>", lambda _event: self._sync_custom_depot(focus=True))

        # Free-text depot, gridded/removed by _sync_custom_depot so it only takes
        # a row while OTHER_DEPOT is selected.
        self.custom_entry = ttk.Entry(parent, textvariable=self.custom_depot, width=58)
        self._custom_grid = dict(
            row=3,
            column=1,
            columnspan=2,
            sticky="we",
            padx=theme.SPACE["md"],
            pady=(0, theme.SPACE["xs"]),
        )

        raw, error = read_material_code_map()
        ttk.Label(parent, text="Material code map:", style="Field.TLabel").grid(
            row=4, column=0, sticky="nw", pady=(theme.SPACE["md"], 0)
        )
        self.code_map = MaterialCodeEditor(parent, initial=raw)
        self.code_map.grid(
            row=4,
            column=1,
            sticky="we",
            padx=theme.SPACE["md"],
            pady=(theme.SPACE["md"], 0),
        )
        ttk.Button(parent, text="Reset", command=self.code_map.reset).grid(
            row=4, column=2, sticky="n", pady=(theme.SPACE["md"], 0)
        )

        # Show the box now if .env restored a custom depot; no focus jump on load.
        self._sync_custom_depot(focus=False)

        # An unreadable .env is worth saying out loud: the box below is then
        # showing raw text that never parsed, not the table appV6 would use.
        if error:
            self.code_map.status.configure(text=error, style="Error.TLabel")

    def _sync_custom_depot(self, focus):
        """Reveal the free-text depot box only while OTHER_DEPOT is chosen."""
        if self.origin_depot.get() == OTHER_DEPOT:
            self.custom_entry.grid(**self._custom_grid)
            if focus:
                self.custom_entry.focus_set()
        else:
            self.custom_entry.grid_remove()

    def _selected_depot(self):
        """The depot to stamp: the free-text box when OTHER_DEPOT is chosen,
        otherwise the dropdown selection."""
        if self.origin_depot.get() == OTHER_DEPOT:
            return self.custom_depot.get().strip()
        return self.origin_depot.get().strip()

    def build_job(self):
        material_code_map, error = self.code_map.validate()
        if error:
            self.log.append(f"Material code map: {error}\n")
            return None

        settings = TransformSettings(
            old_file=self.old_file.get().strip(),
            output_dir=self.output_dir.get().strip(),
            origin_depot=self._selected_depot(),
            material_code_map=material_code_map,
        )

        missing = [
            name
            for name, value in (
                ("Raw Excel file", settings.old_file),
                ("Output folder", settings.output_dir),
                ("Origin depot", settings.origin_depot),
            )
            if not value
        ]
        if missing:
            self.log.append(f"Please fill in: {', '.join(missing)}\n")
            return None

        if not os.path.isfile(settings.old_file):
            self.log.append(f"Raw Excel file not found: {settings.old_file}\n")
            return None
        if os.path.splitext(settings.old_file)[1].lower() not in {".xlsx", ".xls"}:
            self.log.append("Raw Excel file must be .xlsx or .xls\n")
            return None

        def job(stop_event):
            run_transform(settings, stop_event)

        return job
