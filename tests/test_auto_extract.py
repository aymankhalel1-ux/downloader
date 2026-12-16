"""Auto-extract archives after download completion.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_auto_extract.py
"""

import os
import sys
import tarfile
import time
import zipfile
from pathlib import Path

from support import TEMP_HOME, Checker, load_downloader, make_app, read_state

dl = load_downloader()
check = Checker()

WORK = TEMP_HOME / "extract-work"
WORK.mkdir(parents=True, exist_ok=True)


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)


def wait_extract_done(app, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with app._extract_lock:
            if app._extracting == 0:
                return True
        time.sleep(0.05)
    return False


root, app = make_app(dl, worker=False, listener=False, tray=False)
try:
    root.update_idletasks()
    check.check("auto-extract defaults to on", app._auto_extract is True)

    # --- zip extraction contents, archive kept ---
    zpath = WORK / "bundle.zip"
    make_zip(zpath, {"hello.txt": "hello", "sub/inner.txt": "inner"})
    ok, msg = app._extract_archive(str(zpath))
    check.check("zip extracts successfully", ok)
    check.check("zip contents extracted beside archive",
                (WORK / "bundle" / "hello.txt").read_text() == "hello"
                and (WORK / "bundle" / "sub" / "inner.txt").read_text() == "inner")
    check.check("original archive kept after extraction", zpath.is_file())

    # --- folder collision numbering, never overwrite ---
    ok, msg = app._extract_archive(str(zpath))
    check.check("second extraction uses numbered folder",
                ok and (WORK / "bundle (1)" / "hello.txt").is_file())
    check.check("first extraction untouched",
                (WORK / "bundle" / "hello.txt").read_text() == "hello")

    # --- tar.gz extraction + compound stem ---
    src = WORK / "tar-src"
    src.mkdir(exist_ok=True)
    (src / "a.txt").write_text("aaa")
    tpath = WORK / "pack.tar.gz"
    with tarfile.open(tpath, "w:gz") as tf:
        tf.add(src / "a.txt", arcname="a.txt")
    ok, msg = app._extract_archive(str(tpath))
    check.check("tar.gz extracts into stem folder (no .tar in name)",
                ok and (WORK / "pack" / "a.txt").read_text() == "aaa")

    # --- corrupt archive: graceful failure, archive kept ---
    bad = WORK / "broken.zip"
    bad.write_bytes(b"this is not a zip file at all")
    ok, msg = app._extract_archive(str(bad))
    check.check("corrupt archive fails gracefully with Arabic status",
                not ok and "ما قدرناش نفك ضغط" in msg and bad.is_file())

    # --- traversal entries rejected (zip-slip) ---
    evil = WORK / "evil.zip"
    make_zip(evil, {"../escape.txt": "pwned", "ok.txt": "ok"})
    ok, msg = app._extract_archive(str(evil))
    check.check("zip traversal entry rejected",
                not ok and not (WORK / "escape.txt").exists()
                and not (TEMP_HOME / "escape.txt").exists())

    # --- tar traversal rejected too ---
    evil_tar = WORK / "evil.tar"
    with tarfile.open(evil_tar, "w") as tf:
        info = tarfile.TarInfo("../tar-escape.txt")
        data = b"pwned"
        info.size = len(data)
        import io
        tf.addfile(info, io.BytesIO(data))
    ok, msg = app._extract_archive(str(evil_tar))
    check.check("tar traversal entry rejected",
                not ok and not (WORK / "tar-escape.txt").exists())

    # --- rar/7z without 7-Zip: skipped with clear status ---
    original_find = dl.DownloadManagerApp._find_7zip
    dl.DownloadManagerApp._find_7zip = staticmethod(lambda: None)
    try:
        rpath = WORK / "movie.rar"
        rpath.write_bytes(b"Rar!fake")
        ok, msg = app._extract_archive(str(rpath))
        check.check("rar without 7-Zip skipped with clear status",
                    not ok and "7-Zip" in msg and rpath.is_file())
    finally:
        dl.DownloadManagerApp._find_7zip = original_find

    # --- kind detection ---
    check.check("archive kind detection",
                app._archive_kind("x.zip") == "zip"
                and app._archive_kind("x.tar.xz") == "tar"
                and app._archive_kind("x.7z") == "sevenzip"
                and app._archive_kind("x.mp4") is None
                and app._archive_kind("x.zip.part") is None)

    # --- job-completion integration: toggle on extracts, off does not ---
    job_zip = WORK / "jobfile.zip"
    make_zip(job_zip, {"inside.txt": "data"})
    job = {"id": 9001, "url": "https://example.invalid/jobfile.zip",
           "title": "jobfile.zip", "status": "done", "removed": False,
           "filepath": str(job_zip), "status_text": "اكتمل ✅"}
    app._maybe_auto_extract(job)
    check.check("extraction runs after job completion",
                wait_extract_done(app)
                and (WORK / "jobfile" / "inside.txt").read_text() == "data")
    check.check("job row updated after extraction",
                "تم فك الضغط" in job["status_text"])

    off_zip = WORK / "offfile.zip"
    make_zip(off_zip, {"inside.txt": "data"})
    app.auto_extract_var.set(False)
    app._on_auto_extract_changed()
    check.check("toggle off persists to state file",
                read_state().get("auto_extract") is False)
    job2 = dict(job, id=9002, title="offfile.zip", filepath=str(off_zip),
                status_text="اكتمل ✅")
    app._maybe_auto_extract(job2)
    time.sleep(0.3)
    check.check("toggle off means no extraction",
                not (WORK / "offfile").exists())
    app.auto_extract_var.set(True)
    app._on_auto_extract_changed()
    check.check("toggle back on persists to state file",
                read_state().get("auto_extract") is True)

    # --- shutdown waits while extraction is running ---
    app._shutdown_when_done = True
    app._shutdown_armed_done = True
    app.jobs = [dict(job, id=9003)]
    with app._extract_lock:
        app._extracting = 1
    app._maybe_shutdown()
    check.check("shutdown countdown blocked during extraction",
                app._shutdown_after_id is None)
    with app._extract_lock:
        app._extracting = 0
    app._shutdown_when_done = False
    app.jobs = []
finally:
    root.destroy()

sys.exit(check.finish())
