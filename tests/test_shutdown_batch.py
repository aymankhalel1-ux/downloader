"""Shutdown-when-done and batch-link behavior.

The GUI portion runs inside Tk's main loop because the queue worker posts
status updates back to the UI thread.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_shutdown_batch.py
"""

import sys
import threading
import time
from datetime import datetime, timedelta

from support import Checker, load_downloader, make_app, write_state

dl = load_downloader()
check = Checker()

# --- URL extraction (no GUI needed) ---
extract = dl.DownloadManagerApp._extract_urls
urls = extract(
    "see https://example.invalid/a.zip, and http://example.invalid/b.mp4.\n"
    "again https://example.invalid/a.zip"
)
check.check(
    "batch extraction dedupes and strips punctuation",
    urls == ["https://example.invalid/a.zip", "http://example.invalid/b.mp4"],
)

# An old state file may still carry a schedule_at key from versions that
# had a scheduler.  It must be ignored gracefully: no scheduler state on
# the app, and waiting jobs simply run normally.
write_state(
    {"schedule_at": (datetime.now() + timedelta(hours=2)).isoformat(), "jobs": []}
)
root, app = make_app(dl, worker=True, listener=False, tray=False)
finished = []
app._download_auto = lambda job: finished.append(job["url"])


def stage_batch():
    check.check(
        "old schedule_at state key ignored (no scheduler)",
        not hasattr(app, "_schedule_at")
        and not hasattr(app, "schedule_entry"),
    )
    added, skipped = app._add_urls_batch(
        [
            "https://example.invalid/one.zip",
            "https://example.invalid/one.zip",
            "https://example.invalid/two.mp4",
        ]
    )
    check.check("batch add counts added/skipped", (added, skipped) == (2, 1))
    added, skipped = app._add_urls_batch(["https://example.invalid/one.zip"])
    check.check("batch add skips already-queued URL", (added, skipped) == (0, 1))
    root.after(50, lambda: stage_batch_assert(time.time() + 5))


def stage_batch_assert(deadline):
    if len(finished) < 2 and time.time() < deadline:
        root.after(50, lambda: stage_batch_assert(deadline))
        return
    check.check(
        "batch jobs start immediately (nothing holds them)",
        len(finished) == 2,
    )
    check.check(
        "batch jobs complete through the queue",
        all(job["status"] == "done" for job in app.jobs),
    )
    stage_shutdown_matrix(0)


shutdown_cases = [
    ("shutdown: empty queue never fires", [], {}, False),
    ("shutdown: failed-only never fires", ["failed"], {}, False),
    ("shutdown: paused job blocks", ["done", "paused"], {}, False),
    ("shutdown: waiting job blocks", ["done", "waiting"], {}, False),
    ("shutdown: downloading job blocks", ["done", "downloading"], {}, False),
    ("shutdown: not armed blocks", ["done"], {"armed": False}, False),
    ("shutdown: disabled blocks", ["done"], {"enabled": False}, False),
    ("shutdown: done + failed fires", ["done", "failed"], {}, True),
    ("shutdown: all done fires", ["done", "done"], {}, True),
]
shutdown_started = []


def stage_shutdown_matrix(index):
    if index >= len(shutdown_cases):
        stage_countdown()
        return
    name, statuses, options, expected = shutdown_cases[index]
    shutdown_started.clear()
    app._start_shutdown_countdown = lambda: shutdown_started.append(True)
    # Hold the real queue worker so it cannot claim the synthetic waiting
    # job used only for the shutdown-condition matrix.
    app._concurrent_count = lambda: 0
    app.jobs = [
        {
            "id": i + 1,
            "url": f"https://example.invalid/{i}.zip",
            "status": status,
            "removed": False,
            "attempts": 0,
            "progress": 0.0,
            "title": f"{i}.zip",
            "status_text": status,
            "pause_event": threading.Event(),
        }
        for i, status in enumerate(statuses)
    ]
    app._shutdown_when_done = options.get("enabled", True)
    app._shutdown_armed_done = options.get("armed", True)
    app._shutdown_after_id = None
    app._maybe_shutdown()

    def assert_case():
        check.check(name, bool(shutdown_started) is expected)
        stage_shutdown_matrix(index + 1)

    root.after(80, assert_case)


def stage_countdown():
    # Countdown start/cancel without executing a real shutdown.
    app._bring_to_front = lambda: None
    app._start_shutdown_countdown = (
        dl.DownloadManagerApp._start_shutdown_countdown.__get__(app)
    )
    app._start_shutdown_countdown()
    check.check(
        "shutdown countdown starts at 60s",
        app._shutdown_after_id is not None and app._shutdown_seconds_left <= 60,
    )
    app._cancel_shutdown_countdown()
    check.check(
        "shutdown countdown can be cancelled", app._shutdown_after_id is None
    )

    command = dl.DownloadManagerApp._shutdown_command
    check.check(
        "Windows shutdown command",
        command("win32")[:4] == ["shutdown", "/s", "/t", "10"],
    )
    check.check("Linux shutdown command", command("linux") == ["systemctl", "poweroff"])
    root.destroy()


root.after(10, stage_batch)
root.mainloop()
sys.exit(check.finish())
