#!/usr/bin/env python3
"""Pinned downloads: the files the oracle scripts fetch at run time (tool jars, archives), each
pinned by exact version and sha256 in harness/tools/locks/downloads.txt and served from a local
cache keyed by that hash.

    python3 harness/tools/pinned_fetch.py --all          # fetch (or check) every pinned file
    python3 harness/tools/pinned_fetch.py NAME ...       # the cached path of each, one per line

A file is used only when its bytes have the pinned sha256 (and size, where pinned), checked on
every use, cached or freshly downloaded: a mismatch stops the caller with an error naming the file,
both hashes and where the bytes came from, and the bytes are never placed in the cache. A run's
inputs therefore do not depend on a third-party host: once a file is cached (the workflows keep
the cache directory in actions/cache, keyed by the lock), no request is made. Only a cold fetch
goes to the network; it tries each URL of the pin in order and retries a host that answers 429 or
5xx (or does not answer), waiting what its Retry-After header asks (capped), else a growing pause.

The cache directory is $NETORACLES_DOWNLOADS, default ~/.cache/net-oracles/downloads; a file is
stored as <first 16 hex of its sha256>-<name>, so another pin of the same name never meets it.
Standard library only.
"""
from __future__ import annotations

import email.utils
import hashlib
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

LOCK = Path(__file__).resolve().parent / "locks" / "downloads.txt"
TRANSIENT = {408, 425, 429, 500, 502, 503, 504}
TRIES = 6                 # rounds over the URLs of a pin
MAX_WAIT = 600.0          # the longest single wait, whatever Retry-After asks
BACKOFF = 15.0            # first pause without Retry-After; doubles each round


class PinMismatch(RuntimeError):
    """Bytes that are not the pinned file: never used, never cached."""


class FetchFailed(RuntimeError):
    """No URL of a pin served the file within the retries."""


def cache_dir() -> Path:
    d = os.environ.get("NETORACLES_DOWNLOADS")
    return Path(d) if d else Path.home() / ".cache" / "net-oracles" / "downloads"


def read_lock(lock: Path = LOCK) -> dict[str, dict]:
    pins = {}
    for n, line in enumerate(lock.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        f = line.split()
        if len(f) < 4 or len(f[1]) != 64 or any(c not in "0123456789abcdef" for c in f[1]):
            raise ValueError(f"{lock}:{n}: want name, sha256, bytes (or -), url ...")
        if f[0] in pins:
            raise ValueError(f"{lock}:{n}: {f[0]} pinned twice")
        pins[f[0]] = {"name": f[0], "sha256": f[1], "bytes": None if f[2] == "-" else int(f[2]),
                      "urls": f[3:]}
    return pins


def _digest(path: Path) -> tuple[str, int]:
    h, size = hashlib.sha256(), 0
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
            size += len(block)
    return h.hexdigest(), size


def _check(path: Path, pin: dict, origin: str) -> None:
    got, size = _digest(path)
    if got != pin["sha256"] or (pin["bytes"] is not None and size != pin["bytes"]):
        raise PinMismatch(
            f"{pin['name']}: {origin} has sha256 {got} ({size} bytes), the pin is {pin['sha256']}"
            + (f" ({pin['bytes']} bytes)" if pin["bytes"] is not None else "")
            + " (harness/tools/locks/downloads.txt); refused")


def retry_after(value: str | None, now: float | None = None) -> float | None:
    """Seconds a Retry-After header asks for (delta-seconds or an HTTP date), or None."""
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return float(value)
    try:
        when = email.utils.parsedate_to_datetime(value).timestamp()
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    return max(0.0, when - (time.time() if now is None else now))


def _download(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "net-oracles-pinned-fetch"})
    with urllib.request.urlopen(req, timeout=300) as r, dest.open("wb") as out:
        for block in iter(lambda: r.read(1 << 20), b""):
            out.write(block)


def _cold_fetch(pin: dict, target: Path, sleep, log) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    live = list(pin["urls"])
    errors = []
    for round_ in range(TRIES):
        wait = 0.0
        for url in list(live):
            fd, tmp = tempfile.mkstemp(prefix=f".{pin['name']}.", suffix=".part", dir=target.parent)
            os.close(fd)
            part = Path(tmp)
            try:
                _download(url, part)
            except urllib.error.HTTPError as e:
                part.unlink(missing_ok=True)
                errors.append(f"{url}: HTTP {e.code}")
                if e.code in TRANSIENT:
                    asked = retry_after(e.headers.get("Retry-After") if e.headers else None)
                    wait = max(wait, asked if asked is not None else BACKOFF * 2 ** round_)
                else:
                    live.remove(url)      # 403, 404 ...: this URL will not serve it
                log(f"{pin['name']}: {url}: HTTP {e.code}")
                continue
            except (urllib.error.URLError, OSError, TimeoutError) as e:
                part.unlink(missing_ok=True)
                errors.append(f"{url}: {e}")
                wait = max(wait, BACKOFF * 2 ** round_)
                log(f"{pin['name']}: {url}: {e}")
                continue
            try:
                _check(part, pin, url)
            except PinMismatch:
                part.unlink(missing_ok=True)
                raise
            os.replace(part, target)
            log(f"{pin['name']}: fetched from {url}, sha256 {pin['sha256']}")
            return
        if not live:
            break
        if round_ < TRIES - 1:
            wait = min(wait, MAX_WAIT)
            log(f"{pin['name']}: retrying in {wait:.0f} s")
            sleep(wait)
    raise FetchFailed(f"{pin['name']}: not fetched after {TRIES} rounds: " + "; ".join(errors[-6:]))


class _Lock:
    """One process fetches a given file at a time (oracle scripts run in parallel); without
    fcntl (Windows) none is taken: the file still appears only complete and checked."""

    def __init__(self, path: Path):
        self.path, self.fh = path, None

    def __enter__(self):
        try:
            import fcntl
        except ImportError:
            return self
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fh = self.path.open("a")
        fcntl.flock(self.fh, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        if self.fh:
            self.fh.close()


def fetch(name: str, lock: Path = LOCK, cache: Path | None = None, sleep=time.sleep, log=None) -> Path:
    """The cached path of pinned file `name`, its bytes checked against the pin on this use."""
    log = log or (lambda m: print(m, file=sys.stderr))
    pins = read_lock(lock)
    if name not in pins:
        raise KeyError(f"{name} is not pinned in {lock}")
    pin = pins[name]
    cache = cache or cache_dir()
    target = cache / f"{pin['sha256'][:16]}-{name}"
    with _Lock(cache / f".lock-{name}"):
        if target.exists():
            _check(target, pin, f"the cached {target}")   # a changed cache file is refused, not refetched
        else:
            _cold_fetch(pin, target, sleep, log)
    return target


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    lock = LOCK
    if argv[:1] == ["--lock"]:
        lock, argv = Path(argv[1]), argv[2:]
    names = list(read_lock(lock)) if argv == ["--all"] else argv
    try:
        for n in names:
            print(fetch(n, lock))
    except PinMismatch as e:
        print(f"::error title=pinned download::{e}", file=sys.stderr)
        return 2
    except (FetchFailed, KeyError) as e:
        print(f"::error title=pinned download::{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
