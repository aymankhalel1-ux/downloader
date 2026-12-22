"""Arabic display shaping on Linux (Tkinter shows Arabic reversed).

_disp() shapes Arabic text for display on Linux only, using
arabic-reshaper + python-bidi when available.  The logical text is
what stays stored in job state, the state file, folder names and
compared values — shaping happens only where text is shown.
Windows and non-Arabic text are returned unchanged, and missing
libraries degrade to the original text instead of crashing.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_arabic_display.py
"""

import sys

from support import Checker, load_downloader, make_app, read_state, write_state

dl = load_downloader()
check = Checker()
disp = dl._disp

# --- platform gating ---
check.check("Windows: Arabic unchanged",
            disp("الملف", platform="win32") == "الملف")
check.check("macOS: Arabic unchanged",
            disp("الملف", platform="darwin") == "الملف")
shaped = disp("الملف", platform="linux")
libs_available = shaped != "الملف"
if libs_available:
    check.check("Linux: Arabic shaped (presentation forms)",
                shaped != "الملف"
                and all(0xFB50 <= ord(c) <= 0xFEFF for c in shaped))
    check.check("Linux: shaped text differs from reversed logical",
                shaped != "الملف"[::-1])
else:
    print("NOTE arabic-reshaper/python-bidi not installed; "
          "shaping checks skipped, fallback verified instead")
    check.check("Linux without libs: original text, no crash",
                shaped == "الملف")

# --- non-Arabic text never changes, even on Linux ---
for text in ("Fetch qualities", "⬇ Start download", "1080p",
             "/home/y/Downloads", "https://example.com/a.mp4",
             "Mini IDM 1.0", "45.3%", ""):
    check.check(f"Linux: unchanged {text!r}",
                disp(text, platform="linux") == text)
check.check("None passes through", disp(None, platform="linux") is None)
check.check("non-string passes through", disp(8, platform="linux") == 8)

# --- mixed text keeps numbers/paths readable ---
mixed = disp("مسار الحفظ: /home/y/Downloads", platform="linux")
check.check("mixed: path survives shaping",
            "home/y/Downloads" in mixed)
check.check("mixed: shaped on Linux" if libs_available
            else "mixed: fallback keeps original",
            (mixed != "مسار الحفظ: /home/y/Downloads")
            if libs_available
            else mixed == "مسار الحفظ: /home/y/Downloads")
multi = disp("سطر أول\nسطر تاني", platform="linux")
check.check("multiline: line count preserved",
            multi.count("\n") == 1 and len(multi.split("\n")) == 2)

# --- missing libraries degrade gracefully ---
saved_libs = dl._disp_libs
try:
    dl._disp_libs = False
    check.check("libs unavailable: original text",
                disp("الملف", platform="linux") == "الملف")
finally:
    dl._disp_libs = saved_libs

# --- logical text is never shaped in storage/comparisons ---
dl._apply_language("ar")
check.check("_tr stays logical", dl._tr("file_menu") == "الملف"
            and dl._tr("waiting") == "في الانتظار")
check.check("category folder names stay logical Arabic",
            dl.DownloadManagerApp._category_for(
                dl.DownloadManagerApp, "a.zip") == "مضغوط")

# --- live UI: widgets show shaped, job/state stay logical ---
write_state({"jobs": []})
root, app = make_app(dl)
try:
    root.update()
    check.check("window title is display-shaped",
                root.title() == disp("مدير التحميلات - Mini IDM"))
    check.check("buttons are display-shaped",
                app.fetch_btn.cget("text") == disp("جلب الجودات")
                and app.download_btn.cget("text")
                == disp("⬇ بدء التحميل"))
    check.check("status label is display-shaped",
                app.status_label.cget("text") == disp("جاهز للتحميل"))
    check.check("speed combo shows shaped no-limit",
                app.speed_combo.get() == disp("بدون حد"))
    app._on_speed_changed()
    check.check("shaped no-limit still parses as 0",
                app._speed_limit_mbps == 0.0)
    check.check("cookies combo shows shaped none",
                app.cookies_combo.get() == disp("بدون"))
    app._on_cookies_changed()
    check.check("shaped none still parses as no cookies",
                app._cookies_browser == "")

    job = app._new_job("https://example.com/a.mp4")
    root.update()
    check.check("job status_text stays logical",
                job["status_text"] == "في الانتظار"
                and job["quality"] == "تلقائي (أفضل جودة)")
    app._do_refresh_queue_ui()
    root.update()
    item = app.queue_tree.item(str(job["id"]))
    check.check("queue row shows shaped status",
                item["values"][0] == disp("في الانتظار"))
    check.check("state file keeps logical text only",
                "ﻒﻠﻤﻟﺍ" not in str(read_state()))

    # quality combo: shaped display, logical lookup
    app.available_qualities = {"فيديو - 1080p — حوالي 30 ميجا": "code1"}
    app._qualities_url = "https://example.com/v"
    app.quality_combo["values"] = [disp(k)
                                   for k in app.available_qualities]
    app.quality_combo.current(0)
    app.url_entry.insert(0, "https://example.com/v")
    app.start_download()
    root.update()
    picked = [j for j in app.jobs if j["url"].endswith("/v")]
    check.check("shaped quality selection resolves to logical label",
                len(picked) == 1
                and picked[0]["quality"]
                == "فيديو - 1080p — حوالي 30 ميجا"
                and picked[0]["format_code"] == "code1")

    # language switch round-trip with shaped combo values
    app._set_language("en")
    root.update()
    check.check("switch to English: combo translated logical",
                app.quality_combo.get()
                == "Video - 1080p — about 30 MB")
    app._set_language("ar")
    root.update()
    check.check("switch back: combo shaped Arabic again",
                app.quality_combo.get()
                == disp("فيديو - 1080p — حوالي 30 ميجا")
                and app.fetch_btn.cget("text") == disp("جلب الجودات"))
finally:
    root.destroy()
    dl._apply_language("ar")

sys.exit(check.finish())
