import os
import shutil
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from concurrent.futures import ThreadPoolExecutor
import requests
import yt_dlp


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


class DownloadManagerApp:
    def __init__(self, root):
        self.root = root
        self.root.title("مدير التحميلات - Mini IDM")
        self.root.geometry("600x380")
        self.root.resizable(False, False)

        self.save_path = os.path.join(os.path.expanduser("~"), "Downloads")
        self.available_qualities = {}
        # تتبّع مرحلة الدمج عشان نوري الوقت اللي مرّ فيها
        self._merging = False
        self._merge_start = 0

        self._build_ui()

    def _build_ui(self):
        # إطار الرابط
        url_frame = ttk.LabelFrame(self.root, text="رابط التحميل (فيديو أو ملف مباشر)", padding=10)
        url_frame.pack(fill="x", padx=15, pady=10)

        self.url_entry = ttk.Entry(url_frame, width=55)
        self.url_entry.pack(side="left", padx=(0, 10), expand=True, fill="x")
        # Ctrl+V ممكن ما يشتغلش لما الكيبورد يكون عربي، فبنربطه يدوياً
        self.url_entry.bind("<Control-v>", self._on_paste_key)
        self.url_entry.bind("<Control-V>", self._on_paste_key)

        self.fetch_btn = ttk.Button(url_frame, text="جلب الجودات", command=self.start_fetch_qualities)
        self.fetch_btn.pack(side="right")

        # زر لصق: بديل مضمون لـ Ctrl+V في أي لغة كيبورد
        self.paste_btn = ttk.Button(url_frame, text="📋 لصق", command=self.paste_url)
        self.paste_btn.pack(side="right", padx=(0, 5))

        # إطار اختيار الجودة (لليوتيوب)
        quality_frame = ttk.Frame(self.root, padding=(15, 5))
        quality_frame.pack(fill="x")

        ttk.Label(quality_frame, text="الجودة (للفيديو):").pack(side="left", padx=(0, 10))
        self.quality_combo = ttk.Combobox(quality_frame, state="readonly", width=35)
        self.quality_combo.set("اختر الجودة بعد جلبها (أو اتركه للروابط المباشرة)")
        self.quality_combo.pack(side="left", fill="x", expand=True)

        # إطار مسار الحفظ
        path_frame = ttk.Frame(self.root, padding=(15, 10))
        path_frame.pack(fill="x")

        ttk.Label(path_frame, text="مسار الحفظ:").pack(side="left", padx=(0, 10))
        self.path_label = ttk.Label(path_frame, text=self.save_path, relief="sunken", width=42)
        self.path_label.pack(side="left", padx=(0, 10), fill="x", expand=True)

        ttk.Button(path_frame, text="تغيير المسار", command=self.choose_directory).pack(side="right")
        ttk.Button(path_frame, text="📂 فتح المجلد", command=self.open_save_folder).pack(side="right", padx=(0, 5))

        # شريط التقدم والحالة
        progress_frame = ttk.LabelFrame(self.root, text="حالة التحميل", padding=10)
        progress_frame.pack(fill="x", padx=15, pady=10)

        self.progress_bar = ttk.Progressbar(progress_frame, orient="horizontal", length=540, mode="determinate")
        self.progress_bar.pack(pady=5)

        self.status_label = ttk.Label(progress_frame, text="جاهز للتحميل")
        self.status_label.pack()

        # زر التحميل
        self.download_btn = ttk.Button(self.root, text="بدء التحميل", command=self.start_download)
        self.download_btn.pack(pady=10, ipadx=20, ipady=5)

        # زر "عن البرنامج" + سطر المطوّر — زي بطاقة About في تطبيق العربية
        ttk.Button(self.root, text="ℹ️ عن البرنامج", command=self.show_about).pack(pady=(0, 2))
        ttk.Label(self.root, text="المطوّر: أيمن خليل — aymankhalel@hotmail.com").pack(pady=(0, 10))

    def show_about(self):
        """نافذة تعريف بالبرنامج والمطوّر."""
        messagebox.showinfo(
            "عن البرنامج",
            "Mini IDM — مدير التحميلات\n"
            "الإصدار 1.0\n\n"
            "المطوّر: أيمن خليل\n"
            "البريد الإلكتروني:\n"
            "aymankhalel@hotmail.com\n"
            "aymankhalel1@gmail.com",
        )

    def choose_directory(self):
        folder = filedialog.askdirectory(initialdir=self.save_path)
        if folder:
            self.save_path = folder
            self.path_label.config(text=self.save_path)

    def paste_url(self):
        """يلصق الرابط المنسوخ في خانة الرابط.
        بديل مضمون لـ Ctrl+V اللي ممكن ما يشتغلش لما الكيبورد يكون عربي."""
        try:
            text = self.root.clipboard_get()
        except Exception:
            text = ""
        text = (text or "").strip()
        if not text:
            messagebox.showwarning("تنبيه", "الحافظة فاضية أو مفيش نص منسوخ.")
            return
        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, text)

    def _on_paste_key(self, event):
        self.paste_url()
        return "break"

    def open_save_folder(self):
        """يفتح مجلد التحميل في مستكشف الملفات — زي IDM."""
        folder = self.save_path
        if not os.path.isdir(folder):
            messagebox.showwarning("تنبيه", f"المجلد غير موجود:\n{folder}")
            return
        try:
            if os.name == "nt":
                os.startfile(folder)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", folder])
            else:
                subprocess.Popen(["xdg-open", folder])
        except Exception as e:
            messagebox.showerror("خطأ", f"تعذر فتح المجلد:\n{e}")

    def is_youtube_url(self, url):
        return "youtube.com" in url or "youtu.be" in url

    # امتدادات الملفات المباشرة — الروابط دي تنزل بالتحميل المتعدد مش بأداة الفيديو
    DIRECT_EXTS = (".mp4", ".mp3", ".mkv", ".webm", ".avi", ".mov", ".zip", ".rar", ".7z",
                   ".exe", ".msi", ".apk", ".pdf", ".doc", ".docx", ".xls", ".xlsx",
                   ".ppt", ".pptx", ".jpg", ".jpeg", ".png", ".gif", ".iso", ".tar", ".gz")

    def _looks_like_direct_file(self, url):
        path = url.split("?")[0].split("#")[0].lower()
        return path.endswith(self.DIRECT_EXTS)

    def _probe_media(self, url):
        """يفحص الرابط بأداة الفيديو: يرجع معلومات الفيديو لو الموقع مدعوم، وإلا None."""
        try:
            ydl_opts = {"quiet": True, "no_warnings": True, "noplaylist": True,
                        "socket_timeout": 20}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            if info and info.get("formats"):
                return info
        except Exception:
            pass
        return None

    def _download_auto(self, url):
        """يختار طريقة التحميل لوحده: فيديو (أي موقع مدعوم) أو ملف مباشر."""
        if self._looks_like_direct_file(url):
            self._download_direct_file(url)
        elif self.is_youtube_url(url) or self._probe_media(url):
            self._download_media(url)
        else:
            self._download_direct_file(url)

    def update_status(self, text, progress=None):
        self.root.after(0, lambda: self.status_label.config(text=text))
        if progress is not None:
            self.root.after(0, lambda: self.progress_bar.config(value=progress))

    # --- جلب الجودات (أي موقع فيديو مدعوم) ---
    def start_fetch_qualities(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("تنبيه", "الرجاء إدخال الرابط أولاً.")
            return
        if self._looks_like_direct_file(url):
            messagebox.showinfo("معلومة", "هذا رابط ملف مباشر، يمكنك الضغط على (بدء التحميل) مباشرة.")
            return

        self.fetch_btn.config(state="disabled")
        self.update_status("جاري جلب الجودات المتاحة...", 0)
        threading.Thread(target=self._fetch_media_qualities, args=(url,), daemon=True).start()

    def _fetch_media_qualities(self, url):
        try:
            ydl_opts = {"quiet": True, "no_warnings": True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                formats = info.get("formats", [])

            heights = set()
            for f in formats:
                if f.get("vcodec") != "none" and f.get("height"):
                    heights.add(f["height"])

            sorted_heights = sorted(heights, reverse=True)
            self.available_qualities.clear()
            options = []

            for h in sorted_heights:
                label = f"فيديو - {h}p"
                # اختيار صيغة فيديو وصوت متوافقة مع مشغل ويندوز وجميع الأجهزة
                self.available_qualities[label] = (
                    f"bestvideo[height<={h}][vcodec^=avc1]+bestaudio[ext=m4a]/"
                    f"bestvideo[height<={h}][ext=mp4]+bestaudio[ext=m4a]/"
                    f"bestvideo[height<={h}]+bestaudio/best[height<={h}]"
                )
                options.append(label)

            self.available_qualities["صوت فقط (أفضل جودة)"] = "bestaudio[ext=m4a]/bestaudio/best"
            options.append("صوت فقط (أفضل جودة)")

            def update_combo():
                self.quality_combo["values"] = options
                if options:
                    self.quality_combo.current(0)
                self.fetch_btn.config(state="normal")
                self.update_status(f"تم جلب الجودات للفيديو: {info.get('title', '')[:45]}...")

            self.root.after(0, update_combo)

        except Exception as e:
            self.root.after(0, lambda: self.fetch_btn.config(state="normal"))
            self.update_status("فشل في جلب الجودات")
            self.root.after(0, lambda: messagebox.showerror("خطأ", f"حدث خطأ أثناء جلب الجودات:\n{e}"))

    # --- بدء التحميل ---
    def start_download(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showwarning("تنبيه", "الرجاء إدخال رابط التحميل.")
            return

        self.download_btn.config(state="disabled")
        self.update_status("جاري بدء التحميل...", 0)

        threading.Thread(target=self._download_auto, args=(url,), daemon=True).start()

    def _download_media(self, url):
        selected_label = self.quality_combo.get()
        ffmpeg_path = _find_ffmpeg()

        def progress_hook(d):
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                downloaded = d.get("downloaded_bytes", 0)
                # الفيديو والصوت بينزلوا ملفين ورا بعض — نوري اللي بينزل دلوقتي باسمه
                info = d.get("info_dict") or {}
                kind = "الصوت" if info.get("vcodec") == "none" else "الفيديو"
                if total > 0:
                    percent = (downloaded / total) * 100
                    speed = d.get("_speed_str", "")
                    self.update_status(f"جاري تحميل {kind}: {percent:.1f}% | السرعة: {speed}", percent)
            elif d["status"] == "finished":
                # ملحوظة مهمة: دي بتتنده بعد كل ملف لوحده (الفيديو الأول وبعدين الصوت)،
                # مش معناها إن الدمج بدأ — فمنعملش حاجة هنا، والدمج الحقيقي
                # بيتعرف من pp_hook لما الـ Merger يبدأ فعلاً.
                pass

        def pp_hook(d):
            """يتنده لما معالج ما بعد التحميل يبدأ/يخلص — الدمج الحقيقي بس."""
            if d.get("postprocessor") == "Merger":
                if d.get("status") == "started":
                    self._merging = True
                    self._merge_start = time.time()
                    self.update_status("جاري دمج الصوت والصورة...", 100)
                    threading.Thread(target=self._merge_status_loop, daemon=True).start()
                elif d.get("status") == "finished":
                    self._merging = False

        try:
            if ffmpeg_path:
                # المسار العادي: فيديو وصوت منفصلين ثم دمج بـ ffmpeg (مثبّت أو مضمّن مع البرنامج)
                format_code = self.available_qualities.get(
                    selected_label,
                    "bestvideo[vcodec^=avc1]+bestaudio[ext=m4a]/bestvideo[ext=mp4]+bestaudio[ext=m4a]/best"
                )
                ydl_opts = {
                    "format": format_code,
                    "outtmpl": os.path.join(self.save_path, "%(title)s.%(ext)s"),
                    "progress_hooks": [progress_hook],
                    "postprocessor_hooks": [pp_hook],
                    "merge_output_format": "mp4",
                    "concurrent_fragment_downloads": 8,
                    "ffmpeg_location": ffmpeg_path,
                    # الدمج بنسخ المسارات زي ما هي (من غير تحويل الصوت) — أسرع بكتير،
                    # والصوت أصلاً AAC (m4a) في أغلب فيديوهات يوتيوب
                    "postprocessor_args": {
                        "merger": ["-c:v", "copy", "-c:a", "copy"]
                    },
                    "quiet": True,
                }
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
            else:
                # مفيش ffmpeg: جرّب النسخة الجاهزة (صوت+صورة في ملف واحد) بدون دمج
                if selected_label.startswith("صوت فقط"):
                    ready_format = "bestaudio[ext=m4a]/bestaudio/best"
                else:
                    height = 720
                    try:
                        height = int(selected_label.split("-")[1].strip().replace("p", ""))
                    except Exception:
                        height = 720
                    ready_format = f"best[height<={height}][ext=mp4]/best[height<={height}]/best"
                ydl_opts = {
                    "format": ready_format,
                    "outtmpl": os.path.join(self.save_path, "%(title)s.%(ext)s"),
                    "progress_hooks": [progress_hook],
                    "quiet": True,
                }
                try:
                    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                        ydl.download([url])
                except Exception:
                    raise RuntimeError(
                        "مفيش ffmpeg مثبّت، والفيديو ده مفيهوش نسخة جاهزة (صوت+صورة مع بعض).\n"
                        "ثبّت ffmpeg بالأمر: winget install Gyan.FFmpeg"
                    )
            self.update_status("تم التحميل بنجاح!", 100)
            self.root.after(0, lambda: messagebox.showinfo("نجاح", "تم تحميل الفيديو بنجاح!"))
        except Exception as e:
            self.update_status("فشل التحميل")
            self.root.after(0, lambda: messagebox.showerror("خطأ", f"فشل تحميل الفيديو:\n{e}"))
        finally:
            self._merging = False
            self.root.after(0, lambda: self.download_btn.config(state="normal"))

    def _merge_status_loop(self):
        """يحدّث سطر الحالة كل ثانيتين بوقت الدمج المنقضي لحد ما الدمج يخلص."""
        while self._merging:
            elapsed = int(time.time() - self._merge_start)
            self.update_status(f"جاري دمج الصوت والصورة... (مرّت {elapsed} ثانية)", 100)
            time.sleep(2)

    def _download_direct_file(self, url, num_threads=8):
        try:
            head = requests.head(url, allow_redirects=True, timeout=15)
            total_size = int(head.headers.get("content-length", 0))
            accept_ranges = head.headers.get("accept-ranges", "").lower()

            filename = url.split("/")[-1].split("?")[0] or "downloaded_file"
            filepath = os.path.join(self.save_path, filename)

            if accept_ranges != "bytes" or total_size < 1024 * 1024:
                self._download_single_thread(url, filepath)
                return

            with open(filepath, "wb") as f:
                f.truncate(total_size)

            downloaded_size = 0
            lock = threading.Lock()
            chunk_size = total_size // num_threads

            def download_part(start, end):
                nonlocal downloaded_size
                headers = {"Range": f"bytes={start}-{end}"}
                response = requests.get(url, headers=headers, stream=True, timeout=20)
                if response.status_code != 206:
                    # السيرفر تجاهل طلب الـ Range وبعت الملف كامل — نوقف ونحوّل للتحميل العادي
                    raise RuntimeError("no-range")
                response.raise_for_status()

                with open(filepath, "r+b") as f:
                    f.seek(start)
                    for data in response.iter_content(chunk_size=16384):
                        if data:
                            f.write(data)
                            with lock:
                                downloaded_size += len(data)
                                percent = (downloaded_size / total_size) * 100
                                self.update_status(
                                    f"تحميل متعدد ({num_threads} أجزاء): {percent:.1f}% "
                                    f"({downloaded_size // 1024} KB / {total_size // 1024} KB)",
                                    percent,
                                )

            try:
                with ThreadPoolExecutor(max_workers=num_threads) as executor:
                    futures = []
                    for i in range(num_threads):
                        start = i * chunk_size
                        end = total_size - 1 if i == num_threads - 1 else (start + chunk_size - 1)
                        futures.append(executor.submit(download_part, start, end))

                    for future in futures:
                        future.result()
            except RuntimeError as e:
                if str(e) == "no-range":
                    self.update_status("السيرفر لا يدعم التحميل المتعدد، جاري التحميل العادي...", 0)
                    self._download_single_thread(url, filepath)
                    return
                raise

            self.update_status("تم التحميل بنجاح!", 100)
            self.root.after(0, lambda: messagebox.showinfo("نجاح", f"تم حفظ الملف في:\n{filepath}"))

        except Exception as e:
            self.update_status("فشل التحميل")
            self.root.after(0, lambda: messagebox.showerror("خطأ", f"حدث خطأ أثناء التحميل:\n{e}"))
        finally:
            self.root.after(0, lambda: self.download_btn.config(state="normal"))

    def _download_single_thread(self, url, filepath):
        response = requests.get(url, stream=True, timeout=15)
        response.raise_for_status()
        total_size = int(response.headers.get("content-length", 0))
        downloaded_size = 0

        with open(filepath, "wb") as file:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    file.write(chunk)
                    downloaded_size += len(chunk)
                    if total_size > 0:
                        percent = (downloaded_size / total_size) * 100
                        self.update_status(f"جاري التحميل: {percent:.1f}%", percent)

        self.update_status("تم التحميل بنجاح!", 100)
        self.root.after(0, lambda: messagebox.showinfo("نجاح", f"تم حفظ الملف في:\n{filepath}"))


if __name__ == "__main__":
    root = tk.Tk()
    app = DownloadManagerApp(root)
    root.mainloop()
