"""Automatic yt-dlp update: version check, verified wheel install.

No real network: PyPI JSON and wheel bytes are injected mocks.

Run:
    xvfb-run -a python3 tests/test_ytdlp_update.py
"""

import hashlib
import io
import os
import sys
import tempfile
import zipfile

from support import Checker, load_downloader

dl = load_downloader()
check = Checker()


def make_wheel(version="2099.01.01", extra_path=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("yt_dlp/__init__.py", "# fake yt_dlp\n")
        z.writestr("yt_dlp/version.py", f'__version__ = "{version}"\n')
        if extra_path:
            z.writestr(extra_path, "evil\n")
    return buf.getvalue()


def pypi_json(version, wheel_bytes):
    return {
        "info": {"version": version},
        "urls": [{
            "filename": f"yt_dlp-{version}-py3-none-any.whl",
            "url": "https://example.invalid/yt_dlp.whl",
            "digests": {"sha256": hashlib.sha256(wheel_bytes).hexdigest()},
        }],
    }


tmp = tempfile.mkdtemp(prefix="mini-idm-ytdlp-test-")
target = os.path.join(tmp, "yt-dlp-update")

check.check("version tuple compares numerically",
            dl._version_tuple("2026.12.24") > dl._version_tuple("2026.9.1"))

wheel = make_wheel()
result = dl._check_yt_dlp_update(
    fetch_json=lambda url: pypi_json("2099.01.01", wheel),
    fetch_bytes=lambda url: wheel,
    current_version="2026.01.01",
    target_dir=target)
check.check("newer version installs", result == "2099.01.01")
check.check("installed package present",
            os.path.isfile(os.path.join(target, "yt_dlp", "__init__.py")))

result = dl._check_yt_dlp_update(
    fetch_json=lambda url: pypi_json("2099.01.01", wheel),
    fetch_bytes=lambda url: (_ for _ in ()).throw(AssertionError("no fetch")),
    current_version="2099.01.01",
    target_dir=target)
check.check("same version -> no download, no install", result is None)

bad = make_wheel()
data = pypi_json("2099.02.02", bad)
data["urls"][0]["digests"]["sha256"] = "0" * 64
result = dl._check_yt_dlp_update(
    fetch_json=lambda url: data,
    fetch_bytes=lambda url: bad,
    current_version="2026.01.01",
    target_dir=target)
check.check("sha256 mismatch -> rejected", result is None)
check.check("previous install kept after rejection",
            os.path.isfile(os.path.join(target, "yt_dlp", "version.py")))

evil = make_wheel(extra_path="../evil.txt")
result = dl._check_yt_dlp_update(
    fetch_json=lambda url: pypi_json("2099.03.03", evil),
    fetch_bytes=lambda url: evil,
    current_version="2026.01.01",
    target_dir=target)
check.check("zip-slip wheel -> rejected", result is None)
check.check("nothing written outside target",
            not os.path.exists(os.path.join(tmp, "evil.txt")))

result = dl._check_yt_dlp_update(
    fetch_json=lambda url: (_ for _ in ()).throw(OSError("offline")),
    current_version="2026.01.01",
    target_dir=target)
check.check("network failure -> quiet None", result is None)

sys.exit(check.finish())
