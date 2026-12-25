import getpass
import hashlib
import hmac
import http.server
import ipaddress
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tarfile
import threading
import time
import tkinter as tk
import urllib.parse
import zipfile
from tkinter import ttk, filedialog, messagebox
from concurrent.futures import ThreadPoolExecutor
import requests


def _yt_dlp_update_dir():
    """مجلد نسخة yt-dlp المحدّثة في بيانات المستخدم.

    النسخة المثبتة (exe/.deb) فيها yt-dlp مدمجة وقت البناء وبتقدم مع
    الوقت، فالتحديث التلقائي بينزّل نسخة أحدث هنا، وعند بدء البرنامج
    بنحط المجلد ده قبل النسخة المدمجة في مسار البحث فيشتغل الجديد."""
    return os.path.join(os.path.expanduser("~"), ".miniidm", "yt-dlp-update")


def _activate_updated_yt_dlp():
    """يفعّل نسخة yt-dlp المحدّثة لو موجودة وسليمة الشكل.

    لازم يتنادى قبل import yt_dlp. لو النسخة المحدّثة ناقصة أو بايظة
    بنتجاهلها وبتشتغل المدمجة عادي — التحديث ما يعطّلش البرنامج."""
    try:
        update_dir = _yt_dlp_update_dir()
        if os.path.isfile(os.path.join(update_dir, "yt_dlp", "__init__.py")) \
                and update_dir not in sys.path:
            sys.path.insert(0, update_dir)
            return True
    except Exception:
        pass
    return False


_activate_updated_yt_dlp()
import yt_dlp  # noqa: E402

# أيقونة جنب الساعة (System Tray) — اختيارية: لو المكتبة مش موجودة
# البرنامج بيشتغل عادي بس قفل النافذة بيقفل البرنامج خالص
try:
    import pystray
    from PIL import Image, ImageDraw
    _TRAY_AVAILABLE = True
except Exception:
    pystray = None
    Image = None
    ImageDraw = None
    _TRAY_AVAILABLE = False


# منافذ المستمع المحلي: بنجرّب 8765 الأول، ولو مشغول (مثلاً نسخة
# البرنامج شغالة في حساب ويندوز تاني على نفس الجهاز) بناخد أول منفذ
# فاضي بعده لحد 8779 — كده كل حساب ويندوز له نسخته المستقلة.
EXTENSION_PORT_MIN = 8765
EXTENSION_PORT_MAX = 8779

# ================= اللغة / Language =================
# العربية هي الافتراضية، والإنجليزية اختيار من قائمة «الملف» ← «اللغة».
# كل نص بيظهر للمستخدم بيعدي على _tr() بمفتاح من الجدول ده، فتبديل
# اللغة بيغيّر الواجهة والرسائل فوراً من غير إعادة تشغيل. أسماء
# مجلدات التصنيف على القرص بتفضل عربية دايماً (مضغوط/برامج/فيديو...)
# عشان المجلدات الموجودة ما تتسماش من جديد.
_LANG = "ar"
_LANGUAGES = ("ar", "en")

_STRINGS = {
    "window_title": {"ar": "مدير التحميلات - Mini IDM",
                     "en": "Mini IDM - Download Manager"},
    "speed_mb": {"ar": "{value} ميجا/ث", "en": "{value} MB/s"},
    "speed_kb": {"ar": "{value} كيلو/ث", "en": "{value} KB/s"},
    "progress_of": {"ar": "{done} من {total} ميجا",
                    "en": "{done} of {total} MB"},
    "progress_downloaded": {"ar": "نزل {done} ميجا",
                            "en": "downloaded {done} MB"},
    "progress_speed": {"ar": "السرعة {speed}", "en": "Speed {speed}"},
    "progress_eta": {"ar": "المتبقي حوالي {eta}",
                     "en": "Remaining about {eta}"},
    # القائمة والواجهة الرئيسية
    "file_menu": {"ar": "الملف", "en": "File"},
    "minimize_bg": {"ar": "تصغير (يفضل شغال في الخلفية)",
                    "en": "Minimize (keep running in background)"},
    "start_minimized": {"ar": "البدء مصغّراً جنب الساعة",
                        "en": "Start minimized in the system tray"},
    "speed_limit_menu": {"ar": "حد السرعة", "en": "Speed limit"},
    "no_limit_menu": {"ar": "بلا حد", "en": "No limit"},
    "language_menu": {"ar": "اللغة / Language", "en": "Language / اللغة"},
    "exit_app": {"ar": "خروج نهائي", "en": "Exit"},
    "language_changed": {"ar": "اللغة: العربية ✅",
                         "en": "Language: English ✅"},
    "url_frame": {"ar": "رابط التحميل (فيديو أو ملف مباشر)",
                  "en": "Download link (video or direct file)"},
    "fetch_qualities": {"ar": "جلب الجودات", "en": "Fetch qualities"},
    "paste": {"ar": "📋 لصق", "en": "📋 Paste"},
    "quality_label": {"ar": "الجودة (للفيديو):", "en": "Quality (video):"},
    "quality_placeholder": {
        "ar": "اختر الجودة بعد جلبها (أو اتركه للروابط المباشرة)",
        "en": "Choose a quality after fetching (or leave for direct links)"},
    "parts_label": {"ar": "عدد الأجزاء:", "en": "Parts:"},
    "concurrent_label": {"ar": "تحميلات في نفس الوقت:",
                         "en": "Simultaneous downloads:"},
    "speed_limit_label": {"ar": "حد السرعة (ميجا/ث):",
                          "en": "Speed limit (MB/s):"},
    "no_limit": {"ar": "بدون حد", "en": "No limit"},
    "categorize": {"ar": "تصنيف تلقائي في مجلدات",
                   "en": "Auto-sort into folders"},
    "shutdown_after": {"ar": "إطفاء الجهاز بعد انتهاء التحميلات",
                       "en": "Shut down PC after downloads finish"},
    "cancel_shutdown": {"ar": "إلغاء الإطفاء", "en": "Cancel shutdown"},
    "auto_extract": {"ar": "فك الضغط التلقائي بعد التحميل",
                     "en": "Auto-extract archives after download"},
    "cookies_label": {"ar": "كوكيز المتصفح:", "en": "Browser cookies:"},
    "none": {"ar": "بدون", "en": "None"},
    "proxy_label": {"ar": "البروكسي:", "en": "Proxy:"},
    "apply_proxy": {"ar": "تطبيق البروكسي", "en": "Apply proxy"},
    "save_path_label": {"ar": "مسار الحفظ:", "en": "Save folder:"},
    "change_path": {"ar": "تغيير المسار", "en": "Change folder"},
    "open_folder": {"ar": "📂 فتح المجلد", "en": "📂 Open folder"},
    "download_status_frame": {"ar": "حالة التحميل", "en": "Download status"},
    "ready": {"ar": "جاهز للتحميل", "en": "Ready to download"},
    "start_download": {"ar": "⬇ بدء التحميل", "en": "⬇ Start download"},
    "pause": {"ar": "⏸ إيقاف مؤقت", "en": "⏸ Pause"},
    "resume": {"ar": "▶ متابعة", "en": "▶ Resume"},
    "retry": {"ar": "🔄 إعادة المحاولة", "en": "🔄 Retry"},
    "delete": {"ar": "🗑 حذف", "en": "🗑 Delete"},
    "clear_done": {"ar": "🧹 مسح المكتمل", "en": "🧹 Clear finished"},
    "batch_links": {"ar": "📋 روابط متعددة", "en": "📋 Multiple links"},
    "downloads_list": {"ar": "🔽 قائمة التحميلات", "en": "🔽 Downloads list"},
    "downloads_list_up": {"ar": "🔼 قائمة التحميلات",
                          "en": "🔼 Downloads list"},
    "col_name": {"ar": "الرابط / الاسم", "en": "Link / Name"},
    "col_status": {"ar": "الحالة", "en": "Status"},
    "col_percent": {"ar": "النسبة", "en": "Progress"},
    "autostart": {"ar": "🚀 تشغيل مع ويندوز (مستخبي جنب الساعة)",
                  "en": "🚀 Start with Windows (hidden in tray)"},
    "about_btn": {"ar": "ℹ️ عن البرنامج", "en": "ℹ️ About"},
    "developer_line": {"ar": "المطوّر: أيمن خليل — aymankhalel@hotmail.com",
                       "en": "Developer: Ayman Khalil — aymankhalel@hotmail.com"},
    # عن البرنامج
    "about_title": {"ar": "عن البرنامج", "en": "About"},
    "about_intro": {
        "ar": "Mini IDM — مدير التحميلات\nالإصدار 1.0\n\n"
              "المطوّر: أيمن خليل\nالبريد الإلكتروني:\n"
              "aymankhalel@hotmail.com\naymankhalel1@gmail.com\n\n",
        "en": "Mini IDM — Download Manager\nVersion 1.0\n\n"
              "Developer: Ayman Khalil\nEmail:\n"
              "aymankhalel@hotmail.com\naymankhalel1@gmail.com\n\n"},
    "about_ext_on": {
        "ar": "إضافة المتصفح: شغالة ✅ (افتح أي فيديو ودوس زرار التحميل)\n"
              "منفذ الاتصال بالإضافة: {port} — حساب ويندوز: {username}",
        "en": "Browser extension: working ✅ (open any video and press "
              "the download button)\nExtension connection port: {port} — "
              "Windows account: {username}"},
    "about_ext_off": {
        "ar": "إضافة المتصفح: مش شغالة (كل المنافذ {min}-{max} مشغولة)",
        "en": "Browser extension: not working (all ports {min}-{max} "
              "are busy)"},
    "about_tray": {
        "ar": "\n\nقفل النافذة بيستخبى البرنامج جنب الساعة ويكمّل شغل "
              "في الخلفية.\nالإغلاق الحقيقي: كليك يمين على الأيقونة "
              "← إغلاق البرنامج.\nالبرنامج بيبدأ مصغّراً جنب الساعة — "
              "تقدر تلغي ده من قائمة الملف.",
        "en": "\n\nClosing the window hides the app in the system tray "
              "and it keeps working in the background.\nTo exit for "
              "real: right-click the tray icon → Exit app.\nThe app "
              "starts minimized in the tray — you can turn that off "
              "from the File menu."},
    "unknown": {"ar": "غير معروف", "en": "unknown"},
    # رسائل عامة
    "notice": {"ar": "تنبيه", "en": "Notice"},
    "error": {"ar": "خطأ", "en": "Error"},
    "info": {"ar": "معلومة", "en": "Info"},
    "save_path_status": {"ar": "مسار الحفظ: {folder}",
                         "en": "Save folder: {folder}"},
    "clipboard_empty": {"ar": "الحافظة فاضية أو مفيش نص منسوخ.",
                        "en": "The clipboard is empty or has no copied text."},
    "folder_missing": {"ar": "المجلد غير موجود:\n{folder}",
                       "en": "Folder does not exist:\n{folder}"},
    "open_folder_failed": {"ar": "تعذر فتح المجلد:\n{error}",
                           "en": "Could not open the folder:\n{error}"},
    # فك الضغط التلقائي
    "unsafe_path": {"ar": "فيه مسار غير آمن جوه الملف المضغوط",
                    "en": "Unsafe path inside the archive"},
    "sevenzip_failed": {"ar": "7-Zip ما قدرش يفك الملف",
                        "en": "7-Zip could not extract the file"},
    "extract_unsupported": {"ar": "تخطينا فك ضغط {name}: نوع مش مدعوم",
                            "en": "Skipped extracting {name}: unsupported type"},
    "extract_no_7zip": {
        "ar": "اكتمل التحميل ✅ — تخطينا فك ضغط {name}: "
              "برنامج 7-Zip مش متثبت على الجهاز",
        "en": "Download completed ✅ — skipped extracting {name}: "
              "7-Zip is not installed on this PC"},
    "extract_unknown_reason": {"ar": "سبب غير معروف",
                               "en": "unknown reason"},
    "extract_password": {"ar": "الملف محمي بكلمة سر",
                         "en": "the file is password-protected"},
    "extract_failed": {
        "ar": "اكتمل التحميل ✅ — ما قدرناش نفك ضغط {name} "
              "({reason})، الملف المضغوط زي ما هو",
        "en": "Download completed ✅ — could not extract {name} "
              "({reason}); the archive is unchanged"},
    "extract_done_msg": {"ar": "تم فك ضغط {name} في مجلد «{folder}» ✅",
                         "en": "Extracted {name} into folder “{folder}” ✅"},
    "extracting_status": {"ar": "اكتمل ✅ — جاري فك الضغط...",
                          "en": "Completed ✅ — extracting..."},
    "extracted_status": {"ar": "اكتمل ✅ — تم فك الضغط",
                         "en": "Completed ✅ — extracted"},
    "completed_status": {"ar": "اكتمل ✅", "en": "Completed ✅"},
    "extracted_stem": {"ar": "مفكوك", "en": "extracted"},
    # إضافة المتصفح
    "listener_rejected": {"ar": "طلب مرفوض — المستمع ده للإضافة بس",
                          "en": "Request rejected — this listener is for "
                                "the extension only"},
    "pairing_required": {
        "ar": "الإضافة مش مربوطة بالبرنامج لسه — افتح Mini IDM ← "
              "الملف ← ربط الإضافة، وانسخ كود الربط والصقه في نافذة "
              "الإضافة مرة واحدة",
        "en": "The extension is not paired with the app yet — open "
              "Mini IDM → File → Pair extension, copy the pairing code "
              "and paste it into the extension popup once"},
    "pairing_menu": {"ar": "ربط الإضافة (كود الربط)",
                     "en": "Pair extension (pairing code)"},
    "pairing_title": {"ar": "ربط إضافة المتصفح",
                      "en": "Pair the browser extension"},
    "pairing_text": {
        "ar": "انسخ كود الربط ده والصقه مرة واحدة في نافذة إضافة "
              "Mini IDM في المتصفح (خانة «كود الربط») ودوس حفظ.\n"
              "الكود ده سرّي وخاص بحسابك — ما تبعتوش لحد.\n"
              "لو عملت كود جديد، الإضافة هتحتاج الربط من تاني.",
        "en": "Copy this pairing code and paste it once into the "
              "Mini IDM extension popup (the “Pairing code” field), "
              "then press Save.\nThis code is secret and personal — "
              "do not share it.\nGenerating a new code means pairing "
              "the extension again."},
    "pairing_copy": {"ar": "📋 نسخ الكود", "en": "📋 Copy code"},
    "pairing_copied": {"ar": "اتنسخ كود الربط ✅ الصقه في نافذة الإضافة",
                       "en": "Pairing code copied ✅ Paste it into the "
                             "extension popup"},
    "pairing_regen": {"ar": "عمل كود جديد", "en": "Generate a new code"},
    "pairing_regen_confirm": {
        "ar": "عمل كود جديد هيقطع ربط الإضافة الحالي، وهتحتاج تلصق "
              "الكود الجديد فيها. أكمل؟",
        "en": "A new code will disconnect the currently paired "
              "extension; you will need to paste the new code into "
              "it. Continue?"},
    "private_url_blocked": {
        "ar": "الرابط ده بيوجّه لعنوان داخلي/محلي — اترفض للحماية",
        "en": "This link points to a private/local address — "
              "blocked for safety"},
    "rate_limited": {"ar": "طلبات كتير في وقت قصير — استنى لحظة وجرّب تاني",
                     "en": "Too many requests in a short time — wait a "
                           "moment and try again"},
    "ytdlp_update_menu": {"ar": "تحديث yt-dlp تلقائياً",
                          "en": "Update yt-dlp automatically"},
    "ytdlp_updated": {
        "ar": "اتحدّث yt-dlp لنسخة {version} ✅ هيشتغل من المرة الجاية "
              "اللي تفتح فيها البرنامج",
        "en": "yt-dlp updated to {version} ✅ It will take effect the "
              "next time you open the app"},
    "ytdlp_update_failed": {
        "ar": "ما قدرناش نحدّث yt-dlp دلوقتي — هنحاول تاني بعدين، "
              "والتحميل شغال بالنسخة الحالية",
        "en": "Could not update yt-dlp now — we will retry later; "
              "downloads keep working with the current version"},
    "post_only": {"ar": "العملية دي POST بس",
                  "en": "This operation is POST only"},
    "unknown_path": {"ar": "مسار غير معروف", "en": "Unknown path"},
    "shown_msg": {"ar": "تم إظهار البرنامج", "en": "App shown"},
    "alt_port_status": {
        "ar": "الاتصال بالإضافة على منفذ بديل {port} "
              "(حساب {username}) — الإضافة هتلاقيه لوحدها",
        "en": "Extension connection on alternative port {port} "
              "(account {username}) — the extension will find it"},
    "invalid_link": {"ar": "رابط غير صالح", "en": "Invalid link"},
    "already_queued": {"ar": "الرابط موجود في الطابور بالفعل",
                       "en": "Link is already in the queue"},
    "link_received": {"ar": "وصل رابط من المتصفح 🌐",
                      "en": "Link received from browser 🌐"},
    "added_queue_ok": {"ar": "تمت الإضافة إلى الطابور ✅",
                       "en": "Added to queue ✅"},
    "link_sent_choose": {
        "ar": "تم إرسال الرابط إلى البرنامج — اختر الجودة ودوس بدء التحميل",
        "en": "Link sent to the app — choose a quality and press "
              "Start download"},
    "link_received_press": {"ar": "وصل رابط من المتصفح — دوس بدء التحميل",
                            "en": "Link received from browser — press "
                                  "Start download"},
    "fetching_qualities": {"ar": "جاري جلب الجودات المتاحة...",
                           "en": "Fetching available qualities..."},
    # الطابور وحالات التحميل
    "auto_best": {"ar": "تلقائي (أفضل جودة)",
                  "en": "Automatic (best quality)"},
    "waiting": {"ar": "في الانتظار", "en": "Waiting"},
    "downloading": {"ar": "جاري التحميل...", "en": "Downloading..."},
    "completed_title": {"ar": "اكتمل ✅: {title}",
                        "en": "Completed ✅: {title}"},
    "paused_status": {"ar": "متوقف مؤقتاً ⏸", "en": "Paused ⏸"},
    "paused_msg": {"ar": "تم الإيقاف المؤقت", "en": "Paused"},
    "retrying": {"ar": "إعادة محاولة ({attempt}/{max})...",
                 "en": "Retrying ({attempt}/{max})..."},
    "failed_status": {"ar": "فشل ❌: {error}", "en": "Failed ❌: {error}"},
    "failed_msg": {"ar": "فشل التحميل", "en": "Download failed"},
    "shutdown_cancelled_new_job": {
        "ar": "اتلغى إطفاء الجهاز عشان اتضاف تحميل جديد",
        "en": "Shutdown cancelled because a new download was added"},
    "more_active": {"ar": " — +{count} تحميلات تانية شغالة",
                    "en": " — +{count} more downloads running"},
    # الإعدادات
    "parts_status": {"ar": "عدد أجزاء التحميل: {value}",
                     "en": "Download parts: {value}"},
    "concurrent_status": {
        "ar": "تحميلات في نفس الوقت: {value} (بيتطبق على المهام الجديدة)",
        "en": "Simultaneous downloads: {value} (applies to new tasks)"},
    "speed_status": {"ar": "حد السرعة: {value} ميجا/ثانية",
                     "en": "Speed limit: {value} MB/s"},
    "speed_status_none": {"ar": "حد السرعة: بدون حد",
                          "en": "Speed limit: none"},
    "categorize_on": {"ar": "التصنيف التلقائي في مجلدات: شغال ✅",
                      "en": "Auto-sort into folders: on ✅"},
    "categorize_off": {"ar": "التصنيف التلقائي: مقفول — كل حاجة في مسار الحفظ",
                       "en": "Auto-sort: off — everything goes to the "
                             "save folder"},
    "start_min_on": {
        "ar": "البدء مصغّراً جنب الساعة: شغال ✅ — البرنامج هيفتح مستخبي "
              "جنب الساعة",
        "en": "Start minimized in tray: on ✅ — the app will open "
              "hidden in the tray"},
    "start_min_off": {
        "ar": "البدء مصغّراً جنب الساعة: مقفول — النافذة هتظهر على "
              "سطح المكتب عند الفتح",
        "en": "Start minimized in tray: off — the window will show "
              "on the desktop at launch"},
    "auto_extract_on": {"ar": "فك الضغط التلقائي بعد التحميل: شغال ✅",
                        "en": "Auto-extract after download: on ✅"},
    "auto_extract_off": {
        "ar": "فك الضغط التلقائي: مقفول — الملفات المضغوطة هتفضل زي ما هي",
        "en": "Auto-extract: off — archives stay as they are"},
    "cookies_status": {
        "ar": "كوكيز المتصفح: {label} ✅ — للمواقع اللي محتاجة تسجيل دخول. "
              "لو فشل جلب الجودات اقفل المتصفح وجرّب تاني",
        "en": "Browser cookies: {label} ✅ — for sites that need "
              "sign-in. If fetching qualities fails, close the browser "
              "and try again"},
    "cookies_none": {"ar": "كوكيز المتصفح: بدون",
                     "en": "Browser cookies: none"},
    "proxy_invalid_msg": {
        "ar": "صيغة البروكسي غلط.\nاكتبه زي: http://127.0.0.1:8080\n"
              "أو: socks5://127.0.0.1:1080\n"
              "أو سيب الخانة فاضية لو مش عايز بروكسي.",
        "en": "Invalid proxy format.\nWrite it like: "
              "http://127.0.0.1:8080\nor: socks5://127.0.0.1:1080\n"
              "or leave the field empty for no proxy."},
    "proxy_invalid_status": {"ar": "صيغة البروكسي غلط — ما اتطبقش",
                             "en": "Invalid proxy format — not applied"},
    "proxy_status": {"ar": "البروكسي: {value} ✅", "en": "Proxy: {value} ✅"},
    "proxy_none": {"ar": "البروكسي: بدون", "en": "Proxy: none"},
    "cookies_failed": {
        "ar": "تعذر استخدام كوكيز المتصفح (اقفله وجرّب تاني) "
              "— كملنا من غيرها",
        "en": "Could not use browser cookies (close it and try again) "
              "— continued without them"},
    # إطفاء الجهاز
    "shutdown_on": {
        "ar": "إطفاء الجهاز بعد انتهاء التحميلات: مفعّل ✅ "
              "(هيظهر عدّ تنازلي 60 ثانية تقدر تلغيه)",
        "en": "Shut down after downloads finish: on ✅ "
              "(a 60-second countdown will appear; you can cancel it)"},
    "shutdown_off": {"ar": "إطفاء الجهاز بعد انتهاء التحميلات: مقفول",
                     "en": "Shut down after downloads finish: off"},
    "shutdown_countdown": {
        "ar": "اكتملت التحميلات ✅ — هيتم إطفاء الجهاز بعد "
              "{seconds} ثانية (دوس «إلغاء الإطفاء» لو عايز توقفه)",
        "en": "Downloads completed ✅ — the PC will shut down in "
              "{seconds} seconds (press “Cancel shutdown” to stop it)"},
    "shutdown_cancelled": {"ar": "اتلغى إطفاء الجهاز ✅",
                           "en": "Shutdown cancelled ✅"},
    "shutdown_comment": {"ar": "Mini IDM: اكتملت التحميلات",
                         "en": "Mini IDM: downloads completed"},
    "shutting_down": {"ar": "جاري إطفاء الجهاز...", "en": "Shutting down..."},
    "shutdown_failed": {"ar": "معرفتش أطفي الجهاز: {error}",
                        "en": "Could not shut down: {error}"},
    # روابط متعددة
    "batch_added": {"ar": "اتضاف {added} رابط للطابور",
                    "en": "Added {added} links to the queue"},
    "batch_skipped": {"ar": "واتخطى {skipped} (مكرر أو موجود أصلاً)",
                      "en": "skipped {skipped} (duplicate or already queued)"},
    "batch_best": {"ar": "الفيديوهات هتنزل بأفضل جودة تلقائياً",
                   "en": "Videos will download in best quality automatically"},
    "batch_title": {"ar": "روابط متعددة", "en": "Multiple links"},
    "batch_label": {"ar": "الصق الروابط هنا (رابط في كل سطر):",
                    "en": "Paste links here (one per line):"},
    "batch_none": {"ar": "مفيش روابط صالحة في النص ده.",
                   "en": "No valid links in this text."},
    "batch_add_all": {"ar": "⬇ إضافة الكل", "en": "⬇ Add all"},
    "cancel": {"ar": "إلغاء", "en": "Cancel"},
    # استرجاع الجلسة
    "restored_paused": {"ar": "متوقف مؤقتاً ⏸ — دوس متابعة عشان يكمل",
                        "en": "Paused ⏸ — press Resume to continue"},
    "restored_msg": {
        "ar": "رجعنا {count} تحميل ما كملش من الجلسة اللي فاتت "
              "— حدد التحميل ودوس ▶ متابعة عشان يكمل من مكان ما وقف",
        "en": "Restored {count} unfinished downloads from the last "
              "session — select one and press ▶ Resume to continue "
              "where it stopped"},
    # أيقونة الساعة والتشغيل مع ويندوز
    "tray_open": {"ar": "فتح البرنامج", "en": "Open app"},
    "tray_exit": {"ar": "إغلاق البرنامج", "en": "Exit app"},
    "autostart_on": {"ar": "التشغيل مع ويندوز: شغال ✅",
                     "en": "Start with Windows: on ✅"},
    "autostart_off": {"ar": "التشغيل مع ويندوز: مقفول",
                      "en": "Start with Windows: off"},
    "autostart_failed": {"ar": "معرفتش أغيّر إعداد التشغيل مع ويندوز",
                         "en": "Could not change the Start with Windows "
                               "setting"},
    # أزرار الطابور
    "no_active_pause": {"ar": "مفيش تحميل شغال دلوقتي عشان يتوقف",
                        "en": "No download is running to pause"},
    "pausing": {"ar": "جاري إيقاف التحميل: {title}...",
                "en": "Pausing download: {title}..."},
    "not_downloading": {"ar": "التحميل ده مش شغال دلوقتي",
                        "en": "This download is not running now"},
    "no_paused": {"ar": "مفيش تحميل متوقف عشان يكمّل",
                  "en": "No paused download to resume"},
    "select_first_delete": {
        "ar": "حدد التحميل من القايمة الأول وبعدين دوس حذف",
        "en": "Select a download in the list first, then press Delete"},
    "deleted_msg": {"ar": "تم حذف التحميل من القايمة",
                    "en": "Download deleted from the list"},
    "cleared_msg": {"ar": "تم مسح {count} من التحميلات المكتملة",
                    "en": "Cleared {count} finished downloads"},
    "nothing_clear": {"ar": "مفيش تحميلات مكتملة أو فاشلة عشان تتمسح",
                      "en": "No finished or failed downloads to clear"},
    # الجودات والأحجام
    "size_unknown": {"ar": "الحجم غير معروف", "en": "Size unknown"},
    "size_mb": {"ar": "حوالي {value} ميجا", "en": "about {value} MB"},
    "size_kb": {"ar": "حوالي {value} كيلو", "en": "about {value} KB"},
    "size_bytes": {"ar": "حوالي {value} بايت", "en": "about {value} bytes"},
    "quality_video_label": {"ar": "فيديو - {height}p",
                            "en": "Video - {height}p"},
    "quality_audio_only": {"ar": "صوت فقط (أفضل جودة)",
                           "en": "Audio only (best quality)"},
    "enter_link_first": {"ar": "الرجاء إدخال الرابط أولاً.",
                         "en": "Please enter the link first."},
    "direct_link_info": {
        "ar": "هذا رابط ملف مباشر، يمكنك الضغط على (بدء التحميل) مباشرة.",
        "en": "This is a direct file link; you can press "
              "(Start download) directly."},
    "fetch_failed_status": {"ar": "فشل في جلب الجودات",
                            "en": "Failed to fetch qualities"},
    "fetch_failed_msg": {
        "ar": "حدث خطأ أثناء جلب الجودات:\n"
              "تعذر الوصول للفيديو أو الموقع غير مدعوم",
        "en": "An error occurred while fetching qualities:\n"
              "the video could not be reached or the site is unsupported"},
    "fetched_qualities": {"ar": "تم جلب الجودات للفيديو: {title}...",
                          "en": "Fetched qualities for: {title}..."},
    "quality_dialog_title": {"ar": "اختر جودة التحميل",
                             "en": "Choose download quality"},
    "quality_dialog_head": {"ar": "الفيديو: {title}", "en": "Video: {title}"},
    "quality_dialog_choose": {"ar": "اختر جودة التحميل:",
                              "en": "Choose a download quality:"},
    "quality_dialog_label": {"ar": "الجودة (مع الحجم التقريبي):",
                             "en": "Quality (with approximate size):"},
    "download_dialog_btn": {"ar": "⬇ تحميل", "en": "⬇ Download"},
    "fetch_failed_best": {
        "ar": "تعذر جلب الجودات — جاري التحميل بأفضل جودة",
        "en": "Could not fetch qualities — downloading in best quality"},
    "added_queue_label": {"ar": "تمت الإضافة إلى الطابور: {label}",
                          "en": "Added to queue: {label}"},
    "enter_download_link": {"ar": "الرجاء إدخال رابط التحميل.",
                            "en": "Please enter a download link."},
    "added_queue": {"ar": "تمت الإضافة إلى الطابور",
                    "en": "Added to queue"},
    # تحميل الفيديو والملفات المباشرة
    "playlist_error": {
        "ar": "الرابط ده رابط قايمة تشغيل أو قناة، مش فيديو واحد.\n"
              "افتح الفيديو نفسه في المتصفح وخد رابطه، أو دوس زرار "
              "التحميل فوق الفيديو وهو شغال.",
        "en": "This link is a playlist or channel, not a single video.\n"
              "Open the video itself in the browser and copy its link, "
              "or press the download button over the playing video."},
    "kind_video": {"ar": "الفيديو", "en": "video"},
    "kind_audio": {"ar": "الصوت", "en": "audio"},
    "downloading_kind": {"ar": "جاري تحميل {kind}",
                         "en": "Downloading {kind}"},
    "merging": {"ar": "جاري دمج الصوت والصورة...",
                "en": "Merging audio and video..."},
    "merging_elapsed": {
        "ar": "جاري دمج الصوت والصورة... (مرّت {seconds} ثانية)",
        "en": "Merging audio and video... ({seconds}s elapsed)"},
    "ffmpeg_missing": {
        "ar": "مفيش ffmpeg مثبّت، والفيديو ده مفيهوش نسخة جاهزة "
              "(صوت+صورة مع بعض).\n"
              "ثبّت ffmpeg بالأمر: winget install Gyan.FFmpeg",
        "en": "ffmpeg is not installed, and this video has no ready "
              "version (audio+video combined).\n"
              "Install ffmpeg with: winget install Gyan.FFmpeg"},
    "direct_no_multi": {
        "ar": "السيرفر لا يدعم التحميل المتعدد، جاري التحميل العادي...",
        "en": "Server does not support multi-part download, "
              "downloading normally..."},
    "multi_parts_prefix": {"ar": "تحميل متعدد ({count} أجزاء)",
                           "en": "Multi-part download ({count} parts)"},
    "single_downloading": {"ar": "جاري التحميل", "en": "Downloading"},
    "corrupt_state": {"ar": "حالة تالفة", "en": "corrupt state"},
    "server_unexpected": {"ar": "رد غير متوقع من السيرفر: {code}",
                          "en": "Unexpected server response: {code}"},
    "connection_closed_early": {"ar": "الاتصال قفل بدري",
                                "en": "Connection closed early"},
    "download_incomplete": {"ar": "التحميل ما اكتملش — جرّب إعادة المحاولة",
                            "en": "Download did not complete — "
                                  "try retrying"},
}


def _apply_language(lang):
    """تثبيت لغة الواجهة الحالية (ar/en) — أي قيمة غريبة ترجع للعربية."""
    global _LANG
    _LANG = lang if lang in _LANGUAGES else "ar"
    return _LANG


def _tr(key, **fmt):
    """نص الواجهة بالمفتاح وباللغة الحالية، مع تعويض {placeholders}.
    مفتاح ناقص يرجع المفتاح نفسه بدل ما البرنامج يقع."""
    entry = _STRINGS.get(key) or {}
    text = entry.get(_LANG) or entry.get("ar") or key
    if fmt:
        try:
            return text.format(**fmt)
        except Exception:
            return text
    return text


# ================= تشكيل العربي للعرض على لينكس =================
# مكتبة Tkinter على لينكس ما بتشكّلش الحروف العربية ولا بترتّبها من
# اليمين لليسار، فالعربي بيظهر مقلوب ومفكك («الملف» تبان «فلملا»).
# ويندوز بيعمل التشكيل ده لوحده. الحل: على لينكس بس، وقبل العرض
# مباشرة، نشكّل النص بـ arabic-reshaper ونرتّبه بـ python-bidi.
# _disp() للعرض فقط: النص الأصلي (المنطقي) هو اللي بيتخزن في حالة
# المهام وملف الحالة وأسماء المجلدات والقيم اللي بتتقارن — التشكيل
# ما يمسّش أي حاجة من دول. النص اللي مفيهوش عربي (إنجليزي/أرقام/
# مسارات لاتينية) بيرجع زي ما هو، وعلى ويندوز كل حاجة زي ما هي.
# لو المكتبتين مش متثبتين، البرنامج بيشتغل بالنص الأصلي من غير ما يقع.
_ARABIC_RE = re.compile(
    "[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF"
    "\uFB50-\uFDFF\uFE70-\uFEFF]")
_disp_libs = None  # None = لسه ما جرّبناش، False = مش متاحة


def _disp(text, platform=None):
    """نص جاهز للعرض في واجهة Tkinter: على لينكس بيشكّل العربي
    ويرتّبه صح، وغير كده بيرجع النص زي ما هو بالظبط."""
    if not isinstance(text, str) or not text:
        return text
    if not (platform or sys.platform).startswith("linux"):
        return text
    if not _ARABIC_RE.search(text):
        return text
    global _disp_libs
    if _disp_libs is None:
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display
            _disp_libs = (arabic_reshaper.reshape, get_display)
        except Exception:
            _disp_libs = False
    if not _disp_libs:
        return text
    reshape, get_display = _disp_libs
    try:
        return "\n".join(
            get_display(reshape(line)) if line else line
            for line in text.split("\n"))
    except Exception:
        return text


def _should_start_hidden(argv, start_minimized, tray_available):
    """يبدأ البرنامج مستخبي جنب الساعة ولا نافذته ظاهرة؟

    مستخبي في حالتين: التشغيل مع ويندوز (--tray) أو إعداد «البدء
    مصغّراً جنب الساعة» شغال. ولو مفيش أيقونة ساعة أصلاً (المكتبة
    مش موجودة أو فشلت) النافذة تظهر دايماً — ممنوع البرنامج يبدأ
    مستخبي ومفيش طريقة ترجّعه."""
    if not tray_available:
        return False
    return "--tray" in argv or bool(start_minimized)

# ================= معلومات التحميل المباشرة =================
# سطر الحالة تحت شريط التحميل بيوري: النسبة، كام ميجا نزلت من كام،
# السرعة بالميجا/ث، والوقت المتبقي المتوقع — زي IDM.

def _fmt_mb(num_bytes):
    """حجم بالميجا برقم عشري واحد: 120.5"""
    return f"{(num_bytes or 0) / (1024 * 1024):.1f}"


def _fmt_speed(bytes_per_sec):
    """سرعة مقروءة: «3.2 ميجا/ث» أو «512 كيلو/ث» للسرعات الصغيرة.
    None لو السرعة مش معروفة أو صفر."""
    if not bytes_per_sec or bytes_per_sec <= 0:
        return None
    mbps = bytes_per_sec / (1024 * 1024)
    if mbps >= 0.1:
        return _tr("speed_mb", value=f"{mbps:.1f}")
    return _tr("speed_kb", value=f"{bytes_per_sec / 1024:.0f}")


def _fmt_eta(seconds):
    """وقت متبقي بصيغة MM:SS أو HH:MM:SS لو ساعة أو أكتر.
    None لو الوقت مش معروف."""
    if seconds is None or seconds < 0:
        return None
    seconds = int(seconds)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _progress_line(prefix, downloaded, total, speed_bps=None, eta_s=None):
    """سطر معلومات تحميل واحد واضح، وبيتخطى الأجزاء المش معروفة:
    «جاري تحميل الفيديو: 45.2% — 120.5 من 266.0 ميجا — السرعة
    3.2 ميجا/ث — المتبقي حوالي 00:45»"""
    parts = []
    if total and total > 0:
        percent = min(100.0, (downloaded or 0) / total * 100)
        parts.append(f"{prefix}: {percent:.1f}%")
        parts.append(_tr("progress_of", done=_fmt_mb(downloaded),
                         total=_fmt_mb(total)))
    else:
        parts.append(prefix)
        parts.append(_tr("progress_downloaded", done=_fmt_mb(downloaded)))
    speed = _fmt_speed(speed_bps)
    if speed:
        parts.append(_tr("progress_speed", speed=speed))
    eta = _fmt_eta(eta_s)
    if eta:
        parts.append(_tr("progress_eta", eta=eta))
    return " — ".join(parts)


class _SpeedTracker:
    """حساب سرعة التحميل المباشر بتنعيم (متوسط متحرك) عشان الرقم
    ما يتنططش مع كل قطعة بيانات. بيبدأ من حجم مستأنف معروف فالسرعة
    ما تضربش في الأول."""

    def __init__(self, initial_downloaded=0):
        self._last_bytes = initial_downloaded or 0
        self._last_time = None
        self._speed = None

    def update(self, downloaded, now=None):
        """يرجع السرعة المنعّمة بايت/ث أو None لو لسه ما اتحسبتش."""
        if now is None:
            now = time.monotonic()
        if self._last_time is None:
            self._last_time = now
            self._last_bytes = downloaded
            return self._speed
        dt = now - self._last_time
        if dt < 0.25:
            return self._speed
        instant = max(0, downloaded - self._last_bytes) / dt
        self._last_bytes = downloaded
        self._last_time = now
        if self._speed is None:
            self._speed = instant
        else:
            self._speed = 0.7 * self._speed + 0.3 * instant
        return self._speed

    def eta(self, downloaded, total):
        """الوقت المتبقي المتوقع بالثواني أو None."""
        if not total or total <= downloaded or not self._speed:
            return None
        return (total - downloaded) / self._speed



def _current_username():
    """اسم مستخدم نظام التشغيل الحالي — عشان نميّز نسخة البرنامج
    بتاعة الحساب ده عن نسخة شغالة في حساب تاني على نفس الجهاز."""
    try:
        return getpass.getuser() or ""
    except Exception:
        return (os.environ.get("USERNAME") or os.environ.get("USER") or "")


def _state_file_path():
    return os.path.join(os.path.expanduser("~"), ".miniidm_state.json")


def _load_pairing_token():
    """كود ربط الإضافة المحفوظ لحساب المستخدم ده، أو "" لو لسه ما اتعملش.

    الكود سرّي عشوائي لكل حساب: الإضافة بتبعته مع كل طلب، وأي برنامج
    أو صفحة ما تعرفوش ما تقدرش تكلّم المستمع المحلي. بيتحفظ في ملف
    حالة المستخدم نفسه (~/.miniidm_state.json)."""
    try:
        with open(_state_file_path(), "r", encoding="utf-8") as f:
            state = json.load(f)
        token = state.get("pairing_token") if isinstance(state, dict) else ""
        return token if isinstance(token, str) else ""
    except Exception:
        return ""


def _ping_instance(port, timeout=0.4):
    """يسأل منفذاً محلياً: إنت Mini IDM؟ ويرجع بيانات التعريف
    (ok/app/username/port) أو None لو مفيش رد صالح.

    بنبعت كود الربط بتاع حسابنا: النسخة اللي في نفس الحساب بس هي اللي
    هتعرّف نفسها باسم المستخدم، ونسخة حساب تاني (كودها مختلف) هترد
    من غير اسم فنتجاهلها — كده حسابين ويندوز يفضلوا مستقلين."""
    try:
        import urllib.request
        headers = {"X-MiniIDM-Client": "extension"}
        token = _load_pairing_token()
        if token:
            headers["X-MiniIDM-Token"] = token
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/ping", headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if isinstance(data, dict) and data.get("ok") \
                and data.get("app") == "Mini IDM":
            return data
    except Exception:
        pass
    return None


_BLOCKED_NETWORKS = tuple(ipaddress.ip_network(net) for net in (
    "0.0.0.0/8", "10.0.0.0/8", "127.0.0.0/8", "169.254.0.0/16",
    "172.16.0.0/12", "192.0.0.0/24", "192.0.2.0/24", "192.168.0.0/16",
    "198.51.100.0/24", "203.0.113.0/24", "240.0.0.0/4",
    "255.255.255.255/32", "::1/128", "fc00::/7", "fe80::/10",
    "ff00::/8", "2001:db8::/32",
))


def _ip_is_private(ip_text):
    """العنوان ده خاص/محلي/محجوز؟ (مش عنوان إنترنت عام).

    قائمة صريحة بدل is_private الواسعة: نطاقات زي 198.18/15 و
    100.64/10 بتستخدمها شبكات وبروكسيات DNS شرعية (fake-IP/CGNAT)
    لتحليل أسماء عامة، وحظرها هيكسر تحميلات عادية."""
    try:
        ip = ipaddress.ip_address(str(ip_text).strip("[]"))
    except ValueError:
        return False
    return any(ip.version == net.version and ip in net
               for net in _BLOCKED_NETWORKS)


def _url_points_private(url, resolve_dns=True):
    """الرابط بيوجّه لعنوان داخلي/محلي؟ حماية SSRF: رابط تحميل جاي من
    المتصفح ما ينفعش يحوّل البرنامج لنفق يدخل بيه حد على الشبكة
    الداخلية أو على الجهاز نفسه.

    بنفحص: localhost وأسماء .local، عناوين IP الخاصة حرفياً
    (127/10/172.16-31/192.168/169.254/::1 وغيرها)، ولو الاسم بيتحل
    DNS لعنوان خاص. مع بروكسي مضبوط يدوياً التحليل بيحصل عند البروكسي
    مش عندنا، فالمتصل بيمرر resolve_dns=False وساعتها بنفحص الحرفي بس."""
    try:
        parsed = urllib.parse.urlparse(url or "")
        host = (parsed.hostname or "").strip().lower().rstrip(".")
    except Exception:
        return False
    if not host:
        return False
    if host in ("localhost",) or host.endswith(".localhost") \
            or host.endswith(".local") or host.endswith(".internal"):
        return True
    if _ip_is_private(host):
        return True
    # صيغ IP رقمية مختصرة (127.1 أو رقم واحد) المتصفحات بتفهمها محلي
    if re.fullmatch(r"[0-9.]+", host):
        parts = host.split(".")
        try:
            if len(parts) == 1:
                value = int(parts[0])
                return _ip_is_private(str(ipaddress.IPv4Address(value)))
            if len(parts) < 4 and all(p.isdigit() for p in parts):
                return int(parts[0]) in (0, 10, 127) or (
                    int(parts[0]) == 172 and 16 <= int(parts[1]) <= 31) or (
                    int(parts[0]) == 192 and int(parts[1]) == 168) or (
                    int(parts[0]) == 169 and int(parts[1]) == 254)
        except Exception:
            return False
        return False
    if not resolve_dns:
        return False
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except Exception:
        return False  # اسم ما بيتحلش أصلاً — التحميل هيفشل لوحده
    addresses = {info[4][0] for info in infos if info and info[4]}
    return bool(addresses) and all(_ip_is_private(a) for a in addresses)


class _PathRateLimiter:
    """حد معدل بسيط لكل مسار في المستمع المحلي: عدد طلبات أقصى في
    نافذة زمنية، عشان أي حاجة بتخبط على المنفذ ما تزحمش البرنامج.
    الحدود سخية بما يكفي للاستخدام الطبيعي (فحص المنافذ والاعتراض)."""

    LIMITS = {"/ping": 240, "/add": 60, "/open": 60, "/show": 60}
    WINDOW = 60.0

    def __init__(self):
        self._hits = {}
        self._lock = threading.Lock()

    def allow(self, path, now=None):
        limit = self.LIMITS.get(path, 60)
        now = time.monotonic() if now is None else now
        with self._lock:
            hits = [t for t in self._hits.get(path, [])
                    if now - t < self.WINDOW]
            if len(hits) >= limit:
                self._hits[path] = hits
                return False
            hits.append(now)
            self._hits[path] = hits
            return True


# ================= تحديث yt-dlp التلقائي =================
# yt-dlp المدمجة في النسخة المثبتة بتقدم ويوتيوب بيغير، فالبرنامج
# بيفحص كل 12 ساعة عن نسخة أحدث على PyPI وبينزّلها (wheel رسمية
# ببصمة SHA-256 متحققة) في مجلد بيانات المستخدم، وبتتفعل من الفتحة
# الجاية للبرنامج — التحميلات الجارية ما بتتلمسش أبداً.
YT_DLP_UPDATE_INTERVAL = 12 * 3600
YT_DLP_PYPI_JSON = "https://pypi.org/pypi/yt-dlp/json"


def _version_tuple(version):
    parts = []
    for piece in re.split(r"[.\-+_]", str(version or "")):
        if piece.isdigit():
            parts.append(int(piece))
        elif piece:
            break
    return tuple(parts) or (0,)


def _yt_dlp_current_version():
    try:
        from yt_dlp.version import __version__
        return str(__version__)
    except Exception:
        return "0"


def _install_yt_dlp_wheel(wheel_bytes, expected_sha256, target_dir=None):
    """يفك wheel yt-dlp في مجلد التحديث بعد التحقق من البصمة.

    الفك في مجلد مؤقت الأول مع رفض أي مسار بيطلع برّه (zip-slip)،
    وبعد التأكد إن حزمة yt_dlp موجودة بيتبدل المجلد كله ذرياً قدر
    الإمكان. بيرجع True لو اتثبتت."""
    if expected_sha256:
        digest = hashlib.sha256(wheel_bytes).hexdigest()
        if not hmac.compare_digest(digest, expected_sha256.lower()):
            return False
    target_dir = target_dir or _yt_dlp_update_dir()
    parent = os.path.dirname(target_dir)
    staging = target_dir + ".staging"
    backup = target_dir + ".old"
    try:
        os.makedirs(parent, exist_ok=True)
        shutil.rmtree(staging, ignore_errors=True)
        os.makedirs(staging)
        import io
        with zipfile.ZipFile(io.BytesIO(wheel_bytes)) as archive:
            for name in archive.namelist():
                dest = os.path.normpath(os.path.join(staging, name))
                if not dest.startswith(os.path.normpath(staging) + os.sep):
                    shutil.rmtree(staging, ignore_errors=True)
                    return False
            archive.extractall(staging)
        if not os.path.isfile(os.path.join(staging, "yt_dlp", "__init__.py")):
            shutil.rmtree(staging, ignore_errors=True)
            return False
        shutil.rmtree(backup, ignore_errors=True)
        if os.path.isdir(target_dir):
            os.replace(target_dir, backup)
        try:
            os.replace(staging, target_dir)
        except Exception:
            if os.path.isdir(backup) and not os.path.isdir(target_dir):
                os.replace(backup, target_dir)
            raise
        shutil.rmtree(backup, ignore_errors=True)
        return True
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        return False


def _check_yt_dlp_update(fetch_json=None, fetch_bytes=None,
                         current_version=None, target_dir=None):
    """يفحص PyPI عن yt-dlp أحدث ويثبته لو موجود.

    بيرجع رقم النسخة الجديدة لو اتثبتت، وNone لو الحالية هي الأحدث
    أو الفحص/التنزيل فشل (بهدوء — بيتحاول تاني بعدين). fetch_json
    وfetch_bytes قابلين للحقن في الاختبارات من غير شبكة حقيقية."""
    if fetch_json is None:
        def fetch_json(url):
            resp = requests.get(url, timeout=20)
            resp.raise_for_status()
            return resp.json()
    if fetch_bytes is None:
        def fetch_bytes(url):
            resp = requests.get(url, timeout=120)
            resp.raise_for_status()
            return resp.content
    try:
        data = fetch_json(YT_DLP_PYPI_JSON)
        latest = str((data.get("info") or {}).get("version") or "")
        current = current_version or _yt_dlp_current_version()
        if not latest or _version_tuple(latest) <= _version_tuple(current):
            return None
        wheel = None
        for item in data.get("urls") or []:
            if str(item.get("filename", "")).endswith(".whl"):
                wheel = item
                break
        if not wheel or not wheel.get("url"):
            return None
        sha = ((wheel.get("digests") or {}).get("sha256") or "")
        content = fetch_bytes(wheel["url"])
        if _install_yt_dlp_wheel(content, sha, target_dir=target_dir):
            return latest
    except Exception:
        return None
    return None


def _find_ffmpeg():
    """يلاقي ffmpeg: من النظام أولاً، ولو مش موجود يدور جنب البرنامج/الـ exe
    أو جوه مجلد PyInstaller (عشان النسخة المحزومة exe تشتغل من غير تثبيت)."""
    p = shutil.which("ffmpeg")
    if p:
        return p
    exe_name = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
    # جنب الملف التنفيذي / السكربت
    base = os.path.dirname(sys.executable if getattr(sys, "frozen", False)
                           else os.path.abspath(__file__))
    cand = os.path.join(base, exe_name)
    if os.path.isfile(cand):
        return cand
    # جوه حزمة PyInstaller
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        cand = os.path.join(meipass, exe_name)
        if os.path.isfile(cand):
            return cand
    return None


class _Paused(Exception):
    """يتقال لما المستخدم يوقف التحميل مؤقتاً — مش خطأ، والملفات الجزئية بتفضل
    عشان الاستئناف يكمّل من مكان ما وقف."""


class _TokenBucket:
    """حد سرعة إجمالي آمن خيطياً: كل خيوط التحميل المباشر بتسحب من نفس
    الدلو، فالمجموع ما يعدّيش الحد اللي اختاره المستخدم."""

    def __init__(self):
        self._lock = threading.Lock()
        self._rate = 0          # بايت/ثانية — صفر يعني بدون حد
        self._tokens = 0.0
        self._updated = time.monotonic()

    def set_rate(self, bytes_per_sec):
        with self._lock:
            self._rate = max(0, int(bytes_per_sec or 0))
            self._tokens = 0.0
            self._updated = time.monotonic()

    def acquire(self, count, pause_event=None):
        """يستنى لحد ما يبقى مسموح بكتابة count بايت. لو المستخدم وقّف
        التحميل أثناء الانتظار بيرمي _Paused على طول."""
        while True:
            if pause_event is not None and pause_event.is_set():
                raise _Paused()
            with self._lock:
                if self._rate <= 0:
                    return
                now = time.monotonic()
                # الدلو بيتملى بمعدل الحد، وبسعة ثانية واحدة بالكتير
                # عشان ما يحصلش دفعة كبيرة بعد فترة سكون
                self._tokens = min(float(self._rate),
                                   self._tokens + (now - self._updated) * self._rate)
                self._updated = now
                if self._tokens >= count:
                    self._tokens -= count
                    return
                wait = (count - self._tokens) / self._rate
            time.sleep(min(max(wait, 0.01), 0.25))


def _sanitize_filename(name):
    """ينضّف اسم ملف جاي من السيرفر أو الرابط: يفك ترميز URL، يشيل أي
    مسارات أو رموز خطرة على ويندوز، ويمنع الأسماء الفاضية أو النقط."""
    name = urllib.parse.unquote(name or "")
    name = name.replace("\\", "/").split("/")[-1].strip()
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)
    name = name.strip(" .")
    if not name or name in (".", ".."):
        return "downloaded_file"
    # أسماء محجوزة في ويندوز (CON, PRN, AUX, NUL, COM1...) ما تنفعش اسم ملف
    stem = name.split(".")[0].upper()
    if stem in ("CON", "PRN", "AUX", "NUL") or re.fullmatch(r"(COM|LPT)[1-9]", stem):
        name = "_" + name
    return name


def _filename_from_disposition(header):
    """يطلع اسم الملف من Content-Disposition (بيدعم filename*=UTF-8''...)."""
    if not header:
        return None
    m = re.search(r"filename\*\s*=\s*([^;]+)", header, re.IGNORECASE)
    if m:
        value = m.group(1).strip().strip('"')
        # الشكل: UTF-8''اسم%20الملف
        parts = value.split("''", 1)
        if len(parts) == 2:
            value = parts[1]
        return _sanitize_filename(value)
    m = re.search(r'filename\s*=\s*("[^"]*"|[^;]+)', header, re.IGNORECASE)
    if m:
        return _sanitize_filename(m.group(1).strip().strip('"'))
    return None


class DownloadManagerApp:
    def __init__(self, root):
        self.root = root
        # لغة الواجهة من ملف الحالة قبل بناء أي حاجة — العربية افتراضياً
        self.language = _apply_language(
            self._load_window_state().get("language"))
        self.root.title(_disp(_tr("window_title")))
        self.root.geometry("760x680")
        self.root.resizable(True, True)

        self.save_path = os.path.join(os.path.expanduser("~"), "Downloads")
        self.available_qualities = {}
        # الرابط اللي الجودات المعروضة في القايمة تخصه — عشان ما نطبقش جودة
        # فيديو قديم على رابط جديد بالغلط
        self._qualities_url = None
        # نافذة اختيار الجودة مفتوحة دلوقتي؟ (عشان ما تتفتحش مرتين من الإضافة)
        self._quality_dialog_open = False
        # تتبّع مرحلة الدمج عشان نوري الوقت اللي مرّ فيها
        self._merging = False
        self._merge_start = 0
        # عدد أجزاء التحميل المتوازي (المستخدم يختاره من القائمة، وبيتحفظ)
        self._parts_value = 8
        # كام تحميل يشتغل في نفس الوقت (1/2/3 — الافتراضي 1 زي قبل كده)
        self._concurrent_value = 1
        # حد السرعة بالميجا/ثانية (صفر = بدون حد)
        self._speed_limit_mbps = 0.0
        self._rate_limiter = _TokenBucket()
        # تصنيف تلقائي في مجلدات تحت مسار الحفظ (مضغوط/برامج/فيديو...)
        self._categorize = True
        # فك ضغط الملفات المضغوطة تلقائياً بعد اكتمال تحميلها
        self._auto_extract = True
        # البدء مصغّراً جنب الساعة بدل ما النافذة تفضل على سطح المكتب
        # (افتراضي شغال — بيتلغي من قائمة الملف)
        self._start_minimized = True
        # عدد عمليات فك الضغط الشغالة دلوقتي — إطفاء الجهاز بيستناها
        self._extracting = 0
        self._extract_lock = threading.Lock()
        # إطفاء الجهاز بعد انتهاء التحميلات (للجلسة دي بس، مش بيتحفظ)
        self._shutdown_when_done = False
        self._shutdown_armed_done = False  # فيه تحميل اكتمل بعد التفعيل؟
        self._shutdown_after_id = None
        self._shutdown_seconds_left = 0
        # كوكيز المتصفح للمواقع اللي محتاجة تسجيل دخول ("" = بدون)
        self._cookies_browser = ""
        # بروكسي اختياري لكل التحميلات ("" = بدون بروكسي)
        self._proxy = ""
        # تحديث yt-dlp تلقائياً كل 12 ساعة (بيتفعل من الفتحة الجاية)
        self._ytdlp_auto_update = True
        self._ytdlp_last_check = 0.0
        # كود ربط الإضافة السرّي لحساب المستخدم ده (بيتولد أول مرة
        # ويتحفظ في ملف الحالة، والمستخدم يلصقه في الإضافة مرة واحدة)
        self._pairing_token = ""
        self._rate_limiter_paths = _PathRateLimiter()

        # طابور التحميلات: قائمة مهام + موزّع خلفي بيشغّل لحد العدد المختار بالتوازي
        self.jobs = []
        self._job_counter = 0
        # آخر تحديث لسطر الحالة تحت الشريط — بنهدّي التحديثات المباشرة
        # لحوالي 3 مرات في الثانية عشان الواجهة ما تتزحمش
        self._last_label_update = 0.0
        self._active_jobs = set()
        self._queue_lock = threading.Lock()
        # قفل ملف الحالة: الحفظ بيحصل من الواجهة ومن خيوط التحميل مع بعض
        self._state_lock = threading.Lock()
        self._ui_refresh_pending = False
        threading.Thread(target=self._queue_worker, daemon=True).start()

        # مستمع محلي لإضافة المتصفح: بيستقبل روابط من الإضافة على نفس الجهاز بس
        self._extension_listener_on = False
        self._listener_port = None  # المنفذ الفعلي بعد الربط (8765 أو بديل)
        self._username = _current_username()
        # كود الربط لازم يجهز قبل ما المستمع يستقبل أي طلب
        self._ensure_pairing_token()
        threading.Thread(target=self._start_extension_listener, daemon=True).start()

        self._build_ui()
        # استرجاع حالة النافذة والقايمة من آخر مرة (الحجم، التكبير، إخفاء القايمة)
        saved_state = self._apply_saved_state()
        # فحص تحديث yt-dlp في الخلفية (كل 12 ساعة، بيتفعل الفتحة الجاية)
        threading.Thread(target=self._ytdlp_update_worker,
                         daemon=True).start()
        # مجلدات التصنيفات تبان من أول ما البرنامج يفتح (زي IDM)
        self._ensure_category_folders()
        # استرجاع قائمة التحميلات من الجلسة اللي فاتت — اللي ما كملش
        # بيرجع متوقف مؤقتاً ومستني دوسة "متابعة"، مش بيبدأ لوحده
        self._restore_saved_jobs(saved_state.get("jobs"))
        # أيقونة جنب الساعة: قفل النافذة بيستخبى البرنامج في الخلفية
        # والاعتراض يفضل شغال (زي IDM)، والإغلاق الحقيقي من قايمة الأيقونة
        self._tray_icon = None
        self._start_tray()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        if _should_start_hidden(sys.argv, self._start_minimized,
                                self._tray_icon is not None):
            # يبدأ مستخبي جنب الساعة: التشغيل مع ويندوز (--tray) أو
            # إعداد «البدء مصغّراً جنب الساعة» — الفتح من الأيقونة أو
            # من الإضافة أو تشغيل البرنامج تاني بيجيب النافذة قدام
            self.root.withdraw()

    @property
    def _active_job(self):
        """أول مهمة شغالة دلوقتي (للأزرار من غير تحديد صف) أو None."""
        with self._queue_lock:
            for job in self.jobs:
                if job["id"] in self._active_jobs and not job["removed"]:
                    return job
        return None

    @_active_job.setter
    def _active_job(self, job):
        with self._queue_lock:
            if job is None:
                self._active_jobs.clear()
            else:
                self._active_jobs.add(job["id"])

    def _build_file_menu(self):
        """قائمة "الملف" في أعلى النافذة:
        تصغير (يفضل شغال في الخلفية) / البدء مصغّراً جنب الساعة /
        حد السرعة / اللغة / خروج نهائي.
        حد السرعة من القائمة هو نفسه اختيار صف الإعدادات وبيتزامن معاه."""
        menubar = tk.Menu(self.root)
        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(
            label=_disp(_tr("minimize_bg")),
            command=self._minimize_to_background)
        self._start_minimized_var = tk.BooleanVar(
            value=self._start_minimized)
        file_menu.add_checkbutton(
            label=_disp(_tr("start_minimized")),
            variable=self._start_minimized_var,
            command=self._on_start_minimized_changed)
        speed_menu = tk.Menu(file_menu, tearoff=0)
        self._speed_menu_var = tk.DoubleVar(value=self._speed_limit_mbps)
        for label, value in ((_tr("no_limit_menu"), 0.0),
                             (_tr("speed_mb", value=1), 1.0),
                             (_tr("speed_mb", value=2), 2.0),
                             (_tr("speed_mb", value=5), 5.0),
                             (_tr("speed_mb", value=10), 10.0)):
            speed_menu.add_radiobutton(
                label=_disp(label), value=value, variable=self._speed_menu_var,
                command=lambda v=value: self._set_speed_limit(v))
        file_menu.add_cascade(label=_disp(_tr("speed_limit_menu")), menu=speed_menu)
        # اللغة: العربية (الافتراضية) أو English — التبديل فوري وبيتحفظ
        language_menu = tk.Menu(file_menu, tearoff=0)
        self._language_var = tk.StringVar(value=self.language)
        language_menu.add_radiobutton(
            label=_disp("العربية"), value="ar", variable=self._language_var,
            command=lambda: self._set_language("ar"))
        language_menu.add_radiobutton(
            label="English", value="en", variable=self._language_var,
            command=lambda: self._set_language("en"))
        file_menu.add_cascade(label=_disp(_tr("language_menu")),
                              menu=language_menu)
        # ربط الإضافة بكود سرّي (مرة واحدة في كل متصفح/حساب)
        file_menu.add_command(
            label=_disp(_tr("pairing_menu")),
            command=self._show_pairing_dialog)
        # تحديث yt-dlp تلقائياً (بيتفعل من الفتحة الجاية)
        self._ytdlp_update_var = tk.BooleanVar(
            value=self._ytdlp_auto_update)
        file_menu.add_checkbutton(
            label=_disp(_tr("ytdlp_update_menu")),
            variable=self._ytdlp_update_var,
            command=self._on_ytdlp_update_changed)
        file_menu.add_separator()
        file_menu.add_command(label=_disp(_tr("exit_app")), command=self._exit_app)
        menubar.add_cascade(label=_disp(_tr("file_menu")), menu=file_menu)
        self.root.config(menu=menubar)
        self._file_menu = file_menu
        self._speed_menu = speed_menu
        self._language_menu = language_menu

    # --- لغة الواجهة (العربية / English) ---
    @staticmethod
    def _translate_quality_text(text, to_lang):
        """ترجمة تسمية جودة معروضة (فيديو/صوت/حجم) للغة التانية —
        عشان قايمة الجودات والمهام الموجودة تتبدل مع الواجهة."""
        if not text:
            return text
        pairs = [("فيديو - ", "Video - "),
                 ("صوت فقط (أفضل جودة)", "Audio only (best quality)"),
                 ("تلقائي (أفضل جودة)", "Automatic (best quality)"),
                 ("الحجم غير معروف", "Size unknown"),
                 ("حوالي ", "about "), (" ميجا", " MB"),
                 (" كيلو", " KB"), (" بايت", " bytes")]
        if to_lang != "en":
            pairs = [(en, ar) for ar, en in pairs]
        for old, new in pairs:
            text = text.replace(old, new)
        return text

    def _translate_job_texts(self, to_lang):
        """ترجمة حالات المهام الموجودة وتسميات جودتها عند تبديل اللغة —
        النصوص المعروفة بس؛ العناوين وأخطاء السيرفر بتفضل زي ما هي."""
        exact = {}
        for entry in _STRINGS.values():
            if "{" not in entry["ar"] and "{" not in entry["en"]:
                exact[entry["ar"] if to_lang == "en" else entry["en"]] = \
                    entry[to_lang]
        patterns = [
            (r"^اكتمل ✅: (.*)$", r"Completed ✅: \1"),
            (r"^Completed ✅: (.*)$", r"اكتمل ✅: \1"),
            (r"^فشل ❌: (.*)$", r"Failed ❌: \1"),
            (r"^Failed ❌: (.*)$", r"فشل ❌: \1"),
            (r"^إعادة محاولة \((\d+)/(\d+)\)\.\.\.$",
             r"Retrying (\1/\2)..."),
            (r"^Retrying \((\d+)/(\d+)\)\.\.\.$",
             r"إعادة محاولة (\1/\2)..."),
            (r"^جاري دمج الصوت والصورة\.\.\. \(مرّت (\d+) ثانية\)$",
             r"Merging audio and video... (\1s elapsed)"),
            (r"^Merging audio and video\.\.\. \((\d+)s elapsed\)$",
             r"جاري دمج الصوت والصورة... (مرّت \1 ثانية)"),
        ]
        with self._queue_lock:
            jobs = list(self.jobs)
        for job in jobs:
            text = job.get("status_text") or ""
            if text in exact:
                job["status_text"] = exact[text]
            else:
                for pattern, repl in patterns:
                    if re.match(pattern, text):
                        job["status_text"] = re.sub(pattern, repl, text)
                        break
            job["quality"] = self._translate_quality_text(
                job.get("quality") or "", to_lang)

    def _set_language(self, lang):
        """تبديل لغة الواجهة فوراً: إعادة بناء الواجهة باللغة الجديدة
        مع الحفاظ على الرابط والإعدادات وقائمة التحميلات وحجم النافذة،
        وحفظ الاختيار في ملف الحالة. مجلدات التصنيف على القرص بتفضل
        بأسمائها العربية زي ما هي."""
        lang = lang if lang in _LANGUAGES else "ar"
        if lang == self.language and hasattr(self, "url_entry"):
            return
        # التقاط حالة الواجهة الحالية قبل إعادة البناء
        url_text = self.url_entry.get() if hasattr(self, "url_entry") else ""
        proxy_text = (self.proxy_entry.get()
                      if hasattr(self, "proxy_entry") else self._proxy)
        quality_values = []
        quality_selected = ""
        if hasattr(self, "quality_combo"):
            quality_values = list(self.quality_combo["values"] or [])
            quality_selected = self.quality_combo.get()
            # القيم المعروضة على لينكس مشكّلة للعرض — نرجّعها لأصلها
            # المنطقي قبل الترجمة عشان المقارنة والترجمة يشتغلوا
            _unshape = {_disp(k): k for k in self.available_qualities}
            _unshape[_disp(_tr("quality_placeholder"))] = \
                _tr("quality_placeholder")
            quality_values = [_unshape.get(v, v) for v in quality_values]
            quality_selected = _unshape.get(quality_selected,
                                            quality_selected)
        fetch_state = (str(self.fetch_btn.cget("state"))
                       if hasattr(self, "fetch_btn") else "normal")
        download_state = (str(self.download_btn.cget("state"))
                          if hasattr(self, "download_btn") else "normal")
        progress_value = (self.progress_bar.cget("value")
                          if hasattr(self, "progress_bar") else 0)
        queue_visible = getattr(self, "queue_visible", True)
        geometry = self.root.geometry()
        zoomed = self.root.state() == "zoomed"
        selected = ()
        if hasattr(self, "queue_tree"):
            try:
                selected = self.queue_tree.selection()
            except Exception:
                selected = ()

        self.language = _apply_language(lang)
        self._update_state(language=self.language)
        self._translate_job_texts(lang)
        self.available_qualities = {
            self._translate_quality_text(label, lang): code
            for label, code in self.available_qualities.items()}

        for child in list(self.root.winfo_children()):
            child.destroy()
        self.root.title(_disp(_tr("window_title")))
        self._build_ui()

        # استرجاع حالة الواجهة باللغة الجديدة
        self.url_entry.insert(0, url_text)
        self.proxy_entry.delete(0, tk.END)
        self.proxy_entry.insert(0, proxy_text)
        if quality_values:
            self.quality_combo["values"] = [
                _disp(self._translate_quality_text(v, lang))
                for v in quality_values]
            self.quality_combo.set(_disp(
                self._translate_quality_text(quality_selected, lang)))
        elif quality_selected:
            self.quality_combo.set(_disp(_tr("quality_placeholder")))
        self.parts_combo.set(str(self._parts_value))
        self.concurrent_combo.set(str(self._concurrent_value))
        self.speed_combo.set(
            _disp(_tr("no_limit")) if self._speed_limit_mbps == 0
            else f"{self._speed_limit_mbps:g}")
        self.cookies_combo.set(_disp(
            _tr("none") if not self._cookies_browser else
            next((label for label, value in self.COOKIES_CHOICES.items()
                  if value == self._cookies_browser
                  and label not in ("بدون", "None")), _tr("none"))))
        self.categorize_var.set(self._categorize)
        self.auto_extract_var.set(self._auto_extract)
        self.shutdown_var.set(self._shutdown_when_done)
        if self._shutdown_after_id is not None:
            self.cancel_shutdown_btn.config(state="normal")
        self.fetch_btn.config(state=fetch_state)
        self.download_btn.config(state=download_state)
        self.progress_bar.config(value=progress_value)
        if not queue_visible:
            self.queue_tree.pack_forget()
            self.queue_toggle_btn.config(text=_disp(_tr("downloads_list_up")))
            self.queue_visible = False
        if zoomed:
            try:
                self.root.state("zoomed")
            except Exception:
                pass
        else:
            try:
                self.root.geometry(geometry)
            except Exception:
                pass
        self._do_refresh_queue_ui()
        for iid in selected:
            if self.queue_tree.exists(iid):
                self.queue_tree.selection_add(iid)
        # قايمة أيقونة الساعة تتبدل مع اللغة كمان
        if getattr(self, "_tray_icon", None) is not None:
            try:
                self._tray_icon.menu = self._tray_menu()
                self._tray_icon.update_menu()
            except Exception:
                pass
        self.update_status(_tr("language_changed"), progress_value)

    def _minimize_to_background(self):
        """تصغير النافذة والبرنامج يفضل شغال في الخلفية جنب الساعة —
        الاعتراض من المتصفح والتحميلات الشغالة ما يقفوش."""
        self._save_window_state()
        if getattr(self, "_tray_icon", None) is not None:
            self.root.withdraw()
        else:
            # مفيش أيقونة ساعة — تصغير عادي لشريط المهام والبرنامج شغال
            self.root.iconify()

    def _build_ui(self):
        # قائمة "الملف" فوق النافذة — تصغير في الخلفية، حد السرعة، خروج نهائي
        self._build_file_menu()
        # إطار الرابط
        url_frame = ttk.LabelFrame(self.root, text=_disp(_tr("url_frame")), padding=6)
        url_frame.pack(fill="x", padx=12, pady=(6, 2))

        self.url_entry = ttk.Entry(url_frame, width=55)
        self.url_entry.pack(side="left", padx=(0, 10), expand=True, fill="x")
        # Ctrl+V ممكن ما يشتغلش لما الكيبورد يكون عربي، فبنربطه يدوياً
        self.url_entry.bind("<Control-v>", self._on_paste_key)
        self.url_entry.bind("<Control-V>", self._on_paste_key)

        self.fetch_btn = ttk.Button(url_frame, text=_disp(_tr("fetch_qualities")), command=self.start_fetch_qualities)
        self.fetch_btn.pack(side="right")

        # زر لصق: بديل مضمون لـ Ctrl+V في أي لغة كيبورد
        self.paste_btn = ttk.Button(url_frame, text=_disp(_tr("paste")), command=self.paste_url)
        self.paste_btn.pack(side="right", padx=(0, 5))

        # إطار اختيار الجودة (لليوتيوب)
        quality_frame = ttk.Frame(self.root, padding=(12, 2))
        quality_frame.pack(fill="x")

        ttk.Label(quality_frame, text=_disp(_tr("quality_label"))).pack(side="left", padx=(0, 10))
        self.quality_combo = ttk.Combobox(quality_frame, state="readonly", width=35)
        self.quality_combo.set(_disp(_tr("quality_placeholder")))
        self.quality_combo.pack(side="left", fill="x", expand=True)

        # عدد أجزاء التحميل المتوازي — أكثر = أسرع مع سيرفرات بتحدد سرعة الاتصال
        ttk.Label(quality_frame, text=_disp(_tr("parts_label"))).pack(side="left", padx=(15, 5))
        self.parts_combo = ttk.Combobox(quality_frame, state="readonly", width=5,
                                        values=("4", "8", "16", "32"))
        self.parts_combo.set("8")
        self.parts_combo.pack(side="left")
        self.parts_combo.bind("<<ComboboxSelected>>", self._on_parts_changed)

        # إعدادات إضافية: تحميلات متزامنة + حد سرعة + تصنيف تلقائي
        settings_frame = ttk.Frame(self.root, padding=(12, 0))
        settings_frame.pack(fill="x")

        ttk.Label(settings_frame, text=_disp(_tr("concurrent_label"))).pack(side="left", padx=(0, 5))
        self.concurrent_combo = ttk.Combobox(settings_frame, state="readonly", width=4,
                                             values=("1", "2", "3"))
        self.concurrent_combo.set("1")
        self.concurrent_combo.pack(side="left", padx=(0, 15))
        self.concurrent_combo.bind("<<ComboboxSelected>>", self._on_concurrent_changed)

        ttk.Label(settings_frame, text=_disp(_tr("speed_limit_label"))).pack(side="left", padx=(0, 5))
        self.speed_combo = ttk.Combobox(
            settings_frame, state="readonly", width=9,
            values=(_disp(_tr("no_limit")), "0.5", "1", "2", "5", "10"))
        self.speed_combo.set(_disp(_tr("no_limit")))
        self.speed_combo.pack(side="left", padx=(0, 15))
        self.speed_combo.bind("<<ComboboxSelected>>", self._on_speed_changed)

        self.categorize_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(settings_frame, text=_disp(_tr("categorize")),
                        variable=self.categorize_var,
                        command=self._on_categorize_changed).pack(side="left")

        # إطفاء الجهاز بعد انتهاء التحميلات — بعدّ تنازلي يقدر يتلغي
        shutdown_frame = ttk.Frame(self.root, padding=(12, 0))
        shutdown_frame.pack(fill="x")
        self.shutdown_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            shutdown_frame,
            text=_disp(_tr("shutdown_after")),
            variable=self.shutdown_var,
            command=self._on_shutdown_toggle).pack(side="left", padx=(0, 10))
        self.cancel_shutdown_btn = ttk.Button(
            shutdown_frame, text=_disp(_tr("cancel_shutdown")), state="disabled",
            command=self._cancel_shutdown_countdown)
        self.cancel_shutdown_btn.pack(side="left", padx=(0, 15))
        # فك الضغط التلقائي: الملف المضغوط يتفك لوحده بعد ما ينزل
        self.auto_extract_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            shutdown_frame,
            text=_disp(_tr("auto_extract")),
            variable=self.auto_extract_var,
            command=self._on_auto_extract_changed).pack(side="left")

        # كوكيز المتصفح (للمواقع اللي محتاجة تسجيل دخول) + بروكسي اختياري
        network_frame = ttk.Frame(self.root, padding=(12, 2))
        network_frame.pack(fill="x")
        ttk.Label(network_frame, text=_disp(_tr("cookies_label"))).pack(side="left", padx=(0, 5))
        self.cookies_combo = ttk.Combobox(
            network_frame, state="readonly", width=9,
            values=(_disp(_tr("none")), "Chrome", "Brave", "Edge", "Firefox"))
        self.cookies_combo.set(_disp(_tr("none")))
        self.cookies_combo.pack(side="left", padx=(0, 15))
        self.cookies_combo.bind("<<ComboboxSelected>>", self._on_cookies_changed)
        ttk.Label(network_frame, text=_disp(_tr("proxy_label"))).pack(side="left", padx=(0, 5))
        self.proxy_entry = ttk.Entry(network_frame, width=30)
        self.proxy_entry.pack(side="left", padx=(0, 5), fill="x", expand=True)
        self.proxy_entry.bind("<Return>", lambda e: self._apply_proxy())
        ttk.Button(network_frame, text=_disp(_tr("apply_proxy")),
                   command=self._apply_proxy).pack(side="left")

        # إطار مسار الحفظ
        path_frame = ttk.Frame(self.root, padding=(12, 3))
        path_frame.pack(fill="x")

        ttk.Label(path_frame, text=_disp(_tr("save_path_label"))).pack(side="left", padx=(0, 10))
        self.path_label = ttk.Label(path_frame, text=_disp(self.save_path), relief="sunken", width=42)
        self.path_label.pack(side="left", padx=(0, 10), fill="x", expand=True)

        ttk.Button(path_frame, text=_disp(_tr("change_path")), command=self.choose_directory).pack(side="right")
        ttk.Button(path_frame, text=_disp(_tr("open_folder")), command=self.open_save_folder).pack(side="right", padx=(0, 5))

        # شريط التقدم والحالة
        progress_frame = ttk.LabelFrame(self.root, text=_disp(_tr("download_status_frame")), padding=6)
        progress_frame.pack(fill="x", padx=12, pady=(3, 2))

        self.progress_bar = ttk.Progressbar(progress_frame, orient="horizontal", length=540, mode="determinate")
        self.progress_bar.pack(fill="x", pady=(0, 2))

        self.status_label = ttk.Label(progress_frame, text=_disp(_tr("ready")))
        self.status_label.pack()

        # أزرار الطابور
        queue_btn_frame = ttk.Frame(self.root, padding=(12, 2))
        queue_btn_frame.pack(fill="x")

        self.download_btn = ttk.Button(queue_btn_frame, text=_disp(_tr("start_download")),
                                       command=self.start_download)
        self.download_btn.pack(side="left", padx=(0, 5))
        ttk.Button(queue_btn_frame, text=_disp(_tr("pause")),
                   command=self.pause_selected).pack(side="left", padx=(0, 5))
        ttk.Button(queue_btn_frame, text=_disp(_tr("resume")),
                   command=self.resume_selected).pack(side="left", padx=(0, 5))
        ttk.Button(queue_btn_frame, text=_disp(_tr("retry")),
                   command=self.retry_selected).pack(side="left", padx=(0, 5))
        ttk.Button(queue_btn_frame, text=_disp(_tr("delete")),
                   command=self.delete_selected).pack(side="left", padx=(0, 5))
        ttk.Button(queue_btn_frame, text=_disp(_tr("clear_done")),
                   command=self.clear_finished).pack(side="left", padx=(0, 5))
        ttk.Button(queue_btn_frame, text=_disp(_tr("batch_links")),
                   command=self._show_batch_dialog).pack(side="left")

        # قائمة التحميلات
        queue_frame = ttk.LabelFrame(self.root, text="", padding=5)
        queue_frame.pack(fill="both", expand=True, padx=12, pady=(2, 3))

        # زر تصغير/تكبير القائمة
        self.queue_visible = True
        self.queue_toggle_btn = ttk.Button(queue_frame, text=_disp(_tr("downloads_list")),
                                           command=self.toggle_queue)
        self.queue_toggle_btn.pack(anchor="w")

        self.queue_tree = ttk.Treeview(queue_frame, columns=("status", "progress"),
                                       show="tree headings", height=5)
        self.queue_tree.heading("#0", text=_disp(_tr("col_name")))
        self.queue_tree.heading("status", text=_disp(_tr("col_status")))
        self.queue_tree.heading("progress", text=_disp(_tr("col_percent")))
        self.queue_tree.column("#0", width=380)
        self.queue_tree.column("status", width=130)
        self.queue_tree.column("progress", width=70)
        self.queue_tree.pack(fill="both", expand=True)

        # سطر أخير واحد: تشغيل مع ويندوز (ويندوز بس) + عن البرنامج + المطوّر
        # — في صف واحد بدل تلاتة عشان النافذة ما تطولش والسطر يفضل باين
        footer_frame = ttk.Frame(self.root, padding=(12, 2))
        footer_frame.pack(fill="x")
        if sys.platform == "win32":
            self.autostart_var = tk.BooleanVar(value=self._autostart_enabled())
            ttk.Checkbutton(
                footer_frame,
                text=_disp(_tr("autostart")),
                variable=self.autostart_var,
                command=self._toggle_autostart,
            ).pack(side="left", padx=(0, 10))
        ttk.Button(footer_frame, text=_disp(_tr("about_btn")),
                   command=self.show_about).pack(side="left", padx=(0, 10))
        ttk.Label(footer_frame,
                  text=_disp(_tr("developer_line"))).pack(side="left")

    def show_about(self):
        """نافذة تعريف بالبرنامج والمطوّر."""
        if self._extension_listener_on:
            ext = _tr("about_ext_on", port=self._listener_port,
                      username=self._username or _tr("unknown"))
        else:
            ext = _tr("about_ext_off", min=EXTENSION_PORT_MIN,
                      max=EXTENSION_PORT_MAX)
        tray = _tr("about_tray") if self._tray_icon is not None else ""
        messagebox.showinfo(
            _disp(_tr("about_title")),
            _disp(_tr("about_intro") + ext + tray),
        )

    def choose_directory(self):
        folder = filedialog.askdirectory(initialdir=self.save_path)
        if folder:
            self.save_path = folder
            self.path_label.config(text=_disp(self.save_path))
            self._ensure_category_folders()
            self._save_window_state()
            self.update_status(_tr("save_path_status", folder=folder), 0)

    def paste_url(self):
        """يلصق الرابط المنسوخ في خانة الرابط.
        بديل مضمون لـ Ctrl+V اللي ممكن ما يشتغلش لما الكيبورد يكون عربي."""
        try:
            text = self.root.clipboard_get()
        except Exception:
            text = ""
        text = (text or "").strip()
        if not text:
            messagebox.showwarning(_disp(_tr("notice")), _disp(_tr("clipboard_empty")))
            return
        urls = self._extract_urls(text)
        if len(urls) > 1:
            # روابط كتير منسوخة مرة واحدة — تتضاف كلها للطابور على طول
            added, skipped = self._add_urls_batch(urls)
            self._batch_summary(added, skipped, urls)
            return
        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, text)

    def _on_paste_key(self, event):
        self.paste_url()
        return "break"

    def open_save_folder(self):
        """يفتح مجلد التحميل في مستكشف الملفات — زي IDM.
        لو فيه تحميل محدد أو آخر تحميل معروف مكانه، يفتح مجلده هو
        (مجلد التصنيف مثلاً) بدل مسار الحفظ العام."""
        folder = self.save_path
        job = self._selected_job()
        if job is None:
            with self._queue_lock:
                for candidate in reversed(self.jobs):
                    if candidate.get("filepath"):
                        job = candidate
                        break
        if job is not None and job.get("filepath"):
            job_folder = os.path.dirname(job["filepath"])
            if os.path.isdir(job_folder):
                folder = job_folder
        if not os.path.isdir(folder):
            messagebox.showwarning(
                _disp(_tr("notice")),
                _disp(_tr("folder_missing", folder=folder)))
            return
        try:
            if os.name == "nt":
                os.startfile(folder)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except Exception as e:
            messagebox.showerror(
                _disp(_tr("error")),
                _disp(_tr("open_folder_failed", error=e)))

    def is_youtube_url(self, url):
        return "youtube.com" in url or "youtu.be" in url

    # امتدادات الملفات المباشرة — الروابط دي تنزل بالتحميل المتعدد مش بأداة الفيديو
    DIRECT_EXTS = (".mp4", ".mp3", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".wmv",
                   ".flv", ".ts", ".mts", ".zip", ".rar", ".7z", ".tar", ".gz", ".tgz",
                   ".bz2", ".xz", ".zst", ".exe", ".msi", ".cab", ".appx", ".appxbundle",
                   ".msix", ".msixbundle", ".dmg", ".pkg", ".deb", ".rpm", ".apk",
                   ".crx", ".xpi", ".bin", ".img", ".iso", ".pdf", ".doc", ".docx",
                   ".xls", ".xlsx", ".ppt", ".pptx", ".odt", ".ods", ".odp", ".rtf",
                   ".csv", ".epub", ".mobi", ".jpg", ".jpeg", ".png", ".gif", ".webp",
                   ".flac", ".wav", ".ogg", ".m4a", ".aac", ".wma", ".torrent")

    # مجلدات التصنيف التلقائي حسب الامتداد — زي تصنيفات IDM
    CATEGORY_EXTS = {
        "مضغوط": (".zip", ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".zst"),
        "برامج": (".exe", ".msi", ".cab", ".appx", ".appxbundle", ".msix",
                  ".msixbundle", ".dmg", ".pkg", ".deb", ".rpm", ".apk", ".crx",
                  ".xpi", ".bin", ".img", ".iso", ".torrent"),
        "فيديو": (".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v", ".wmv",
                  ".flv", ".ts", ".mts"),
        "صوت": (".mp3", ".flac", ".wav", ".ogg", ".m4a", ".aac", ".wma"),
        "مستندات": (".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
                    ".odt", ".ods", ".odp", ".rtf", ".csv", ".epub", ".mobi"),
        "صور": (".jpg", ".jpeg", ".png", ".gif", ".webp"),
    }

    # أنواع محتوى من السيرفر معناها "ده ملف" مش صفحة ويب
    _DIRECT_CONTENT_TYPES = (
        "application/octet-stream", "application/zip", "application/x-rar-compressed",
        "application/vnd.rar", "application/x-7z-compressed", "application/gzip",
        "application/x-gzip", "application/x-tar", "application/x-bzip2",
        "application/x-xz", "application/zstd", "application/pdf",
        "application/msword", "application/vnd.ms-excel",
        "application/vnd.ms-powerpoint", "application/vnd.openxmlformats-officedocument",
        "application/vnd.oasis.opendocument", "application/epub+zip",
        "application/x-mobipocket-ebook", "application/x-msdownload",
        "application/x-msi", "application/vnd.microsoft.portable-executable",
        "application/vnd.ms-appx", "application/vnd.ms-appx.bundle",
        "application/appx", "application/appxbundle", "application/msix",
        "application/msixbundle", "application/vnd.android.package-archive",
        "application/x-apple-diskimage", "application/x-debian-package",
        "application/x-rpm", "application/x-iso9660-image",
        "application/x-bittorrent", "application/x-chrome-extension",
    )
    # امتداد يتلزق في اسم الملف لو السيرفر بعت نوع معروف والاسم من غير امتداد
    _CONTENT_TYPE_EXT = {
        "application/zip": ".zip", "application/x-rar-compressed": ".rar",
        "application/vnd.rar": ".rar", "application/x-7z-compressed": ".7z",
        "application/gzip": ".gz", "application/x-tar": ".tar",
        "application/pdf": ".pdf", "application/epub+zip": ".epub",
        "application/vnd.android.package-archive": ".apk",
        "application/x-iso9660-image": ".iso", "video/mp4": ".mp4",
        "audio/mpeg": ".mp3",
    }

    def _looks_like_direct_file(self, url):
        path = url.split("?")[0].split("#")[0].lower()
        return path.endswith(self.DIRECT_EXTS)

    def _category_for(self, filename="", content_type=""):
        """اسم مجلد التصنيف لملف: بالامتداد الأول، ولو مش معروف بنوع المحتوى."""
        lower = (filename or "").lower()
        for category, exts in self.CATEGORY_EXTS.items():
            if lower.endswith(exts):
                return category
        ctype = (content_type or "").split(";")[0].strip().lower()
        if ctype.startswith("video/"):
            return "فيديو"
        if ctype.startswith("audio/"):
            return "صوت"
        if ctype.startswith("image/"):
            return "صور"
        if ctype in ("application/zip", "application/x-rar-compressed",
                     "application/vnd.rar", "application/x-7z-compressed",
                     "application/gzip", "application/x-gzip", "application/x-tar",
                     "application/x-bzip2", "application/x-xz", "application/zstd"):
            return "مضغوط"
        if ctype in ("application/pdf", "application/msword",
                     "application/epub+zip") or "officedocument" in ctype \
                or "opendocument" in ctype:
            return "مستندات"
        if ctype.startswith("application/") and ctype != "application/octet-stream":
            return "برامج"
        return "أخرى"

    def _ensure_category_folders(self):
        """ينشئ مجلدات التصنيفات كلها تحت مسار الحفظ من بدري، عشان
        تبان موجودة زي IDM حتى قبل أول تحميل. بتتنادى عند فتح
        البرنامج، وعند تفعيل التصنيف، وعند تغيير مسار الحفظ."""
        if not self._categorize:
            return
        for category in list(self.CATEGORY_EXTS) + ["أخرى"]:
            try:
                os.makedirs(os.path.join(self.save_path, category),
                            exist_ok=True)
            except Exception:
                pass

    def _target_dir(self, filename="", content_type="", media_kind=None):
        """المجلد اللي الملف هينزل فيه: مسار الحفظ نفسه لو التصنيف مقفول،
        أو مجلد التصنيف تحته (بيتنشئ وقت الحاجة بس) لو شغال."""
        if not self._categorize:
            return self.save_path
        category = media_kind or self._category_for(filename, content_type)
        folder = os.path.join(self.save_path, category)
        try:
            os.makedirs(folder, exist_ok=True)
        except Exception:
            return self.save_path
        return folder

    # --- فك الضغط التلقائي بعد التحميل ---
    # الامتدادات اللي البرنامج يعرف يفكها: zip وtar بأنواعه من مكتبات
    # بايثون نفسها، وrar و7z ببرنامج 7-Zip لو متثبت على الجهاز
    _ARCHIVE_COMPOUND_EXTS = (".tar.gz", ".tar.bz2", ".tar.xz")
    _ARCHIVE_EXTS = (".zip", ".tar", ".tgz", ".tbz2", ".txz",
                     ".rar", ".7z")

    @classmethod
    def _archive_kind(cls, filepath):
        """نوع الملف المضغوط من اسمه: zip / tar / sevenzip / None."""
        name = os.path.basename(filepath).lower()
        if name.endswith(".part"):
            return None
        if name.endswith(cls._ARCHIVE_COMPOUND_EXTS):
            return "tar"
        if name.endswith(".zip"):
            return "zip"
        if name.endswith((".tar", ".tgz", ".tbz2", ".txz")):
            return "tar"
        if name.endswith((".rar", ".7z")):
            return "sevenzip"
        return None

    @classmethod
    def _archive_stem(cls, filepath):
        """اسم الملف من غير امتداد الضغط (حتى المركّب زي .tar.gz)."""
        name = os.path.basename(filepath)
        lower = name.lower()
        for ext in cls._ARCHIVE_COMPOUND_EXTS:
            if lower.endswith(ext):
                return name[:-len(ext)]
        return os.path.splitext(name)[0]

    @staticmethod
    def _find_7zip():
        """يلاقي برنامج 7-Zip: من النظام أولاً، وعلى ويندوز من مجلدات
        التثبيت المعتادة كمان. يرجع المسار أو None."""
        for exe in ("7z", "7za", "7z.exe"):
            found = shutil.which(exe)
            if found:
                return found
        if os.name == "nt":
            for base in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                         os.environ.get("ProgramFiles(x86)",
                                        r"C:\Program Files (x86)")):
                cand = os.path.join(base, "7-Zip", "7z.exe")
                if os.path.isfile(cand):
                    return cand
        return None

    @staticmethod
    def _safe_member_path(target_dir, member_name):
        """المسار الكامل لعنصر جوه الأرشيف لو آمن، أو None لو بيحاول
        يطلع برّه مجلد الفك (مسار مطلق أو .. أو حرف سواقة)."""
        name = member_name.replace("\\", "/")
        if not name or name.startswith("/") or re.match(r"^[a-zA-Z]:", name):
            return None
        dest = os.path.normpath(os.path.join(target_dir, name))
        root = os.path.normpath(target_dir)
        if dest != root and not dest.startswith(root + os.sep):
            return None
        return dest

    def _extract_zip(self, archive, target_dir):
        with zipfile.ZipFile(archive) as zf:
            for info in zf.infolist():
                dest = self._safe_member_path(target_dir, info.filename)
                if dest is None:
                    raise ValueError(_tr("unsafe_path"))
                # روابط رمزية جوه zip: نتجاهلها عشان ما تشاورش برّه
                if (info.external_attr >> 16) & 0o170000 == 0o120000:
                    continue
                if info.is_dir():
                    os.makedirs(dest, exist_ok=True)
                    continue
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with zf.open(info) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)

    def _extract_tar(self, archive, target_dir):
        with tarfile.open(archive, "r:*") as tf:
            for member in tf.getmembers():
                dest = self._safe_member_path(target_dir, member.name)
                if dest is None:
                    raise ValueError(_tr("unsafe_path"))
                if member.isdir():
                    os.makedirs(dest, exist_ok=True)
                    continue
                # ملفات عادية بس — الروابط والأجهزة تتجاهل للأمان
                if not member.isfile():
                    continue
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                src = tf.extractfile(member)
                if src is None:
                    continue
                with src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)

    def _extract_with_7zip(self, archive, target_dir, seven_zip):
        result = subprocess.run(
            [seven_zip, "x", "-y", "-o" + target_dir, archive],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=3600)
        if result.returncode != 0:
            raise RuntimeError(_tr("sevenzip_failed"))

    def _extract_archive(self, archive):
        """يفك ملف مضغوط في مجلد باسمه جنبه. يرجع (نجح؟، رسالة عربية).
        ما بيمسحش الأرشيف الأصلي أبداً، وما بيكتبش فوق ملفات موجودة:
        لو مجلد الفك موجود ومش فاضي بيستخدم اسم مرقّم."""
        name = os.path.basename(archive)
        kind = self._archive_kind(archive)
        if kind is None:
            return False, _tr("extract_unsupported", name=name)
        seven_zip = None
        if kind == "sevenzip":
            seven_zip = self._find_7zip()
            if not seven_zip:
                return False, _tr("extract_no_7zip", name=name)
        parent = os.path.dirname(os.path.abspath(archive))
        stem = self._archive_stem(archive) or _tr("extracted_stem")
        target = os.path.join(parent, stem)
        counter = 1
        while os.path.exists(target) and (
                not os.path.isdir(target) or os.listdir(target)):
            target = os.path.join(parent, f"{stem} ({counter})")
            counter += 1
        try:
            os.makedirs(target, exist_ok=True)
            if kind == "zip":
                self._extract_zip(archive, target)
            elif kind == "tar":
                self._extract_tar(archive, target)
            else:
                self._extract_with_7zip(archive, target, seven_zip)
        except Exception as e:
            # ملف تالف أو محمي بكلمة سر أو مسار غير آمن: التحميل نفسه
            # ناجح، الفك بس اللي ما تمش والأرشيف يفضل زي ما هو
            reason = str(e)[:80] or _tr("extract_unknown_reason")
            if "password" in reason.lower() or "encrypted" in reason.lower():
                reason = _tr("extract_password")
            return False, _tr("extract_failed", name=name, reason=reason)
        return True, _tr("extract_done_msg", name=name,
                         folder=os.path.basename(target))

    def _maybe_auto_extract(self, job):
        """بعد اكتمال تحميل: لو الفك التلقائي شغال والملف مضغوط،
        يفكه في خيط خلفي. العدّاد بيزيد فوراً (قبل الخيط) عشان
        إطفاء الجهاز يستنى الفك يخلص."""
        if not self._auto_extract or job.get("removed"):
            return
        filepath = job.get("filepath") or ""
        if not filepath or not os.path.isfile(filepath):
            return
        if self._archive_kind(filepath) is None:
            return
        with self._extract_lock:
            self._extracting += 1
        threading.Thread(target=self._auto_extract_worker,
                         args=(job, filepath), daemon=True).start()

    def _auto_extract_worker(self, job, filepath):
        try:
            job["status_text"] = _tr("extracting_status")
            try:
                self._refresh_queue_ui()
            except Exception:
                pass
            ok, message = self._extract_archive(filepath)
            if not job.get("removed"):
                job["status_text"] = (_tr("extracted_status") if ok
                                      else _tr("completed_status"))
                try:
                    self.update_status(message, 100)
                    self._refresh_queue_ui()
                except Exception:
                    pass
        except Exception:
            pass
        finally:
            with self._extract_lock:
                self._extracting = max(0, self._extracting - 1)
            # لو إطفاء الجهاز كان مستني الفك، دلوقتي يقدر يبدأ عدّه
            self._maybe_shutdown()

    def _head_info(self, url):
        """يجيب معلومات الملف من السيرفر من غير ما ينزّله: HEAD الأول، ولو
        السيرفر رفضه أو فشل نجرب GET بطلب بايت واحد ونقفل على طول.
        يرجع قاموس أو None لو معرفناش نوصل."""
        response = None
        try:
            response = requests.head(url, allow_redirects=True, timeout=6,
                                     proxies=self._proxies())
            if response.status_code >= 400:
                response.close()
                response = None
        except Exception:
            response = None
        if response is None:
            try:
                response = requests.get(url, headers={"Range": "bytes=0-0"},
                                        stream=True, timeout=6,
                                        proxies=self._proxies())
                if response.status_code >= 400:
                    response.close()
                    return None
            except Exception:
                return None
        # تحويلة لعنوان داخلي/محلي = رفض (SSRF عبر redirect)
        if response.url and response.url != url \
                and self._url_blocked_private(response.url):
            try:
                response.close()
            except Exception:
                pass
            return None
        try:
            headers = response.headers
            total = 0
            content_range = headers.get("content-range", "")
            m = re.search(r"/(\d+)\s*$", content_range or "")
            if m:
                total = int(m.group(1))
            elif response.request.method == "HEAD" or response.status_code == 200:
                total = int(headers.get("content-length", 0) or 0)
            info = {
                "final_url": response.url or url,
                "filename": _filename_from_disposition(
                    headers.get("content-disposition", "")),
                "disposition": (headers.get("content-disposition", "") or "").lower(),
                "content_type": (headers.get("content-type", "") or "")
                                .split(";")[0].strip().lower(),
                "total_size": total,
                "accept_ranges": (headers.get("accept-ranges", "") or "").lower() == "bytes"
                                 or response.status_code == 206,
            }
            # سيرفرات بتدعم Range بس ما بتعلنش في HEAD — نتأكد بطلب بايت
            # واحد عشان التقسيم الديناميكي يشتغل عليها برضه
            looks_file = (self._looks_like_direct_file(info["final_url"])
                          or (info["filename"] or "").lower().endswith(self.DIRECT_EXTS)
                          or info["content_type"] in self._DIRECT_CONTENT_TYPES
                          or info["content_type"].startswith(("video/", "audio/")))
            if not info["accept_ranges"] and looks_file \
                    and response.request.method == "HEAD":
                try:
                    probe = requests.get(url, headers={"Range": "bytes=0-0"},
                                         stream=True, timeout=6,
                                         proxies=self._proxies())
                    try:
                        if probe.status_code == 206:
                            info["accept_ranges"] = True
                            m2 = re.search(r"/(\d+)\s*$",
                                           probe.headers.get("content-range", "") or "")
                            if m2 and not info["total_size"]:
                                info["total_size"] = int(m2.group(1))
                    finally:
                        probe.close()
                except Exception:
                    pass
            return info
        except Exception:
            return None
        finally:
            try:
                response.close()
            except Exception:
                pass

    def _probe_direct_file(self, url):
        """لرابط من غير امتداد معروف: يسأل السيرفر ده ملف ولا صفحة؟
        يرجع معلومات الملف لو ملف مباشر (زي ZIP من GitHub أو msix برابط
        من غير امتداد)، وNone لو صفحة (text/html) أو معرفناش — وساعتها
        السلوك الحالي بيكمّل زي ما هو."""
        info = self._head_info(url)
        if not info:
            return None
        filename = info["filename"] or ""
        if filename and filename.lower().endswith(self.DIRECT_EXTS):
            return info
        if self._looks_like_direct_file(info["final_url"]):
            return info
        ctype = info["content_type"]
        if ctype in ("text/html", "application/xhtml+xml", "application/json",
                     "text/plain", "text/javascript", "application/javascript"):
            return None
        if "attachment" in info["disposition"]:
            return info
        if ctype.startswith(("video/", "audio/", "image/")):
            return info
        if ctype in self._DIRECT_CONTENT_TYPES:
            return info
        return None

    def _probe_media(self, url):
        """يفحص الرابط بأداة الفيديو: يرجع معلومات الفيديو لو الموقع مدعوم، وإلا None."""
        try:
            info = self._extract_info(
                url, {"quiet": True, "no_warnings": True, "noplaylist": True,
                      "socket_timeout": 20})
            if info and info.get("formats"):
                return info
        except Exception:
            pass
        return None

    def _download_auto(self, job):
        """يختار طريقة التحميل لوحده: فيديو (أي موقع مدعوم) أو ملف مباشر.
        الرابط اللي من غير امتداد بنسأل السيرفر عنه الأول (ملف ولا صفحة؟)
        قبل فحص أداة الفيديو — صفحات الفيديو text/html بتفضل تروح للميديا."""
        url = job["url"]
        job.pop("_probe", None)
        if self._url_blocked_private(url):
            raise RuntimeError(_tr("private_url_blocked"))
        if self._looks_like_direct_file(url):
            self._download_direct_file(job)
        elif self.is_youtube_url(url):
            self._download_media(job)
        else:
            probe = self._probe_direct_file(url)
            if probe:
                job["_probe"] = probe
                self._download_direct_file(job)
            elif self._probe_media(url):
                self._download_media(job)
            else:
                self._download_direct_file(job)

    # ================= إضافة المتصفح =================
    EXTENSION_PORT = EXTENSION_PORT_MIN   # أول منفذ بنجرّبه (127.0.0.1 بس)

    def _ensure_pairing_token(self):
        """يجيب كود ربط الإضافة لحساب المستخدم ده، ويولّده أول مرة.

        الكود عشوائي طويل وبيتحفظ في ملف حالة المستخدم (صلاحيات
        مقيدة)، فكل حساب ويندوز له كوده المستقل ونسخته المستقلة."""
        token = _load_pairing_token()
        if not token or len(token) < 24:
            token = secrets.token_urlsafe(32)
            self._update_state(pairing_token=token)
        self._pairing_token = token
        return token

    def _regenerate_pairing_token(self):
        self._pairing_token = secrets.token_urlsafe(32)
        self._update_state(pairing_token=self._pairing_token)
        return self._pairing_token

    def _show_pairing_dialog(self):
        """نافذة كود الربط: المستخدم ينسخه ويلصقه في الإضافة مرة واحدة."""
        win = tk.Toplevel(self.root)
        win.title(_disp(_tr("pairing_title")))
        ttk.Label(win, text=_disp(_tr("pairing_text")),
                  justify="left").pack(padx=15, pady=(12, 8), anchor="w")
        code_var = tk.StringVar(value=self._pairing_token)
        entry = ttk.Entry(win, textvariable=code_var, width=52,
                          state="readonly", justify="center")
        entry.pack(padx=15, pady=4, fill="x")

        def _copy():
            self.root.clipboard_clear()
            self.root.clipboard_append(code_var.get())
            self.update_status(_tr("pairing_copied"), 0)

        def _regen():
            if messagebox.askyesno(
                    _disp(_tr("pairing_title")),
                    _disp(_tr("pairing_regen_confirm")), parent=win):
                code_var.set(self._regenerate_pairing_token())

        btns = ttk.Frame(win)
        btns.pack(pady=12)
        ttk.Button(btns, text=_disp(_tr("pairing_copy")),
                   command=_copy).pack(side="left", padx=5)
        ttk.Button(btns, text=_disp(_tr("pairing_regen")),
                   command=_regen).pack(side="left", padx=5)
        ttk.Button(btns, text=_disp(_tr("cancel")),
                   command=win.destroy).pack(side="left", padx=5)
        win.transient(self.root)
        win.grab_set()

    def _start_extension_listener(self):
        """سيرفر محلي صغير: الإضافة بتبعت رابط فيديو/ملف فيتضاف للطابور.
        مربوط على 127.0.0.1 بس، فمحدش من برّه الجهاز يقدر يوصله.
        بنجرّب 8765 الأول، ولو مشغول (مثلاً نسخة البرنامج شغالة في
        حساب ويندوز تاني) بناخد أول منفذ فاضي لحد 8779، فكل حساب
        يبقى له نسخته المستقلة والإضافة تعرف توصله."""
        app = self

        class _ExtensionHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _origin_allowed(self):
                """طبقة حماية إضافية: أي Origin/Referer من موقع http/https
                بيترفض (طلب CSRF من صفحة ويب). الطلبات المسموحة:
                - من الإضافة نفسها (Origin أو Referer بيبدأ بـ
                  chrome-extension:// أو moz-extension://) — وده بيشمل
                  كروم وBrave وEdge لأنهم نفس النظام.
                - من غير Origin وReferer خالص (نسخة تانية من البرنامج).
                دي طبقة تانية فوق الهيدر الخاص الإلزامي في _authorized."""
                for header in ("Origin", "Referer"):
                    value = (self.headers.get(header) or "").strip().lower()
                    if value and not value.startswith(
                            ("chrome-extension://", "moz-extension://")):
                        return False
                return True

            def _host_allowed(self):
                """فحص Host ضد DNS rebinding: الطلب لازم يكون موجّه
                لعنواننا المحلي نفسه (127.0.0.1/localhost) وبالمنفذ
                اللي بنسمع عليه — أي دومين بيوجّه لينا بيترفض."""
                host = (self.headers.get("Host") or "").strip().lower()
                if not host:
                    return False
                try:
                    parsed = urllib.parse.urlparse("//" + host)
                    hostname = (parsed.hostname or "").rstrip(".")
                    port = parsed.port
                except Exception:
                    return False
                if hostname not in ("127.0.0.1", "localhost", "::1"):
                    return False
                return port is None or port == app._listener_port

            def _token_ok(self):
                """كود الربط السرّي بتاع حساب المستخدم ده وصل صح؟"""
                sent = (self.headers.get("X-MiniIDM-Token") or "").strip()
                return bool(sent and app._pairing_token) and \
                    hmac.compare_digest(sent, app._pairing_token)

            def _authorized(self, require_token=True):
                """التحقق من المستمع المحلي، طبقات فوق بعض:
                1) Host لازم يكون عنواننا المحلي (ضد DNS rebinding).
                2) الهيدر الخاص X-MiniIDM-Client: extension — صفحات
                   الويب ما تقدرش تبعته من غير إذن CORS مننا.
                3) فحص Origin/Referer.
                4) كود الربط السرّي (لأي عملية بتغيّر حالة البرنامج).
                الـ ping بس بيعدي من غير كود عشان الإضافة تكتشف
                البرنامج قبل الربط، ورده من غير كود ما فيهوش اسم
                المستخدم ولا أي معلومة حساسة."""
                client = (self.headers.get("X-MiniIDM-Client") or "").strip()
                if client != "extension" or not self._host_allowed() \
                        or not self._origin_allowed():
                    return False
                return self._token_ok() if require_token else True

            def _reject_unauthorized(self, pairing=False):
                self._send_json(
                    {"ok": False, "pairing_required": bool(pairing),
                     "message": _tr("pairing_required" if pairing
                                    else "listener_rejected")}, 403)

            def _gate(self, path, require_token=True):
                """بوابة كل طلب: حد المعدل الأول، وبعدين التحقق.
                بيرجع True لو الطلب يكمل، وFalse لو اترفض واترد عليه."""
                if not app._rate_limiter_paths.allow(path):
                    self._send_json(
                        {"ok": False, "message": _tr("rate_limited")}, 429)
                    return False
                if not self._authorized(require_token=require_token):
                    # لو المشكلة كود الربط بس، نقول للمستخدم يعمل إيه
                    # بدل رفض صامت: الهيدر والـ Host والـ Origin تمام
                    # والكود ناقص/غلط = الإضافة مش مربوطة لسه
                    pairing = require_token and not self._token_ok() and \
                        self._authorized(require_token=False)
                    self._reject_unauthorized(pairing=pairing)
                    return False
                return True

            def _request_url(self, parsed):
                """رابط التحميل من جسم POST (JSON أو فورم) أو من
                الـ query string — الإضافة بتبعته في الجسم."""
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = 0
                if length > 0:
                    raw = self.rfile.read(min(length, 65536))
                    try:
                        data = json.loads(raw.decode("utf-8"))
                        if isinstance(data, dict) and data.get("url"):
                            return str(data["url"]).strip()
                    except Exception:
                        pass
                    q = urllib.parse.parse_qs(raw.decode("utf-8", "ignore"))
                    if q.get("url"):
                        return q["url"][0].strip()
                q = urllib.parse.parse_qs(parsed.query)
                return (q.get("url") or [""])[0].strip()

            def _send_json(self, data, code=200):
                body = json.dumps(data, ensure_ascii=False).encode("utf-8")
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    # مفيش Access-Control-Allow-Origin عام: بنعكسه بس
                    # لو الطلب جاي من الإضافة، فصفحات الويب ما تقدرش
                    # تقرأ الرد حتى لو بعتت طلب
                    origin = (self.headers.get("Origin") or "").strip()
                    if origin.lower().startswith(
                            ("chrome-extension://", "moz-extension://")):
                        self.send_header("Access-Control-Allow-Origin", origin)
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass  # الإضافة قفلت الاتصال قبل ما تقرأ الرد — مش مشكلة

            def _ping_payload(self):
                # تعريف النسخة دي للإضافة وفحص النسخة الواحدة. اسم
                # المستخدم ما بيظهرش غير للي معاه كود الربط الصح —
                # قبل الربط الرد بيقول بس إن البرنامج موجود ولسه
                # محتاج ربط، من غير أي معلومة عن الحساب.
                paired = self._token_ok()
                return {"ok": True, "app": "Mini IDM",
                        "username": app._username if paired else "",
                        "paired": paired,
                        "port": app._listener_port}

            def do_GET(self):
                # GET للـ ping بس (فحص إن البرنامج شغال). العمليات اللي
                # بتغيّر حالة البرنامج (/add و/open و/show) POST بس
                # وبكود الربط — GET عليها بيترفض 405.
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path == "/ping":
                    if not self._gate("/ping", require_token=False):
                        return
                    self._send_json(self._ping_payload())
                    return
                if not self._gate(parsed.path):
                    return
                if parsed.path in ("/add", "/open", "/show"):
                    self._send_json(
                        {"ok": False,
                         "message": _tr("post_only")}, 405)
                    return
                self._send_json({"ok": False, "message": _tr("unknown_path")}, 404)

            def do_POST(self):
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path == "/ping":
                    if not self._gate("/ping", require_token=False):
                        return
                    self._send_json(self._ping_payload())
                    return
                if not self._gate(parsed.path):
                    return
                if parsed.path == "/add":
                    ok, msg = app._extension_add_url(self._request_url(parsed))
                    self._send_json({"ok": ok, "message": msg})
                    return
                if parsed.path == "/open":
                    # زرار الفيديو في المتصفح: الرابط بس يروح للبرنامج،
                    # ونافذته تتجاب لقدام عشان المستخدم يختار الجودة ويدوس بدء التحميل
                    ok, msg = app._extension_open_url(self._request_url(parsed))
                    self._send_json({"ok": ok, "message": msg})
                    return
                if parsed.path == "/show":
                    # نسخة تانية اتفتحت والبرنامج شغال في الخلفية:
                    # نظهر النافذة بدل ما نفتح نسخة جديدة
                    app.root.after(0, app._bring_to_front)
                    self._send_json({"ok": True, "message": _tr("shown_msg")})
                    return
                self._send_json({"ok": False, "message": _tr("unknown_path")}, 404)

        server = None
        for port in range(EXTENSION_PORT_MIN, EXTENSION_PORT_MAX + 1):
            try:
                server = http.server.ThreadingHTTPServer(
                    ("127.0.0.1", port), _ExtensionHandler)
                self._listener_port = port
                break
            except OSError:
                continue  # المنفذ مشغول — جرّب اللي بعده
        if server is None:
            return
        self._extension_listener_on = True
        if self._listener_port != self.EXTENSION_PORT:
            # منفذ بديل: غالباً نسخة تانية شغالة في حساب ويندوز تاني.
            # نبلّغ المستخدم في شريط الحالة (بعد ما الواجهة تجهز).
            msg = _tr("alt_port_status", port=self._listener_port,
                      username=self._username)
            try:
                self.root.after(800, lambda: self.update_status(msg, 0))
            except Exception:
                pass
        try:
            server.serve_forever()
        except Exception:
            pass
        finally:
            self._extension_listener_on = False

    def _url_blocked_private(self, url):
        """رابط بيوجّه لعنوان داخلي/محلي؟ مع بروكسي مضبوط يدوياً
        التحليل بيحصل عند البروكسي، فبنفحص العناوين الحرفية بس
        عشان ما نكسرش تحميلات شرعية ماشية عبر البروكسي."""
        return _url_points_private(url, resolve_dns=not self._proxy)

    def _extension_add_url(self, url):
        """يضيف رابط جاي من إضافة المتصفح — مع رفض الروابط الغلط والمكررة.
        الملف المباشر بيتضاف للطابور على طول، أما الفيديو فالرابط بس يروح
        للبرنامج ونافذته تتجاب لقدام عشان المستخدم يختار الجودة ويدوس
        بدء التحميل — من غير تحميل أوتوماتيك."""
        if not url or not (url.startswith("http://") or url.startswith("https://")):
            return False, _tr("invalid_link")
        if self._url_blocked_private(url):
            return False, _tr("private_url_blocked")
        with self._queue_lock:
            for job in self.jobs:
                if (not job["removed"] and job["url"] == url
                        and job["status"] in ("waiting", "downloading", "paused", "retrying")):
                    return False, _tr("already_queued")
        if self._looks_like_direct_file(url):
            self._new_job(url)
            self.update_status(_tr("link_received"))
            return True, _tr("added_queue_ok")
        # فيديو: الرابط بس يروح للبرنامج، ونافذته تتجاب لقدام
        return self._extension_open_url(url)

    def _extension_open_url(self, url):
        """رابط فيديو جاي من الإضافة: يتحط في خانة الرابط بس (من غير تحميل)،
        ونافذة البرنامج تتجاب لقدام عشان المستخدم يختار الجودة ويدوس بدء التحميل.
        لو الرابط موجود في الطابور أصلاً بيرفضه عشان ما يتضافش مرتين."""
        if not url or not (url.startswith("http://") or url.startswith("https://")):
            return False, _tr("invalid_link")
        if self._url_blocked_private(url):
            return False, _tr("private_url_blocked")
        with self._queue_lock:
            for job in self.jobs:
                if (not job["removed"] and job["url"] == url
                        and job["status"] in ("waiting", "downloading", "paused", "retrying")):
                    return False, _tr("already_queued")
        self.root.after(0, lambda: self._open_url_in_app(url))
        return True, _tr("link_sent_choose")

    def _open_url_in_app(self, url):
        """(في خيط الواجهة) يحط الرابط في الخانة، يجيب النافذة لقدام،
        ويجلب الجودات أوتوماتيك لو الرابط فيديو (الملف المباشر ملهوش جودة)."""
        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, url)
        # رابط جديد: جودات الفيديو اللي قبله ما تنفعش معاه — نمسحها فوراً
        # عشان ما تفضلش جودة قديمة معروضة جنب رابط جديد
        self.available_qualities.clear()
        self._qualities_url = None
        self.quality_combo["values"] = []
        self.quality_combo.set("")
        self._pending_fetch_url = url
        self._bring_to_front()
        if self._looks_like_direct_file(url):
            self.update_status(_tr("link_received_press"), 0)
            return
        self.update_status(_tr("fetching_qualities"), 0)
        self.fetch_btn.config(state="disabled")
        # جلب أوتوماتيك: لو فشل (رابط ملف من غير امتداد، أو موقع مش مدعوم)
        # مفيش نافذة خطأ — الرابط جاهز والتحميل نفسه هيشتغل
        threading.Thread(target=self._fetch_media_qualities, args=(url, False),
                         daemon=True).start()

    def _bring_to_front(self):
        """يجيب نافذة البرنامج لقدام فوق كل النوافذ (حتى لو متصغّرة في شريط المهام)."""
        try:
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(500, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
        except Exception:
            pass

    def update_status(self, text, progress=None):
        shown = _disp(text)
        self.root.after(0, lambda: self.status_label.config(text=shown))
        if progress is not None:
            self.root.after(0, lambda: self.progress_bar.config(value=progress))

    # ================= طابور التحميلات =================
    MAX_ATTEMPTS = 3   # عدد المحاولات التلقائية قبل ما المهمة تفشل نهائياً
    RETRY_DELAY = 5    # ثواني بين المحاولة والتانية

    def _new_job(self, url, quality_label=None, format_code=None):
        """يضيف مهمة تحميل جديدة للطابور ويرجعها."""
        with self._queue_lock:
            self._job_counter += 1
            job_id = self._job_counter
        if format_code is None:
            quality_label = _tr("auto_best")
            format_code = ("bestvideo[vcodec^=avc1]+bestaudio[ext=m4a]/"
                           "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best")
        job = {
            "id": job_id, "url": url, "quality": quality_label,
            "format_code": format_code, "status": "waiting", "progress": 0.0,
            "status_text": _tr("waiting"), "attempts": 0, "title": url[:60],
            "error": "", "removed": False, "pause_event": threading.Event(),
        }
        with self._queue_lock:
            self.jobs.append(job)
        # تحميل جديد أثناء عدّ إطفاء الجهاز = إلغاء الإطفاء على طول
        if self._shutdown_after_id is not None:
            self.root.after(0, lambda: (
                self._cancel_shutdown_countdown(silent=True),
                self.shutdown_var.set(False),
                setattr(self, "_shutdown_when_done", False),
                setattr(self, "_shutdown_armed_done", False),
                self.update_status(
                    _tr("shutdown_cancelled_new_job"), 0)))
        self._persist_queue()
        self._refresh_queue_ui()
        return job

    CONCURRENT_CHOICES = (1, 2, 3)

    def _concurrent_count(self):
        return self._concurrent_value if self._concurrent_value in self.CONCURRENT_CHOICES else 1

    def _queue_worker(self):
        """موزّع خلفي: يشغّل مهام منتظرة بالتوازي لحد العدد اللي اختاره
        المستخدم (الافتراضي 1 — واحدة ورا التانية زي قبل كده بالظبط)."""
        persist_counter = 0
        while True:
            to_start = []
            with self._queue_lock:
                slots = self._concurrent_count() - len(self._active_jobs)
                if slots > 0:
                    for job in self.jobs:
                        if slots <= 0:
                            break
                        if not job["removed"] and job["status"] == "waiting":
                            # نحجز المهمة فوراً عشان ما تتاخدش مرتين
                            job["status"] = "downloading"
                            job["status_text"] = _tr("downloading")
                            self._active_jobs.add(job["id"])
                            to_start.append(job)
                            slots -= 1
            for job in to_start:
                threading.Thread(target=self._run_job, args=(job,),
                                 daemon=True).start()
            # أثناء التحميل نحفظ القائمة كل ~10 ثواني (العنوان والنسبة
            # ومسار الملف) عشان لو البرنامج اتقفل فجأة ترجع حديثة
            persist_counter += 1
            if persist_counter >= 33:
                persist_counter = 0
                with self._queue_lock:
                    has_active = bool(self._active_jobs)
                if has_active:
                    self._persist_queue()
            time.sleep(0.3)

    def _run_job(self, job):
        with self._queue_lock:
            self._active_jobs.add(job["id"])
        job["attempts"] += 1
        job["status"] = "downloading"
        job["status_text"] = _tr("downloading")
        job["pause_event"].clear()
        self._refresh_queue_ui()
        # تحديد المهمة الشغالة في القايمة عشان أزرار الإيقاف/المتابعة تشتغل
        # عليها على طول — بس لو هي الوحيدة الشغالة، عشان التحديد ما يتنططش
        with self._queue_lock:
            only_active = len(self._active_jobs) == 1
        if only_active:
            self.root.after(0, lambda: self.queue_tree.selection_set(str(job["id"])))
        try:
            self._download_auto(job)
            if job["removed"]:
                return
            job["status"] = "done"
            job["progress"] = 100.0
            job["status_text"] = _tr("completed_status")
            # تحميل اكتمل — لو إطفاء الجهاز مفعّل، ده اللي بيجهّزه
            self._shutdown_armed_done = True
            self.update_status(_tr("completed_title", title=job["title"]), 100)
            # لو الملف مضغوط والفك التلقائي شغال، يتفك في الخلفية
            self._maybe_auto_extract(job)
        except _Paused:
            if job["removed"]:
                return
            job["status"] = "paused"
            job["status_text"] = _tr("paused_status")
            self.update_status(_tr("paused_msg"), job["progress"])
        except Exception as e:
            if job["removed"]:
                return
            job["error"] = str(e)
            if job["attempts"] < self.MAX_ATTEMPTS:
                job["status"] = "retrying"
                job["status_text"] = _tr(
                    "retrying", attempt=job["attempts"],
                    max=self.MAX_ATTEMPTS)
                self._refresh_queue_ui()
                # الانتظار قبل إعادة المحاولة في خيط جانبي عشان ما يحجزش
                # مكان تحميل متزامن على الفاضي
                def _requeue():
                    time.sleep(self.RETRY_DELAY)
                    if not job["removed"] and job["status"] == "retrying":
                        job["status"] = "waiting"
                        job["status_text"] = _tr("waiting")
                        self._persist_queue()
                        self._refresh_queue_ui()
                threading.Thread(target=_requeue, daemon=True).start()
            else:
                job["status"] = "failed"
                job["status_text"] = _tr("failed_status", error=str(e)[:60])
                self.update_status(_tr("failed_msg"), job["progress"])
        finally:
            with self._queue_lock:
                self._active_jobs.discard(job["id"])
            # الحالة النهائية للمهمة (اكتمل/متوقف/فشل/إعادة محاولة) تتحفظ
            # عشان لو البرنامج اتقفل القائمة ترجع زي ما هي
            self._persist_queue()
            self._refresh_queue_ui()
            # لو دي كانت آخر مهمة وإطفاء الجهاز مفعّل، يبدأ العدّ التنازلي
            self._maybe_shutdown()

    def _set_job_progress(self, job, text, progress=None, live=False):
        """يحدّث سطر المهمة في القائمة وسطر الحالة تحت الشريط.
        live=True لتحديثات التحميل المباشرة (نسبة/ميجا/سرعة/متبقي):
        سطر الحالة بيوري أول تحميل شغال + عدد الباقيين، وبيتحدّث
        بهدوء حوالي 3 مرات في الثانية من غير ما يتنطط بين المهام."""
        job["status_text"] = text
        if progress is not None:
            job["progress"] = progress
        self._refresh_queue_ui()
        if not live:
            job.pop("_live_text", None)
            job.pop("_live_progress", None)
            self.update_status(text, progress)
            return
        job["_live_text"] = text
        job["_live_progress"] = progress
        now = time.monotonic()
        if now - self._last_label_update < 0.3 and (progress or 0) < 100:
            return
        self._last_label_update = now
        with self._queue_lock:
            active = [j for j in self.jobs
                      if j["id"] in self._active_jobs and not j["removed"]]
            live_jobs = [j for j in active if j.get("_live_text")]
        if not live_jobs:
            self.update_status(text, progress)
            return
        first = live_jobs[0]
        label = first["_live_text"]
        if len(active) > 1:
            label += _tr("more_active", count=len(active) - 1)
        self.update_status(label, first.get("_live_progress"))

    def _refresh_queue_ui(self):
        """يجدول تحديث القايمة على خيط الواجهة — مع منع التزاحم."""
        if self._ui_refresh_pending:
            return
        self._ui_refresh_pending = True
        self.root.after(0, self._do_refresh_queue_ui)

    def _do_refresh_queue_ui(self):
        self._ui_refresh_pending = False
        try:
            selected = set(self.queue_tree.selection())
            for child in self.queue_tree.get_children():
                self.queue_tree.delete(child)
            with self._queue_lock:
                jobs = list(self.jobs)
            for job in jobs:
                if job["removed"]:
                    continue
                self.queue_tree.insert(
                    "", "end", iid=str(job["id"]),
                    text=_disp(job["title"][:70]),
                    values=(_disp(job["status_text"]),
                            f"{job['progress']:.0f}%"))
            for iid in selected:
                if self.queue_tree.exists(iid):
                    self.queue_tree.selection_add(iid)
        except Exception:
            pass

    def toggle_queue(self):
        """تصغير/تكبير قايمة التحميلات — يخفي الجدول أو يظهره ويصغّر النافذة معاه.
        لو النافذة مكسّمة (maximized) مابنغيّرش حجمها عشان نحافظ على حالتها."""
        if self.queue_visible:
            self.queue_tree.pack_forget()
            self.queue_toggle_btn.config(text=_disp(_tr("downloads_list_up")))
            self.queue_visible = False
            if self.root.state() != "zoomed":
                self.root.geometry("760x400")
        else:
            self.queue_tree.pack(fill="both", expand=True)
            self.queue_toggle_btn.config(text=_disp(_tr("downloads_list")))
            self.queue_visible = True
            if self.root.state() != "zoomed":
                self.root.geometry("760x680")
        self._save_window_state()

    # --- حفظ واسترجاع حالة النافذة (الحجم، التكبير، إخفاء القايمة) ---
    # --- عدد أجزاء التحميل المتوازي ---
    PARTS_CHOICES = (4, 8, 16, 32)

    def _parts_count(self):
        """عدد الأجزاء اللي اختاره المستخدم (بيتقرأ من خيوط التحميل،
        فبنرجّع رقم محفوظ بدل ما نقرأ القائمة نفسها)."""
        return self._parts_value if self._parts_value in self.PARTS_CHOICES else 8

    def _on_parts_changed(self, event=None):
        try:
            self._parts_value = int(self.parts_combo.get())
        except (TypeError, ValueError):
            self._parts_value = 8
        # نحفظ الاختيار فوراً عشان يفضل موجود بعد قفل البرنامج وفتحه
        self._save_window_state()
        self.update_status(_tr("parts_status", value=self._parts_value), 0)

    SPEED_CHOICES = (0.0, 0.5, 1.0, 2.0, 5.0, 10.0)

    def _on_concurrent_changed(self, event=None):
        try:
            self._concurrent_value = int(self.concurrent_combo.get())
        except (TypeError, ValueError):
            self._concurrent_value = 1
        self._save_window_state()
        self.update_status(
            _tr("concurrent_status", value=self._concurrent_value), 0)

    def _set_speed_limit(self, value):
        """تثبيت حد السرعة من أي مكان (قائمة الملف أو صف الإعدادات)
        ومزامنة الاتنين مع بعض وحفظ الاختيار."""
        try:
            self._speed_limit_mbps = float(value)
        except (TypeError, ValueError):
            self._speed_limit_mbps = 0.0
        self._rate_limiter.set_rate(self._speed_limit_mbps * 1024 * 1024)
        if hasattr(self, "speed_combo"):
            self.speed_combo.set(_disp(_tr("no_limit"))
                                 if self._speed_limit_mbps == 0
                                 else f"{self._speed_limit_mbps:g}")
        if hasattr(self, "_speed_menu_var"):
            self._speed_menu_var.set(self._speed_limit_mbps)
        self._save_window_state()
        if self._speed_limit_mbps > 0:
            self.update_status(_tr("speed_status",
                                   value=f"{self._speed_limit_mbps:g}"), 0)
        else:
            self.update_status(_tr("speed_status_none"), 0)

    def _on_speed_changed(self, event=None):
        text = self.speed_combo.get()
        try:
            value = 0.0 if text in ("بدون حد", "No limit",
                                    _disp("بدون حد")) else float(text)
        except (TypeError, ValueError):
            value = 0.0
        self._set_speed_limit(value)

    def _on_categorize_changed(self):
        self._categorize = bool(self.categorize_var.get())
        if self._categorize:
            self._ensure_category_folders()
        self._save_window_state()
        self.update_status(
            _tr("categorize_on") if self._categorize
            else _tr("categorize_off"), 0)

    def _on_start_minimized_changed(self):
        self._start_minimized = bool(self._start_minimized_var.get())
        self._save_window_state()
        self.update_status(
            _tr("start_min_on") if self._start_minimized
            else _tr("start_min_off"), 0)

    def _on_ytdlp_update_changed(self):
        self._ytdlp_auto_update = bool(self._ytdlp_update_var.get())
        self._update_state(ytdlp_auto_update=self._ytdlp_auto_update)
        if self._ytdlp_auto_update:
            # فعّله دلوقتي: فحص فوري في الخلفية بدل انتظار 12 ساعة
            self._ytdlp_last_check = 0.0
            threading.Thread(target=self._ytdlp_update_worker,
                             daemon=True).start()

    def _ytdlp_update_worker(self):
        """فحص تحديث yt-dlp في الخلفية كل 12 ساعة.

        التحديث بينزل في مجلد بيانات المستخدم وبيتفعل من الفتحة
        الجاية، فالتحميلات الجارية ما بتتأثرش أبداً. الفشل صامت
        تقريباً: رسالة حالة هادية وهنحاول في الفحص الجاي."""
        while True:
            if self._ytdlp_auto_update:
                now = time.time()
                if now - self._ytdlp_last_check >= YT_DLP_UPDATE_INTERVAL:
                    self._ytdlp_last_check = now
                    self._update_state(ytdlp_last_check=now)
                    new_version = _check_yt_dlp_update()
                    if new_version:
                        try:
                            self.root.after(
                                0, lambda v=new_version: self.update_status(
                                    _tr("ytdlp_updated", version=v), 0))
                        except Exception:
                            pass
            time.sleep(3600)  # نصحى كل ساعة نشوف عدى 12 ساعة ولا لأ

    def _on_auto_extract_changed(self):
        self._auto_extract = bool(self.auto_extract_var.get())
        self._save_window_state()
        self.update_status(
            _tr("auto_extract_on") if self._auto_extract
            else _tr("auto_extract_off"), 0)

    # --- كوكيز المتصفح والبروكسي ---
    COOKIES_CHOICES = {"بدون": "", "None": "", "Chrome": "chrome",
                       "Brave": "brave", "Edge": "edge",
                       "Firefox": "firefox"}

    def _on_cookies_changed(self, event=None):
        shown = self.cookies_combo.get()
        label = next((k for k in self.COOKIES_CHOICES
                      if k == shown or _disp(k) == shown), shown)
        self._cookies_browser = self.COOKIES_CHOICES.get(label, "")
        self._update_state(cookies_browser=self._cookies_browser)
        if self._cookies_browser:
            self.update_status(_tr("cookies_status", label=label), 0)
        else:
            self.update_status(_tr("cookies_none"), 0)

    def _apply_proxy(self):
        value = self.proxy_entry.get().strip()
        if value and not re.fullmatch(
                r"(https?|socks5h?|socks4)://[^\s/]+(:\d+)?(/\S*)?", value):
            messagebox.showwarning(_disp(_tr("notice")),
                                   _disp(_tr("proxy_invalid_msg")))
            self.proxy_entry.delete(0, tk.END)
            self.proxy_entry.insert(0, self._proxy)
            self.update_status(_tr("proxy_invalid_status"), 0)
            return
        self._proxy = value
        self._update_state(proxy=value)
        self.update_status(
            _tr("proxy_status", value=value) if value
            else _tr("proxy_none"), 0)

    def _ydl_network_opts(self):
        """خيارات الشبكة لأداة الفيديو: كوكيز المتصفح والبروكسي لو مفعّلين."""
        opts = {}
        if self._cookies_browser:
            opts["cookiesfrombrowser"] = (self._cookies_browser,)
        if self._proxy:
            opts["proxy"] = self._proxy
        return opts

    def _proxies(self):
        """البروكسي بصيغة مكتبة requests للتحميلات المباشرة (أو None)."""
        if not self._proxy:
            return None
        return {"http": self._proxy, "https": self._proxy}

    def _extract_info(self, url, base_opts):
        """يجلب معلومات فيديو بأداة الفيديو مع الكوكيز والبروكسي.
        لو الكوكيز فشلت (المتصفح مفتوح وقافل ملف الكوكيز مثلاً) بيحاول
        مرة تانية من غيرها بدل ما العملية كلها تقع، وبيبلّغ المستخدم."""
        opts = dict(base_opts)
        opts.update(self._ydl_network_opts())
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.extract_info(url, download=False)
        except Exception:
            if not self._cookies_browser:
                raise
            self.update_status(_tr("cookies_failed"), 0)
            opts.pop("cookiesfrombrowser", None)
            with yt_dlp.YoutubeDL(opts) as ydl:
                return ydl.extract_info(url, download=False)

    def _ydl_download(self, ydl_opts, url):
        """ينزّل بأداة الفيديو، ولو الكوكيز بوّظت المحاولة بيحاول مرة
        تانية من غيرها (الملفات الجزئية بتكمّل عادي)."""
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
        except _Paused:
            raise
        except Exception:
            if "cookiesfrombrowser" not in ydl_opts:
                raise
            self.update_status(_tr("cookies_failed"), 0)
            retry_opts = dict(ydl_opts)
            retry_opts.pop("cookiesfrombrowser", None)
            with yt_dlp.YoutubeDL(retry_opts) as ydl:
                ydl.download([url])

    # --- إطفاء الجهاز بعد الانتهاء ---
    def _on_shutdown_toggle(self):
        self._shutdown_when_done = bool(self.shutdown_var.get())
        if self._shutdown_when_done:
            # لازم تحميل يكتمل بعد التفعيل — قائمة فاضية أو مكتملة
            # أصلاً ما تطفيش الجهاز
            self._shutdown_armed_done = False
            self.update_status(_tr("shutdown_on"), 0)
            self._maybe_shutdown()
        else:
            self._cancel_shutdown_countdown(silent=True)
            self.update_status(_tr("shutdown_off"), 0)

    def _maybe_shutdown(self):
        """يبدأ عدّ الإطفاء التنازلي بس لو: الاختيار مفعّل، وفيه تحميل
        اكتمل بعد التفعيل، ومفيش أي تحميل منتظر أو شغال أو متوقف أو
        بيحاول تاني. قائمة فاضية أو فاشلة بس أو فيها متوقف = مفيش إطفاء."""
        if not self._shutdown_when_done or not self._shutdown_armed_done:
            return
        if self._shutdown_after_id is not None:
            return
        # فك ضغط شغال؟ نستنى يخلص الأول — آخر خطوة منه بتنادي هنا تاني
        with self._extract_lock:
            if self._extracting > 0:
                return
        with self._queue_lock:
            jobs = [j for j in self.jobs if not j["removed"]]
        if not any(j["status"] == "done" for j in jobs):
            return
        if any(j["status"] in ("waiting", "downloading", "retrying", "paused")
               for j in jobs):
            return
        self.root.after(0, self._start_shutdown_countdown)

    def _start_shutdown_countdown(self):
        if self._shutdown_after_id is not None:
            return
        self._shutdown_seconds_left = 60
        self.cancel_shutdown_btn.config(state="normal")
        # النافذة تتجاب لقدام عشان العدّ التنازلي يتشاف ويتلغي لو عايز
        self._bring_to_front()
        self._shutdown_tick()

    def _shutdown_tick(self):
        if self._shutdown_seconds_left <= 0:
            self._shutdown_after_id = None
            self.cancel_shutdown_btn.config(state="disabled")
            self._execute_shutdown()
            return
        self.update_status(
            _tr("shutdown_countdown",
                seconds=self._shutdown_seconds_left), 100)
        self._shutdown_seconds_left -= 1
        self._shutdown_after_id = self.root.after(1000, self._shutdown_tick)

    def _cancel_shutdown_countdown(self, silent=False):
        was_counting = self._shutdown_after_id is not None
        if was_counting:
            try:
                self.root.after_cancel(self._shutdown_after_id)
            except Exception:
                pass
            self._shutdown_after_id = None
        try:
            self.cancel_shutdown_btn.config(state="disabled")
        except Exception:
            pass
        if was_counting and not silent:
            self.shutdown_var.set(False)
            self._shutdown_when_done = False
            self._shutdown_armed_done = False
            self.update_status(_tr("shutdown_cancelled"), 0)

    @staticmethod
    def _shutdown_command(platform=None):
        platform = platform or sys.platform
        if platform == "win32":
            return ["shutdown", "/s", "/t", "10",
                    "/c", _tr("shutdown_comment")]
        if platform == "darwin":
            return ["osascript", "-e",
                    'tell app "System Events" to shut down']
        return ["systemctl", "poweroff"]

    def _execute_shutdown(self):
        self.shutdown_var.set(False)
        self._shutdown_when_done = False
        self._shutdown_armed_done = False
        self._save_window_state()
        self._persist_queue()
        try:
            subprocess.Popen(self._shutdown_command())
            self.update_status(_tr("shutting_down"), 100)
        except Exception:
            # لينكس من غير صلاحيات systemctl — نجرب shutdown العادية
            try:
                subprocess.Popen(["shutdown", "-h", "now"])
                self.update_status(_tr("shutting_down"), 100)
            except Exception as e:
                self.update_status(_tr("shutdown_failed", error=e), 0)

    # --- لصق روابط متعددة مرة واحدة ---
    @staticmethod
    def _extract_urls(text):
        """يطلع كل روابط http/https من نص (سطر لكل رابط أو مخلوطة بكلام)،
        من غير تكرار وبنفس الترتيب."""
        urls = []
        for match in re.findall(r"https?://[^\s<>\"']+", text or ""):
            url = match.rstrip(").,;،]}")
            if url and url not in urls:
                urls.append(url)
        return urls

    def _add_urls_batch(self, urls):
        """يضيف مجموعة روابط للطابور مرة واحدة، ويتخطى المكرر الموجود
        أصلاً في القائمة، ويرجع (اتضاف كام، اتخطى كام)."""
        added = skipped = 0
        for url in urls:
            if self._url_blocked_private(url):
                skipped += 1  # رابط داخلي/محلي — مرفوض للحماية
                continue
            with self._queue_lock:
                duplicate = any(
                    not j["removed"] and j["url"] == url
                    and j["status"] in ("waiting", "downloading",
                                        "paused", "retrying")
                    for j in self.jobs)
            if duplicate:
                skipped += 1
                continue
            self._new_job(url)
            added += 1
        return added, skipped

    def _batch_summary(self, added, skipped, urls):
        parts = [_tr("batch_added", added=added)]
        if skipped:
            parts.append(_tr("batch_skipped", skipped=skipped))
        if any(not self._looks_like_direct_file(u) for u in urls):
            parts.append(_tr("batch_best"))
        self.update_status(" — ".join(parts), 0)

    def _show_batch_dialog(self):
        """نافذة لصق روابط كتير مرة واحدة (رابط في كل سطر)."""
        win = tk.Toplevel(self.root)
        win.title(_disp(_tr("batch_title")))
        ttk.Label(win, text=_disp(_tr("batch_label"))).pack(
            padx=15, pady=(12, 5), anchor="w")
        text_box = tk.Text(win, width=70, height=12)
        text_box.pack(padx=15, fill="both", expand=True)
        # لصق تلقائي من الحافظة لو فيها روابط — توفير خطوة
        try:
            clipboard = self.root.clipboard_get()
            if self._extract_urls(clipboard):
                text_box.insert("1.0", clipboard)
        except Exception:
            pass
        text_box.focus_set()

        def _confirm():
            urls = self._extract_urls(text_box.get("1.0", tk.END))
            if not urls:
                messagebox.showwarning(
                    _disp(_tr("notice")), _disp(_tr("batch_none")),
                    parent=win)
                return
            added, skipped = self._add_urls_batch(urls)
            win.destroy()
            self._batch_summary(added, skipped, urls)

        btns = ttk.Frame(win)
        btns.pack(pady=12)
        ttk.Button(btns, text=_disp(_tr("batch_add_all")), command=_confirm).pack(
            side="left", padx=5)
        ttk.Button(btns, text=_disp(_tr("cancel")), command=win.destroy).pack(
            side="left", padx=5)
        win.transient(self.root)
        win.grab_set()

    def _state_path(self):
        return _state_file_path()

    def _load_window_state(self):
        try:
            with open(self._state_path(), "r", encoding="utf-8") as f:
                state = json.load(f)
            return state if isinstance(state, dict) else {}
        except Exception:
            return {}

    def _update_state(self, **keys):
        """يحدّث مفاتيح معينة في ملف الحالة من غير ما يمسح الباقي
        (الإعدادات، قائمة التحميلات... كل واحد بيتحفظ لوحده).
        الكتابة ذرية (ملف مؤقت + استبدال) وآمنة من أي خيط."""
        with self._state_lock:
            try:
                state = self._load_window_state()
                state.update(keys)
                tmp = self._state_path() + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(state, f, ensure_ascii=False)
                # ملف الحالة فيه كود الربط السرّي وروابط التحميل —
                # نقيد صلاحياته على صاحبه قدر الإمكان (لينكس/ماك)
                try:
                    os.chmod(tmp, 0o600)
                except Exception:
                    pass
                os.replace(tmp, self._state_path())
                try:
                    os.chmod(self._state_path(), 0o600)
                except Exception:
                    pass
            except Exception:
                pass

    def _save_window_state(self):
        try:
            self._update_state(
                geometry=self.root.geometry(),
                zoomed=self.root.state() == "zoomed",
                queue_visible=self.queue_visible,
                parts=self._parts_value,
                concurrent=self._concurrent_value,
                speed_limit_mbps=self._speed_limit_mbps,
                categorize=self._categorize,
                auto_extract=self._auto_extract,
                start_minimized=self._start_minimized,
                language=self.language,
                save_path=self.save_path,
            )
        except Exception:
            pass

    # --- حفظ واسترجاع قائمة التحميلات ---
    def _serialize_job(self, job):
        return {
            "url": job["url"],
            "title": job.get("title", ""),
            "quality": job.get("quality", ""),
            "format_code": job.get("format_code", ""),
            "status": job.get("status", "paused"),
            "progress": job.get("progress", 0.0),
            "filepath": job.get("filepath", ""),
            "error": job.get("error", ""),
        }

    def _persist_queue(self):
        """يحفظ قائمة التحميلات الحالية في ملف الحالة — بيتنادى مع كل
        تغيير (إضافة/حذف/إيقاف/اكتمال) ومن خيوط التحميل كمان."""
        with self._queue_lock:
            saved = [self._serialize_job(job) for job in self.jobs
                     if not job["removed"]]
        self._update_state(jobs=saved)

    def _restore_saved_jobs(self, saved_jobs):
        """يرجّع تحميلات الجلسة اللي فاتت للقائمة. اللي اكتمل يفضل مكتمل،
        واللي فشل يفضل فاشل، وأي حاجة تانية (كانت شغالة أو مستنية أو
        متوقفة) بترجع متوقفة مؤقتاً — ما بتبدأش لوحدها أبداً، المستخدم
        يدوس "متابعة" والملفات الجزئية بتكمّل من مكان ما وقفت."""
        if not isinstance(saved_jobs, list):
            return
        restored_unfinished = 0
        for entry in saved_jobs:
            if not isinstance(entry, dict):
                continue
            url = entry.get("url") or ""
            if not (url.startswith("http://") or url.startswith("https://")):
                continue
            status = entry.get("status")
            try:
                progress = float(entry.get("progress") or 0.0)
            except (TypeError, ValueError):
                progress = 0.0
            if status == "done":
                job_status, status_text, progress = "done", _tr("completed_status"), 100.0
            elif status == "failed":
                job_status = "failed"
                status_text = _tr("failed_status",
                                   error=str(entry.get("error") or "")[:60])
            else:
                job_status = "paused"
                status_text = _tr("restored_paused")
                restored_unfinished += 1
            with self._queue_lock:
                self._job_counter += 1
                job_id = self._job_counter
                self.jobs.append({
                    "id": job_id, "url": url,
                    "quality": entry.get("quality") or _tr("auto_best"),
                    "format_code": entry.get("format_code") or (
                        "bestvideo[vcodec^=avc1]+bestaudio[ext=m4a]/"
                        "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best"),
                    "status": job_status, "progress": progress,
                    "status_text": status_text, "attempts": 0,
                    "title": entry.get("title") or url[:60],
                    "error": entry.get("error") or "",
                    "filepath": entry.get("filepath") or "",
                    "removed": False, "pause_event": threading.Event(),
                })
        if self.jobs:
            self._refresh_queue_ui()
        if restored_unfinished:
            self.update_status(
                _tr("restored_msg", count=restored_unfinished), 0)

    def _apply_saved_state(self):
        saved = self._load_window_state()
        if not saved:
            return saved
        if isinstance(saved.get("save_path"), str) \
                and os.path.isdir(saved["save_path"]):
            self.save_path = saved["save_path"]
            self.path_label.config(text=_disp(self.save_path))
        if saved.get("parts") in self.PARTS_CHOICES:
            self._parts_value = saved["parts"]
            self.parts_combo.set(str(self._parts_value))
        if saved.get("concurrent") in self.CONCURRENT_CHOICES:
            self._concurrent_value = saved["concurrent"]
            self.concurrent_combo.set(str(self._concurrent_value))
        if saved.get("speed_limit_mbps") in self.SPEED_CHOICES:
            self._speed_limit_mbps = float(saved["speed_limit_mbps"])
            self.speed_combo.set(_disp(_tr("no_limit"))
                                 if self._speed_limit_mbps == 0
                                 else f"{self._speed_limit_mbps:g}")
            if hasattr(self, "_speed_menu_var"):
                self._speed_menu_var.set(self._speed_limit_mbps)
            self._rate_limiter.set_rate(self._speed_limit_mbps * 1024 * 1024)
        if isinstance(saved.get("categorize"), bool):
            self._categorize = saved["categorize"]
            self.categorize_var.set(self._categorize)
        if isinstance(saved.get("auto_extract"), bool):
            self._auto_extract = saved["auto_extract"]
            self.auto_extract_var.set(self._auto_extract)
        if isinstance(saved.get("start_minimized"), bool):
            self._start_minimized = saved["start_minimized"]
            if hasattr(self, "_start_minimized_var"):
                self._start_minimized_var.set(self._start_minimized)
        if saved.get("cookies_browser") in self.COOKIES_CHOICES.values():
            self._cookies_browser = saved["cookies_browser"]
            if not self._cookies_browser:
                self.cookies_combo.set(_disp(_tr("none")))
            else:
                for label, value in self.COOKIES_CHOICES.items():
                    if value == self._cookies_browser:
                        self.cookies_combo.set(_disp(label))
                        break
        if isinstance(saved.get("proxy"), str) and saved["proxy"]:
            self._proxy = saved["proxy"]
            self.proxy_entry.delete(0, tk.END)
            self.proxy_entry.insert(0, self._proxy)
        if isinstance(saved.get("ytdlp_auto_update"), bool):
            self._ytdlp_auto_update = saved["ytdlp_auto_update"]
            if hasattr(self, "_ytdlp_update_var"):
                self._ytdlp_update_var.set(self._ytdlp_auto_update)
        if isinstance(saved.get("ytdlp_last_check"), (int, float)):
            self._ytdlp_last_check = float(saved["ytdlp_last_check"])
        if saved.get("queue_visible") is False:
            self.queue_tree.pack_forget()
            self.queue_toggle_btn.config(text=_disp(_tr("downloads_list_up")))
            self.queue_visible = False
        if saved.get("zoomed"):
            try:
                self.root.state("zoomed")
            except Exception:
                pass
        elif saved.get("geometry"):
            try:
                self.root.geometry(saved["geometry"])
            except Exception:
                pass
        return saved

    def _on_close(self):
        """قفل النافذة (X): لو فيه أيقونة ساعة، البرنامج يستخبى في الخلفية
        والاعتراض يفضل شغال — الإغلاق الحقيقي من قايمة الأيقونة."""
        self._save_window_state()
        if self._tray_icon is not None:
            self.root.withdraw()
            return
        self.root.destroy()

    def _exit_app(self):
        """إغلاق حقيقي للبرنامج (من قايمة أيقونة الساعة)."""
        self._save_window_state()
        if self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None
        self.root.destroy()

    # --- أيقونة جنب الساعة (System Tray) ---
    def _make_tray_image(self):
        """أيقونة بسيطة مرسومة بالكود: مربع أزرق وسهم تحميل أبيض."""
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([2, 2, 62, 62], radius=14, fill=(26, 115, 232, 255))
        # سهم لتحت
        d.rectangle([27, 12, 37, 36], fill=(255, 255, 255, 255))
        d.polygon([(18, 34), (46, 34), (32, 52)], fill=(255, 255, 255, 255))
        return img

    def _start_tray(self):
        if not _TRAY_AVAILABLE:
            return
        try:
            menu = self._tray_menu()
            # العنوان ASCII بس: بعض الأنظمة بتشفّر اسم الأيقونة latin-1
            # وبتقع مع العربي أو الشرطة الطويلة
            self._tray_icon = pystray.Icon(
                "mini-idm", self._make_tray_image(), "Mini IDM", menu)
            self._tray_icon.run_detached()
        except Exception:
            self._tray_icon = None

    def _tray_menu(self):
        """قايمة أيقونة الساعة باللغة الحالية."""
        return pystray.Menu(
            pystray.MenuItem(_tr("tray_open"), self._tray_open,
                             default=True),
            pystray.MenuItem(_tr("tray_exit"), self._tray_exit),
        )

    def _tray_open(self, icon=None, item=None):
        # بيتنادى من خيط الأيقونة — نرجع لخيط الواجهة
        self.root.after(0, self._bring_to_front)

    def _tray_exit(self, icon=None, item=None):
        self.root.after(0, self._exit_app)

    # --- التشغيل التلقائي مع ويندوز ---
    _AUTOSTART_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
    _AUTOSTART_NAME = "Mini IDM"

    def _autostart_command(self):
        if getattr(sys, "frozen", False):
            return f'"{sys.executable}" --tray'
        script = os.path.abspath(__file__)
        return f'"{sys.executable}" "{script}" --tray'

    def _autostart_enabled(self):
        if sys.platform != "win32":
            return False
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                self._AUTOSTART_KEY) as key:
                winreg.QueryValueEx(key, self._AUTOSTART_NAME)
            return True
        except Exception:
            return False

    def _toggle_autostart(self):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._AUTOSTART_KEY,
                                0, winreg.KEY_SET_VALUE) as key:
                if self.autostart_var.get():
                    winreg.SetValueEx(key, self._AUTOSTART_NAME, 0,
                                      winreg.REG_SZ, self._autostart_command())
                    self.update_status(_tr("autostart_on"))
                else:
                    try:
                        winreg.DeleteValue(key, self._AUTOSTART_NAME)
                    except FileNotFoundError:
                        pass
                    self.update_status(_tr("autostart_off"))
        except Exception:
            self.update_status(_tr("autostart_failed"))
            self.autostart_var.set(self._autostart_enabled())

    # --- أزرار التحكم في القايمة ---
    def _selected_job(self):
        try:
            sel = self.queue_tree.selection()
            if not sel:
                return None
            job_id = int(sel[0])
        except Exception:
            return None
        with self._queue_lock:
            for job in self.jobs:
                if job["id"] == job_id:
                    return job
        return None

    def pause_selected(self):
        # من غير تحديد: يوقف التحميل الشغال حالياً
        job = self._selected_job() or self._active_job
        if not job:
            # مفيش تحميل شغال — نصفّر الشريط عشان مايبانش إن فيه تحميل ماشي
            self.update_status(_tr("no_active_pause"), 0)
            return
        if job["status"] == "downloading":
            job["pause_event"].set()
            self.update_status(_tr("pausing", title=job["title"][:40]), None)
        elif job["status"] == "waiting":
            job["status"] = "paused"
            job["status_text"] = _tr("paused_status")
            self._persist_queue()
            self._refresh_queue_ui()
        else:
            self.update_status(_tr("not_downloading"), None)

    def resume_selected(self):
        # من غير تحديد: يكمّل أول تحميل متوقف
        job = self._selected_job()
        if not job:
            with self._queue_lock:
                for j in self.jobs:
                    if j["status"] == "paused":
                        job = j
                        break
        if not job:
            # مفيش تحميل متوقف — نصفّر الشريط عشان مايبانش إن فيه تحميل ماشي
            self.update_status(_tr("no_paused"), 0)
            return
        if job["status"] in ("paused", "failed"):
            job["attempts"] = 0
            job["error"] = ""
            job["pause_event"].clear()
            job["status"] = "waiting"
            job["status_text"] = _tr("waiting")
            self._persist_queue()
            self._refresh_queue_ui()

    def retry_selected(self):
        self.resume_selected()

    def delete_selected(self):
        # من غير تحديد: يحذف التحميل الشغال حالياً، ولو مفيش يطلب تحديد صف
        job = self._selected_job() or self._active_job
        if not job:
            if not self.queue_visible:
                self.toggle_queue()
            self.update_status(_tr("select_first_delete"), 0)
            return
        job["removed"] = True
        if job["status"] == "downloading":
            job["pause_event"].set()
        with self._queue_lock:
            self.jobs = [j for j in self.jobs if j is not job]
        self._persist_queue()
        self._refresh_queue_ui()
        self.update_status(_tr("deleted_msg"), 0)

    def clear_finished(self):
        with self._queue_lock:
            before = len(self.jobs)
            self.jobs = [j for j in self.jobs
                         if j["status"] not in ("done", "failed")]
            removed = before - len(self.jobs)
        self._persist_queue()
        self._refresh_queue_ui()
        if removed:
            self.update_status(_tr("cleared_msg", count=removed), 0)
        else:
            self.update_status(_tr("nothing_clear"), 0)

    # --- جلب الجودات (أي موقع فيديو مدعوم) ---
    def _format_size(self, size):
        """يحوّل حجم بالبايت لنص عربي مختصر: 'حوالي 245 ميجا'."""
        if not size or size <= 0:
            return _tr("size_unknown")
        if size >= 1024 * 1024:
            return _tr("size_mb", value=f"{size / 1024 / 1024:.0f}")
        if size >= 1024:
            return _tr("size_kb", value=f"{size / 1024:.0f}")
        return _tr("size_bytes", value=size)

    def _fetch_format_options(self, url):
        """يجلب الجودات المتاحة مع الحجم التقريبي لكل جودة.
        يرجع (عنوان الفيديو، قايمة خيارات) وكل خيار (التسمية، كود الصيغة، نص الحجم)،
        أو (None, None) لو فشل الجلب — وأعلى جودة أول واحدة في القايمة."""
        try:
            info = self._extract_info(
                url, {"quiet": True, "no_warnings": True, "noplaylist": True})
            formats = info.get("formats", [])
            if not formats:
                return None, None

            # أفضل صوت m4a — حجمه بيتجمع مع كل جودة فيديو
            audio_size = 0
            for f in formats:
                if (f.get("vcodec") == "none" and f.get("acodec") != "none"
                        and f.get("ext") == "m4a"):
                    audio_size = max(audio_size,
                                     f.get("filesize") or f.get("filesize_approx") or 0)
            if not audio_size:
                for f in formats:
                    if f.get("vcodec") == "none" and f.get("acodec") != "none":
                        audio_size = max(audio_size,
                                         f.get("filesize") or f.get("filesize_approx") or 0)

            # أفضل نسخة فيديو لكل ارتفاع — نفضّل avc1 (mp4) زي ما كود الصيغة بيعمل
            by_height = {}
            for f in formats:
                if f.get("vcodec") != "none" and f.get("height"):
                    h = f["height"]
                    cur = by_height.get(h)
                    if cur is None:
                        by_height[h] = f
                        continue
                    cur_avc = (cur.get("vcodec") or "").startswith("avc1")
                    new_avc = (f.get("vcodec") or "").startswith("avc1")
                    if new_avc and not cur_avc:
                        by_height[h] = f
                    elif new_avc == cur_avc:
                        if ((f.get("filesize") or f.get("filesize_approx") or 0)
                                > (cur.get("filesize") or cur.get("filesize_approx") or 0)):
                            by_height[h] = f

            options = []
            for h in sorted(by_height, reverse=True):
                vf = by_height[h]
                vsize = vf.get("filesize") or vf.get("filesize_approx") or 0
                label = _tr("quality_video_label", height=h)
                # اختيار صيغة فيديو وصوت متوافقة مع مشغل ويندوز وجميع الأجهزة
                code = (f"bestvideo[height<={h}][vcodec^=avc1]+bestaudio[ext=m4a]/"
                        f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
                        f"bestvideo[height<={h}]+bestaudio/best[height<={h}]")
                options.append((label, code, self._format_size(vsize + audio_size)))

            options.append((_tr("quality_audio_only"),
                            "bestaudio[ext=m4a]/bestaudio/best",
                            self._format_size(audio_size)))
            return info.get("title", ""), options
        except Exception:
            return None, None

    def start_fetch_qualities(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning(_disp(_tr("notice")), _disp(_tr("enter_link_first")))
            return
        if self._looks_like_direct_file(url):
            messagebox.showinfo(_disp(_tr("info")), _disp(_tr("direct_link_info")))
            return

        self.fetch_btn.config(state="disabled")
        self.update_status(_tr("fetching_qualities"), 0)
        self._pending_fetch_url = url
        threading.Thread(target=self._fetch_media_qualities, args=(url,), daemon=True).start()

    def _fetch_media_qualities(self, url, show_error=True):
        title, options = self._fetch_format_options(url)
        # لو وصل رابط جديد أثناء الجلب، النتيجة دي بتاعة رابط قديم — نتجاهلها
        # عشان ما نعرضش جودات فيديو على رابط فيديو تاني
        if getattr(self, "_pending_fetch_url", None) != url:
            self.root.after(0, lambda: self.fetch_btn.config(state="normal"))
            return
        if not options:
            self.root.after(0, lambda: self.fetch_btn.config(state="normal"))
            if show_error:
                # المستخدم دوس "جلب الجودات" بنفسه — نوريه الخطأ في نافذة
                self.update_status(_tr("fetch_failed_status"))
                self.root.after(
                    0, lambda: messagebox.showerror(
                        _disp(_tr("error")),
                        _disp(_tr("fetch_failed_msg"))))
            else:
                # جلب أوتوماتيك من الإضافة: من غير نافذة خطأ — ممكن يكون
                # رابط ملف مباشر من غير امتداد (زي رابط ZIP من GitHub)،
                # والتحميل نفسه هيشتغل أول ما يدوس "بدء التحميل"
                def _clear_combo():
                    self.available_qualities.clear()
                    self._qualities_url = None
                    self.quality_combo["values"] = []
                    self.quality_combo.set("")
                self.root.after(0, _clear_combo)
                self.update_status(_tr("link_received_press"), 0)
            return

        self.available_qualities.clear()
        display = []
        for label, code, size_text in options:
            shown = f"{label} — {size_text}"
            self.available_qualities[shown] = code
            display.append(shown)
        self._qualities_url = url

        def update_combo():
            self.quality_combo["values"] = [_disp(d) for d in display]
            if display:
                self.quality_combo.current(0)
            self.fetch_btn.config(state="normal")
            self.update_status(_tr("fetched_qualities", title=title[:45]))

        self.root.after(0, update_combo)

    # --- نافذة اختيار الجودة (زي IDM) ---
    def _show_quality_dialog(self, url, title, options, on_pick):
        """نافذة منبثقة فيها الجودات مع الحجم التقريبي لكل واحدة — وأعلى جودة
        مختارة افتراضياً، فاللي عايزها يدوس تحميل على طول. لو اتقفلت من غير
        اختيار مبيتضافش أي تحميل."""
        if self._quality_dialog_open:
            return
        self._quality_dialog_open = True
        win = tk.Toplevel(self.root)
        win.title(_disp(_tr("quality_dialog_title")))
        win.resizable(False, False)

        head = (_tr("quality_dialog_head", title=title[:60]) if title
                else _tr("quality_dialog_choose"))
        ttk.Label(win, text=_disp(head), wraplength=420).pack(padx=15, pady=(12, 5), anchor="w")
        ttk.Label(win, text=_disp(_tr("quality_dialog_label"))).pack(padx=15, anchor="w")

        var = tk.StringVar(value=options[0][0])
        for label, _code, size_text in options:
            ttk.Radiobutton(win, text=_disp(f"{label} — {size_text}"),
                            variable=var, value=label).pack(padx=20, anchor="w")

        def _close():
            self._quality_dialog_open = False
            win.destroy()

        def _confirm():
            picked = var.get()
            for label, code, _size in options:
                if label == picked:
                    on_pick(label, code)
                    break
            _close()

        btns = ttk.Frame(win)
        btns.pack(pady=12)
        ttk.Button(btns, text=_disp(_tr("download_dialog_btn")), command=_confirm).pack(side="left", padx=5)
        ttk.Button(btns, text=_disp(_tr("cancel")), command=_close).pack(side="left", padx=5)
        win.protocol("WM_DELETE_WINDOW", _close)
        win.transient(self.root)
        win.grab_set()
        win.wait_window()

    def _download_with_quality_dialog(self, url):
        """يجلب الجودات في خيط خلفي وبعدين يفتح نافذة الاختيار على الواجهة.
        لو الجلب فشل، بينزّل بأفضل جودة زي قبل كده بدل ما يسيب المستخدم معلّق."""
        title, options = self._fetch_format_options(url)

        def _after():
            self.download_btn.config(state="normal")
            if not options:
                self._new_job(url)
                self.update_status(_tr("fetch_failed_best"), 0)
                return
            self._show_quality_dialog(
                url, title, options,
                on_pick=lambda label, code: self._add_job_with_quality(url, title, options, label, code))

        self.root.after(0, _after)

    def _add_job_with_quality(self, url, title, options, label, code):
        """يضيف التحميل بالجودة اللي اختارها المستخدم من النافذة، ويثبّت الاختيار
        في قايمة الجودة عشان لو نزّل نفس الرابط تاني ميسألوش من جديد."""
        self.available_qualities.clear()
        display = []
        for lab, cod, size_text in options:
            shown = f"{lab} — {size_text}"
            self.available_qualities[shown] = cod
            display.append(shown)
        self._qualities_url = url
        self.quality_combo["values"] = [_disp(d) for d in display]
        shown_picked = next((d for d in display if d.startswith(label + " — ")), label)
        self.quality_combo.set(_disp(shown_picked))
        self._new_job(url, label, code)
        self.url_entry.delete(0, tk.END)
        self.update_status(_tr("added_queue_label", label=label), 0)

    # --- بدء التحميل (إضافة للطابور) ---
    def start_download(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning(_disp(_tr("notice")), _disp(_tr("enter_download_link")))
            return
        # كذا رابط في الخانة مرة واحدة — يتضافوا كلهم للطابور
        urls = self._extract_urls(url)
        if len(urls) > 1:
            added, skipped = self._add_urls_batch(urls)
            self.url_entry.delete(0, tk.END)
            self._batch_summary(added, skipped, urls)
            return
        if self._url_blocked_private(url):
            messagebox.showwarning(
                _disp(_tr("notice")), _disp(_tr("private_url_blocked")))
            return
        # الملف المباشر ملهوش جودة — يتحمل على طول
        if self._looks_like_direct_file(url):
            self._new_job(url)
            self.url_entry.delete(0, tk.END)
            self.update_status(_tr("added_queue"), 0)
            return
        # جودة مختارة بالفعل من "جلب الجودات" لنفس الرابط — نزّل على طول من غير سؤال
        shown_label = self.quality_combo.get()
        quality_label = next(
            (k for k in self.available_qualities
             if k == shown_label or _disp(k) == shown_label), shown_label)
        format_code = self.available_qualities.get(quality_label)
        if format_code is not None and self._qualities_url == url:
            self._new_job(url, quality_label, format_code)
            self.url_entry.delete(0, tk.END)
            self.update_status(_tr("added_queue"), 0)
            return
        # غير كده: نافذة اختيار الجودة زي IDM قبل ما التحميل يبدأ
        self.download_btn.config(state="disabled")
        self.update_status(_tr("fetching_qualities"), 0)
        threading.Thread(target=self._download_with_quality_dialog, args=(url,),
                         daemon=True).start()

    @staticmethod
    def _single_video_url(url):
        """رابط يوتيوب لفيديو واحد بس: نشيل منه قايمة التشغيل (list/index)
        عشان أداة التحميل ما تنزّلش فيديوهات القايمة أو القناة كلها
        ورا بعض — البرنامج بينزّل الفيديو اللي اخترته بس، زي ما اتفقنا
        إن تحميل القوائم الكاملة مش مطلوب دلوقتي."""
        try:
            parsed = urllib.parse.urlparse(url)
            host = (parsed.netloc or "").lower()
            if "youtube.com" not in host and "youtu.be" not in host:
                return url
            query = urllib.parse.parse_qs(parsed.query)
            if query.get("v"):
                return ("https://www.youtube.com/watch?v="
                        + urllib.parse.quote(query["v"][0]))
            # youtu.be/<id> و /shorts/<id> و /live/<id> فيديو واحد أصلاً —
            # نشيل أي باراميترات زيادة ونسيب الرابط نضيف
            if "youtu.be" in host or parsed.path.startswith(
                    ("/shorts/", "/live/", "/embed/")):
                return urllib.parse.urlunparse(
                    (parsed.scheme, parsed.netloc, parsed.path, "", "", ""))
            return url
        except Exception:
            return url

    @staticmethod
    def _is_playlist_or_channel_url(url):
        """رابط قايمة تشغيل أو قناة يوتيوب من غير فيديو محدد — ده مش
        فيديو واحد، وتحميله معناه تنزيل فيديوهات كتير ورا بعض."""
        try:
            parsed = urllib.parse.urlparse(url)
            host = (parsed.netloc or "").lower()
            if "youtube.com" not in host:
                return False
            if urllib.parse.parse_qs(parsed.query).get("v"):
                return False
            path = parsed.path.lower()
            return (path.startswith(("/playlist", "/@", "/channel/", "/c/",
                                     "/user/", "/results"))
                    or path.rstrip("/").endswith(("/videos", "/streams",
                                                  "/shorts", "/playlists")))
        except Exception:
            return False

    def _download_media(self, job):
        url = job["url"]
        if self._is_playlist_or_channel_url(url):
            raise RuntimeError(_tr("playlist_error"))
        url = self._single_video_url(url)
        selected_label = job["quality"]
        format_code = job["format_code"]
        ffmpeg_path = _find_ffmpeg()

        def progress_hook(d):
            # الإيقاف المؤقت: نرمي _Paused فتتوقف yt-dlp وتفضل الملفات الجزئية للاستئناف
            if job["pause_event"].is_set():
                raise _Paused()
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes", 0)
                # الفيديو والصوت بينزلوا ملفين ورا بعض — نوري اللي بينزل دلوقتي باسمه
                info = d.get("info_dict") or {}
                if info.get("title"):
                    job["title"] = info["title"][:60]
                if d.get("filename"):
                    # مسار الملف النهائي (بعد الدمج بيبقى .mp4) — بيتحفظ
                    # مع القائمة وبيفيد زرار فتح المجلد
                    job["filepath"] = d["filename"]
                kind = _tr("kind_audio") if info.get("vcodec") == "none" \
                    else _tr("kind_video")
                percent = (downloaded / total * 100) if total > 0 else None
                # أرقام yt-dlp الحقيقية: نازل كام ميجا من كام، السرعة
                # بالميجا/ث، والوقت المتبقي — حتى لو الحجم الكلي مش معروف
                self._set_job_progress(
                    job,
                    _progress_line(_tr("downloading_kind", kind=kind),
                                   downloaded, total,
                                   d.get("speed"), d.get("eta")),
                    percent, live=True)
            elif d["status"] == "finished":
                # ملحوظة مهمة: دي بتتنده بعد كل ملف لوحده (الفيديو الأول وبعدين الصوت)،
                # مش معناها إن الدمج بدأ — فمنعملش حاجة هنا، والدمج الحقيقي
                # بيتعرف من pp_hook لما الـ Merger يبدأ فعلاً.
                pass

        def pp_hook(d):
            """يتنده لما معالج ما بعد التحميل يبدأ/يخلص — الدمج الحقيقي بس.
            حالة الدمج لكل مهمة لوحدها عشان التحميلات المتزامنة ما تلخبطش بعض."""
            if d.get("postprocessor") == "Merger":
                if d.get("status") == "started":
                    job["_merging"] = True
                    job["_merge_start"] = time.time()
                    self._set_job_progress(job, _tr("merging"), 100)
                    threading.Thread(target=self._merge_status_loop, args=(job,),
                                     daemon=True).start()
                elif d.get("status") == "finished":
                    job["_merging"] = False

        # مجلد التصنيف: فيديو، أو صوت لو الاختيار صوت فقط
        media_kind = ("صوت" if (selected_label or "").startswith(
            ("صوت فقط", "Audio only")) else "فيديو")
        out_dir = self._target_dir(media_kind=media_kind)
        # حد السرعة للميديا بيروح لـ yt-dlp نفسه
        ratelimit = int(self._speed_limit_mbps * 1024 * 1024) \
            if self._speed_limit_mbps > 0 else None

        try:
            if ffmpeg_path:
                # المسار العادي: فيديو وصوت منفصلين ثم دمج بـ ffmpeg (مثبّت أو مضمّن مع البرنامج)
                ydl_opts = {
                    "format": format_code,
                    "outtmpl": os.path.join(out_dir, "%(title)s.%(ext)s"),
                    "progress_hooks": [progress_hook],
                    "postprocessor_hooks": [pp_hook],
                    "merge_output_format": "mp4",
                    # فيديو واحد بس — من غير ده، رابط فيه قايمة تشغيل
                    # بينزّل فيديوهات القايمة/القناة كلها ورا بعض
                    "noplaylist": True,
                    "concurrent_fragment_downloads": self._parts_count(),
                    "ffmpeg_location": ffmpeg_path,
                    # الدمج بنسخ المسارات زي ما هي (من غير تحويل الصوت) — أسرع بكتير،
                    # والصوت أصلاً AAC (m4a) في أغلب فيديوهات يوتيوب
                    "postprocessor_args": {
                        "merger": ["-c:v", "copy", "-c:a", "copy"]
                    },
                    "quiet": True,
                }
                ydl_opts.update(self._ydl_network_opts())
                if ratelimit:
                    ydl_opts["ratelimit"] = ratelimit
                self._ydl_download(ydl_opts, url)
            else:
                # مفيش ffmpeg: جرّب النسخة الجاهزة (صوت+صورة في ملف واحد) بدون دمج
                if (selected_label or "").startswith(("صوت فقط", "Audio only")):
                    ready_format = "bestaudio[ext=m4a]/bestaudio/best"
                else:
                    height = 720
                    m = re.search(r"(\d+)p", selected_label or "")
                    if m:
                        try:
                            height = int(m.group(1))
                        except Exception:
                            height = 720
                    ready_format = f"best[height<={height}][ext=mp4]/best[height<={height}]/best"
                ydl_opts = {
                    "format": ready_format,
                    "outtmpl": os.path.join(out_dir, "%(title)s.%(ext)s"),
                    "progress_hooks": [progress_hook],
                    "noplaylist": True,  # فيديو واحد بس، مش القايمة كلها
                    "quiet": True,
                }
                ydl_opts.update(self._ydl_network_opts())
                if ratelimit:
                    ydl_opts["ratelimit"] = ratelimit
                try:
                    self._ydl_download(ydl_opts, url)
                except _Paused:
                    raise
                except Exception:
                    raise RuntimeError(_tr("ffmpeg_missing"))
        finally:
            job["_merging"] = False

    def _merge_status_loop(self, job=None):
        """يحدّث سطر الحالة كل ثانيتين بوقت الدمج المنقضي لحد ما الدمج يخلص."""
        while job is not None and job.get("_merging"):
            elapsed = int(time.time() - job.get("_merge_start", time.time()))
            text = _tr("merging_elapsed", seconds=elapsed)
            self._set_job_progress(job, text, 100)
            time.sleep(2)

    # أصغر قطعة قابلة للتقسيم في التحميل الديناميكي — أصغر من كده
    # الاتصال اللي شغال عليها يكمّلها لوحده من غير مساعدة
    MIN_SEGMENT = 1024 * 1024

    def _direct_filename(self, url, info):
        """اسم الملف النهائي: من Content-Disposition لو السيرفر بعته،
        وإلا من آخر الرابط (بعد التحويلات)، منضّف ومفكوك الترميز."""
        filename = (info or {}).get("filename")
        if not filename:
            final_url = (info or {}).get("final_url") or url
            path = urllib.parse.urlparse(final_url).path
            filename = _sanitize_filename(path.rstrip("/").split("/")[-1])
        # اسم من غير امتداد ونوع المحتوى معروف — نلزق الامتداد الصح
        if "." not in filename:
            ext = self._CONTENT_TYPE_EXT.get((info or {}).get("content_type", ""))
            if ext:
                filename += ext
        return filename

    def _download_direct_file(self, job, num_threads=None):
        """تحميل ملف مباشر بتقسيم ديناميكي زي IDM، مع استئناف وإيقاف مؤقت.
        التحميل بيروح لملف .part وملف حالة جانبي، والاسم النهائي ما بيظهرش
        غير لما الملف يكتمل فعلاً — فمفيش ملف ناقص بيبان كأنه كامل."""
        if num_threads is None:
            num_threads = self._parts_count()
        url = job["url"]
        info = job.pop("_probe", None) or self._head_info(url) or {}
        total_size = int(info.get("total_size") or 0)
        accept_ranges = bool(info.get("accept_ranges"))
        content_type = info.get("content_type", "")

        filename = self._direct_filename(url, info)
        folder = self._target_dir(filename, content_type)
        filepath = os.path.join(folder, filename)
        # توافق مع النسخ القديمة: لو فيه جزء ناقص في مسار الحفظ نفسه
        # (قبل التصنيف) نكمّل عليه بدل ما نبدأ من الصفر في مجلد التصنيف.
        # ملف كامل قديم في مسار الحفظ ما يوقفش تحميل جديد لنفس الاسم —
        # اللي على السيرفر ممكن يكون نسخة أحدث (زي ZIP المشروع من GitHub).
        if folder != self.save_path:
            root_path = os.path.join(self.save_path, filename)
            root_partial = os.path.exists(root_path + ".part") or (
                os.path.exists(root_path) and total_size > 0
                and 0 < os.path.getsize(root_path) < total_size)
            if (not os.path.exists(filepath)
                    and not os.path.exists(filepath + ".part")
                    and root_partial):
                filepath = root_path

        existing = os.path.getsize(filepath) if os.path.exists(filepath) else 0
        if existing > 0 and (total_size == 0 or existing >= total_size) \
                and not os.path.exists(filepath + ".part"):
            # فيه ملف كامل بنفس الاسم في مجلد الهدف — ما نقولش "اكتمل"
            # من غير ما ننزّل، عشان النسخة الجديدة ممكن تختلف عن القديمة.
            # ننزّل باسم مرقّم زي المتصفح: name (1).ext
            stem, ext = os.path.splitext(filepath)
            counter = 1
            while os.path.exists(f"{stem} ({counter}){ext}") \
                    or os.path.exists(f"{stem} ({counter}){ext}.part"):
                counter += 1
            filepath = f"{stem} ({counter}){ext}"
            existing = 0
        job["title"] = os.path.basename(filepath)
        job["filepath"] = filepath
        if existing > 0 and total_size > 0 and accept_ranges:
            # ملف نهائي ناقص من نسخة قديمة — نكمّله بخيط واحد زي قبل كده
            self._download_single_thread(job, filepath, start_from=existing,
                                         total_size=total_size, use_part=False)
            return

        if not accept_ranges or total_size < self.MIN_SEGMENT:
            self._download_single_thread(job, filepath, total_size=total_size,
                                         accept_ranges=accept_ranges)
            return

        try:
            self._download_dynamic(job, filepath, total_size, num_threads)
        except RuntimeError as e:
            if str(e) == "no-range":
                self._set_job_progress(
                    job, _tr("direct_no_multi"), 0)
                self._download_single_thread(job, filepath, total_size=total_size,
                                             accept_ranges=False)
                return
            raise

    def _download_dynamic(self, job, filepath, total_size, num_threads):
        """تقسيم ديناميكي (سرقة شغل): كل اتصال بينزّل قطعة، ولما يخلصها
        يدور على أكبر جزء باقي عند غيره ويقسمه نصين ويشتغل على النص التاني.
        الحالة بتتحفظ في ملف جانبي فالإيقاف/القفل ما يضيّعش اللي نزل."""
        url = job["url"]
        part_path = filepath + ".part"
        state_path = part_path + ".json"
        lock = threading.Lock()
        abort = threading.Event()
        job["_steals"] = 0

        # --- استرجاع الحالة أو بداية جديدة ---
        segments = None
        if os.path.exists(part_path) and os.path.exists(state_path):
            try:
                with open(state_path, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                if (saved.get("url") == url
                        and int(saved.get("total") or 0) == total_size
                        and os.path.getsize(part_path) == total_size):
                    segments = [{"start": int(s[0]), "pos": int(s[1]),
                                 "end": int(s[2]), "owner": None}
                                for s in saved["segments"]]
                    # تحقق سريع: القطع بتغطي الملف كله من غير فجوات/تداخل
                    segments.sort(key=lambda s: s["start"])
                    expect = 0
                    for seg in segments:
                        if seg["start"] != expect or not (seg["start"] <= seg["pos"] <= seg["end"] + 1):
                            raise ValueError(_tr("corrupt_state"))
                        expect = seg["end"] + 1
                    if expect != total_size:
                        raise ValueError(_tr("corrupt_state"))
            except Exception:
                segments = None
        if segments is None:
            # جزء قديم نازل بالترتيب (أصغر من الحجم الكلي ومن غير حالة):
            # نعتبر اللي نزل سليم ونكمّل من بعده بدل ما نرميه
            sequential = 0
            if os.path.exists(part_path):
                size = os.path.getsize(part_path)
                if 0 < size < total_size:
                    sequential = size
            with open(part_path, "r+b" if sequential else "wb") as f:
                f.truncate(total_size)
            if sequential:
                segments = [{"start": 0, "pos": sequential, "end": sequential - 1,
                             "owner": None},
                            {"start": sequential, "pos": sequential,
                             "end": total_size - 1, "owner": None}]
            else:
                # تقسيمة أولية متساوية، من غير ما القطعة تصغر عن الحد الأدنى
                count = max(1, min(num_threads, total_size // self.MIN_SEGMENT))
                chunk = total_size // count
                segments = []
                for i in range(count):
                    start = i * chunk
                    end = total_size - 1 if i == count - 1 else start + chunk - 1
                    segments.append({"start": start, "pos": start, "end": end,
                                     "owner": None})

        downloaded = sum(seg["pos"] - seg["start"] for seg in segments)
        last_save = [0.0]
        last_progress = [0.0]
        # سرعة منعّمة ووقت متبقي لسطر الحالة (بيبدأ من اللي نزل قبل كده
        # في الاستئناف عشان السرعة ما تضربش في الأول)
        tracker = _SpeedTracker(downloaded)

        def save_state(force=False):
            now = time.monotonic()
            if not force and now - last_save[0] < 1.0:
                return
            last_save[0] = now
            try:
                tmp = state_path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"url": url, "total": total_size,
                               "segments": [[s["start"], s["pos"], s["end"]]
                                            for s in segments]}, f)
                os.replace(tmp, state_path)
            except Exception:
                pass

        def report_progress():
            now = time.monotonic()
            if now - last_progress[0] < 0.25 and downloaded < total_size:
                return
            last_progress[0] = now
            percent = (downloaded / total_size) * 100 if total_size else 0
            speed = tracker.update(downloaded, now)
            self._set_job_progress(
                job,
                _progress_line(_tr("multi_parts_prefix",
                                               count=num_threads),
                               downloaded, total_size, speed,
                               tracker.eta(downloaded, total_size)),
                percent, live=True)

        def claim_segment(worker_id):
            """ياخد قطعة للشغل: قطعة فاضية الأول، وإلا يقسم أكبر جزء باقي
            عند اتصال تاني نصين وياخد النص التاني (سرقة شغل زي IDM)."""
            with lock:
                for seg in segments:
                    if seg["owner"] is None and seg["pos"] <= seg["end"]:
                        seg["owner"] = worker_id
                        return seg
                victim = None
                victim_remaining = 0
                for seg in segments:
                    if seg["owner"] is None or seg["owner"] == worker_id:
                        continue
                    remaining = seg["end"] - seg["pos"] + 1
                    if remaining > victim_remaining:
                        victim = seg
                        victim_remaining = remaining
                if victim is not None and victim_remaining >= 2 * self.MIN_SEGMENT:
                    new_start = victim["pos"] + victim_remaining // 2
                    stolen = {"start": new_start, "pos": new_start,
                              "end": victim["end"], "owner": worker_id}
                    victim["end"] = new_start - 1
                    segments.append(stolen)
                    job["_steals"] = job.get("_steals", 0) + 1
                    save_state(force=True)
                    return stolen
                return None

        def download_segment(seg, handle):
            """ينزّل قطعة واحدة من موضعها الحالي لنهايتها (النهاية ممكن
            تصغر أثناء الشغل لو اتصال تاني سرق النص التاني)."""
            nonlocal downloaded
            attempts = 0
            while True:
                with lock:
                    start, end = seg["pos"], seg["end"]
                if start > end:
                    return
                try:
                    response = requests.get(
                        url, headers={"Range": f"bytes={start}-{end}"},
                        stream=True, timeout=20, proxies=self._proxies())
                    try:
                        if response.url and response.url != url \
                                and self._url_blocked_private(response.url):
                            abort.set()
                            raise RuntimeError(_tr("private_url_blocked"))
                        if response.status_code == 200:
                            abort.set()
                            raise RuntimeError("no-range")
                        response.raise_for_status()
                        if response.status_code != 206:
                            raise RuntimeError(_tr("server_unexpected",
                                                       code=response.status_code))
                        for data in response.iter_content(chunk_size=65536):
                            if job["pause_event"].is_set():
                                raise _Paused()
                            if abort.is_set():
                                raise RuntimeError("no-range")
                            if not data:
                                continue
                            with lock:
                                allowed = seg["end"] - seg["pos"] + 1
                                if allowed <= 0:
                                    return
                                if len(data) > allowed:
                                    data = data[:allowed]
                                pos = seg["pos"]
                            self._rate_limiter.acquire(len(data), job["pause_event"])
                            handle.seek(pos)
                            handle.write(data)
                            handle.flush()
                            with lock:
                                seg["pos"] = pos + len(data)
                                downloaded += len(data)
                                save_state()
                            report_progress()
                        with lock:
                            if seg["pos"] <= seg["end"]:
                                # الاتصال قفل قبل ما القطعة تخلص — نعيد من موضعنا
                                raise requests.ConnectionError(_tr("connection_closed_early"))
                        return
                    finally:
                        response.close()
                except (_Paused, RuntimeError):
                    raise
                except Exception:
                    attempts += 1
                    if attempts >= 3 or job["pause_event"].is_set():
                        raise
                    time.sleep(1)

        def worker(worker_id):
            with open(part_path, "r+b") as handle:
                while True:
                    if job["pause_event"].is_set():
                        raise _Paused()
                    if abort.is_set():
                        raise RuntimeError("no-range")
                    seg = claim_segment(worker_id)
                    if seg is None:
                        return
                    try:
                        download_segment(seg, handle)
                    finally:
                        with lock:
                            seg["owner"] = None
                            save_state()

        save_state(force=True)
        report_progress()
        try:
            with ThreadPoolExecutor(max_workers=num_threads) as executor:
                futures = [executor.submit(worker, i) for i in range(num_threads)]
                for future in futures:
                    future.result()
        except BaseException:
            with lock:
                save_state(force=True)
            raise

        with lock:
            complete = all(seg["pos"] > seg["end"] for seg in segments)
            save_state(force=True)
        if not complete or downloaded < total_size:
            raise RuntimeError(_tr("download_incomplete"))
        # اكتمل فعلاً: دلوقتي بس ياخد الاسم النهائي
        os.replace(part_path, filepath)
        try:
            os.remove(state_path)
        except Exception:
            pass
        job["progress"] = 100.0
        report_progress()

    def _download_single_thread(self, job, filepath, start_from=0, total_size=0,
                                use_part=True, accept_ranges=True):
        """تحميل بخيط واحد. عادة بيروح لملف .part ويتنقل للاسم النهائي عند
        الاكتمال، وبيستأنف من حجم الـ .part لو السيرفر بيدعم Range.
        use_part=False للملف النهائي الناقص من نسخة قديمة (تكميل في مكانه)."""
        part_path = filepath + ".part" if use_part else filepath
        if use_part and start_from == 0 and accept_ranges \
                and os.path.exists(part_path):
            size = os.path.getsize(part_path)
            # جزء أصغر من الحجم الكلي = تحميل متسلسل وقف في النص — نكمّل منه.
            # جزء بحجم الملف كله من غير حالة = فراغات محتملة، ما نثقش فيه.
            if 0 < size and (total_size == 0 or size < total_size):
                start_from = size
            elif total_size and size >= total_size:
                start_from = 0

        headers = {}
        if start_from > 0:
            headers["Range"] = f"bytes={start_from}-"
        response = requests.get(job["url"], headers=headers, stream=True,
                                timeout=15, proxies=self._proxies())
        try:
            if response.url and response.url != job["url"] \
                    and self._url_blocked_private(response.url):
                raise RuntimeError(_tr("private_url_blocked"))
            if start_from > 0 and response.status_code != 206:
                # السيرفر تجاهل الـ Range وبعت الملف كامل — نبدأ من الأول
                response.close()
                return self._download_single_thread(
                    job, filepath, start_from=0, total_size=total_size,
                    use_part=use_part, accept_ranges=False)
            response.raise_for_status()
            remaining = int(response.headers.get("content-length", 0) or 0)
            total = total_size or (start_from + remaining if remaining else 0)
            downloaded_size = start_from
            last_progress = 0.0
            tracker = _SpeedTracker(start_from)

            mode = "ab" if start_from > 0 else "wb"
            with open(part_path, mode) as file:
                for chunk in response.iter_content(chunk_size=65536):
                    if job["pause_event"].is_set():
                        raise _Paused()
                    if chunk:
                        self._rate_limiter.acquire(len(chunk), job["pause_event"])
                        file.write(chunk)
                        downloaded_size += len(chunk)
                        now = time.monotonic()
                        if now - last_progress >= 0.25 \
                                or (total > 0 and downloaded_size >= total):
                            last_progress = now
                            percent = (downloaded_size / total * 100) \
                                if total > 0 else None
                            speed = tracker.update(downloaded_size, now)
                            self._set_job_progress(
                                job,
                                _progress_line(
                                    _tr("single_downloading"),
                                    downloaded_size, total,
                                    speed,
                                    tracker.eta(downloaded_size, total)),
                                percent, live=True)
        finally:
            try:
                response.close()
            except Exception:
                pass
        if use_part:
            # اكتمل: ياخد الاسم النهائي، وملف الحالة لو موجود يتمسح
            os.replace(part_path, filepath)
            try:
                os.remove(part_path + ".json")
            except Exception:
                pass
        job["progress"] = 100.0


def _already_running(username=None, ping_fn=None, show_fn=None):
    """لو نسخة تانية من البرنامج شغالة في نفس حساب ويندوز (في الخلفية
    جنب الساعة)، نظهر نافذتها ونرجع True عشان النسخة دي تقفل.

    بنفحص كل المنافذ 8765-8779، وبنعتبر النسخة "بتاعتنا" بس لو اسم
    مستخدمها نفس اسم مستخدمنا. نسخة شغالة في حساب ويندوز تاني على
    نفس الجهاز مش بتاعتنا: بنتجاهلها ونبدأ عادي على منفذ بديل، فكل
    حساب يبقى له نسخته المستقلة. نسخة قديمة ما بتعرّفش نفسها باسم
    مستخدم ما بتتحسبش بتاعتنا برضه (ما نقدرش نتأكد إنها نفس الحساب)."""
    if username is None:
        username = _current_username()
    if ping_fn is None:
        ping_fn = _ping_instance
    for port in range(EXTENSION_PORT_MIN, EXTENSION_PORT_MAX + 1):
        data = ping_fn(port)
        if not data:
            continue
        other = str(data.get("username") or "")
        if other.casefold() != str(username or "").casefold():
            continue  # نسخة حساب تاني — سيبها في حالها
        # نسختنا إحنا: اظهر نافذتها بدل ما نفتح نسخة جديدة
        try:
            if show_fn is not None:
                show_fn(port)
            else:
                import urllib.request
                headers = {"X-MiniIDM-Client": "extension"}
                token = _load_pairing_token()
                if token:
                    headers["X-MiniIDM-Token"] = token
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/show", data=b"",
                    headers=headers,
                    method="POST")
                urllib.request.urlopen(req, timeout=1).read()
        except Exception:
            pass
        return True
    return False


if __name__ == "__main__":
    if _already_running():
        sys.exit(0)
    root = tk.Tk()
    app = DownloadManagerApp(root)
    root.mainloop()
    # ضمان إن العملية تقفل فعلاً حتى لو خيط مكتبة (أيقونة الساعة) علّق —
    # حالة النافذة اتحفظت قبل القفل، والتحميلات الجزئية بتتكمل بعدين
    os._exit(0)
