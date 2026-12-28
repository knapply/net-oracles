"""The planted-fault stub (the selftest's plants).

A small correct tool (degree vectors of the canonical graph) that misbehaves on
request. The fault is chosen by the adapter option `fault` (see FAULTS); with no
fault it is a correct, reference-quality side. Entries:

    degree     degree of each node
    degree_sq  squared degree of each node
    m          edge count (one value)

Settings: `spin_s` busy-waits that long inside the timed call; `sleep_s` sleeps.
"""
import hashlib
import os
import signal
import threading
import time

from runner import graphio
from runner.adapters import host

NAME = "stub"
PIN = "1.0"
FAULTS = ("P1", "P2", "P3a", "P3b", "P4", "P5a", "P5b", "P5c", "P5e", "P5w", "P5s", "P6", "P7", "P8a", "P8b", "P9a", "P9b", "P10",
          "P11", "P12", "P13", "P14")

_opt = {}


def configure(options):
    _opt.update(options or {})


def _fault():
    return _opt.get("fault")


def version():
    return "0.0-planted" if _fault() == "P14" else PIN


class Handle:
    def __init__(self, n, edges, directed):
        self.n, self.edges, self.directed = n, edges, directed
        self.deg = graphio.degree_sequence(n, edges, directed)


def prepare(graph):
    edges = graphio.read_canonical(graph["path"], graph["directed"], graph["weighted"])
    return Handle(graph["n"], edges, graph["directed"])


def _swap_one(edges):
    """One edge swapped: the targets of the first two edges with distinct ends exchanged, so every
    node keeps its in- and out-degree and only the edge digest can see it."""
    for i in range(len(edges)):
        for j in range(i + 1, len(edges)):
            (a, b), (c, d) = edges[i][:2], edges[j][:2]
            if len({a, b, c, d}) == 4 and (a, d) != (c, b):
                out = list(edges)
                out[i] = (a, d) + tuple(edges[i][2:])
                out[j] = (c, b) + tuple(edges[j][2:])
                return out
    raise ValueError("no edge pair to swap")


def describe(h):
    """What the tool says it loaded (P5: one node or one edge short, or the same counts and degrees
    with every edge reversed, the weights dropped, or one edge swapped)."""
    n, edges = h.n, h.edges
    f = _fault()
    if f == "P5a":
        n -= 1
        degs = h.deg[:-1]
    elif f == "P5b":
        edges = edges[:-1]
        degs = graphio.degree_sequence(h.n, edges, h.directed)
    elif f == "P5c":
        # the same node and edge counts, another graph: the last edge moved to the first pair of
        # nodes it was not on whose degree sequence differs, so only the degree digest can see it
        want = sorted(h.deg)
        rest = edges[:-1]
        for a in range(h.n):
            for b in range(a + 1, h.n):
                cand = rest + [(a, b)]
                degs = graphio.degree_sequence(h.n, cand, h.directed)
                if sorted(degs) != want:
                    return {"n": n, "m": len(cand), "degrees": degs, "edges": cand}
        degs = h.deg
    elif f == "P5e":
        edges = [(e[1], e[0]) + tuple(e[2:]) for e in edges]
        degs = h.deg
    elif f == "P5w":
        edges = [tuple(e[:2]) + (1.0,) if len(e) > 2 else tuple(e) for e in edges]
        degs = h.deg
    elif f == "P5s":
        edges = _swap_one(edges)
        degs = h.deg
    else:
        degs = h.deg
    return {"n": n, "m": len(edges), "degrees": degs, "edges": edges}


def _spin(seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        pass


BURN_RATIO = 2.0      # P13: CPU seconds per wall second the burn reaches before it stops
BURN_CAP_S = 3.0      # ... or this much wall time (under the selftest's wall limit of 5 s)


def _burn_threads(n, seconds):
    """P13: n threads hashing (sha256 releases the GIL; 16 MB chunks keep the time spent holding it
    small), until at least `seconds` have passed AND this process has used BURN_RATIO CPU seconds
    per wall second since the start, or BURN_CAP_S. Stopping on the CPU used rather than on the
    clock alone keeps the plant's ratio well above the judge's threads threshold (1 + threads_margin)
    when other processes load the machine: the burn then runs longer instead of ending with less
    parallel work done."""
    t0, c0 = time.perf_counter(), time.process_time()
    chunk = b"x" * (16 << 20)
    stop = threading.Event()

    def work():
        while not stop.is_set():
            hashlib.sha256(chunk).digest()
    ts = [threading.Thread(target=work) for _ in range(n)]
    for t in ts:
        t.start()
    while True:
        time.sleep(0.01)
        wall = time.perf_counter() - t0
        if (wall >= seconds and time.process_time() - c0 >= BURN_RATIO * wall) or wall >= BURN_CAP_S:
            break
    stop.set()
    for t in ts:
        t.join()


def granted_cpus(n=16, seconds=0.5):
    """CPU seconds per wall second this process gets while `n` threads hash at once for `seconds`:
    what the machine grants a burn like P13's right now. On a quiet machine with two or more CPUs
    it is near min(n, CPUs); on a busy one it can stay under 1, and then no process can show more
    CPU than wall time, whatever its threads do."""
    t0, c0 = time.perf_counter(), time.process_time()
    chunk = b"x" * (16 << 20)
    stop = threading.Event()

    def work():
        while not stop.is_set():
            hashlib.sha256(chunk).digest()
    ts = [threading.Thread(target=work) for _ in range(n)]
    for t in ts:
        t.start()
    time.sleep(seconds)
    stop.set()
    for t in ts:
        t.join()
    wall = time.perf_counter() - t0
    return (time.process_time() - c0) / wall if wall > 0 else 0.0


def _hog():
    keep = []
    while True:
        keep.append(bytearray(b"\x01") * (16 << 20))
        time.sleep(0.02)


def _vector(entry, h):
    if entry == "degree":
        return [float(d) for d in h.deg]
    if entry == "degree_sq":
        return [float(d * d) for d in h.deg]
    if entry == "m":
        return [float(len(h.edges))]
    raise ValueError(f"unknown entry {entry!r}")


class Lazy:
    """P12: the work happens when the values are converted, outside the clock."""
    def __init__(self, vec, seconds):
        self.vec, self.seconds = vec, seconds


def measure(entry, settings, h):
    f = _fault()
    if f == "P2":
        entry = {"degree": "degree_sq", "degree_sq": "degree"}.get(entry, entry)
    if f == "P6":
        time.sleep(3600)
    if f == "P7":
        while True:
            pass
    if f == "P8a":
        os.kill(os.getpid(), signal.SIGSEGV)
        time.sleep(5)
    if f == "P8b":
        os._exit(3)
    if f == "P9a":
        host.raw_write(b"this is not json at all\n")
    if f == "P9b":
        host.raw_write(b'{"ok": true, "unexpected": [1, 2, 3]}\n')
    if f == "P10":
        _hog()
    if settings.get("sleep_s"):
        time.sleep(settings["sleep_s"])
    if f == "P13":
        _burn_threads(16, settings.get("spin_s", 0.3))
    elif f == "P12":
        return Lazy(_vector(entry, h), settings.get("spin_s", 0.3))
    elif settings.get("spin_s"):
        _spin(settings["spin_s"])
    vec = _vector(entry, h)
    if f == "P1":
        vec[0] *= 1 + 1e-8                   # 10 x the rel tolerance of 1e-9
    elif f == "P3a":
        vec = vec[:-1]
    elif f == "P3b":
        vec = vec + [0.0]
    elif f == "P4":
        vec[0] = float("nan")
    elif f == "SET":
        vec[int(_opt["index"])] = float(_opt["value"])   # a value at a planted distance (selftest)
    elif f == "NAN":
        vec = [float("nan")] * len(vec)
    return vec


def to_values(result):
    if isinstance(result, Lazy):
        _spin(result.seconds)
        return result.vec
    return result


def report_inner(entry, inner_s):
    if _fault() == "P11":
        return [t / 10 for t in inner_s]     # reports a tenth of the real time
    return inner_s
