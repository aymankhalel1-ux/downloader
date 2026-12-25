"""Local-listener authentication and routing matrix.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_listener_auth.py
"""

import json
import sys
import threading
import time
import urllib.error
import urllib.request

from support import Checker, load_downloader, make_app

dl = load_downloader()
check = Checker()
HDR = {"X-MiniIDM-Client": "extension"}
WRONG = {"X-MiniIDM-Client": "nope"}
WEB = {"Origin": "https://example.invalid"}
EXT = {"Origin": "chrome-extension://abcdefghijklmnop"}


def call(method, path, headers=None, body=None):
    request = urllib.request.Request(
        "http://127.0.0.1:8765" + path,
        data=body,
        headers=headers or {},
        method=method,
    )
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read().decode("utf-8"))


def run_tests(root):
    HDR["X-MiniIDM-Token"] = app._pairing_token
    check.check("GET /ping without header -> 403", call("GET", "/ping")[0] == 403)
    check.check("GET /ping wrong header -> 403", call("GET", "/ping", WRONG)[0] == 403)
    status, data = call("GET", "/ping", HDR)
    check.check(
        "GET /ping with header -> 200",
        status == 200 and data.get("ok") and data.get("app") == "Mini IDM",
    )
    check.check(
        "GET /ping with pairing token identifies instance",
        data.get("username") == dl._current_username()
        and data.get("port") == 8765 and data.get("paired") is True,
    )
    status, data = call("GET", "/ping",
                        {"X-MiniIDM-Client": "extension"})
    check.check(
        "GET /ping without token -> discovery only, no username",
        status == 200 and data.get("paired") is False
        and not data.get("username"),
    )
    status, data = call(
        "POST", "/add",
        {"X-MiniIDM-Client": "extension",
         "Content-Type": "application/json"},
        json.dumps({"url": "https://example.invalid/a.zip"}).encode())
    check.check(
        "POST /add without pairing token -> 403 pairing_required",
        status == 403 and data.get("pairing_required") is True,
    )
    status, data = call(
        "POST", "/add",
        {**HDR, "X-MiniIDM-Token": "wrong-token",
         "Content-Type": "application/json"},
        json.dumps({"url": "https://example.invalid/a.zip"}).encode())
    check.check(
        "POST /add wrong pairing token -> 403 pairing_required",
        status == 403 and data.get("pairing_required") is True,
    )
    check.check(
        "GET /ping foreign Host -> 403 (DNS rebinding)",
        call("GET", "/ping", {**HDR, "Host": "evil.example"})[0] == 403,
    )
    check.check(
        "GET /ping Host with wrong port -> 403",
        call("GET", "/ping", {**HDR, "Host": "127.0.0.1:9999"})[0] == 403,
    )
    for private_url in ("http://127.0.0.1:9/x.zip",
                        "http://192.168.1.5/x.zip",
                        "http://10.0.0.7/x.zip",
                        "http://[::1]/x.zip",
                        "http://localhost/x.zip"):
        status, data = call(
            "POST", "/add", {**HDR, "Content-Type": "application/json"},
            json.dumps({"url": private_url}).encode())
        check.check(
            f"POST /add private URL {private_url} -> rejected",
            status == 200 and not data.get("ok"),
        )
    limiter = dl._PathRateLimiter()
    allowed = [limiter.allow("/add", now=1000.0 + i * 0.01)
               for i in range(70)]
    check.check(
        "rate limiter allows normal burst then blocks",
        all(allowed[:60]) and not any(allowed[60:]),
    )
    check.check(
        "rate limiter window resets",
        limiter.allow("/add", now=1000.0 + 61),
    )
    check.check(
        "GET /ping header + web origin -> 403",
        call("GET", "/ping", {**HDR, **WEB})[0] == 403,
    )
    check.check(
        "GET /ping header + extension origin -> 200",
        call("GET", "/ping", {**HDR, **EXT})[0] == 200,
    )
    check.check("POST /ping with header -> 200", call("POST", "/ping", HDR, b"")[0] == 200)
    check.check("POST /ping without header -> 403", call("POST", "/ping", None, b"")[0] == 403)

    for endpoint in ("/add", "/open", "/show"):
        check.check(
            f"GET {endpoint} with header -> 405",
            call("GET", endpoint + "?url=https://example.invalid/a.zip", HDR)[0] == 405,
        )
        check.check(
            f"GET {endpoint} without header -> 403",
            call("GET", endpoint + "?url=https://example.invalid/a.zip")[0] == 403,
        )
        check.check(
            f"POST {endpoint} without header -> 403",
            call("POST", endpoint, None, b"{}")[0] == 403,
        )
        check.check(
            f"POST {endpoint} wrong header -> 403",
            call("POST", endpoint, WRONG, b"{}")[0] == 403,
        )
        check.check(
            f"POST {endpoint} header + web origin -> 403",
            call("POST", endpoint, {**HDR, **WEB}, b"{}")[0] == 403,
        )

    body = json.dumps({"url": "https://8.8.8.8/test-file.zip"}).encode()
    status, data = call(
        "POST", "/add", {**HDR, "Content-Type": "application/json"}, body
    )
    check.check("POST /add direct file -> ok", status == 200 and data.get("ok"))
    status, data = call(
        "POST", "/add", {**HDR, "Content-Type": "application/json"}, body
    )
    check.check("POST /add duplicate -> rejected", status == 200 and not data.get("ok"))

    # A direct-file URL avoids any media-site quality fetch in this test.
    body = json.dumps({"url": "https://8.8.8.8/movie.mp4"}).encode()
    status, data = call(
        "POST", "/open", {**HDR, "Content-Type": "application/json"}, body
    )
    check.check("POST /open -> ok", status == 200 and data.get("ok"))

    status, data = call("POST", "/add?url=https://8.8.8.8/other.zip", HDR, b"")
    check.check("POST /add query fallback -> ok", status == 200 and data.get("ok"))

    status, data = call("POST", "/show", HDR, b"")
    check.check("POST /show with header -> ok", status == 200 and data.get("ok"))

    status, data = call(
        "POST",
        "/add",
        {**HDR, "Content-Type": "application/json"},
        json.dumps({"url": "not-a-url"}).encode(),
    )
    check.check("POST /add bad URL -> rejected", status == 200 and not data.get("ok"))
    check.check("GET unknown path with header -> 404", call("GET", "/unknown", HDR)[0] == 404)
    check.check(
        "POST unknown path with header -> 404",
        call("POST", "/unknown", HDR, b"")[0] == 404,
    )
    check.check("_already_running() uses header + POST flow", dl._already_running() is True)
    root.after(0, root.destroy)


root, app = make_app(dl, worker=False, listener=True, tray=False)


def starter():
    for _ in range(50):
        try:
            if call("GET", "/ping", HDR)[0] == 200:
                break
        except Exception:
            pass
        time.sleep(0.1)
    run_tests(root)


threading.Thread(target=starter, daemon=True).start()
root.mainloop()
sys.exit(check.finish())
