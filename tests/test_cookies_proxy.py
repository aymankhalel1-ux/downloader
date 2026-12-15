"""Browser-cookie options, proxy validation, and a real local proxy hop.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_cookies_proxy.py
"""

import http.server
import sys
import threading

from support import Checker, load_downloader, make_app, read_state

dl = load_downloader()
check = Checker()
root, app = make_app(dl, worker=False, listener=False, tray=False)
try:
    # --- option construction ---
    app._cookies_browser = "brave"
    app._proxy = "socks5://127.0.0.1:1080"
    opts = app._ydl_network_opts()
    check.check("yt-dlp opts include cookies browser",
                opts.get("cookiesfrombrowser") == ("brave",))
    check.check("yt-dlp opts include proxy",
                opts.get("proxy") == "socks5://127.0.0.1:1080")
    check.check("requests proxies include http/https",
                app._proxies() == {"http": app._proxy, "https": app._proxy})
    app._cookies_browser = ""
    app._proxy = ""
    check.check("empty cookies/proxy produce no network opts",
                app._ydl_network_opts() == {} and app._proxies() is None)

    # --- cookie failure falls back once, without cookies ---
    seen_opts = []

    class FlakyYoutubeDL:
        def __init__(self, opts):
            self.opts = opts
            seen_opts.append(dict(opts))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def extract_info(self, url, download=False):
            if "cookiesfrombrowser" in self.opts:
                raise RuntimeError("cookie database is locked")
            return {"formats": [{"format_id": "test"}]}

        def download(self, urls):
            if "cookiesfrombrowser" in self.opts:
                raise RuntimeError("cookie database is locked")
            return 0

    dl.yt_dlp.YoutubeDL = FlakyYoutubeDL
    app._cookies_browser = "chrome"
    info = app._extract_info("https://example.invalid/watch", {"quiet": True})
    check.check("extract falls back without cookies",
                bool(info and info.get("formats"))
                and len(seen_opts) == 2
                and "cookiesfrombrowser" in seen_opts[0]
                and "cookiesfrombrowser" not in seen_opts[1])

    seen_opts.clear()
    app._ydl_download({"cookiesfrombrowser": ("chrome",)}, "https://example.invalid/watch")
    check.check("download falls back without cookies",
                len(seen_opts) == 2
                and "cookiesfrombrowser" not in seen_opts[1])

    # Pause must never be swallowed by the cookie fallback.
    class PausingYoutubeDL(FlakyYoutubeDL):
        def download(self, urls):
            raise dl._Paused()

    dl.yt_dlp.YoutubeDL = PausingYoutubeDL
    try:
        app._ydl_download({"cookiesfrombrowser": ("chrome",)},
                          "https://example.invalid/watch")
        paused = False
    except dl._Paused:
        paused = True
    check.check("pause propagates instead of cookie fallback", paused)

    # --- proxy field validation + persistence ---
    warnings = []
    dl.messagebox.showwarning = lambda *args, **kwargs: warnings.append(args)
    app._proxy = ""
    app.proxy_entry.delete(0, "end")
    app.proxy_entry.insert(0, "not a proxy")
    app._apply_proxy()
    check.check("invalid proxy rejected and field reverted",
                app._proxy == "" and app.proxy_entry.get() == "" and warnings)

    app.proxy_entry.delete(0, "end")
    app.proxy_entry.insert(0, "http://127.0.0.1:18080")
    app._apply_proxy()
    check.check("valid proxy applied and persisted",
                app._proxy == "http://127.0.0.1:18080"
                and read_state().get("proxy") == "http://127.0.0.1:18080")

    # --- real HTTP through a local forward proxy ---
    payload = b"x" * 2048

    class OriginHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_HEAD(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()

    origin = http.server.ThreadingHTTPServer(("127.0.0.1", 0), OriginHandler)
    origin_port = origin.server_address[1]
    proxy_hits = []

    class ProxyHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_HEAD(self):
            proxy_hits.append(self.path)
            # requests sends the absolute URI to an HTTP proxy.
            path = self.path
            if path.startswith("http://"):
                path = "/" + path.split("/", 3)[3] if path.count("/") >= 3 else "/"
            import http.client

            conn = http.client.HTTPConnection("127.0.0.1", origin_port, timeout=5)
            conn.request("HEAD", path)
            response = conn.getresponse()
            response.read()
            self.send_response(response.status)
            for key, value in response.getheaders():
                if key.lower() not in ("transfer-encoding", "connection"):
                    self.send_header(key, value)
            self.end_headers()
            conn.close()

    proxy = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ProxyHandler)
    proxy_port = proxy.server_address[1]
    for server in (origin, proxy):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        app._cookies_browser = ""
        app._proxy = f"http://127.0.0.1:{proxy_port}"
        info = app._head_info(f"http://127.0.0.1:{origin_port}/file.zip")
        check.check("HEAD request really travelled through local proxy",
                    bool(proxy_hits))
        check.check("proxied HEAD metadata parsed",
                    bool(info)
                    and info["total_size"] == len(payload)
                    and info["accept_ranges"] is True
                    and info["content_type"] == "application/zip")
    finally:
        origin.shutdown()
        proxy.shutdown()
finally:
    root.destroy()

sys.exit(check.finish())
