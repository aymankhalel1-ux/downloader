"""Queue save/restore behavior.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_queue_persistence.py
"""

import sys
import time
from datetime import datetime, timedelta

from support import Checker, load_downloader, make_app, read_state, state_path, write_state

dl = load_downloader()
check = Checker()

# Seed a previous session before constructing the app.  The legacy
# schedule_at key (from versions that had a scheduler) must be ignored,
# and restored unfinished jobs must not silently start.
write_state(
    {
        "parts": 16,
        "cookies_browser": "brave",
        "proxy": "http://127.0.0.1:8080",
        "schedule_at": (datetime.now() + timedelta(hours=2)).isoformat(),
        "jobs": [
            {"url": "https://example.invalid/done.zip", "title": "done.zip",
             "status": "done", "progress": 12},
            {"url": "https://example.invalid/failed.zip", "title": "failed.zip",
             "status": "failed", "error": "boom"},
            {"url": "https://example.invalid/waiting.zip", "title": "waiting.zip",
             "status": "waiting", "progress": 25},
            {"url": "https://example.invalid/active.zip", "title": "active.zip",
             "status": "downloading", "progress": 40},
            {"url": "not-a-url", "status": "waiting"},
            "corrupt-entry",
        ],
    }
)

root, app = make_app(dl, worker=True, listener=False, tray=False)
try:
    root.update_idletasks()
    by_title = {job["title"]: job for job in app.jobs}
    check.check("valid saved jobs restored, corrupt entries skipped", len(app.jobs) == 4)
    check.check("done job restores as done at 100%",
                by_title["done.zip"]["status"] == "done"
                and by_title["done.zip"]["progress"] == 100.0)
    check.check("failed job restores as failed",
                by_title["failed.zip"]["status"] == "failed")
    check.check("waiting job restores paused, not waiting",
                by_title["waiting.zip"]["status"] == "paused")
    check.check("downloading job restores paused with progress kept",
                by_title["active.zip"]["status"] == "paused"
                and by_title["active.zip"]["progress"] == 40.0)

    time.sleep(0.45)
    root.update_idletasks()
    check.check("restored unfinished jobs do not auto-start",
                not app._active_jobs
                and by_title["waiting.zip"]["status"] == "paused"
                and by_title["active.zip"]["status"] == "paused")
    check.check("other saved settings survive job restore",
                app._parts_value == 16
                and app._cookies_browser == "brave"
                and app._proxy == "http://127.0.0.1:8080")

    added = app._new_job("https://example.invalid/new.zip")
    saved_urls = [job["url"] for job in read_state()["jobs"]]
    check.check("new job persisted immediately",
                "https://example.invalid/new.zip" in saved_urls)
    check.check("persisting jobs preserves unrelated state keys",
                read_state().get("cookies_browser") == "brave"
                and read_state().get("proxy") == "http://127.0.0.1:8080")

    # Select and delete the added job through the real UI command.
    for _ in range(50):
        root.update()
        if app.queue_tree.exists(str(added["id"])):
            break
        time.sleep(0.02)
    app.queue_tree.selection_set(str(added["id"]))
    app.delete_selected()
    saved_urls = [job["url"] for job in read_state()["jobs"]]
    check.check("deleted job removed from persisted queue",
                "https://example.invalid/new.zip" not in saved_urls)

    app.clear_finished()
    saved_statuses = [job["status"] for job in read_state()["jobs"]]
    check.check("clear-finished persists only unfinished jobs",
                saved_statuses == ["paused", "paused"])

    # Corrupt state file and corrupt job entries are handled gracefully.
    state_path().write_text("{not json", encoding="utf-8")
    check.check("corrupt state file loads as empty state",
                app._load_window_state() == {})
    before = len(app.jobs)
    app._restore_saved_jobs([None, 42, {"url": "ftp://example.invalid/x"}])
    check.check("corrupt saved-job entries are ignored", len(app.jobs) == before)
finally:
    root.destroy()

sys.exit(check.finish())
