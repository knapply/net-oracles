#!/usr/bin/env python3
"""Fetch licence evidence and source files for the catalogue on a machine with open network
access (the `catalogue-evidence` workflow), and record what was fetched.

    python3 evidence.py LIST.yaml OUT_DIR

LIST.yaml is a list of requests: {key, url, method: GET | HEAD (default GET), max_bytes
(default 50 MB; a larger body is not kept, only its size and hash), accept, kind: page | raw |
api, delay (seconds to wait first), retries, wait}. For each request OUT_DIR/index.json records the HTTP status, final URL, content type,
bytes, sha256 of the body, the UTC time it was retrieved, and the file it was saved as
(OUT_DIR/files/<key>). Nothing is interpreted here: quotes are taken from the saved pages
afterwards (`catalogue.licence`), so the evidence is the page itself and its hash.

Standard library and PyYAML only; no oracle or judging code.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

UA = "net-oracles-catalogue/1"


def fetch(req: dict, out: Path) -> dict:
    """One request, retried on HTTP 429 and 5xx (up to `retries` times, waiting Retry-After or
    `wait` seconds, default 65)."""
    import time
    rec = {}
    for attempt in range(int(req.get("retries", 3)) + 1):
        rec = fetch_once(req, out)
        if rec.get("status") not in (429, 500, 502, 503, 504) and rec.get("status") is not None:
            return rec
        time.sleep(float(rec.pop("retry_after", None) or req.get("wait", 65)))
        rec["attempts"] = attempt + 2
    return rec


def fetch_once(req: dict, out: Path) -> dict:
    url, method = req["url"], req.get("method", "GET")
    cap = int(req.get("max_bytes", 50_000_000))
    headers = {"User-Agent": UA}
    if req.get("accept"):
        headers["Accept"] = req["accept"]
    rec = {"key": req["key"], "url": url, "method": method, "kind": req.get("kind", "page"),
           "retrieved": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=headers, method=method),
                                   timeout=int(req.get("timeout", 600)))
        rec.update(status=r.status, final_url=r.geturl(), content_type=r.headers.get("Content-Type"),
                   content_length=r.headers.get("Content-Length"),
                   last_modified=r.headers.get("Last-Modified"), etag=r.headers.get("ETag"))
        if method == "HEAD":
            return rec
        h, n, kept = hashlib.sha256(), 0, True
        path = out / "files" / req["key"]
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as fh:
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                h.update(chunk)
                n += len(chunk)
                if n <= cap:
                    fh.write(chunk)
                else:
                    kept = False
        if not kept:
            path.unlink()
        rec.update(bytes=n, sha256=h.hexdigest(), saved=f"files/{req['key']}" if kept else None)
    except urllib.error.HTTPError as exc:
        rec.update(status=exc.code, error=f"HTTPError {exc.code} {exc.reason}")
        ra = exc.headers.get("Retry-After") if exc.headers else None
        if ra and ra.isdigit():
            rec["retry_after"] = min(int(ra), 300)
    except Exception as exc:  # noqa: BLE001
        rec.update(status=None, error=f"{type(exc).__name__}: {exc}")
    return rec


def main(argv: list[str]) -> int:
    import yaml
    reqs = yaml.safe_load(Path(argv[1]).read_text())
    out = Path(argv[2])
    out.mkdir(parents=True, exist_ok=True)
    recs = []
    import time
    for req in reqs:
        if req.get("delay"):
            time.sleep(float(req["delay"]))
        rec = fetch(req, out)
        print(f"{rec.get('status')!s:>5} {rec.get('bytes', '-')!s:>11} {req['key']}  {rec.get('error', '')}",
              flush=True)
        recs.append(rec)
    (out / "index.json").write_text(json.dumps(recs, indent=1, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
