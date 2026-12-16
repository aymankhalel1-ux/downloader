/* Extension routing + port-resolution harness with mocked chrome APIs.
 * Verifies the manifest permission surface (1.8: local host any port +
 * storage for the remembered port) and that the background worker finds
 * the right Mini IDM instance when two Windows accounts each run one
 * on a different port (8765-8779).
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
check('manifest version is 1.8', manifest.version === '1.8');
check('host_permissions local app only, any fallback port',
  JSON.stringify(manifest.host_permissions) ===
    JSON.stringify(['http://127.0.0.1/*']));
check('content script still matches http/https sites',
  JSON.stringify([...manifest.content_scripts[0].matches].sort()) ===
    JSON.stringify(['http://*/*', 'https://*/*']));
check('API permissions: downloads/tabs/activeTab + storage for port',
  JSON.stringify([...manifest.permissions].sort()) ===
    JSON.stringify(['activeTab', 'downloads', 'storage', 'tabs']));

// ---------- background harness (fresh context per scenario) ----------
// instances: {port: username} for app instances that answer /ping.
// storedPort: value pre-seeded in chrome.storage.local (or null).
function loadBackground({ instances = {}, storedPort = null } = {}) {
  const calls = [];
  const storage = {};
  if (storedPort !== null) storage.miniIdmPort = storedPort;
  let messageListener = null;
  let createdListener = null;
  let changedListener = null;
  const env = {
    calls,
    storage,
    itemState: 'complete',
    currentItem: null,
    sendMessage: (message) =>
      new Promise((resolve) => messageListener(message, {}, resolve)),
    created: (item) => createdListener(item),
    changed: (delta) => changedListener(delta),
    fetchCalls: () => calls.filter((c) => c[0] === 'fetch'),
  };
  const chromeBg = {
    runtime: { onMessage: { addListener: (fn) => { messageListener = fn; } } },
    storage: {
      local: {
        get: async (key) => ({ [key]: storage[key] }),
        set: async (obj) => { Object.assign(storage, obj); },
      },
    },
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
        return [{ ...env.currentItem, state: env.itemState }];
      },
    },
  };
  async function fetchMock(url, opts = {}) {
    calls.push(['fetch', url, opts]);
    const port = Number(new URL(url).port);
    if (!(port in instances)) throw new Error('connection refused');
    if (url.endsWith('/ping')) {
      return { json: async () => ({
        ok: true, app: 'Mini IDM', username: instances[port], port }) };
    }
    return { json: async () => ({ ok: true, message: 'ok' }) };
  }
  const context = vm.createContext({
    chrome: chromeBg, fetch: fetchMock, console, AbortSignal, setTimeout, URL,
  });
  vm.runInContext(
    fs.readFileSync(path.join(ROOT, 'extension', 'background.js'), 'utf8'),
    context);
  return env;
}

const hasHeader = (opts) =>
  Boolean(opts && opts.headers && opts.headers['X-MiniIDM-Client'] === 'extension');
const tick = () => new Promise((resolve) => setTimeout(resolve, 40));

(async () => {
  // ----- basic routing on the default port -----
  let env = loadBackground({ instances: { 8765: 'papa' } });
  let res = await env.sendMessage({ type: 'mini-idm-ping' });
  check('background ping ok + sends client header',
    res.ok === true && env.fetchCalls().some((c) => hasHeader(c[2])));
  check('scan found 8765 and stored it', env.storage.miniIdmPort === 8765);

  env.calls.length = 0;
  await env.sendMessage({ type: 'mini-idm-add', url: 'https://example.invalid/a.zip' });
  const addCall = env.fetchCalls().find((c) => c[1].endsWith('/add'));
  check('background add is POST + header + JSON body',
    Boolean(addCall) &&
    addCall[1] === 'http://127.0.0.1:8765/add' &&
    addCall[2].method === 'POST' &&
    hasHeader(addCall[2]) &&
    JSON.parse(addCall[2].body).url === 'https://example.invalid/a.zip');

  env.calls.length = 0;
  await env.sendMessage({ type: 'mini-idm-open', url: 'https://example.invalid/watch' });
  const openCall = env.fetchCalls().find((c) => c[1].endsWith('/open'));
  check('background open is POST + header + JSON body',
    Boolean(openCall) &&
    openCall[2].method === 'POST' &&
    hasHeader(openCall[2]) &&
    JSON.parse(openCall[2].body).url === 'https://example.invalid/watch');

  // Microsoft Store web installer interception (default port).
  env.calls.length = 0;
  env.currentItem = {
    id: 1,
    url: 'https://get.microsoft.com/installer/download/EXAMPLE',
    filename: '',
    mime: '',
  };
  await env.created(env.currentItem);
  await tick();
  const pingCall = env.fetchCalls().find((c) => c[1].endsWith('/ping'));
  const fwdCall = env.fetchCalls().find((c) => c[1].endsWith('/open'));
  check('store installer intercepted and browser download cancelled',
    env.calls.some((c) => c[0] === 'cancel' && c[1] === 1) && Boolean(fwdCall));
  check('interception ping/open carry the client header',
    Boolean(pingCall && fwdCall) && hasHeader(pingCall[2]) &&
    fwdCall[2].method === 'POST' && hasHeader(fwdCall[2]));

  // Brave Save-As dialog can block the first cancel; onChanged retries the
  // cancel without forwarding the URL a second time.
  env.itemState = 'in_progress';
  env.calls.length = 0;
  env.currentItem = {
    id: 2,
    url: 'https://get.microsoft.com/installer/download/EXAMPLE2',
    filename: '',
    mime: '',
  };
  await env.created(env.currentItem);
  await tick();
  const opensBeforeRetry =
    env.fetchCalls().filter((c) => c[1].endsWith('/open')).length;
  env.itemState = 'complete';
  await env.changed({ id: 2, filename: { current: 'Example Installer.exe' } });
  await tick();
  check('cancel retried after Save-As dialog',
    env.calls.filter((c) => c[0] === 'cancel' && c[1] === 2).length === 2);
  check('retry does not forward URL twice',
    opensBeforeRetry === 1 &&
    env.fetchCalls().filter((c) => c[1].endsWith('/open')).length === 1);

  // Ordinary web pages are not downloads.
  env.calls.length = 0;
  env.currentItem = { id: 4, url: 'https://example.invalid/page', filename: '', mime: 'text/html' };
  await env.created(env.currentItem);
  await tick();
  check('HTML page ignored', env.calls.length === 0);

  // ----- app closed: browser download resumes untouched -----
  env = loadBackground({ instances: {} });
  env.itemState = 'in_progress';
  env.currentItem = {
    id: 3,
    url: 'https://example.invalid/file.zip',
    filename: 'file.zip',
    mime: 'application/zip',
  };
  await env.created(env.currentItem);
  await tick();
  check('app down resumes browser download',
    env.calls.some((c) => c[0] === 'resume') &&
    !env.calls.some((c) => c[0] === 'cancel'));
  res = await env.sendMessage({ type: 'mini-idm-status' });
  check('status reports not connected when app is down',
    res.ok === false && res.port === null);

  // ----- two accounts: stored port wins -----
  env = loadBackground({
    instances: { 8765: 'papa', 8766: 'Ayman khalil' },
    storedPort: 8766,
  });
  res = await env.sendMessage({ type: 'mini-idm-status' });
  check('stored port preferred over first found (own account)',
    res.ok === true && res.port === 8766 && res.username === 'Ayman khalil');
  check('stored port pinged directly, no full scan needed',
    env.fetchCalls().every((c) => c[1].includes(':8766/')));
  env.calls.length = 0;
  await env.sendMessage({ type: 'mini-idm-open', url: 'https://example.invalid/v' });
  check('open goes to own account port, not the other account',
    env.fetchCalls().some((c) => c[1] === 'http://127.0.0.1:8766/open') &&
    !env.fetchCalls().some((c) => c[1].includes(':8765/')));

  // ----- two accounts, nothing stored: scan finds first, stores it -----
  env = loadBackground({ instances: { 8765: 'papa', 8766: 'Ayman khalil' } });
  res = await env.sendMessage({ type: 'mini-idm-status' });
  check('scan with multiple instances picks first and stores it',
    res.ok === true && res.port === 8765 && env.storage.miniIdmPort === 8765);

  // ----- manual correction from popup -----
  res = await env.sendMessage({ type: 'mini-idm-set-port', port: 8766 });
  check('manual set-port switches to own account and stores it',
    res.ok === true && res.port === 8766 &&
    res.username === 'Ayman khalil' && env.storage.miniIdmPort === 8766);
  env.calls.length = 0;
  await env.sendMessage({ type: 'mini-idm-open', url: 'https://example.invalid/v2' });
  check('after correction, open uses corrected port',
    env.fetchCalls().some((c) => c[1] === 'http://127.0.0.1:8766/open'));
  res = await env.sendMessage({ type: 'mini-idm-set-port', port: 9999 });
  check('manual set-port rejects out-of-range port', res.ok === false);

  // ----- stale stored port: rescan finds the moved instance -----
  env = loadBackground({ instances: { 8767: 'Ayman khalil' }, storedPort: 8765 });
  res = await env.sendMessage({ type: 'mini-idm-status' });
  check('stale stored port rescans and finds fallback instance',
    res.ok === true && res.port === 8767 && env.storage.miniIdmPort === 8767);

  // ---------- popup.js ----------
  const popupMessages = [];
  const elements = {
    status: { textContent: '', style: {} },
    result: { textContent: '', style: {} },
    port: { value: '' },
    dl: { click: null, addEventListener: (e, fn) => { elements.dl.click = fn; } },
    'save-port': {
      click: null,
      addEventListener: (e, fn) => { elements['save-port'].click = fn; },
    },
  };
  const popupContext = vm.createContext({
    document: { getElementById: (id) => elements[id] },
    chrome: {
      runtime: {
        lastError: null,
        sendMessage: (message, callback) => {
          popupMessages.push(message);
          if (message.type === 'mini-idm-status') {
            callback({ ok: true, port: 8766, username: 'Ayman khalil' });
          } else if (message.type === 'mini-idm-set-port') {
            callback({ ok: true, port: message.port, username: 'Ayman khalil' });
          } else {
            callback({ ok: true, message: 'ok' });
          }
        },
      },
      tabs: { query: async () => [{ url: 'https://example.invalid/watch' }] },
    },
    console,
  });
  vm.runInContext(
    fs.readFileSync(path.join(ROOT, 'extension', 'popup.js'), 'utf8'), popupContext);
  await tick();
  check('popup shows connected port + Windows account',
    elements.status.textContent.includes('8766') &&
    elements.status.textContent.includes('Ayman khalil') &&
    Number(elements.port.value) === 8766);
  popupMessages.length = 0;
  await elements.dl.click();
  check('popup current-page sends mini-idm-open with tab URL',
    popupMessages.length === 1 &&
    popupMessages[0].type === 'mini-idm-open' &&
    popupMessages[0].url === 'https://example.invalid/watch');
  elements.port.value = '8767';
  popupMessages.length = 0;
  await elements['save-port'].click();
  check('popup save-port sends manual port to background',
    popupMessages.length === 1 &&
    popupMessages[0].type === 'mini-idm-set-port' &&
    popupMessages[0].port === 8767);

  console.log(`\n${passed}/${total} PASS`);
  process.exit(passed === total ? 0 : 1);
})();
