// Mini IDM — background service worker: اعتراض تلقائي لتحميلات المتصفح
// زي IDM و Neat Download Manager: أول ما المتصفح يبدأ تحميل ملف، الإضافة
// تلغي تحميل المتصفح وتبعت الرابط لبرنامج Mini IDM على جهازك.
// الرابط دايماً بيروح عن طريق /open: نافذة البرنامج بتتفتح قدامك فوق كل
// النوافذ والرابط بيتحط في الخانة، وتدوس "بدء التحميل" بنفسك — زي اليوتيوب
// بالظبط (وفيديو: تختار الجودة الأول من القايمة). مفيش تحميل أوتوماتيك.
// - البرنامج مقفول؟ المتصفح بيكمّل التحميل عادي من غير أي اعتراض.
// - تحميل بدأته إضافة تانية (IDM مثلاً) مش بنعترضه.
(function () {
  const API = "http://127.0.0.1:8765";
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
                        "application/x-msi", "application/vnd.ms-appx",
                        "application/appx", "application/msix",
                        "application/vnd.android.package-archive",
                        "application/x-apple-diskimage",
                        "application/x-debian-package", "application/x-rpm",
                        "application/x-iso9660-image", "application/x-bittorrent",
                        "application/octet-stream"];

  function isFileUrl(url) {
    if (!url) return false;
    if (!url.startsWith("http://") && !url.startsWith("https://")) return false;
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
      const res = await fetch(API + "/ping", { signal: AbortSignal.timeout(2000) });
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
      const res = await fetch(API + "/open?url=" + encodeURIComponent(url));
      const data = await res.json();
      return !!data.ok;
    } catch (e) {
      return false;
    }
  }

  chrome.downloads.onCreated.addListener(async (item) => {
    if (!isDownloadItem(item)) return;
    if (!(await appRunning())) return; // البرنامج مقفول — المتصفح يكمّل عادي
    const url = item.finalUrl || item.url;
    if (!(await forwardToApp(url))) return; // البرنامج ما استقبلش — سيب تحميل المتصفح
    try { await chrome.downloads.cancel(item.id); } catch (e) {}
    try { await chrome.downloads.erase({ id: item.id }); } catch (e) {}
  });
})();
