"""Shared helpers for Python adapters.

An adapter is one file in bench/adapters/ that defines a class and ends with
`main(Adapter)`. The command line is the same for every adapter:

    python3 bench/adapters/<tool>.py --measure ID --graph PATH --threads T --reps R

and it prints one JSON line (see `report`). Other options: `--list` prints the
measure ids the adapter implements, `--prepare` builds anything the adapter
caches next to the graph (not measured), `--budget S` stops repeating once the
calls so far took more than half of S seconds.

`--session` serves the session protocol instead (bench/PROTOCOL.md): JSON lines
on standard input and output, the graph loaded once, many timed calls, results
fetched outside the clock. A call may return a function instead of a digest; it
is called outside the clock (after the timing, or on `fetch` in a session).
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import os
import random
import sys
import time

MAGIC = b"NETEDGE1"
HEADER = 24


# ---- graph files -------------------------------------------------------------

def read_header(path):
    """(n, directed) from the header of an edge file."""
    with open(path, "rb") as f:
        head = f.read(HEADER)
    if head[:8] != MAGIC:
        raise ValueError("not an edge file: " + path)
    return int.from_bytes(head[8:16], "little"), bool(int.from_bytes(head[16:24], "little"))


def read_edges(path):
    """(n, directed, edges): `edges` is an (m, 2) uint32 array. File layout: the
    8 bytes NETEDGE1, node count (u64), directed flag (u64), then m pairs of u32,
    all little-endian."""
    import numpy as np
    with open(path, "rb") as f:
        head = f.read(HEADER)
    if head[:8] != MAGIC:
        raise ValueError("not an edge file: " + path)
    n = int.from_bytes(head[8:16], "little")
    directed = bool(int.from_bytes(head[16:24], "little"))
    return n, directed, np.fromfile(path, dtype="<u4", offset=HEADER).reshape(-1, 2)


def write_edges(path, n, directed, u, v):
    import numpy as np
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(MAGIC + int(n).to_bytes(8, "little") + int(bool(directed)).to_bytes(8, "little"))
        np.stack([u, v], axis=1).astype("<u4").tofile(f)
    os.replace(tmp, path)


def lone_node_file(path, folder):
    """The graph of `path` and one node more, with no edge, written to `folder` under the same file name: what a measure
    with `lone_node` (measures.yaml, where the reason stands) is timed on, for every tool alike (rounds.py and run.py)."""
    import shutil
    n, directed, edges = read_edges(path)
    out = os.path.join(folder, os.path.basename(path))
    write_edges(out, n + 1, directed, edges[:, 0], edges[:, 1])
    shutil.copyfile(path + ".sources", out + ".sources")
    return out


def pick_sources(edges, n, seed, k=16, graph_path=None, directed=False):
    """k search sources among nodes with at least one edge (on a directed graph, at least one
    out-arc, so that no search starts at a sink), drawn once per graph (seeded by the graph name,
    so every tool uses the same ones; the runner writes them to PATH.sources so that adapters in
    other languages read the same list)."""
    import numpy as np
    if graph_path and os.path.exists(graph_path + ".sources"):  # written by the runner, read by every language
        return [int(x) for x in open(graph_path + ".sources").read().split()]
    live = np.flatnonzero(np.bincount(edges[:, 0] if directed else edges.ravel(), minlength=n))
    rng = random.Random(seed)
    return sorted(int(live[i]) for i in rng.sample(range(len(live)), min(k, len(live))))


# ---- memory -------------------------------------------------------------------

def status_kb(key):
    try:
        with open("/proc/self/status") as f:
            for line in f:
                if line.startswith(key):
                    return float(line.split()[1])
    except OSError:
        pass
    return float("nan")


def rss_mb():
    return status_kb("VmRSS:") / 1024


def peak_mb():
    return status_kb("VmHWM:") / 1024


def reset_peak():
    """Reset the kernel's high-water mark of this process's resident memory; False where that is not
    possible (the peak read afterwards would then be the process's lifetime peak, not the call's)."""
    try:
        with open("/proc/self/clear_refs", "w") as f:
            f.write("5")
        return True
    except OSError:
        return False


def peak_above(base, reset):
    """Peak resident MB above `base` since reset_peak(), or None when the mark could not be reset:
    a lifetime peak is never reported as the peak of a call."""
    return round(max(peak_mb() - base, 0), 1) if reset else None


# ---- digests ------------------------------------------------------------------

def sig(x, digits=6):
    """x rounded to `digits` significant digits (so tools agree to rounding)."""
    x = float(x)
    if x == 0 or not math.isfinite(x):
        return x if math.isfinite(x) else str(x)
    return float(f"{x:.{digits}g}")


def vec(values):
    """Digest of a per-node vector: its sum and maximum."""
    vals = [float(x) for x in values if math.isfinite(float(x))]  # isolated nodes give nan in some tools
    return {"sum": sig(sum(vals)), "max": sig(max(vals)) if vals else 0.0}


def node_digest(values, ctx, **more):
    """The digest of a vector with node v at values[v]: `sum`, `id_sum` and `at_sources`, not rounded
    (bench/reference.py says what they must be). `form` names the answer given where a measure has several."""
    import reference
    return reference.digest(values, ctx.sources) | more


def part_digest(labels, ctx):
    """The digest of a partition from any labels: every node gets the smallest node id of its part."""
    import numpy as np
    labels = np.asarray(labels)
    _, first, part = np.unique(labels, return_index=True, return_inverse=True)
    return node_digest(first[part.ravel()], ctx, components=len(first))


def closeness_digest(values, ctx, form):
    """node_digest of closeness, undefined values counted as 0, with its `form` (the convention for nodes that
    not every node is reachable from: measures.yaml), and the proof of the search direction that bench/oracle.py
    reads: `unreached`, the number of nodes whose closeness is 0 or undefined (on a directed graph searched
    along out-arcs, the nodes without out-arcs), and `unreached_id_sum`, the sum of their ids."""
    import numpy as np
    x = np.array(values, dtype=np.float64)
    x[np.isnan(x)] = 0
    dead = np.flatnonzero(x == 0)
    return node_digest(x, ctx, form=form, unreached=len(dead), unreached_id_sum=int(dead.sum()))


def betweenness_digest(values, ctx, halved=False, sampled=False):
    """node_digest of a betweenness from the shared sources, with the tool's documented normalization undone,
    so that each ordered pair counts once:
    - `halved`: on an undirected graph the tool counts a pair of nodes once, not once per order;
    - `sampled`: the tool scales a sum over k pivots to a mean. A node that is no pivot is divided by
      k (n - 2); a pivot, which cannot be inside its own pairs, by (k - 1) (n - 2)."""
    import numpy as np
    x = np.array(values, dtype=np.float64)
    if halved and not ctx.directed:
        x *= 2
    if sampled:
        k = len(ctx.sources)
        x *= k * (ctx.n - 2)
        x[ctx.sources] *= (k - 1) / k
    return node_digest(x, ctx)


# Holland and Leinhardt's 16 triad types in MAN order (the order of measures.yaml triad_census).
MAN = ["003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T", "030C", "201", "120D", "120U", "120C", "210", "300"]


def census_digest(counts):
    """Digest of a triad census given in MAN order: the 16 exact counts, their total, and a short hash."""
    c = [int(x) for x in counts]
    if len(c) != 16:
        raise ValueError(f"a triad census has 16 counts, got {len(c)}")
    return {"census": c, "triads": sum(c), "census_sha": hashlib.sha256(",".join(map(str, c)).encode()).hexdigest()[:16]}


# ---- driver -------------------------------------------------------------------

class Context:
    def __init__(self, n, directed, edges, sources, threads):
        self.n, self.directed, self.edges, self.sources, self.threads = n, directed, edges, sources, threads


class Adapter:
    """Subclass and set `tool`; implement `version`, `load`, and put one callable per
    measure id in `calls`: `calls[id](G, ctx) -> digest dict` (the call is timed)."""
    tool = ""
    calls: dict = {}
    note = ""

    def version(self):
        raise NotImplementedError

    def threads(self, requested):
        """Set the thread count (0 = every CPU offered) and return the count in use."""
        return 1

    def load(self, ctx):
        """Build the tool's graph from ctx.edges (timed as the `load` measure)."""
        raise NotImplementedError

    def prepare(self, graph_path):
        pass

    def forms(self):
        """The measures whose call takes the graph in another form than `load` builds (its reverse, its undirected copy)."""
        return []

    def ready(self, mid, G):
        """Build and keep the form of the graph that the call of `mid` takes. It is made outside the clock of the call, whose
        time is then the measure's and not that of the direction being turned round (measures.yaml `other_forms`)."""

    def forget(self, G):
        """Drop what earlier calls kept with the graph (a copy converted for an engine), so that the next
        call costs what a first call on this graph costs."""

    def forget_derived(self, G):
        """Drop what calls keep beyond the converted graph (the adapter names it in `keeps`), and only that."""


def report(a, args, extra):
    row = {"tool": a.tool, "tool_version": "", "measure": args.measure, "graph": os.path.basename(args.graph),
           "threads": args.threads, "seconds": [], "peak_megabytes": None, "status": "ok", "digest": {}, "note": ""}
    row.update(extra)
    print(json.dumps(row), flush=True)


def degree_proof(edges, n, directed=False):
    """Proof that the right graph was read: node and edge counts and the sum of squared degrees
    (every endpoint counted); on a directed graph also the direction flag and the sum of squared
    out-degrees (`out_sq`, which a reversed or symmetrized graph does not match). bench/session.py
    computes the same from the file."""
    import numpy as np
    e = np.asarray(edges)
    d = np.bincount(e.ravel(), minlength=n).astype(np.int64) if len(e) else np.zeros(n, dtype=np.int64)
    out = {"n": int(n), "m": int(len(e)), "deg_sq": int((d * d).sum()), "deg_max": int(d.max()) if n else 0, "directed": bool(directed)}
    if directed:
        o = np.bincount(e[:, 0], minlength=n).astype(np.int64) if len(e) else np.zeros(n, dtype=np.int64)
        out["out_sq"] = int((o * o).sum())
    return out


def digest_of(r):
    return (r() if callable(r) else r) or {}


def own_imports():
    """What this wrapper itself needs, imported before any memory is read, so that it is in no tool's figure."""
    import numpy  # noqa: F401
    import reference  # noqa: F401


def release():
    """Give freed memory back to the system: what an earlier call left behind is not in the next call's figure."""
    gc.collect()
    try:
        import ctypes
        ctypes.CDLL(None).malloc_trim(0)
    except (OSError, AttributeError):  # no glibc
        pass


def session(cls, stdin=None, stdout=None):
    """Serve protocol 1 (bench/PROTOCOL.md) on stdin/stdout until `quit` or end of input."""
    stdin = stdin or sys.stdin
    out = stdout or sys.stdout
    sys.stdout = sys.stderr  # whatever a tool prints goes to the log, never into the channel
    a = G = ctx = None
    results, k = {}, 0
    for line in stdin:
        if not line.strip():
            continue
        req = json.loads(line)
        op = req.get("op")
        resp = {"op": op}
        try:
            if op == "hello":
                own_imports()
                a = cls()
                resp |= {"ok": True, "name": a.tool, "version": a.version(), "protocol": 1,
                         "entries": sorted(["load"] + list(a.calls)), "work": dict(getattr(a, "work", {}) or {}),
                         "outside_clock": getattr(a, "outside_clock", ""), "forget": True}
                if a.forms():
                    resp["forms"] = sorted(a.forms())
                if getattr(a, "clock_resolution", None):
                    resp["clock_resolution"] = a.clock_resolution
                if getattr(a, "keeps", ""):
                    resp["keeps"] = a.keeps
                if getattr(a, "conversion", ""):
                    resp["conversion"] = a.conversion
            elif op == "forget":
                if req.get("only") == "derived":
                    a.forget_derived(G)
                else:
                    a.forget(G)
                    release()
                resp["ok"] = True
            elif op == "ready":
                t = time.perf_counter()
                a.ready(req["entry"], G)
                gc.collect()
                resp |= {"ok": True, "seconds": [round(time.perf_counter() - t, 6)]}
            elif op == "load":
                G = ctx = None
                results.clear()
                used = a.threads(int(req.get("threads") or 0))
                n, directed, edges = read_edges(req["path"])
                proof = degree_proof(edges, n, directed)
                ctx = Context(n, directed, edges, pick_sources(edges, n, os.path.basename(req["path"]), graph_path=req["path"]), used)
                gc.collect()
                base = rss_mb()
                t = time.perf_counter()
                G = a.load(ctx)
                dt = time.perf_counter() - t
                ctx.edges = None
                del edges
                gc.collect()
                resp |= {"ok": True, "threads": used, "seconds": [round(dt, 6)], "graph_megabytes": round(max(rss_mb() - base, 0), 1)} | proof
            elif op == "call":
                mid = req["entry"]
                if mid not in a.calls:
                    resp |= {"status": "unsupported", "seconds": [], "note": "not implemented by the adapter"}
                else:
                    call, r = a.calls[mid], None
                    reps = max(int(req.get("repeats") or 1), 1)
                    t = time.perf_counter()  # one pair of clock readings around the whole batch
                    for _ in range(reps):
                        r = call(G, ctx)
                    times = [(time.perf_counter() - t) / reps]
                    resp |= {"status": "ok", "seconds": [round(x, 10) for x in times], "threads": ctx.threads}
                    if req.get("keep"):
                        k += 1
                        results[str(k)] = r
                        resp["handle"] = str(k)
            elif op == "fetch":
                resp |= {"ok": True, "digest": digest_of(results.pop(str(req["handle"])))}
            elif op == "calib":
                t = time.perf_counter()
                times = [time.perf_counter() - t]
                resp |= {"ok": True, "seconds": times}
            elif op == "quit":
                print(json.dumps(resp | {"ok": True}), file=out, flush=True)
                return 0
            else:
                resp |= {"ok": False, "error": "unknown op"}
        except NotImplementedError as e:
            resp |= {"ok": False, "status": "unsupported", "seconds": [], "note": str(e)[:200]}
        except Exception as e:  # a tool's own failure is reported, the session goes on
            resp |= {"ok": False, "status": "error", "seconds": [], "note": f"{type(e).__name__}: {str(e)[:200]}"}
        print(json.dumps(resp), file=out, flush=True)
        r = None  # the result is freed after the answer, outside the caller's window
    return 0


def parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--measure")
    ap.add_argument("--graph")
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--budget", type=float, default=0)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--prepare", action="store_true")
    ap.add_argument("--session", action="store_true", help="serve the session protocol on stdin/stdout")
    return ap


def _main(cls):
    args = parser().parse_args()
    if args.session:
        return session(cls)
    a = cls()
    if args.list:
        print(json.dumps(sorted(["load"] + list(a.calls))))
        return 0
    if args.prepare:
        a.prepare(args.graph)
        return 0
    if args.measure != "load" and args.measure not in a.calls:
        report(a, args, {"status": "unsupported"})
        return 0
    try:
        version = a.version()
        used = a.threads(args.threads)
        own_imports()
    except Exception as e:  # tool missing or broken
        report(a, args, {"status": "error", "note": f"{type(e).__name__}: {str(e)[:200]}"})
        return 0
    gc.collect()
    base = rss_mb()  # interpreter and the tool's modules, before the graph is read
    extra = {"tool_version": version, "threads": used, "base_megabytes": round(base, 1)}
    try:
        n, directed, edges = read_edges(args.graph)
        ctx = Context(n, directed, edges, pick_sources(edges, n, os.path.basename(args.graph), graph_path=args.graph), used)
        extra.update(nodes=n, edges=int(len(edges)))
        times, digest = [], {}
        if args.measure == "load":
            reset = reset_peak()
            for r in range(args.reps):
                t = time.perf_counter()
                G = a.load(ctx)
                gc.collect()
                times.append(time.perf_counter() - t)
                if r == 0:
                    extra["peak_megabytes"] = peak_above(base, reset)
                    extra["graph_megabytes"] = round(max(rss_mb() - base, 0), 1)
                if r < args.reps - 1:
                    del G
                    gc.collect()
                if args.budget and sum(times) > args.budget / 2:
                    break
        else:
            G = a.load(ctx)
            del ctx.edges
            ctx.edges = None
            del edges
            gc.collect()
            a.ready(args.measure, G)
            reset = reset_peak()
            call = a.calls[args.measure]
            for _ in range(args.reps):
                t = time.perf_counter()
                digest = call(G, ctx)
                times.append(time.perf_counter() - t)
                if args.budget and sum(times) > args.budget / 2:
                    break
            digest = digest_of(digest)
            extra["peak_megabytes"] = peak_above(base, reset)
        report(a, args, extra | {"seconds": [round(x, 6) for x in times], "digest": digest or {}, "note": a.note})
    except NotImplementedError as e:
        report(a, args, extra | {"status": "unsupported", "note": str(e)[:200]})
    except MemoryError:
        report(a, args, extra | {"status": "error", "note": "MemoryError"})
    except Exception as e:  # a tool's own failure is recorded, not hidden
        report(a, args, extra | {"status": "error", "note": f"{type(e).__name__}: {str(e)[:200]}"})
    return 0


def main(cls):
    sys.exit(_main(cls))
