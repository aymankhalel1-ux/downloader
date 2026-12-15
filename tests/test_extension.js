/* Extension routing harness with mocked chrome APIs and fetch.
 * Also verifies the manifest permission surface, including the 1.7
 * host-permission trim to the local app origin only.
 * Run: node tests/test_extension.js
 */
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const ROOT = path.resolve(__dirname, '..');
let passed = 0;
let total = 0;
function check(name, condition) {
  total += 1;
  if (condition) passed += 1;
  console.log((condition ? 'PASS ' : 'FAIL ') + name);
}

// ---------- manifest / permission surface ----------
const manifest = JSON.parse(
  fs.readFileSync(path.join(ROOT, 'extension', 'manifest.json'), 'utf8'));
check('manifest version is 1.7', manifest.version === '1.7');
check('host_permissions trimmed to local app only',
  JSON.stringify(manifest.host_permissions) ===
    JSON.stringify(['http://127.0.0.1:8765/*']));
check('content script still matches http/https sites',
  JSON.stringify([...manifest.content_scripts[0].matches].sort()) ===
    JSON.stringify(['http://*/*', 'https://*/*']));
check('API permissions unchanged',
  JSON.stringify([...manifest.permissions].sort()) ===
    JSON.stringify(['activeTab', 'downloads', 'tabs']));

// ---------- background.js ----------
const calls = [];
let appUp = true;
let messageListener = null;
let createdListener = null;
let changedListener = null;
let currentItem = null;
let itemState = 'complete';
const chromeBg = {
  runtime: { onMessage: { addListener: (fn) => { messageListener = fn; } } },
  downloads: {
    onCreated: { addListener: (fn) => { createdListener = fn; } },
    onChanged: { addListener: (fn) => { changedListener = fn; } },
    onDeterminingFilename: { addListener: () => {} },
    pause: async (id) => calls.push(['pause', id]),
    resume: async (id) => calls.push(['resume', id]),
    cancel: async (id) => calls.push(['cancel', id]),
    erase: async (opts) => calls.push(['erase', opts.id]),
    search: async (query) => {
      calls.push(['search', query.id]);
      return [{ ...currentItem, state: itemState }];
    },
  },
};
async function fetchMock(url, opts = {}) {
  calls.push(['fetch', url, opts]);
  if (url.endsWith('/ping')) return { json: async () => ({ ok: appUp }) };
  return { json: async () => ({ ok: true, message: 'ok' }) };
}
const bgContext = vm.createContext({
  chrome: chromeBg, fetch: fetchMock, console, AbortSignal, setTimeout, URL,
});
vm.runInContext(
  fs.readFileSync(path.join(ROOT, 'extension', 'background.js'), 'utf8'), bgContext);

function sendMessage(message) {
  return new Promise((resolve) => messageListener(message, {}, resolve));
}
const hasHeader = (opts) =>
  Boolean(opts && opts.headers && opts.headers['X-MiniIDM-Client'] === 'extension');
const fetchCalls = () => calls.filter((c) => c[0] === 'fetch');
const tick = () => new Promise((resolve) => setTimeout(resolve, 40));

(async () => {
  calls.length = 0;
  await sendMessage({ type: 'mini-idm-ping' });
  check('background ping sends client header',
    fetchCalls().length === 1 && hasHeader(fetchCalls()[0][2]));

  calls.length = 0;
  await sendMessage({ type: 'mini-idm-add', url: 'https://example.invalid/a.zip' });
  check('background add is POST + header + JSON body',
    fetchCalls().length === 1 &&
    fetchCalls()[0][1].endsWith('/add') &&
    fetchCalls()[0][2].method === 'POST' &&
    hasHeader(fetchCalls()[0][2]) &&
    JSON.parse(fetchCalls()[0][2].body).url === 'https://example.invalid/a.zip');

  calls.length = 0;
  await sendMessage({ type: 'mini-idm-open', url: 'https://example.invalid/watch' });
  check('background open is POST + header + JSON body',
    fetchCalls().length === 1 &&
    fetchCalls()[0][1].endsWith('/open') &&
    fetchCalls()[0][2].method === 'POST' &&
    hasHeader(fetchCalls()[0][2]) &&
    JSON.parse(fetchCalls()[0][2].body).url === 'https://example.invalid/watch');

  // Microsoft Store web installer: no file extension in the URL.
  itemState = 'complete';
  calls.length = 0;
  currentItem = {
    id: 1,
    url: 'https://get.microsoft.com/installer/download/EXAMPLE',
    filename: '',
    mime: '',
  };
  await createdListener(currentItem);
  await tick();
  const pingCall = fetchCalls().find((c) => c[1].endsWith('/ping'));
  const openCall = fetchCalls().find((c) => c[1].endsWith('/open'));
  check('store installer intercepted and browser download cancelled',
    calls.some((c) => c[0] === 'cancel' && c[1] === 1) && Boolean(openCall));
  check('interception ping/open carry the client header',
    Boolean(pingCall && openCall) && hasHeader(pingCall[2]) &&
    openCall[2].method === 'POST' && hasHeader(openCall[2]));

  // Brave Save-As dialog can block the first cancel; onChanged retries the
  // cancel without forwarding the URL a second time.
  itemState = 'in_progress';
  calls.length = 0;
  currentItem = {
    id: 2,
    url: 'https://get.microsoft.com/installer/download/EXAMPLE2',
    filename: '',
    mime: '',
  };
  await createdListener(currentItem);
  await tick();
  const opensBeforeRetry = fetchCalls().filter((c) => c[1].endsWith('/open')).length;
  itemState = 'complete';
  await changedListener({ id: 2, filename: { current: 'Example Installer.exe' } });
  await tick();
  check('cancel retried after Save-As dialog',
    calls.filter((c) => c[0] === 'cancel' && c[1] === 2).length === 2);
  check('retry does not forward URL twice',
    opensBeforeRetry === 1 &&
    fetchCalls().filter((c) => c[1].endsWith('/open')).length === 1);

  // App closed: the browser download must resume untouched.
  appUp = false;
  itemState = 'in_progress';
  calls.length = 0;
  currentItem = {
    id: 3,
    url: 'https://example.invalid/file.zip',
    filename: 'file.zip',
    mime: 'application/zip',
  };
  await createdListener(currentItem);
  await tick();
  check('app down resumes browser download',
    calls.some((c) => c[0] === 'resume') && !calls.some((c) => c[0] === 'cancel'));
  appUp = true;

  // Ordinary web pages are not downloads.
  calls.length = 0;
  currentItem = { id: 4, url: 'https://example.invalid/page', filename: '', mime: 'text/html' };
  await createdListener(currentItem);
  await tick();
  check('HTML page ignored', calls.length === 0);

  // ---------- popup.js ----------
  const popupCalls = [];
  const elements = {
    status: { textContent: '', style: {} },
    result: { textContent: '', style: {} },
    dl: {
      click: null,
      addEventListener: (event, fn) => { elements.dl.click = fn; },
    },
  };
  const popupContext = vm.createContext({
    document: { getElementById: (id) => elements[id] },
    chrome: { tabs: { query: async () => [{ url: 'https://example.invalid/watch' }] } },
    fetch: async (url, opts = {}) => {
      popupCalls.push({ url, opts });
      return { json: async () => ({ ok: true, message: 'ok' }) };
    },
    console,
  });
  vm.runInContext(
    fs.readFileSync(path.join(ROOT, 'extension', 'popup.js'), 'utf8'), popupContext);
  await tick();
  check('popup ping sends client header',
    popupCalls.length >= 1 && hasHeader(popupCalls[0].opts));
  popupCalls.length = 0;
  await elements.dl.click();
  check('popup current-page open is POST + header + JSON body',
    popupCalls.length === 1 &&
    popupCalls[0].url.endsWith('/open') &&
    popupCalls[0].opts.method === 'POST' &&
    hasHeader(popupCalls[0].opts) &&
    JSON.parse(popupCalls[0].opts.body).url === 'https://example.invalid/watch');

  console.log(`\n${passed}/${total} PASS`);
  process.exit(passed === total ? 0 : 1);
})();
