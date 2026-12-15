"""Shared helpers for Mini IDM's standalone test suites.

The suites intentionally use only local servers and mocks.  They do not
contact YouTube or any other live website, and they isolate the app state in
a temporary home directory.
"""

import json
import os
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMP_HOME = Path(tempfile.mkdtemp(prefix="mini-idm-tests-"))


class Checker:
    def __init__(self):
        self.passed = 0
        self.failed = 0

    def check(self, name, condition):
        ok = bool(condition)
        print(("PASS " if ok else "FAIL ") + name)
        if ok:
            self.passed += 1
        else:
            self.failed += 1
        return ok

    def finish(self):
        total = self.passed + self.failed
        print(f"\n{self.passed}/{total} PASS")
        return 0 if self.failed == 0 else 1


def load_downloader():
    """Import downloader.py with isolated state and a stub yt_dlp module.

    The real yt-dlp is not needed by these tests: media extraction is mocked
    where it is exercised.  requests remains a real dependency because the
    direct-download and proxy suites exercise the real HTTP client against
    local test servers.
    """
    os.environ["HOME"] = str(TEMP_HOME)
    os.environ["USERPROFILE"] = str(TEMP_HOME)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))

    yt_dlp = types.ModuleType("yt_dlp")

    class YoutubeDL:  # pragma: no cover - replaced by individual suites
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            return {"formats": []}

        def download(self, urls):
            return 0

    yt_dlp.YoutubeDL = YoutubeDL
    sys.modules["yt_dlp"] = yt_dlp

    import downloader

    return downloader


def state_path():
    return TEMP_HOME / ".miniidm_state.json"


def write_state(state):
    state_path().write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")


def read_state():
    return json.loads(state_path().read_text(encoding="utf-8"))


def make_app(dl, *, worker=False, listener=False, tray=False):
    """Create the Tk app, optionally suppressing background services.

    Suppressing a service only replaces the starter method during
    construction; the rest of the application object is the real one.
    """
    import tkinter as tk

    patches = {}
    if not worker:
        patches["_queue_worker"] = lambda self: None
    if not listener:
        patches["_start_extension_listener"] = lambda self: None
    if not tray:
        patches["_start_tray"] = lambda self: None

    originals = {}
    for name, replacement in patches.items():
        originals[name] = getattr(dl.DownloadManagerApp, name)
        setattr(dl.DownloadManagerApp, name, replacement)
    try:
        root = tk.Tk()
        root.withdraw()
        app = dl.DownloadManagerApp(root)
    finally:
        for name, original in originals.items():
            setattr(dl.DownloadManagerApp, name, original)
    return root, app
