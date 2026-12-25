// Mini IDM — popup: حالة الاتصال بالبرنامج + تحميل الصفحة الحالية
// الاتصال نفسه بيتم عن طريق الخلفية (background.js) لأنها هي اللي
// بتحدد منفذ البرنامج: كل حساب ويندوز له نسخته على منفذ مختلف
// (8765-8779)، والخلفية بتحفظ المنفذ الصح وبتدور عليه لو اتغير.
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("result");
const portEl = document.getElementById("port");
const tokenEl = document.getElementById("token");

function sendMessage(message) {
  return new Promise((resolve) => {
    try {
      chrome.runtime.sendMessage(message, (response) => {
        if (chrome.runtime.lastError) resolve(null);
        else resolve(response || null);
      });
    } catch (e) {
      resolve(null);
    }
  });
}

function showStatus(status) {
  if (status && status.ok && !status.paired) {
    statusEl.textContent =
      "البرنامج شغال، بس الإضافة مش مربوطة لسه — الصق كود الربط تحت ودوس حفظ";
    statusEl.style.color = "orange";
    if (status.port) portEl.value = status.port;
    return false;
  }
  if (status && status.ok) {
    let text = `متصل ومربوط ✅ — البرنامج شغال (منفذ ${status.port})`;
    if (status.username) text += `\nحساب ويندوز: ${status.username}`;
    statusEl.textContent = text;
    statusEl.style.color = "green";
    if (status.port) portEl.value = status.port;
    return true;
  }
  statusEl.textContent = "مش متصل — افتح برنامج Mini IDM الأول";
  statusEl.style.color = "red";
  return false;
}

async function refreshStatus() {
  showStatus(await sendMessage({ type: "mini-idm-status" }));
}

document.getElementById("dl").addEventListener("click", async () => {
  const tabs = await chrome.tabs.query({ active: true, currentWindow: true });
  const tab = tabs && tabs[0];
  if (!tab || !tab.url || !tab.url.startsWith("http")) {
    resultEl.textContent = "الصفحة دي ملهاش رابط ينفع يتحمل";
    return;
  }
  const data = await sendMessage({ type: "mini-idm-open", url: tab.url });
  if (!data) {
    resultEl.textContent = "افتح برنامج Mini IDM الأول، وبعدين جرّب تاني";
    return;
  }
  resultEl.textContent =
    data.message || (data.ok ? "تم الإرسال إلى البرنامج ✅" : "تعذر الإرسال");
});

document.getElementById("save-port").addEventListener("click", async () => {
  const port = Number(portEl.value);
  const status = await sendMessage({ type: "mini-idm-set-port", port });
  if (!status) {
    resultEl.textContent = "تعذر حفظ المنفذ";
    return;
  }
  showStatus(status);
  resultEl.textContent = status.ok
    ? `اتحفظ المنفذ ${status.port} ✅`
    : (status.message || "تعذر الاتصال بالمنفذ ده");
});

refreshStatus();

document.getElementById("save-token").addEventListener("click", async () => {
  const token = tokenEl.value.trim();
  if (!token) {
    resultEl.textContent = "الصق كود الربط الأول (من قائمة الملف ← ربط الإضافة في البرنامج)";
    return;
  }
  const status = await sendMessage({ type: "mini-idm-set-token", token });
  tokenEl.value = "";
  if (!status) {
    resultEl.textContent = "تعذر حفظ كود الربط";
    return;
  }
  showStatus(status);
  resultEl.textContent = status.paired
    ? "اتربطت الإضافة بالبرنامج ✅"
    : "اتحفظ الكود، بس الربط لسه مش شغال — اتأكد إن الكود من نفس حساب ويندوز والبرنامج مفتوح";
});
