// Mini IDM — background service worker: اعتراض تلقائي لتحميلات المتصفح
// زي IDM و Neat Download Manager: أول ما المتصفح يبدأ تحميل ملف، الإضافة
// تلغي تحميل المتصفح وتبعت الرابط لبرنامج Mini IDM على جهازك.
// الرابط دايماً بيروح عن طريق /open: نافذة البرنامج بتتفتح قدامك فوق كل
// النوافذ والرابط بيتحط في الخانة، وتدوس "بدء التحميل" بنفسك — زي اليوتيوب
// بالظبط (وفيديو: تختار الجودة الأول من القايمة). مفيش تحميل أوتوماتيك.
// - البرنامج مقفول؟ المتصفح بيكمّل التحميل عادي من غير أي اعتراض.
// - تحميل بدأته إضافة تانية (IDM مثلاً) مش بنعترضه.
// - روابط مثبّت متجر مايكروسوفت (get.microsoft.com/installer/download/...)
//   مفيهاش امتداد ملف في الرابط، واسم الملف ونوعه ممكن ما يبانوش غير بعد
//   نافذة "حفظ باسم" في Brave — فبنعترضها بالرابط نفسه، وبنعيد الفحص
//   لما اسم الملف أو نوعه يتحدد، وبنوقف تحميل المتصفح فوراً على ما نتأكد
//   إن البرنامج شغال عشان الملفات الصغيرة ما تخلصش قبل الاعتراض.
(function () {
  const API = "http://127.0.0.1:8765";
  // الهيدر الخاص اللي البرنامج بيطلبه في كل طلب (من الإصدار 1.6):
  // صفحات الويب ما تقدرش تبعته، فمفيش موقع يقدر يكلم البرنامج.
  const CLIENT_HEADERS = { "X-MiniIDM-Client": "extension" };
  const FILE_EXTS = [".mp4", ".mp3", ".mkv", ".webm", ".avi", ".mov",
                     ".m4v", ".wmv", ".flv", ".ts", ".mts", ".zip",
                     ".rar", ".7z", ".tar", ".gz", ".tgz", ".bz2",
                     ".xz", ".zst", ".exe", ".msi", ".cab", ".appx",
                     ".appxbundle", ".msix", ".msixbundle", ".dmg", ".pkg", ".deb",
                     ".rpm", ".apk", ".crx", ".xpi", ".bin", ".img",
                     ".iso", ".pdf", ".doc", ".docx", ".xls", ".xlsx",
                     ".ppt", ".pptx", ".odt", ".ods", ".odp", ".rtf",
                     ".csv", ".epub", ".mobi", ".jpg", ".jpeg", ".png",
                     ".gif", ".webp", ".flac", ".wav", ".ogg", ".m4a",
                     ".aac", ".wma", ".torrent"];
  const BINARY_MIMES = ["video/", "audio/", "image/", "application/zip",
                        "application/x-rar-compressed", "application/vnd.rar",
                        "application/x-7z-compressed", "application/gzip",
                        "application/x-tar", "application/x-bzip2",
                        "application/x-xz", "application/zstd", "application/pdf",
                        "application/epub+zip", "application/x-msdownload",
                        "application/x-ms-dos-executable",
                        "application/vnd.microsoft.portable-executable",
                        "application/x-executable", "binary/octet-stream",
                        "application/x-msi", "application/vnd.ms-appx",
                        "application/appx", "application/msix",
                        "application/vnd.android.package-archive",
                        "application/x-apple-diskimage",
                        "application/x-debian-package", "application/x-rpm",
                        "application/x-iso9660-image", "application/x-bittorrent",
                        "application/octet-stream"];
  // روابط تحميل ملفات معروفة من غير امتداد في الرابط نفسه — أهمها مثبّت
  // متجر مايكروسوفت: get.microsoft.com/installer/download/<رقم التطبيق>
  // والملف اللي بينزل اسمه "<التطبيق> Installer.exe" وحجمه صغير.
  const FILE_URL_PATTERNS = [
    /^https?:\/\/get\.microsoft\.com\/installer\/download\//i,
    /^https?:\/\/apps\.microsoft\.com\/.*\/download(\?|$)/i,
  ];

  function isFileUrl(url) {
    if (!url) return false;
    if (!url.startsWith("http://") && !url.startsWith("https://")) return false;
    if (FILE_URL_PATTERNS.some((p) => p.test(url))) return true;
    const clean = url.split("?")[0].split("#")[0].toLowerCase();
    return FILE_EXTS.some((ext) => clean.endsWith(ext));
  }

  function isDownloadItem(item) {
    if (!item || item.byExtensionId) return false; // تحميل بدأته إضافة تانية — سيبه
    const url = item.finalUrl || item.url || "";
    if (isFileUrl(url)) return true;
    if (item.filename && isFileUrl("http://x/" + item.filename)) return true;
    const mime = (item.mime || "").toLowerCase();
    if (mime && BINARY_MIMES.some((m) => mime.startsWith(m))) return true;
    return false;
  }

  async function appRunning() {
    try {
      const res = await fetch(API + "/ping",
        { headers: CLIENT_HEADERS, signal: AbortSignal.timeout(2000) });
      const data = await res.json();
      return !!data.ok;
    } catch (e) {
      return false;
    }
  }

  async function forwardToApp(url) {
    // دايماً /open: البرنامج يتفتح قدامك والرابط يتحط في الخانة، وتدوس
    // "بدء التحميل" بنفسك — زي اليوتيوب بالظبط (ملف مباشر أو فيديو).
    try {
      const res = await fetch(API + "/open", {
        method: "POST",
        headers: { ...CLIENT_HEADERS, "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      const data = await res.json();
      return !!data.ok;
    } catch (e) {
      return false;
    }
  }

  // أزرار الصفحة (content.js) ما بتكلمش البرنامج بنفسها: البرنامج بيقبل
  // الطلبات اللي جاية من الإضافة بس وبيرفض طلبات صفحات الويب، فالزرار
  // بيبعت رسالة هنا وإحنا اللي بنكلم البرنامج من سياق الإضافة.
  async function callApp(path, url) {
    try {
      const res = await fetch(API + path, {
        method: "POST",
        headers: { ...CLIENT_HEADERS, "Content-Type": "application/json" },
        body: JSON.stringify({ url: url || "" }),
        signal: AbortSignal.timeout(4000),
      });
      return await res.json();
    } catch (e) {
      return null; // البرنامج مقفول أو ما ردش
    }
  }

  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (!message || typeof message.type !== "string") return;
    if (message.type === "mini-idm-ping") {
      appRunning().then((ok) => sendResponse({ ok }));
      return true; // الرد غير متزامن
    }
    if (message.type === "mini-idm-add" || message.type === "mini-idm-open") {
      const path = message.type === "mini-idm-add" ? "/add" : "/open";
      callApp(path, message.url).then((data) => sendResponse(data));
      return true;
    }
  });

  // كل تحميل بيتبعت للبرنامج مرة واحدة بس، حتى لو وصلنا من أكتر من حدث.
  // لكن إلغاء تحميل المتصفح ممكن ما يمشيش من أول مرة لو نافذة "حفظ باسم"
  // في Brave مفتوحة وقتها — فبنعيد محاولة الإلغاء مع أي تغيير بعد كده
  // من غير ما نبعت الرابط للبرنامج تاني.
  const handled = new Set();
  const forwarded = new Set();

  async function handleItem(item) {
    if (!item || handled.has(item.id)) return;
    if (!isDownloadItem(item)) return;
    handled.add(item.id);
    // نوقف تحميل المتصفح فوراً على ما نتأكد إن البرنامج شغال — ملف
    // مثبّت المتجر صغير (أقل من ميجا) وممكن يخلص قبل الاعتراض.
    // لو الإيقاف فشل (مثلاً نافذة "حفظ باسم" مفتوحة) بنكمّل عادي.
    let paused = false;
    try { await chrome.downloads.pause(item.id); paused = true; } catch (e) {}
    const url = item.finalUrl || item.url;
    if (!forwarded.has(item.id)) {
      if (!(await appRunning()) || !(await forwardToApp(url))) {
        // البرنامج مقفول أو ما استقبلش — نرجّع تحميل المتصفح يكمّل عادي
        if (paused) {
          try { await chrome.downloads.resume(item.id); } catch (e) {}
        }
        handled.delete(item.id); // ممكن نحاول تاني لو الاسم/النوع اتحدد بعدين
        return;
      }
      forwarded.add(item.id);
    }
    try { await chrome.downloads.cancel(item.id); } catch (e) {}
    // اتأكد إن الإلغاء مشي فعلاً — لو التحميل لسه شغال (نافذة الحفظ كانت
    // مفتوحة مثلاً) سيب الباب مفتوح لإعادة المحاولة مع أول تغيير جاي
    try {
      const items = await chrome.downloads.search({ id: item.id });
      if (items && items[0] && items[0].state === "in_progress") {
        handled.delete(item.id);
        return;
      }
    } catch (e) {}
    try { await chrome.downloads.erase({ id: item.id }); } catch (e) {}
  }

  chrome.downloads.onCreated.addListener((item) => { handleItem(item); });

  // اسم الملف ونوعه ممكن ما يبانوش غير بعد نافذة "حفظ باسم" (Brave) —
  // أول ما يتحددوا نعيد الفحص ونعترض لو طلع ملف.
  if (chrome.downloads.onChanged) {
    chrome.downloads.onChanged.addListener(async (delta) => {
      if (!delta.filename && !delta.mime && !delta.state && !delta.paused) return;
      try {
        const items = await chrome.downloads.search({ id: delta.id });
        if (items && items[0]) handleItem(items[0]);
      } catch (e) {}
    });
  }

  // لحظة تحديد اسم الملف: هنا الاسم المؤقت والنوع بيكونوا معروفين حتى
  // قبل ما نافذة الحفظ تخلص — نعترض من هنا كمان، ولازم ننده suggest
  // مرة واحدة عشان المتصفح ما يعلّقش.
  if (chrome.downloads.onDeterminingFilename) {
    chrome.downloads.onDeterminingFilename.addListener((item, suggest) => {
      try { handleItem(item); } catch (e) {}
      suggest();
    });
  }
})();
