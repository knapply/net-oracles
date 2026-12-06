"""Local store of records by cell key.

Layout: root/records/<key[:2]>/<key>.json, root/blobs/<digest>.json.
Each record file holds {"sum": sha256 of the record line, "rec": record}.
Writes go to a temporary name in the same directory, are fsynced and renamed.
One writer: a writer holds an exclusive lock on root/.writer.lock. A record
is verified on read (checksum, schema, key); a corrupt record is a miss and
is reported. Only cacheable statuses are stored.
"""
import fcntl
import json
import os
import threading

from runner import schema


def atomic_write(path, data: bytes):
    """Write to a temporary name beside `path`, fsync, rename."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = os.path.join(os.path.dirname(path), f".{os.path.basename(path)}.{os.getpid()}.{threading.get_ident()}.tmp")
    with open(tmp, "wb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read_record_file(path, key):
    """(record, None) for a valid record file, (None, None) when the file is
    absent, (None, reason) when it is there and bad: unreadable, not a record
    file, failing the schema or its checksum, or holding another key."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        return None, None
    except OSError as e:
        return None, f"unreadable: {e}"
    try:
        obj = json.loads(raw)
        rec, total = obj["rec"], obj["sum"]
    except (ValueError, KeyError, TypeError) as e:
        return None, f"not a record file: {e}"
    errs = schema.validate_record(rec)
    if errs:
        return None, "schema: " + errs[0]
    if schema.sha256_text(schema.canon(rec)) != total:
        return None, "checksum differs"
    if rec["key"] != key:
        return None, f"holds key {rec['key'][:12]}"
    return rec, None


def read_blob_file(path, name):
    """(values, None), (None, None) when absent, or (None, reason)."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except FileNotFoundError:
        return None, None
    except OSError as e:
        return None, f"unreadable: {e}"
    if schema.sha256_text(raw.decode("utf-8", "replace")) != name:
        return None, "blob checksum differs"
    try:
        return json.loads(raw), None
    except ValueError as e:
        return None, f"not a blob: {e}"


class StoreLocked(RuntimeError):
    pass


class Store:
    def __init__(self, root, writer=True, emit=None):
        self.root = os.fspath(root)
        self.emit = emit or (lambda s: None)
        self.corrupt = []            # (key, reason) found on read
        self._lock = None
        os.makedirs(os.path.join(self.root, "records"), exist_ok=True)
        os.makedirs(os.path.join(self.root, "blobs"), exist_ok=True)
        if writer:
            self._lock = open(os.path.join(self.root, ".writer.lock"), "a")
            try:
                fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                self._lock.close()
                self._lock = None
                raise StoreLocked(f"store {self.root} already has a writer")

    def close(self):
        if self._lock is not None:
            fcntl.flock(self._lock, fcntl.LOCK_UN)
            self._lock.close()
            self._lock = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    # ---------------------------------------------------------------- records

    def _path(self, key):
        return os.path.join(self.root, "records", key[:2], key + ".json")

    def _atomic(self, path, data: bytes):
        atomic_write(path, data)

    def put(self, rec):
        """Store a record. Returns False (nothing written) for a status that is
        never cached."""
        if self._lock is None:
            raise StoreLocked("store opened without write access")
        if rec.get("status") not in schema.CACHEABLE:
            return False
        line = schema.record_line(rec)
        body = json.dumps({"sum": schema.sha256_text(line), "rec": rec}, sort_keys=True, allow_nan=False)
        self._atomic(self._path(rec["key"]), body.encode())
        return True

    def get(self, key):
        """The valid record for `key`, or None (a miss; corruption is reported)."""
        rec, reason = read_record_file(self._path(key), key)
        if reason:
            return self._bad(key, reason)
        return rec

    def _bad(self, key, reason):
        self.corrupt.append((key, reason))
        self.emit(f"store: 1 corrupt record ignored ({key[:12]}: {reason})")
        return None

    def keys(self):
        out = []
        base = os.path.join(self.root, "records")
        for d in sorted(os.listdir(base)):
            for f in sorted(os.listdir(os.path.join(base, d))):
                if f.endswith(".json") and not f.startswith("."):
                    out.append(f[:-5])
        return out

    # ------------------------------------------------------------------ blobs

    def put_blob(self, values):
        """Store a value vector; the name is the digest of its canonical text."""
        text = schema.values_text(values)
        name = schema.sha256_text(text)
        path = os.path.join(self.root, "blobs", name + ".json")
        if not os.path.exists(path):
            self._atomic(path, text.encode())
        return name

    def get_blob(self, name):
        """The values of a blob, verified against its name; None when absent or corrupt."""
        values, reason = read_blob_file(os.path.join(self.root, "blobs", name + ".json"), name)
        if reason:
            self.corrupt.append((name, reason))
        return values
