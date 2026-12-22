"""Live download info under the progress bar.

Percent, downloaded/total MB, speed in MB/s, and ETA in one Arabic
status line — for media (yt-dlp numbers) and direct files alike.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_progress_info.py
"""

import time

from support import Checker, load_downloader, make_app

dl = load_downloader()
check = Checker()
MB = 1024 * 1024

# --- formatting helpers ---
check.check("MB formatting one decimal", dl._fmt_mb(120.5 * MB) == "120.5")
check.check("MB formatting zero/None",
            dl._fmt_mb(0) == "0.0" and dl._fmt_mb(None) == "0.0")
check.check("speed MB/s", dl._fmt_speed(3.2 * MB) == "3.2 ميجا/ث")
check.check("speed KB/s when slow", dl._fmt_speed(50 * 1024) == "50 كيلو/ث")
check.check("speed unknown/zero is None",
            dl._fmt_speed(None) is None and dl._fmt_speed(0) is None)
check.check("ETA mm:ss", dl._fmt_eta(45) == "00:45"
            and dl._fmt_eta(605) == "10:05")
check.check("ETA hh:mm:ss over an hour", dl._fmt_eta(3723) == "01:02:03")
check.check("ETA unknown/negative is None",
            dl._fmt_eta(None) is None and dl._fmt_eta(-5) is None)
check.check("ETA zero is 00:00", dl._fmt_eta(0) == "00:00")

# --- full status line ---
line = dl._progress_line("جاري تحميل الفيديو", 120.5 * MB, 266 * MB,
                         3.2 * MB, 45)
check.check("full line format",
            line == "جاري تحميل الفيديو: 45.3% — 120.5 من 266.0 ميجا "
                    "— السرعة 3.2 ميجا/ث — المتبقي حوالي 00:45")
line = dl._progress_line("جاري التحميل", 10 * MB, 0, 2 * MB, None)
check.check("unknown total omits percent/total/ETA gracefully",
            line == "جاري التحميل — نزل 10.0 ميجا — السرعة 2.0 ميجا/ث")
line = dl._progress_line("جاري تحميل الصوت", 5 * MB, 10 * MB, None, None)
check.check("unknown speed/ETA omitted",
            line == "جاري تحميل الصوت: 50.0% — 5.0 من 10.0 ميجا")
line = dl._progress_line("تحميل متعدد (8 أجزاء)", 200 * MB, 100 * MB,
                         MB, 0)
check.check("percent capped at 100", ": 100.0%" in line)

# --- speed tracker with fake clock ---
tracker = dl._SpeedTracker(0)
check.check("tracker first update has no speed yet",
            tracker.update(0, now=100.0) is None)
speed = tracker.update(4 * MB, now=101.0)  # 4 MB in 1s
check.check("tracker measures bytes/sec", speed == 4 * MB)
speed = tracker.update(6 * MB, now=102.0)  # instant 2 MB/s, smoothed
check.check("tracker smooths jitter", 2 * MB < speed < 4 * MB)
check.check("tracker ignores too-short intervals",
            tracker.update(6 * MB, now=102.1) == speed)
eta = tracker.eta(6 * MB, 6 * MB + int(speed * 10))
check.check("tracker ETA from remaining/speed", eta is not None
            and abs(eta - 10) < 0.5)
check.check("tracker ETA None when done/unknown",
            tracker.eta(10 * MB, 10 * MB) is None
            and tracker.eta(10 * MB, 0) is None)
resumed = dl._SpeedTracker(50 * MB)
resumed.update(50 * MB, now=0.0)
speed = resumed.update(52 * MB, now=1.0)
check.check("resumed tracker does not spike from existing bytes",
            speed == 2 * MB)

# --- app integration: live label, concurrent suffix, throttle ---
root, app = make_app(dl, worker=False, listener=False, tray=False)
try:
    root.update_idletasks()
    job1 = app._new_job("https://example.com/a.mp4")
    job2 = app._new_job("https://example.com/b.mp4")
    with app._queue_lock:
        app._active_jobs.add(job1["id"])
        app._active_jobs.add(job2["id"])

    app._last_label_update = 0.0
    text1 = dl._progress_line("جاري تحميل الفيديو", 50 * MB, 100 * MB,
                              5 * MB, 10)
    app._set_job_progress(job1, text1, 50.0, live=True)
    root.update()
    check.check("row carries full live info", job1["status_text"] == text1)
    check.check("label shows first job + others suffix",
                app.status_label.cget("text") ==
                dl._disp(text1 + " — +1 تحميلات تانية شغالة"))

    # second job updating immediately must not steal/flicker the label
    text2 = dl._progress_line("جاري التحميل", 1 * MB, 10 * MB, MB, 9)
    app._set_job_progress(job2, text2, 10.0, live=True)
    root.update()
    check.check("label throttled, still first job",
                app.status_label.cget("text") ==
                dl._disp(text1 + " — +1 تحميلات تانية شغالة"))

    # after throttle window, label still anchored on first active job
    app._last_label_update = time.monotonic() - 1
    app._set_job_progress(job2, text2, 10.0, live=True)
    root.update()
    check.check("label stays on first active job, no flicker",
                app.status_label.cget("text") ==
                dl._disp(text1 + " — +1 تحميلات تانية شغالة"))

    # non-live message (completion/merging style) takes the label
    app._set_job_progress(job1, "جاري دمج الصوت والصورة...", 100)
    root.update()
    check.check("merging message unchanged",
                app.status_label.cget("text") == dl._disp("جاري دمج الصوت والصورة..."))
    check.check("live info cleared after non-live update",
                "_live_text" not in job1)
finally:
    root.destroy()

raise SystemExit(check.finish())
