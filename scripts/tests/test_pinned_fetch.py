"""harness/tools/pinned_fetch.py: a pinned download is used only with its pinned sha256, cached by
that hash, and fetched from the network only when not cached, retrying a host that answers 429 as
long as its Retry-After asks. Planted faults: a source serving other bytes, a cached file changed
after it was checked, a host rate-limiting, a URL that is gone."""
from __future__ import annotations

import hashlib
import http.server
import importlib.util
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "harness" / "tools" / "pinned_fetch.py"
_spec = importlib.util.spec_from_file_location("pinned_fetch", TOOL)
pf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pf)

BODY = b"PK\x03\x04 a pinned jar's bytes\n"
SHA = hashlib.sha256(BODY).hexdigest()


class _Handler(http.server.BaseHTTPRequestHandler):
    plan: list = []          # per request: (status, headers)
    seen: list = []

    def do_GET(self):
        self.seen.append(self.path)
        status, headers = self.plan.pop(0) if self.plan else (200, {})
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        body = BODY if status == 200 else b"no"
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


class PinnedFetch(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.cache = self.tmp / "cache"
        self.src = self.tmp / "src.jar"
        self.src.write_bytes(BODY)
        self.slept = []
        self.logs = []

    def lock(self, sha=SHA, size=len(BODY), urls=None):
        p = self.tmp / "downloads.txt"
        urls = urls or [self.src.as_uri()]
        p.write_text(f"# test\nx.jar  {sha}  {size if size is not None else '-'}  {'  '.join(urls)}\n")
        return p

    def fetch(self, lock):
        return pf.fetch("x.jar", lock, self.cache, sleep=self.slept.append, log=self.logs.append)

    def serve(self, plan):
        _Handler.plan, _Handler.seen = list(plan), []
        srv = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_port}/x.jar"

    def test_the_pinned_bytes_are_fetched_once_then_served_from_the_cache(self):
        lock = self.lock()
        p = self.fetch(lock)
        self.assertEqual(p.read_bytes(), BODY)
        self.assertEqual(p.name, f"{SHA[:16]}-x.jar")
        self.src.unlink()                      # no source any more: the cache alone serves it
        self.assertEqual(self.fetch(lock), p)

    def test_a_source_serving_other_bytes_is_refused_and_nothing_is_cached(self):
        lock = self.lock(sha="0" * 64)
        with self.assertRaises(pf.PinMismatch) as cm:
            self.fetch(lock)
        self.assertIn(SHA, str(cm.exception))
        self.assertIn("refused", str(cm.exception))
        self.assertEqual([p for p in self.cache.iterdir() if not p.name.startswith(".lock")], [])

    def test_a_wrong_size_is_refused(self):
        with self.assertRaises(pf.PinMismatch):
            self.fetch(self.lock(size=len(BODY) + 1))

    def test_a_cached_file_changed_after_its_check_is_refused_not_refetched(self):
        lock = self.lock()
        p = self.fetch(lock)
        p.write_bytes(BODY + b"tampered")
        with self.assertRaises(pf.PinMismatch) as cm:
            self.fetch(lock)
        self.assertIn("cached", str(cm.exception))
        self.assertEqual(p.read_bytes(), BODY + b"tampered")   # left for inspection, never used

    def test_429_waits_what_retry_after_asks(self):
        url = self.serve([(429, {"Retry-After": "7"}), (429, {"Retry-After": "3"}), (200, {})])
        p = self.fetch(self.lock(urls=[url]))
        self.assertEqual(p.read_bytes(), BODY)
        self.assertEqual(self.slept, [7.0, 3.0])
        self.assertEqual(len(_Handler.seen), 3)

    def test_429_without_retry_after_backs_off(self):
        url = self.serve([(429, {}), (200, {})])
        self.fetch(self.lock(urls=[url]))
        self.assertEqual(self.slept, [pf.BACKOFF])

    def test_retry_after_is_capped(self):
        url = self.serve([(429, {"Retry-After": "86400"}), (200, {})])
        self.fetch(self.lock(urls=[url]))
        self.assertEqual(self.slept, [pf.MAX_WAIT])

    def test_a_gone_url_falls_over_to_the_next_without_waiting(self):
        gone = self.serve([(404, {})])
        p = self.fetch(self.lock(urls=[gone, self.src.as_uri()]))
        self.assertEqual(p.read_bytes(), BODY)
        self.assertEqual(self.slept, [])

    def test_a_host_that_keeps_refusing_fails_loudly(self):
        url = self.serve([(429, {"Retry-After": "0"})] * pf.TRIES)
        with self.assertRaises(pf.FetchFailed) as cm:
            self.fetch(self.lock(urls=[url]))
        self.assertIn("HTTP 429", str(cm.exception))
        self.assertEqual(len(self.slept), pf.TRIES - 1)

    def test_retry_after_as_a_date(self):
        self.assertEqual(pf.retry_after("Thu, 01 Jan 1970 00:01:40 GMT", now=40.0), 60.0)
        self.assertEqual(pf.retry_after("120"), 120.0)
        self.assertIsNone(pf.retry_after("soon"))

    def test_the_command_exits_2_on_a_mismatch(self):
        lock = self.lock(sha="1" * 64)
        env = dict(os.environ, NETORACLES_DOWNLOADS=str(self.cache))
        r = subprocess.run([sys.executable, str(TOOL), "--lock", str(lock), "x.jar"],
                           capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("::error title=pinned download::", r.stderr)


class TheLock(unittest.TestCase):
    def test_every_file_an_oracle_names_is_pinned(self):
        pins = pf.read_lock()
        oracles = ROOT / "harness" / "oracles"
        named = set()
        for f in ("jgrapht_oracle.py", "gephi_oracle.py", "io_formats_jgrapht_oracle.py", "bct_oracle.py"):
            text = (oracles / f).read_text(encoding="utf-8")
            named |= {n for n in pins if n in text}
        for n in ("jgrapht-core-1.5.2.jar", "jgrapht-io-1.5.2.jar", "jheaps-0.14.jar", "apfloat-1.10.1.jar",
                  "antlr4-runtime-4.12.0.jar"):
            self.assertIn(n, named)
        self.assertIn("gephi-toolkit-0.11.3-all.jar", pins)
        self.assertIn("BCT_2019_03_03.zip", pins)
        for p in pins.values():
            self.assertTrue(all(u.startswith("https://") for u in p["urls"]), p["name"])


if __name__ == "__main__":
    unittest.main()
