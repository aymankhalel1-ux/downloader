"""Start-minimized-to-tray setting.

Ayman asked for the app to go straight to the tray (جنب الساعة) on
launch instead of staying open on the desktop.  The setting defaults
ON, lives as a checkable item in the الملف menu, and must never hide
the window when no tray icon exists.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_start_minimized.py
"""

import sys

from support import Checker, load_downloader, read_state, write_state

dl = load_downloader()
check = Checker()
decide = dl._should_start_hidden

# --- decision matrix (no GUI needed) ---
check.check("setting on + tray -> hidden",
            decide([], True, True) is True)
check.check("setting off + tray -> window shows",
            decide([], False, True) is False)
check.check("--tray autostart hides even with setting off",
            decide(["--tray"], False, True) is True)
check.check("no tray icon -> never hidden (setting on)",
            decide([], True, False) is False)
check.check("no tray icon -> never hidden (--tray)",
            decide(["--tray"], True, False) is False)


def make_app(tray_icon):
    """Real app with worker/listener suppressed and a fake tray.

    Unlike support.make_app the root is NOT withdrawn first, so the
    test can observe whether construction itself hid the window.
    tray_icon=None simulates pystray missing/failing.
    """
    import tkinter as tk

    patches = {
        "_queue_worker": lambda self: None,
        "_start_extension_listener": lambda self: None,
        "_start_tray": lambda self: setattr(self, "_tray_icon", tray_icon),
    }
    originals = {}
    for name, replacement in patches.items():
        originals[name] = getattr(dl.DownloadManagerApp, name)
        setattr(dl.DownloadManagerApp, name, replacement)
    try:
        root = tk.Tk()
        app = dl.DownloadManagerApp(root)
        root.update()
    finally:
        for name, original in originals.items():
            setattr(dl.DownloadManagerApp, name, original)
    return root, app


def menu_labels(app):
    labels = []
    end = app._file_menu.index("end")
    for i in range(end + 1):
        try:
            labels.append(app._file_menu.entrycget(i, "label"))
        except Exception:
            pass  # separators have no label
    return labels


# --- default ON: fresh state, tray present -> starts hidden ---
write_state({"jobs": []})
root, app = make_app(tray_icon=object())
check.check("default is ON", app._start_minimized is True)
check.check("fresh launch with tray starts hidden",
            root.state() == "withdrawn")
check.check("menu has the checkable item",
            dl._disp("البدء مصغّراً جنب الساعة") in menu_labels(app))
check.check("menu checkmark matches default",
            app._start_minimized_var.get() is True)

# --- toggling off persists; toggling back on persists ---
app._start_minimized_var.set(False)
app._on_start_minimized_changed()
root.update()
check.check("toggle off updates the setting",
            app._start_minimized is False)
check.check("toggle off is persisted",
            read_state().get("start_minimized") is False)
app._start_minimized_var.set(True)
app._on_start_minimized_changed()
root.update()
check.check("toggle on is persisted",
            read_state().get("start_minimized") is True)
root.destroy()

# --- saved OFF: window shows on launch, checkmark restored ---
write_state({"jobs": [], "start_minimized": False})
root, app = make_app(tray_icon=object())
check.check("saved OFF restored", app._start_minimized is False)
check.check("saved OFF -> window visible on launch",
            root.state() == "normal")
check.check("menu checkmark restored OFF",
            app._start_minimized_var.get() is False)
root.destroy()

# --- saved ON but no tray icon: window must show ---
write_state({"jobs": [], "start_minimized": True})
root, app = make_app(tray_icon=None)
check.check("no tray icon -> window visible despite setting ON",
            root.state() == "normal")
root.destroy()

# --- autostart --tray still hides with setting OFF ---
write_state({"jobs": [], "start_minimized": False})
old_argv = sys.argv
sys.argv = old_argv + ["--tray"]
try:
    root, app = make_app(tray_icon=object())
finally:
    sys.argv = old_argv
check.check("--tray autostart hides with setting OFF",
            root.state() == "withdrawn")
root.destroy()

sys.exit(check.finish())
