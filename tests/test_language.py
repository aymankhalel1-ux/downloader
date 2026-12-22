"""Arabic/English UI language support.

Arabic is the default; English is selectable from the File menu
(الملف ← اللغة / Language), applies immediately by rebuilding the UI,
and persists in the state file.  Category folder names on disk stay
Arabic in both languages.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_language.py
"""

import re
import sys

from support import Checker, load_downloader, make_app, read_state, write_state

dl = load_downloader()
check = Checker()
MB = 1024 * 1024

# --- translation table completeness ---
table = dl._STRINGS
check.check("table has entries", len(table) > 100)
check.check("every key has ar+en",
            all(set(v) == {"ar", "en"} and v["ar"] and v["en"]
                for v in table.values()))
check.check("placeholders match ar/en",
            all(set(re.findall(r"\{(\w+)\}", v["ar"]))
                == set(re.findall(r"\{(\w+)\}", v["en"]))
                for v in table.values()))
check.check("missing key falls back to key, no crash",
            dl._tr("no_such_key_xyz") == "no_such_key_xyz")
check.check("bad language falls back to Arabic",
            dl._apply_language("fr") == "ar" and dl._LANG == "ar")


def menu_labels(menu):
    labels = []
    for i in range(menu.index("end") + 1):
        if menu.type(i) != "separator":
            labels.append(menu.entrycget(i, "label"))
    return labels


# --- default Arabic on fresh state ---
write_state({"jobs": []})
root, app = make_app(dl)
try:
    root.update()
    check.check("default language is Arabic", app.language == "ar")
    check.check("Arabic window title",
                root.title() == dl._disp("مدير التحميلات - Mini IDM"))
    check.check("Arabic buttons",
                app.fetch_btn.cget("text") == dl._disp("جلب الجودات")
                and app.download_btn.cget("text") == dl._disp("⬇ بدء التحميل"))
    check.check("Arabic status", app.status_label.cget("text")
                == dl._disp("جاهز للتحميل"))
    check.check("File menu has language submenu",
                dl._disp("اللغة / Language") in menu_labels(app._file_menu)
                and menu_labels(app._language_menu)
                == [dl._disp("العربية"), "English"])
    check.check("Arabic queue headings",
                app.queue_tree.heading("#0")["text"] == dl._disp("الرابط / الاسم")
                and app.queue_tree.heading("status")["text"] == dl._disp("الحالة"))
    check.check("Arabic progress line unchanged",
                dl._progress_line("جاري تحميل الفيديو", 120.5 * MB,
                                  266 * MB, 3.2 * MB, 45)
                == "جاري تحميل الفيديو: 45.3% — 120.5 من 266.0 ميجا "
                   "— السرعة 3.2 ميجا/ث — المتبقي حوالي 00:45")

    # state that must survive the switch
    app.url_entry.insert(0, "https://example.com/video")
    job = app._new_job("https://example.com/a.mp4")
    app.available_qualities = {"فيديو - 1080p — حوالي 30 ميجا": "code1",
                               "صوت فقط (أفضل جودة) — حوالي 3 ميجا": "code2"}
    app.quality_combo["values"] = list(app.available_qualities)
    app.quality_combo.set("فيديو - 1080p — حوالي 30 ميجا")
    root.update()

    # --- switch to English: immediate ---
    app._set_language("en")
    root.update()
    check.check("language is English", app.language == "en"
                and dl._LANG == "en")
    check.check("English window title",
                root.title() == "Mini IDM - Download Manager")
    check.check("English buttons",
                app.fetch_btn.cget("text") == "Fetch qualities"
                and app.download_btn.cget("text") == "⬇ Start download")
    check.check("English File menu",
                "File" not in menu_labels(app._file_menu)  # cascade label
                and "Exit" in menu_labels(app._file_menu)
                and dl._disp("Language / اللغة") in menu_labels(app._file_menu))
    check.check("English queue headings",
                app.queue_tree.heading("#0")["text"] == "Link / Name"
                and app.queue_tree.heading("status")["text"] == "Status"
                and app.queue_tree.heading("progress")["text"]
                == "Progress")
    check.check("URL entry preserved across switch",
                app.url_entry.get() == "https://example.com/video")
    check.check("job status/quality translated",
                job["status_text"] == "Waiting"
                and job["quality"] == "Automatic (best quality)")
    check.check("quality combo translated",
                app.quality_combo.get()
                == "Video - 1080p — about 30 MB"
                and app.available_qualities.get(
                    "Audio only (best quality) — about 3 MB") == "code2")
    check.check("speed/cookies combos translated",
                app.speed_combo.get() == "No limit"
                and app.cookies_combo.get() == "None")
    check.check("English progress line",
                dl._progress_line(
                    dl._tr("downloading_kind", kind=dl._tr("kind_video")),
                    120.5 * MB, 266 * MB, 3.2 * MB, 45)
                == "Downloading video: 45.3% — 120.5 of 266.0 MB "
                   "— Speed 3.2 MB/s — Remaining about 00:45")
    check.check("English speed/size formatting",
                dl._fmt_speed(50 * 1024) == "50 KB/s"
                and app._format_size(30 * MB) == "about 30 MB"
                and app._format_size(0) == "Size unknown")
    check.check("English persisted", read_state().get("language") == "en")
    check.check("category folders stay Arabic on disk",
                "مضغوط" in app.CATEGORY_EXTS
                and app._category_for("a.zip") == "مضغوط"
                and app._category_for("a.mp4") == "فيديو")

    # settings handlers speak English now
    app._on_categorize_changed()
    root.update()
    check.check("settings feedback in English",
                "Auto-sort" in app.status_label.cget("text"))
    app._set_speed_limit(0)
    root.update()
    check.check("speed feedback in English",
                app.status_label.cget("text") == "Speed limit: none")

    # --- switch back to Arabic ---
    app._set_language("ar")
    root.update()
    check.check("back to Arabic immediately",
                app.language == "ar"
                and app.fetch_btn.cget("text") == dl._disp("جلب الجودات")
                and job["status_text"] == "في الانتظار")
    check.check("Arabic persisted", read_state().get("language") == "ar")
    check.check("quality combo back to Arabic",
                app.quality_combo.get()
                == dl._disp("فيديو - 1080p — حوالي 30 ميجا"))
finally:
    root.destroy()

# --- saved English is restored on launch ---
write_state({"jobs": [], "language": "en"})
root, app = make_app(dl)
try:
    root.update()
    check.check("saved English restored at launch",
                app.language == "en"
                and app.fetch_btn.cget("text") == "Fetch qualities"
                and app._language_var.get() == "en")
finally:
    root.destroy()

# --- invalid saved language falls back to Arabic ---
write_state({"jobs": [], "language": "xx"})
root, app = make_app(dl)
try:
    root.update()
    check.check("invalid saved language -> Arabic",
                app.language == "ar"
                and app.fetch_btn.cget("text") == dl._disp("جلب الجودات"))
finally:
    root.destroy()
    dl._apply_language("ar")

sys.exit(check.finish())
