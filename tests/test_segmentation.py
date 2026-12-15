"""Dynamic multi-part direct download against a local Range server.

Run under Xvfb on headless Linux:
    xvfb-run -a python3 tests/test_segmentation.py
"""

import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading
from pathlib import Path

from support import Checker, load_downloader, make_app

dl = load_downloader()
check = Checker()

# Deterministic 4 MiB payload (four minimum-size segments).
PAYLOAD = bytes((i * 31 + 7) % 251 for i in range(4 * 1024 * 1024))
range_requests = []
range_lock = threading.Lock()


class RangeHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _headers(self, status, length, content_range=None):
        self.send_response(status)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if content_range:
            self.send_header("Content-Range", content_range)
        self.end_headers()

    def do_HEAD(self):
        self._headers(200, len(PAYLOAD))

    def do_GET(self):
        range_header = self.headers.get("Range", "")
        if range_header.startswith("bytes="):
            start_text, _, end_text = range_header[6:].partition("-")
            start = int(start_text or 0)
            end = int(end_text) if end_text else len(PAYLOAD) - 1
            end = min(end, len(PAYLOAD) - 1)
            with range_lock:
                range_requests.append((start, end))
            body = PAYLOAD[start:end + 1]
            self._headers(206, len(body), f"bytes {start}-{end}/{len(PAYLOAD)}")
            self.wfile.write(body)
        else:
            self._headers(200, len(PAYLOAD))
            self.wfile.write(PAYLOAD)


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), RangeHandler)
port = server.server_address[1]
threading.Thread(target=server.serve_forever, daemon=True).start()

root, app = make_app(dl, worker=False, listener=False, tray=False)
outcome = {}


def run_downloads():
    """Run downloads off the UI thread, as the real queue worker does."""
    try:
        with tempfile.TemporaryDirectory(prefix="mini-idm-segments-") as tmp:
            app.save_path = tmp
            app._categorize = False
            app._proxy = ""

            job = {
                "id": 1,
                "url": f"http://127.0.0.1:{port}/payload.zip",
                "title": "payload.zip",
                "status": "downloading",
                "progress": 0.0,
                "pause_event": threading.Event(),
                "removed": False,
            }
            app._download_direct_file(job, num_threads=4)
            final = Path(tmp) / "payload.zip"
            outcome["final_exists"] = final.is_file()
            outcome["final_hash_ok"] = (
                final.is_file()
                and hashlib.sha256(final.read_bytes()).hexdigest()
                == hashlib.sha256(PAYLOAD).hexdigest()
            )
            outcome["range_requests"] = list(range_requests)
            outcome["part_cleaned"] = (
                not Path(str(final) + ".part").exists()
                and not Path(str(final) + ".part.json").exists()
            )

            # Resume from a saved segment state: first segment already
            # complete in the .part file; the rest must be fetched.
            range_requests.clear()
            resume_final = Path(tmp) / "resume.zip"
            part = Path(str(resume_final) + ".part")
            segment = 1024 * 1024
            with open(part, "wb") as handle:
                handle.truncate(len(PAYLOAD))
                handle.seek(0)
                handle.write(PAYLOAD[:segment])
            state = {
                "url": f"http://127.0.0.1:{port}/resume.zip",
                "total": len(PAYLOAD),
                "segments": [
                    [0, segment, segment - 1],
                    [segment, segment, 2 * segment - 1],
                    [2 * segment, 2 * segment, 3 * segment - 1],
                    [3 * segment, 3 * segment, len(PAYLOAD) - 1],
                ],
            }
            Path(str(part) + ".json").write_text(
                json.dumps(state), encoding="utf-8")
            resume_job = dict(job)
            resume_job.update({
                "id": 2,
                "url": state["url"],
                "title": "resume.zip",
                "pause_event": threading.Event(),
            })
            app._download_direct_file(resume_job, num_threads=4)
            outcome["resume_exists"] = resume_final.is_file()
            outcome["resume_hash_ok"] = (
                resume_final.is_file()
                and hashlib.sha256(resume_final.read_bytes()).hexdigest()
                == hashlib.sha256(PAYLOAD).hexdigest()
            )
            outcome["resume_range_requests"] = list(range_requests)
            outcome["segment"] = segment
    except BaseException as error:  # reported as a failed check below
        outcome["error"] = repr(error)
    finally:
        outcome["done"] = True


def poll_downloads():
    if not outcome.get("done"):
        root.after(50, poll_downloads)
        return
    if "error" in outcome:
        print("download thread error:", outcome["error"])
    check.check("multi-part download produced final file",
                outcome.get("final_exists"))
    check.check("downloaded bytes are intact", outcome.get("final_hash_ok"))
    requests_seen = outcome.get("range_requests", [])
    check.check("server saw at least four range requests",
                len(requests_seen) >= 4)
    check.check("range requests cover distinct segment starts",
                len({start for start, _ in requests_seen}) >= 4)
    check.check("part/state files cleaned after completion",
                outcome.get("part_cleaned"))
    check.check("segment-state resume produced final file",
                outcome.get("resume_exists"))
    check.check("resumed bytes are intact", outcome.get("resume_hash_ok"))
    segment = outcome.get("segment", 0)
    check.check(
        "completed first segment was not re-downloaded",
        bool(outcome.get("resume_range_requests"))
        and all(start >= segment
                for start, _ in outcome["resume_range_requests"]),
    )
    root.destroy()


threading.Thread(target=run_downloads, daemon=True).start()
root.after(50, poll_downloads)
root.mainloop()
server.shutdown()
sys.exit(check.finish())
