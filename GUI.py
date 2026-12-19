"""Launcher for the GUI. The window itself lives in the GUI/ package:

    GUI/app.py                 main window + tabs
    GUI/splitter_tab.py        PDF splitter  (splitFileProgram.py)
    GUI/verify_tab.py          Verify data   (verify_data.py)
    GUI/transform_tab.py       Excel transform (appV6.py)
    GUI/transform_adapter.py   loads and configures the transform script
    GUI/rpa_tab.py             RPA form filler (RPA-v4.py)
    GUI/rpa_adapter.py         loads and configures the RPA script
    GUI/attach_tab.py          RPA attach PDF only (rpa-attach-only.py)
    GUI/attach_adapter.py      loads and configures the attachment script
    GUI/runner.py              background thread + log streaming
    GUI/widgets.py             log console, form rows, shared tab behaviour

Run with:  python GUI.py     (or: python -m GUI)
"""

from GUI.app import main

if __name__ == "__main__":
    main()
