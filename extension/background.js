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
  // البرنامج بيشتغل عادة على منفذ 8765، ولو مشغول (نسخة تانية شغالة
  // في حساب ويندوز تاني على نفس الجهاز) بياخد أول منفذ فاضي لحد 8779.
  // الإضافة بتحفظ المنفذ اللي وصلت له، ولو ما ردش بتدور في النطاق كله.
  const PORT_MIN = 8765;
  const PORT_MAX = 8779;
  const STORAGE_KEY = "miniIdmPort";
  const TOKEN_KEY = "miniIdmToken";
  // الهيدر الخاص اللي البرنامج بيطلبه في كل طلب: صفحات الويب ما
  // تقدرش تبعته، فمفيش موقع يقدر يكلم البرنامج. وفوقه كود ربط
  // سرّي (من الإصدار 1.11) بيتلصق مرة واحدة في نافذة الإضافة من
  // قائمة «الملف ← ربط الإضافة» في البرنامج، وبيتبعت مع كل عملية.
  const CLIENT_HEADERS = { "X-MiniIDM-Client": "extension" };
  let pairingToken = "";

  async function loadToken() {
    try {
      const data = await chrome.storage.local.get(TOKEN_KEY);
      pairingToken = (data && data[TOKEN_KEY]) || "";
    } catch (e) { pairingToken = ""; }
    return pairingToken;
  }

  async function authHeaders() {
    if (!pairingToken) await loadToken();
    return pairingToken
      ? { ...CLIENT_HEADERS, "X-MiniIDM-Token": pairingToken }
      : { ...CLIENT_HEADERS };
  }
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
    // روابط blob:/data: مولّدة جوه الصفحة ومفيش رابط حقيقي يتبعت
    // للبرنامج — لو اعترضناها هنوقف تحميل المتصفح ونضيّع الملف،
    // فبنسيبها للمتصفح يكملها عادي مهما كان اسم الملف أو نوعه.
    if (!/^https?:\/\//i.test(url)) return false;
    if (isFileUrl(url)) return true;
    if (item.filename && isFileUrl("http://x/" + item.filename)) return true;
    const mime = (item.mime || "").toLowerCase();
    if (mime && BINARY_MIMES.some((m) => mime.startsWith(m))) return true;
    return false;
  }

  // ---------- تحديد منفذ البرنامج ----------
  // كل حساب ويندوز له نسخته المستقلة على منفذ مختلف. الإضافة بتجرّب
  // المنفذ المحفوظ الأول، ولو ما ردش بتمسح النطاق 8765-8779 وتختار
  // أول نسخة تلاقيها (أو المحفوظة لو موجودة) وتحفظ اختيارها. لو
  // التحميلات راحت لحساب غلط، المستخدم يصحح المنفذ من نافذة الإضافة.
  let resolvedPort = null;
  let resolvedInfo = null; // {port, username}
  let resolving = null;

  async function storageGet() {
    try {
      const data = await chrome.storage.local.get(STORAGE_KEY);
      const port = data && data[STORAGE_KEY];
      return Number.isInteger(port) && port >= PORT_MIN && port <= PORT_MAX
        ? port : null;
    } catch (e) {
      return null;
    }
  }

  async function storageSet(port) {
    try { await chrome.storage.local.set({ [STORAGE_KEY]: port }); }
    catch (e) {}
  }

  async function pingPort(port) {
    try {
      const res = await fetch(`http://127.0.0.1:${port}/ping`,
        { headers: await authHeaders(), signal: AbortSignal.timeout(600) });
      const data = await res.json();
      if (data && data.ok && data.app === "Mini IDM") {
        return { port, username: data.username || "",
                 paired: !!data.paired };
      }
    } catch (e) {}
    return null;
  }

  async function resolvePort() {
    if (resolving) return resolving;
    resolving = (async () => {
      if (resolvedPort) {
        const info = await pingPort(resolvedPort);
        if (info) { resolvedInfo = info; return resolvedPort; }
        resolvedPort = null;
        resolvedInfo = null;
      }
      const stored = await storageGet();
      if (stored) {
        const info = await pingPort(stored);
        if (info) {
          resolvedPort = stored;
          resolvedInfo = info;
          return stored;
        }
      }
      const ports = [];
      for (let p = PORT_MIN; p <= PORT_MAX; p++) ports.push(p);
      const found = (await Promise.all(ports.map(pingPort))).filter(Boolean);
      if (!found.length) return null;
      const chosen = found.find((i) => i.port === stored) || found[0];
      resolvedPort = chosen.port;
      resolvedInfo = chosen;
      await storageSet(chosen.port);
      return chosen.port;
    })();
    try {
      return await resolving;
    } finally {
      resolving = null;
    }
  }

  async function apiFetch(path, options) {
    const headers = await authHeaders();
    const doFetch = (port) => fetch(`http://127.0.0.1:${port}${path}`, {
      ...options,
      headers: { ...headers, ...(options.headers || {}) },
    });
    let port = await resolvePort();
    if (!port) return null;
    try {
      return await doFetch(port);
    } catch (e) {
      // البرنامج قفل أو انتقل لمنفذ تاني — دور من جديد وحاول مرة كمان
      resolvedPort = null;
      resolvedInfo = null;
      port = await resolvePort();
      if (!port) return null;
      try {
        return await doFetch(port);
      } catch (e2) {
        return null;
      }
    }
  }

  async function appRunning() {
    return (await resolvePort()) !== null;
  }

  async function appStatus() {
    const port = await resolvePort();
    return {
      ok: port !== null,
      port,
      username: resolvedInfo ? resolvedInfo.username : "",
      paired: !!(resolvedInfo && resolvedInfo.paired),
    };
  }

  async function setManualPort(port) {
    port = Number(port);
    if (!Number.isInteger(port) || port < PORT_MIN || port > PORT_MAX) {
      return { ok: false, port: null, username: "",
               message: `المنفذ لازم يكون رقم بين ${PORT_MIN} و${PORT_MAX}` };
    }
    await storageSet(port);
    resolvedPort = null;
    resolvedInfo = null;
    const info = await pingPort(port);
    if (info) {
      resolvedPort = port;
      resolvedInfo = info;
      return { ok: true, port, username: info.username };
    }
    return { ok: false, port, username: "",
             message: "اتحفظ المنفذ، بس البرنامج مش بيرد عليه دلوقتي" };
  }

  async function forwardToApp(url) {
    // دايماً /open: البرنامج يتفتح قدامك والرابط يتحط في الخانة، وتدوس
    // "بدء التحميل" بنفسك — زي اليوتيوب بالظبط (ملف مباشر أو فيديو).
    try {
      const res = await apiFetch("/open", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      if (!res) return false;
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
      const res = await apiFetch(path, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: url || "" }),
        signal: AbortSignal.timeout(4000),
      });
      if (!res) return null;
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
    if (message.type === "mini-idm-status") {
      appStatus().then((status) => sendResponse(status));
      return true;
    }
    if (message.type === "mini-idm-set-port") {
      setManualPort(message.port).then((status) => sendResponse(status));
      return true;
    }
    if (message.type === "mini-idm-set-token") {
      (async () => {
        pairingToken = String(message.token || "").trim();
        try {
          await chrome.storage.local.set({ [TOKEN_KEY]: pairingToken });
        } catch (e) {}
        resolvedPort = null;
        resolvedInfo = null;
        sendResponse(await appStatus());
      })();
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
