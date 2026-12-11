"""Test tool module: reports what its process can see of its environment.

The names are read from the process's own environment block as the system holds it (Linux
/proc/self/environ, macOS _NSGetEnviron, Windows GetEnvironmentStringsW), not through Python's copy."""
import os
import sys

NAME = "probe"


def version():
    return "1"


def prepare(graph):
    return graph


def describe(graph):
    from runner import graphio
    return {"n": graph["n"], "edges": graphio.read_canonical(graph["path"], graph["directed"], graph["weighted"])}


def measure(entry, settings, handle):
    if entry == "count":
        seen = names()
        print("environment names:", " ".join(seen), file=sys.stderr)
        return [float(len(seen))]
    if entry == "cwd":
        return [float(len(os.getcwd()))]
    raise ValueError("unknown entry")


def to_values(result):
    return result


def _pairs():
    if os.path.exists("/proc/self/environ"):
        with open("/proc/self/environ", "rb") as f:
            return [kv for kv in f.read().split(b"\0") if kv]
    import ctypes
    if sys.platform == "darwin":
        libc = ctypes.CDLL(None)
        libc._NSGetEnviron.restype = ctypes.POINTER(ctypes.POINTER(ctypes.c_char_p))
        block = libc._NSGetEnviron().contents
        out, i = [], 0
        while block[i] is not None:
            out.append(block[i])
            i += 1
        return out
    if os.name == "nt":
        k32 = ctypes.WinDLL("kernel32")
        k32.GetEnvironmentStringsW.restype = ctypes.c_void_p
        k32.FreeEnvironmentStringsW.argtypes = [ctypes.c_void_p]
        p = k32.GetEnvironmentStringsW()
        out, off = [], 0
        try:
            while True:
                s = ctypes.wstring_at(p + off)
                if not s:
                    break
                off += (len(s) + 1) * ctypes.sizeof(ctypes.c_wchar)
                if not s.startswith("="):            # the system's hidden per-drive directories
                    out.append(s.encode("utf-8"))
        finally:
            k32.FreeEnvironmentStringsW(p)
        return out
    raise OSError("no way to read the environment block on this platform")


def names():
    return sorted(kv.split(b"=", 1)[0].decode() for kv in _pairs())
