"""The mirror unit of a network with several source files: a deterministic, uncompressed POSIX
ustar archive of the verbatim files, in the entry's file order, each named by its `name`, with
mode 0644, owner 0/0, no user or group names and mtime 0. The same files always give the same
bytes, so the bundle is pinned by its own sha256 beside the sha256 of every member."""
from __future__ import annotations

import hashlib
import io
import tarfile


def make(files: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for name, data in files:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            info.mtime = 0
            info.type = tarfile.REGTYPE
            t.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def members(data: bytes) -> dict[str, bytes]:
    """The files of a bundle, in order."""
    out = {}
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as t:
        for m in t.getmembers():
            if not m.isreg():
                raise ValueError(f"bundle member {m.name!r} is not a regular file")
            out[m.name] = t.extractfile(m).read()
    return out


def unpack(entry_files: list[dict], data: bytes) -> dict[str, bytes]:
    """The source files of an entry from its mirror unit (the file itself, or its bundle), each
    checked against its pin."""
    if len(entry_files) == 1:
        got = {entry_files[0]["name"]: data}
    else:
        got = members(data)
        if list(got) != [f["name"] for f in entry_files]:
            raise ValueError(f"bundle holds {list(got)[:5]}..., the entry lists {[f['name'] for f in entry_files][:5]}...")
    for f in entry_files:
        b = got[f["name"]]
        if hashlib.sha256(b).hexdigest() != f["sha256"] or len(b) != f["bytes"]:
            raise ValueError(f"{f['name']}: not the pinned file")
    return got
