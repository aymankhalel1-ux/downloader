// Mini IDM — content script: زرار تحميل فوق الفيديوهات وروابط الملفات
// بيبعت الرابط لبرنامج Mini IDM اللي شغال على جهازك (منفذ محلي 8765-8779)
// عن طريق الـ background service worker بتاع الإضافة، مش من الصفحة نفسها:
// البرنامج بيقبل الطلبات اللي جاية من الإضافة بس وبيرفض أي طلب جاي من
// صفحة ويب، فالاتصال لازم يطلع من الإضافة مش من سياق الصفحة.
// زرار الفيديو: بيبعت الرابط بس للبرنامج، والبرنامج بيفتح نافذته قدامك عشان
// تختار الجودة وتدوس بدء التحميل — من غير تحميل أوتوماتيك.
// زرار رابط الملف المباشر: بيتضاف للطابور على طول (الملف ملهوش جودة).
// من الإصدار 1.9 السكربت بيشتغل جوه الإطارات المضمّنة كمان (all_frames):
// مشغّل الفيلم في مواقع الأفلام بيبقى جوه iframe من موقع تاني، فمن غير
// كده الزرار ما كانش بيظهر أصلاً. كل إطار بيبعت رابط نفسه (رابط المشغّل).
(function () {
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

  // رابط مثبّت متجر مايكروسوفت مفيهوش امتداد ملف، بس هو ملف exe صغير
  const STORE_INSTALLER_RE = /^https?:\/\/get\.microsoft\.com\/installer\/download\//i;

  function isFileLink(href) {
    if (!href) return false;
    if (STORE_INSTALLER_RE.test(href)) return true;
    const clean = href.split("?")[0].split("#")[0].toLowerCase();
    return FILE_EXTS.some((ext) => clean.endsWith(ext));
  }

  // في صفحة تطبيق في متجر مايكروسوفت، رابط المثبّت بيتبني من رقم التطبيق
  // اللي في رابط الصفحة نفسه: /detail/<رقم التطبيق>
  function storeInstallerUrl() {
    if (!/(^|\.)apps\.microsoft\.com$/i.test(location.hostname)) return null;
    const match = location.pathname.match(/\/detail\/([A-Za-z0-9]+)/i);
    if (!match) return null;
    return "https://get.microsoft.com/installer/download/" + match[1];
  }

  // كل كلام مع البرنامج بيعدي على الـ background worker بتاع الإضافة،
  // عشان الطلب يطلع من الإضافة نفسها مش من صفحة الويب (البرنامج بيرفض
  // الطلبات اللي جاية من صفحات الويب حمايةً للمستخدم).
  function callApp(type, url) {
    return new Promise((resolve) => {
      let done = false;
      const finish = (value) => { if (!done) { done = true; resolve(value); } };
      // مهلة أمان: لو الـ background ما ردش، ما نعلّقش الزرار
      setTimeout(() => finish(null), 5000);
      try {
        chrome.runtime.sendMessage({ type, url }, (response) => {
          if (chrome.runtime.lastError) { finish(null); return; }
          finish(response || null);
        });
      } catch (e) {
        finish(null);
      }
    });
  }

  async function appRunning() {
    const data = await callApp("mini-idm-ping");
    return !!(data && data.ok);
  }

  function showToast(text, ok) {
    let toast = document.getElementById("mini-idm-toast");
    if (!toast) {
      toast = document.createElement("div");
      toast.id = "mini-idm-toast";
      toast.style.cssText = "position:fixed;bottom:20px;left:20px;z-index:2147483647;"
        + "background:#222;color:#fff;padding:10px 16px;border-radius:8px;"
        + "font-size:14px;font-family:sans-serif;box-shadow:0 2px 12px rgba(0,0,0,.4);direction:rtl;";
      document.body.appendChild(toast);
    }
    toast.style.background = ok === false ? "#b00020" : "#222";
    toast.textContent = text;
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => toast.remove(), 3500);
  }

  async function sendToApp(url, label) {
    const data = await callApp("mini-idm-add", url);
    if (!data) {
      showToast("افتح برنامج Mini IDM الأول، وبعدين جرّب تاني", false);
    } else if (data.ok) {
      // البرنامج بيبعت رسالة مناسبة: إضافة مباشرة للملفات
      showToast(data.message || ("⬇ تمت الإضافة إلى Mini IDM" + (label ? " — " + label : "") + " ✅"));
    } else {
      showToast(data.message || "تعذرت الإضافة", false);
    }
  }

  // رابط الإطار الحالي اللي ينفع يتبعت للبرنامج: رابط الإطار نفسه لو
  // http/https (في المشغّل المضمّن ده رابط المشغّل، والبرنامج يفحصه)،
  // ولو الإطار about:blank/blob/data نرجع لرابط الصفحة اللي فتحته
  // (referrer) لو موجود، وغير كده مفيش رابط صالح.
  function framePageUrl() {
    if (/^https?:\/\//i.test(location.href)) return location.href;
    if (document.referrer && /^https?:\/\//i.test(document.referrer)) {
      return document.referrer;
    }
    return null;
  }

  // زرار الفيديو: الرابط بس يروح للبرنامج، والبرنامج بيفتح نافذته قدامك
  // عشان تختار الجودة وتدوس بدء التحميل — من غير تحميل أوتوماتيك
  async function openInApp(url) {
    if (!url || !/^https?:\/\//i.test(url)) {
      showToast("مش قادر أوصل لرابط الفيديو في الصفحة دي", false);
      return;
    }
    const data = await callApp("mini-idm-open", url);
    if (!data) {
      showToast("افتح برنامج Mini IDM الأول، وبعدين جرّب تاني", false);
    } else {
      showToast(data.message || "تم إرسال الرابط إلى البرنامج ✅", data.ok !== false);
    }
  }

  function pageVideoUrl(video) {
    const host = location.hostname;
    // يوتيوب: رابط الفيديو نفسه مش رابط تحميل، فبنبعت رابط الصفحة والبرنامج يفحصه
    if (host.includes("youtube.com") || host.includes("youtu.be")) return framePageUrl();
    const src = video.currentSrc || video.src || "";
    if (src && src.startsWith("http")) return src;
    const source = video.querySelector("source");
    if (source && source.src && source.src.startsWith("http")) return source.src;
    // صفحات ومشغّلات الأفلام: البرنامج يفحص رابط الإطار نفسه بأداة الفيديو
    // (في المشغّل المضمّن ده رابط المشغّل، مش رابط صفحة الفيلم)
    return framePageUrl();
  }

  // زرار عائم واحد يظهر فوق الفيديو اللي الماوس عليه (زي IDM)
  let floatBtn = null;
  let currentVideo = null;
  let hideTimer = null;

  function ensureFloatBtn() {
    if (floatBtn) return floatBtn;
    floatBtn = document.createElement("button");
    floatBtn.textContent = "⬇ تحميل بـ Mini IDM";
    floatBtn.style.cssText = "position:fixed;z-index:2147483647;background:#1a73e8;color:#fff;"
      + "border:0;border-radius:6px;padding:6px 12px;font-size:13px;font-family:sans-serif;"
      + "cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.35);display:none;";
    floatBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      if (currentVideo) openInApp(pageVideoUrl(currentVideo));
    });
    floatBtn.addEventListener("mouseenter", () => clearTimeout(hideTimer));
    floatBtn.addEventListener("mouseleave", scheduleHide);
    document.body.appendChild(floatBtn);
    return floatBtn;
  }

  function scheduleHide() {
    clearTimeout(hideTimer);
    hideTimer = setTimeout(() => { if (floatBtn) floatBtn.style.display = "none"; }, 400);
  }

  function showForVideo(video) {
    currentVideo = video;
    const btn = ensureFloatBtn();
    const r = video.getBoundingClientRect();
    if (r.width < 120 || r.height < 60) return; // فيديو صغير أو مخفي — سيبه
    btn.style.top = Math.max(8, r.top + 8) + "px";
    btn.style.left = Math.max(8, r.left + 8) + "px";
    btn.style.display = "block";
    clearTimeout(hideTimer);
  }

  // الفيديوهات المعروفة في الإطار ده — عشان حركة الماوس تلاقيها بسرعة
  let knownVideos = [];

  function watchVideo(video) {
    if (video._miniIdmWatched) return;
    video._miniIdmWatched = true;
    video.addEventListener("mouseenter", () => showForVideo(video));
    video.addEventListener("mouseleave", scheduleHide);
  }

  // مشغّلات الأفلام المضمّنة بتغطي الفيديو بطبقة تحكم، فالماوس ما بيوصلش
  // للفيديو نفسه وحدث mouseenter ما بيحصلش. فبنتابع حركة الماوس على
  // الإطار كله: لو المؤشر جوه مستطيل فيديو كبير كفاية، نظهر الزرار فوقه.
  let lastMoveCheck = 0;
  document.addEventListener("mousemove", (e) => {
    const now = Date.now();
    if (now - lastMoveCheck < 120) return;
    lastMoveCheck = now;
    for (const video of knownVideos) {
      const r = video.getBoundingClientRect();
      if (r.width < 120 || r.height < 60) continue; // صغير/إعلان — سيبه
      if (e.clientX >= r.left && e.clientX <= r.right
          && e.clientY >= r.top && e.clientY <= r.bottom) {
        showForVideo(video);
        return;
      }
    }
    scheduleHide();
  });
  // التمرير بيحرّك الفيديو من تحت الزرار الثابت — نخفيه لحد حركة ماوس جديدة
  document.addEventListener("scroll", scheduleHide, true);

  function watchFileLink(a) {
    if (a._miniIdmWatched) return;
    a._miniIdmWatched = true;
    const btn = document.createElement("button");
    btn.textContent = "⬇";
    btn.title = "تحميل بـ Mini IDM";
    btn.style.cssText = "margin:0 4px;padding:0 6px;font-size:12px;cursor:pointer;"
      + "background:#1a73e8;color:#fff;border:0;border-radius:4px;vertical-align:middle;";
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      // مثبّت المتجر زي اعتراض المتصفح: يفتح البرنامج وتدوس بدء التحميل بنفسك
      if (STORE_INSTALLER_RE.test(a.href)) openInApp(a.href);
      else sendToApp(a.href, "ملف");
    });
    a.after(btn);
  }

  function isDownloadText(text) {
    return /تحميل|تنزيل|download/i.test(text || "");
  }

  // رابط "تحميل" مش ملف مباشر (صفحة تحميل، رابط مختصر، زرار تحويل):
  // زرار ⬇ يبعت الرابط للبرنامج عشان يفحصه (جودات لو فيديو، أو تحميل مباشر)
  function watchDownloadLink(a) {
    if (a._miniIdmWatched) return;
    if (!a.getClientRects().length) return; // مخفي — سيبه
    a._miniIdmWatched = true;
    const btn = document.createElement("button");
    btn.textContent = "⬇";
    btn.title = "تحميل بـ Mini IDM";
    btn.style.cssText = "margin:0 4px;padding:0 6px;font-size:12px;cursor:pointer;"
      + "background:#1a73e8;color:#fff;border:0;border-radius:4px;vertical-align:middle;";
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      openInApp(a.href);
    });
    a.after(btn);
  }

  // زرار "تحميل" نفسه (مش رابط): الزرار بيشتغل بجافاسكربت فمفيش رابط ناخده،
  // فالـ ⬇ اللي جنبه بيبعت رابط الصفحة الحالية للبرنامج عشان يفحصها
  function watchDownloadButton(el) {
    if (el._miniIdmWatched) return;
    if (!el.getClientRects().length) return; // مخفي — سيبه
    el._miniIdmWatched = true;
    const installerUrl = storeInstallerUrl();
    if (installerUrl) {
      // زرار Download في متجر مايكروسوفت نفسه: نعترض الضغطة قبل ما
      // Brave يفتح نافذة "حفظ باسم"، ونبعت رابط المثبّت للبرنامج.
      // البرنامج مقفول؟ نسيب التحميل يمشي في المتصفح عادي.
      el.addEventListener("click", async (e) => {
        e.preventDefault();
        e.stopPropagation();
        e.stopImmediatePropagation();
        if (await appRunning()) {
          openInApp(installerUrl);
        } else {
          showToast("Mini IDM مقفول — التحميل هيكمل في المتصفح", false);
          window.location.href = installerUrl;
        }
      }, true);
    }
    const btn = document.createElement("button");
    btn.textContent = "⬇";
    btn.title = "تحميل بـ Mini IDM";
    btn.style.cssText = "margin:0 4px;padding:0 6px;font-size:12px;cursor:pointer;"
      + "background:#1a73e8;color:#fff;border:0;border-radius:4px;vertical-align:middle;";
    btn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      // في متجر مايكروسوفت نبعت رابط المثبّت نفسه، مش رابط الصفحة
      openInApp(installerUrl || framePageUrl());
    });
    el.after(btn);
  }

  function scan() {
    knownVideos = Array.from(document.querySelectorAll("video"));
    knownVideos.forEach(watchVideo);
    document.querySelectorAll("a[href]").forEach((a) => {
      if (isFileLink(a.href)) watchFileLink(a);
      else if (isDownloadText(a.textContent) || isDownloadText(a.href)
               || isDownloadText(a.title)) watchDownloadLink(a);
    });
    document.querySelectorAll('button, fluent-button, [role="button"]')
      .forEach((b) => {
        if (isDownloadText(b.textContent)) watchDownloadButton(b);
      });
  }

  // اعتراض ضغطة Download في متجر مايكروسوفت على مستوى الصفحة كلها —
  // زرار المتجر ممكن ما يكونش <button> عادي (مكوّن Fluent مثلاً)،
  // فبنمسك الضغطة وهي نازلة قبل ما توصل للزرار نفسه أصلاً.
  document.addEventListener("click", async (e) => {
    const installerUrl = storeInstallerUrl();
    if (!installerUrl) return;
    const el = e.target && e.target.closest
      ? e.target.closest('button, a, fluent-button, [role="button"]')
      : null;
    if (!el) return;
    const text = (el.textContent || "").trim();
    if (!/^(download|تنزيل|تحميل)$/i.test(text)) return;
    e.preventDefault();
    e.stopPropagation();
    e.stopImmediatePropagation();
    if (await appRunning()) {
      openInApp(installerUrl);
    } else {
      showToast("Mini IDM مقفول — التحميل هيكمل في المتصفح", false);
      window.location.href = installerUrl;
    }
  }, true);

  scan();
  // الصفحات بتحمّل فيديوهاتها متأخر (يوتيوب وغيره)، فبنعيد الفحص مع أي تغيير
  let scanTimer = null;
  new MutationObserver(() => {
    clearTimeout(scanTimer);
    scanTimer = setTimeout(scan, 800);
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
