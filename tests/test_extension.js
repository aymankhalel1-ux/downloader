/* Extension routing + port-resolution harness with mocked chrome APIs.
 * Verifies the manifest permission surface (1.10: local host any port +
 * storage for the remembered port + all_frames so the button appears
 * inside embedded movie players), that the background worker finds
 * the right Mini IDM instance when two Windows accounts each run one
 * on a different port (8765-8779), that blob:/data: downloads are
 * left to the browser, that content.js inside a subframe injects
 * one button and sends the frame's own URL, and that the video
 * button is draggable (1.10): plain click downloads, drag past the
 * threshold moves without downloading, position persists in
 * chrome.storage.local, double-click resets, drag clamps on-screen.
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
check('manifest version is 1.11', manifest.version === '1.11');
check('content script runs in all frames (embedded players)',
  manifest.content_scripts[0].all_frames === true);
check('about:blank frames stay excluded (match_about_blank default)',
  manifest.content_scripts[0].match_about_blank !== true);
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
// Video-button click is delayed ~280ms so a double-click (reset
// position) can cancel it before it downloads twice.
const clickWait = () => new Promise((resolve) => setTimeout(resolve, 360));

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

  // ----- pairing token (1.11): saved once, sent with every call -----
  res = await env.sendMessage(
    { type: 'mini-idm-set-token', token: 'secret-pairing-code' });
  check('set-token stores the pairing code',
    env.storage.miniIdmToken === 'secret-pairing-code');
  env.calls.length = 0;
  await env.sendMessage({ type: 'mini-idm-add', url: 'https://example.invalid/b.zip' });
  const pairedCall = env.fetchCalls().find((c) => c[1].endsWith('/add'));
  check('paired calls carry X-MiniIDM-Token',
    Boolean(pairedCall) &&
    pairedCall[2].headers['X-MiniIDM-Token'] === 'secret-pairing-code');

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
    token: { value: '' },
    'save-token': {
      click: null,
      addEventListener: (e, fn) => { elements['save-token'].click = fn; },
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
            callback({ ok: true, port: 8766, username: 'Ayman khalil', paired: true });
          } else if (message.type === 'mini-idm-set-port') {
            callback({ ok: true, port: message.port, username: 'Ayman khalil', paired: true });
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

  // ----- blob:/data: downloads cannot be forwarded — leave to browser -----
  env = loadBackground({ instances: { 8765: 'papa' } });
  env.currentItem = {
    id: 10, url: 'blob:https://movies.example.invalid/9f2c',
    filename: 'movie.mp4', mime: 'video/mp4',
  };
  await env.created(env.currentItem);
  await tick();
  check('blob: download left to browser (no pause/cancel/forward)',
    env.calls.length === 0);
  env.currentItem = {
    id: 11, url: 'data:video/mp4;base64,AAAA',
    filename: 'movie.mp4', mime: 'video/mp4',
  };
  await env.created(env.currentItem);
  await tick();
  check('data: download left to browser (no pause/cancel/forward)',
    env.calls.length === 0);
  // ...but a real http video download still intercepts.
  env.calls.length = 0;
  env.currentItem = {
    id: 12, url: 'https://cdn.example.invalid/movie.mp4',
    filename: 'movie.mp4', mime: 'video/mp4',
  };
  await env.created(env.currentItem);
  await tick();
  check('http mp4 download still intercepted',
    env.calls.some((c) => c[0] === 'cancel' && c[1] === 12));

  // ---------- content.js harness (minimal DOM stub) ----------
  function makeElement(tag) {
    const el = {
      tagName: tag.toUpperCase(), style: {}, children: [], listeners: {},
      textContent: '', title: '', id: '', href: '', src: '', currentSrc: '',
      _rect: { width: 640, height: 360, top: 10, left: 10, right: 650, bottom: 370 },
      offsetWidth: 160, offsetHeight: 32,
      setPointerCapture: () => {},
      addEventListener: (type, fn) => {
        (el.listeners[type] = el.listeners[type] || []).push(fn);
      },
      dispatch: (type, event = {}) => {
        (el.listeners[type] || []).forEach((fn) =>
          fn({ stopPropagation() {}, preventDefault() {}, ...event }));
      },
      appendChild: (child) => { el.children.push(child); return child; },
      after: (node) => { el._after = node; },
      remove: () => { el._removed = true; },
      getBoundingClientRect: () => el._rect,
      getClientRects: () => [el._rect],
      querySelector: () => null,
      closest: () => null,
    };
    return el;
  }
  function loadContent({ url, referrer = '', videos = [], links = [], storage = {} }) {
    const messages = [];
    const body = makeElement('body');
    const created = [];
    let mutationCallback = null;
    const docListeners = {};
    const parsed = new URL(url === 'about:blank' ? 'https://blank.invalid/' : url);
    const documentStub = {
      body,
      referrer,
      documentElement: makeElement('html'),
      createElement: (tag) => {
        const el = makeElement(tag);
        created.push(el);
        return el;
      },
      getElementById: (id) =>
        body.children.find((c) => c.id === id && !c._removed) || null,
      querySelectorAll: (selector) => {
        if (selector === 'video') return videos;
        if (selector === 'a[href]') return links;
        return [];
      },
      addEventListener: (type, fn) => {
        (docListeners[type] = docListeners[type] || []).push(fn);
      },
    };
    const context = vm.createContext({
      document: documentStub,
      location: {
        href: url,
        hostname: url === 'about:blank' ? '' : parsed.hostname,
        pathname: parsed.pathname,
      },
      window: { innerWidth: 1000, innerHeight: 800 },
      chrome: {
        runtime: {
          lastError: null,
          sendMessage: (message, callback) => {
            messages.push(message);
            callback({ ok: true, message: 'ok' });
          },
        },
        storage: {
          local: {
            get: (key, callback) => callback({ [key]: storage[key] }),
            set: (obj) => Object.assign(storage, obj),
            remove: (key) => { delete storage[key]; },
          },
          onChanged: { addListener: () => {} },
        },
      },
      MutationObserver: class {
        constructor(cb) { mutationCallback = cb; }
        observe() {}
      },
      console, setTimeout, clearTimeout, Date,
    });
    vm.runInContext(
      fs.readFileSync(path.join(ROOT, 'extension', 'content.js'), 'utf8'),
      context);
    return {
      messages, body, created, storage,
      floatButtons: () => body.children.filter(
        (c) => c.tagName === 'BUTTON' && c.textContent.includes('Mini IDM')),
      toast: () => body.children.find((c) => c.id === 'mini-idm-toast'),
      mousemove: (x, y) => (docListeners.mousemove || []).forEach(
        (fn) => fn({ clientX: x, clientY: y })),
      rescan: async () => { mutationCallback(); await tick(); await tick(); },
    };
  }
  function makeVideo(src, rect) {
    const v = makeElement('video');
    v.currentSrc = src;
    if (rect) v._rect = rect;
    return v;
  }

  // Embedded movie player (cross-origin iframe, blob stream): hovering
  // the player area shows the button even though the overlay covers the
  // video element itself; clicking sends the FRAME url to the app.
  let frameVideo = makeVideo('blob:https://player.example.invalid/abc');
  let page = loadContent({
    url: 'https://player.example.invalid/embed/12345',
    referrer: 'https://movies.example.invalid/watch/7',
    videos: [frameVideo],
  });
  page.mousemove(300, 200); // pointer over player overlay, inside video rect
  check('subframe: button appears over embedded player on hover',
    page.floatButtons().length === 1 &&
    page.floatButtons()[0].style.display === 'block');
  page.floatButtons()[0].dispatch('click');
  await clickWait();
  check('subframe: click sends frame (embed) URL via mini-idm-open',
    page.messages.length === 1 &&
    page.messages[0].type === 'mini-idm-open' &&
    page.messages[0].url === 'https://player.example.invalid/embed/12345');
  await page.rescan();
  page.mousemove(300, 200);
  check('subframe: rescan does not duplicate the button',
    page.floatButtons().length === 1);

  // Embedded player with a direct http stream: send the stream URL.
  frameVideo = makeVideo('https://cdn.example.invalid/movie.mp4');
  page = loadContent({
    url: 'https://player.example.invalid/embed/999',
    videos: [frameVideo],
  });
  frameVideo.dispatch('mouseenter');
  page.floatButtons()[0].dispatch('click');
  await clickWait();
  check('subframe: direct http stream URL sent instead of embed URL',
    page.messages.length === 1 &&
    page.messages[0].url === 'https://cdn.example.invalid/movie.mp4');

  // Tiny ad/preview video in a frame: no button.
  frameVideo = makeVideo('blob:https://ads.example.invalid/x',
    { width: 100, height: 50, top: 0, left: 0, right: 100, bottom: 50 });
  page = loadContent({
    url: 'https://ads.example.invalid/banner',
    videos: [frameVideo],
  });
  page.mousemove(50, 25);
  frameVideo.dispatch('mouseenter');
  check('subframe: tiny video gets no visible button',
    page.floatButtons().every((b) => b.style.display !== 'block'));

  // about:blank frame with a referrer: fall back to the referring page.
  frameVideo = makeVideo('blob:https://movies.example.invalid/x');
  page = loadContent({
    url: 'about:blank',
    referrer: 'https://movies.example.invalid/watch/7',
    videos: [frameVideo],
  });
  frameVideo.dispatch('mouseenter');
  page.floatButtons()[0].dispatch('click');
  await clickWait();
  check('about:blank frame falls back to referrer URL',
    page.messages.length === 1 &&
    page.messages[0].url === 'https://movies.example.invalid/watch/7');

  // about:blank with no referrer: no message, Arabic toast instead.
  frameVideo = makeVideo('blob:https://movies.example.invalid/x');
  page = loadContent({ url: 'about:blank', videos: [frameVideo] });
  frameVideo.dispatch('mouseenter');
  page.floatButtons()[0].dispatch('click');
  await clickWait();
  check('about:blank without referrer sends nothing, shows toast',
    page.messages.length === 0 && Boolean(page.toast()));

  // Top frame YouTube behavior unchanged: page URL sent, one button.
  frameVideo = makeVideo('blob:https://www.youtube.com/xyz');
  page = loadContent({
    url: 'https://www.youtube.com/watch?v=EXAMPLE',
    videos: [frameVideo],
  });
  frameVideo.dispatch('mouseenter');
  page.floatButtons()[0].dispatch('click');
  await clickWait();
  check('top frame YouTube still sends the watch page URL',
    page.messages.length === 1 &&
    page.messages[0].url === 'https://www.youtube.com/watch?v=EXAMPLE' &&
    page.floatButtons().length === 1);

  // ---------- draggable video button (1.10) ----------
  const dragStorage = {};
  frameVideo = makeVideo('blob:https://www.youtube.com/drag');
  page = loadContent({
    url: 'https://www.youtube.com/watch?v=DRAG',
    videos: [frameVideo],
    storage: dragStorage,
  });
  frameVideo.dispatch('mouseenter');
  let btn = page.floatButtons()[0];
  check('drag: button starts at default spot with grab cursor',
    btn.style.left === '18px' && btn.style.top === '18px' &&
    btn.style.cssText.includes('cursor:grab'));

  // Movement under the threshold is still a plain click: downloads.
  btn.dispatch('pointerdown', { button: 0, clientX: 20, clientY: 20 });
  btn.dispatch('pointermove', { clientX: 23, clientY: 22 });
  btn.dispatch('pointerup', {});
  btn.dispatch('click');
  await clickWait();
  check('drag: sub-threshold movement still counts as click (downloads)',
    page.messages.length === 1 &&
    page.messages[0].type === 'mini-idm-open' &&
    !('miniIdmBtnPos' in dragStorage));

  // Drag past the threshold: moves, release does NOT download, saved.
  page.messages.length = 0;
  btn.dispatch('pointerdown', { button: 0, clientX: 20, clientY: 20 });
  btn.dispatch('pointermove', { clientX: 220, clientY: 170 });
  btn.dispatch('pointerup', {});
  btn.dispatch('click'); // the release click must be suppressed
  await clickWait();
  check('drag: drag moves button without downloading',
    btn.style.left === '218px' && btn.style.top === '168px' &&
    page.messages.length === 0);
  check('drag: new position saved as window fractions',
    Math.abs(dragStorage.miniIdmBtnPos.x - 0.218) < 0.001 &&
    Math.abs(dragStorage.miniIdmBtnPos.y - 0.21) < 0.001);

  // Next page load with the same storage: button appears at saved spot.
  frameVideo = makeVideo('blob:https://www.youtube.com/drag2');
  page = loadContent({
    url: 'https://www.youtube.com/watch?v=DRAG2',
    videos: [frameVideo],
    storage: dragStorage,
  });
  frameVideo.dispatch('mouseenter');
  btn = page.floatButtons()[0];
  check('drag: saved position restored on next page',
    btn.style.left === '218px' && btn.style.top === '168px');

  // Dragging far past the edge clamps inside the window.
  btn.dispatch('pointerdown', { button: 0, clientX: 220, clientY: 170 });
  btn.dispatch('pointermove', { clientX: 5000, clientY: 5000 });
  btn.dispatch('pointerup', {});
  check('drag: position clamped inside window bounds',
    btn.style.left === '840px' && btn.style.top === '768px');

  // Double-click: back to default, saved position cleared, no download.
  page.messages.length = 0;
  btn.dispatch('click');
  btn.dispatch('click');
  btn.dispatch('dblclick');
  await clickWait();
  check('drag: double-click resets to default and clears saved position',
    btn.style.left === '18px' && btn.style.top === '18px' &&
    !('miniIdmBtnPos' in dragStorage));
  check('drag: double-click does not download',
    page.messages.length === 0);

  // After reset, a plain click downloads again.
  btn.dispatch('click');
  await clickWait();
  check('drag: plain click downloads again after reset',
    page.messages.length === 1 &&
    page.messages[0].url === 'https://www.youtube.com/watch?v=DRAG2');

  console.log(`\n${passed}/${total} PASS`);
  process.exit(passed === total ? 0 : 1);
})();
