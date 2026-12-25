"""Two Windows accounts on one PC: per-account listener ports.

Covers port fallback when 8765 is busy (another account's instance),
/ping identity (username + port), and the single-instance decision:
only a same-username instance counts as "mine".

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_two_accounts.py
Close Mini IDM first so ports 8765-8779 are free.
"""

import json
import socket
import sys
import threading
import time
import urllib.request

from support import Checker, load_downloader, make_app

dl = load_downloader()
check = Checker()
HDR = {"X-MiniIDM-Client": "extension"}
# كود الربط بيتولد مع إنشاء البرنامج وبيتقرأ وقت الـ ping الفعلي
ME = dl._current_username()

# ---------- _already_running decision (mocked ping/show) ----------
shown = []


def fake_ping_factory(instances):
    def ping(port):
        return instances.get(port)
    return ping


def fake_show(port):
    shown.append(port)


def instance(username, port):
    return {"ok": True, "app": "Mini IDM", "username": username, "port": port}


shown.clear()
check.check(
    "no instance anywhere -> start normally",
    dl._already_running("Ayman khalil", fake_ping_factory({}), fake_show)
    is False and not shown,
)
shown.clear()
check.check(
    "same-user instance on 8765 -> show it and exit",
    dl._already_running(
        "Ayman khalil",
        fake_ping_factory({8765: instance("Ayman khalil", 8765)}),
        fake_show,
    ) is True and shown == [8765],
)
shown.clear()
check.check(
    "same-user instance on fallback port -> show that port",
    dl._already_running(
        "Ayman khalil",
        fake_ping_factory({8767: instance("Ayman khalil", 8767)}),
        fake_show,
    ) is True and shown == [8767],
)
shown.clear()
check.check(
    "other account's instance only -> start normally (the bug)",
    dl._already_running(
        "Ayman khalil",
        fake_ping_factory({8765: instance("papa", 8765)}),
        fake_show,
    ) is False and not shown,
)
shown.clear()
check.check(
    "other account on 8765 + mine on 8766 -> show mine",
    dl._already_running(
        "Ayman khalil",
        fake_ping_factory({
            8765: instance("papa", 8765),
            8766: instance("Ayman khalil", 8766),
        }),
        fake_show,
    ) is True and shown == [8766],
)
shown.clear()
check.check(
    "username match is case-insensitive (Windows)",
    dl._already_running(
        "ayman khalil",
        fake_ping_factory({8765: instance("Ayman Khalil", 8765)}),
        fake_show,
    ) is True and shown == [8765],
)
shown.clear()
check.check(
    "legacy instance without username -> not proven mine, start normally",
    dl._already_running(
        "Ayman khalil",
        fake_ping_factory({8765: {"ok": True, "app": "Mini IDM"}}),
        fake_show,
    ) is False and not shown,
)

# ---------- port fallback + ping identity (real app) ----------
# Occupy 8765 and 8766 the way other accounts' instances would.
blockers = []
for port in (8765, 8766):
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", port))
    sock.listen(1)
    blockers.append(sock)


def ping(port):
    headers = dict(HDR)
    token = dl._load_pairing_token()
    if token:
        headers["X-MiniIDM-Token"] = token
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/ping", headers=headers)
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def run_app_tests(root, app):
    for _ in range(50):
        if app._listener_port:
            break
        time.sleep(0.1)
    check.check(
        "8765+8766 busy -> app binds fallback 8767",
        app._listener_port == 8767 and app._extension_listener_on,
    )
    status, data = ping(8767)
    check.check(
        "/ping identifies instance (app + username + port)",
        status == 200 and data.get("ok") and data.get("app") == "Mini IDM"
        and data.get("username") == ME and data.get("port") == 8767,
    )
    check.check(
        "_ping_instance reads identity from fallback port",
        (dl._ping_instance(8767) or {}).get("username") == ME,
    )
    check.check(
        "_already_running finds own fallback instance",
        dl._already_running() is True,
    )
    check.check(
        "_already_running ignores it for another username",
        dl._already_running(username="someone-else") is False,
    )
    for sock in blockers:
        sock.close()
    root.after(0, root.destroy)


root, app = make_app(dl, worker=False, listener=True, tray=False)
threading.Thread(target=run_app_tests, args=(root, app), daemon=True).start()
root.mainloop()
sys.exit(check.finish())
