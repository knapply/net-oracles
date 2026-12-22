"""Graph suites: seeded generators and checked downloads, written as edge files (see common.py).

Pins. graphs.lock lists, per graph, the node count, the edge count, the directed flag and the sha256 of
its edge file. `materialize` checks every graph it hands out against its pin, each time (a cached file
too): a file that differs is refused (PinError), and so is a graph without a pin unless the caller
allows unpinned graphs. `python3 bench/graphs.py lock NAME...` prints the lock lines of graphs built here.
"""
from __future__ import annotations

import gzip
import hashlib
import os
import re
import shutil
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

DESCRIPTION = {
    "kron": "R-MAT (Graph500 parameters a=0.57, b=0.19, c=0.19; edge factor 16), 2^{scale} nodes, seed {seed}; "
            "self-loops and duplicates dropped, undirected, node ids randomly permuted",
    "urand": "uniform random pairs (edge factor 8), 2^{scale} nodes, seed {seed}; self-loops and duplicates "
             "dropped, undirected, node ids randomly permuted",
    "road": "square lattice {side}x{side} with 10% of edges removed at random, seed {seed}; node ids randomly permuted",
    "dkron": "directed R-MAT (Graph500 parameters a=0.57, b=0.19, c=0.19; edge factor 16), 2^{scale} nodes, seed {seed}; "
             "each generated pair is an arc from its first to its second node; self-loops and duplicate arcs dropped, "
             "node ids randomly permuted",
    "dgnm": "directed G(n, m): exactly {arcs} distinct arcs drawn uniformly from the n(n-1) ordered pairs of 2^{scale} "
            "nodes (edge factor 8), seed {seed}; node ids randomly permuted",
    "lfr": "LFR benchmark (NetworKit LFRGenerator), 2^{scale} nodes, average degree 20, degree exponent 2.5, "
           "community sizes exponent 1.5, mixing 0.3, seed {seed}",
}


def simple_undirected(n, a, b, rng):
    """Drop self-loops and duplicates, orient u < v, permute node ids."""
    import numpy as np
    keep = a != b
    a, b = a[keep], b[keep]
    lo, hi = np.minimum(a, b).astype(np.int64), np.maximum(a, b).astype(np.int64)
    key = np.unique(lo * n + hi)
    perm = rng.permutation(n)
    return perm[key // n], perm[key % n]


def simple_directed(n, a, b, rng):
    """Drop self-loops and duplicate arcs (a -> b and b -> a are different arcs), permute node ids."""
    import numpy as np
    keep = a != b
    a, b = a[keep].astype(np.int64), b[keep].astype(np.int64)
    key = np.unique(a * n + b)
    perm = rng.permutation(n)
    return perm[key // n], perm[key % n]


def gnm_directed(n, m, rng):
    """Exactly m distinct arcs, uniform over the n(n-1) ordered pairs without self-loops (sorted by key)."""
    import numpy as np
    if m > n * (n - 1):
        raise ValueError("more arcs than ordered pairs")
    key = np.zeros(0, dtype=np.int64)
    while len(key) < m:
        a, b = rng.integers(0, n, 2 * (m - len(key)) + 16), rng.integers(0, n, 2 * (m - len(key)) + 16)
        k = (a * n + b)[a != b]
        _, first = np.unique(k, return_index=True)  # first occurrence of each new key, in draw order
        new = k[np.sort(first)]
        new = new[~np.isin(new, key)]
        key = np.concatenate([key, new[:m - len(key)]])
    return key // n, key % n


def generate(family: str, scale: int, seed: int, path: str) -> dict:
    """Write the generated graph to `path`; returns its description."""
    import numpy as np
    rng = np.random.Generator(np.random.PCG64(seed))
    fmt = {"scale": scale, "seed": seed}
    directed = family in ("dkron", "dgnm")
    if family in ("kron", "dkron"):
        n, m = 1 << scale, 16 << scale
        a = np.zeros(m, dtype=np.int64)
        b = np.zeros(m, dtype=np.int64)
        for bit in range(scale):
            r1, r2 = rng.random(m), rng.random(m)
            ib = r1 > 0.57 + 0.19  # c+d quadrants: source bit set
            jb = r2 < np.where(ib, 0.05 / 0.24, 0.19 / 0.76)  # b or d quadrant: target bit set
            a |= ib.astype(np.int64) << bit
            b |= jb.astype(np.int64) << bit
        u, v = (simple_directed if directed else simple_undirected)(n, a, b, rng)
    elif family == "urand":
        n, m = 1 << scale, 8 << scale
        u, v = simple_undirected(n, rng.integers(0, n, m), rng.integers(0, n, m), rng)
    elif family == "dgnm":
        n, m = 1 << scale, 8 << scale
        fmt["arcs"] = m
        a, b = gnm_directed(n, m, rng)
        perm = rng.permutation(n)
        u, v = perm[a], perm[b]
    elif family == "road":
        side = 1 << (scale // 2)
        n = side * side
        fmt["side"] = side
        idx = np.arange(n).reshape(side, side)
        a = np.concatenate([idx[:, :-1].ravel(), idx[:-1, :].ravel()])
        b = np.concatenate([idx[:, 1:].ravel(), idx[1:, :].ravel()])
        keep = rng.random(len(a)) >= 0.10
        u, v = simple_undirected(n, a[keep], b[keep], rng)
    elif family == "lfr":
        import networkit as nk
        n = 1 << scale
        maxdeg, maxc = (100, 300) if scale <= 12 else (200, 1000)
        nk.setNumberOfThreads(1)
        try:
            nk.engineering.setSeed(seed, False)
        except AttributeError:
            nk.setSeed(seed, False)
        gen = nk.generators.LFRGenerator(n)
        gen.generatePowerlawDegreeSequence(20, maxdeg, -2.5)
        gen.generatePowerlawCommunitySizeSequence(20, maxc, -1.5)
        gen.setMu(0.3)
        e = np.array(list(gen.generate().iterEdges()), dtype=np.int64).reshape(-1, 2)
        u, v = simple_undirected(n, e[:, 0], e[:, 1], rng)
    else:
        raise ValueError("unknown family " + family)
    common.write_edges(path, n, directed, u, v)
    return {"nodes": int(n), "edges": int(len(u)), "directed": directed, "source": DESCRIPTION[family].format(**fmt)}


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(spec: dict, raw: str, allow_unpinned: bool = False) -> str:
    """Fetch spec['url'] to `raw` (once) and check it against spec['sha256']; returns the sha256 of the file."""
    if not os.path.exists(raw):
        os.makedirs(os.path.dirname(os.path.abspath(raw)), exist_ok=True)
        with urllib.request.urlopen(spec["url"], timeout=600) as r, open(raw + ".part", "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
        os.replace(raw + ".part", raw)
    got = sha256(raw)
    want = spec.get("sha256") or ""
    if want != got:
        if want or not allow_unpinned:
            os.remove(raw)
            raise RuntimeError(f"sha256 of {spec['url']} is {got}, expected {want or '(none pinned)'}")
        print(f"unpinned download {spec['url']}: sha256 {got}", file=sys.stderr)
    return got


def edge_lines(spec: dict, raw: str):
    """Text lines of the edge list in the downloaded file: plain, gzip, or one member of a zip archive
    (spec['member'], default edges.csv, as Netzschleuder's .csv.zip files hold it)."""
    import io
    import zipfile
    url = spec["url"]
    if url.endswith(".zip"):
        with zipfile.ZipFile(raw) as z, z.open(spec.get("member", "edges.csv")) as f:
            yield from io.TextIOWrapper(f, encoding="utf-8")
        return
    op = gzip.open if url.endswith(".gz") else open
    with op(raw, "rt") as f:
        yield from f


def download(spec: dict, path: str, allow_unpinned: bool = False) -> dict:
    """Fetch spec['url'], check spec['sha256'], and convert the edge list (text, one 'u v' or 'u,v,...'
    per line, '#' and '%' comments, ids renumbered densely; undirected unless spec['directed']) to `path`."""
    import numpy as np
    raw = path + ".download"
    got = fetch(spec, raw, allow_unpinned)
    rows = [tuple(map(int, re.split(r"[\s,]+", ln.strip())[:2])) for ln in edge_lines(spec, raw)
            if ln.strip() and not ln.startswith(("#", "%"))]
    arr = np.array(rows, dtype=np.int64)
    ids, inv = np.unique(arr, return_inverse=True)
    arr = inv.reshape(-1, 2)
    arr = arr[arr[:, 0] != arr[:, 1]]
    directed = bool(spec.get("directed"))
    if not directed:
        arr = np.unique(np.sort(arr, axis=1), axis=0)
    else:
        arr = np.unique(arr, axis=0)
    common.write_edges(path, len(ids), directed, arr[:, 0], arr[:, 1])
    return {"nodes": int(len(ids)), "edges": int(len(arr)), "directed": directed,
            "source": f"{spec['url']} (sha256 {got[:16]}), self-loops and duplicates dropped, ids renumbered"}


def generate_gnm(nodes: int, degree: float, seed: int, path: str) -> dict:
    """Uniform random undirected graph on `nodes` nodes with about nodes*degree/2 edges (for model fits)."""
    import numpy as np
    rng = np.random.Generator(np.random.PCG64(seed))
    m = int(nodes * degree / 2)
    u, v = simple_undirected(nodes, rng.integers(0, nodes, 2 * m), rng.integers(0, nodes, 2 * m), rng)
    u, v = u[:m], v[:m]
    common.write_edges(path, nodes, False, u, v)
    return {"nodes": int(nodes), "edges": int(len(u)), "directed": False,
            "source": f"uniform random graph, {nodes} nodes, about {degree:g} average degree, seed {seed}; duplicates and self-loops dropped"}


def export_rdata(dataset: str, path: str) -> dict:
    """Export a dataset of an R package (data/export_statnet.R) and write wave 1 as an edge file; the
    waves, ties and node attributes stay next to it in PATH.raw/ for adapters that read tables."""
    import subprocess
    import numpy as np
    raw = path + ".raw"
    here = os.path.dirname(os.path.abspath(__file__))
    subprocess.run(["Rscript", os.path.join(here, "data", "export_statnet.R"), dataset, raw], check=True)
    meta = open(os.path.join(raw, "meta.tsv")).read().split("\n")[1].split("\t")
    n, directed = int(meta[0]), bool(int(meta[1]))
    rows = [ln.split("\t") for ln in open(os.path.join(raw, "edges.tsv")).read().splitlines()[1:]]
    w1 = np.array([(int(r[1]) - 1, int(r[2]) - 1) for r in rows if r[0] == "1"], dtype=np.int64).reshape(-1, 2)
    w1 = w1[w1[:, 0] != w1[:, 1]]
    if not directed:
        w1 = np.unique(np.sort(w1, axis=1), axis=0)
    common.write_edges(path, n, directed, w1[:, 0], w1[:, 1])
    return {"nodes": n, "edges": int(len(w1)), "directed": directed, "source": f"R dataset {dataset}, wave 1 as the edge file"}


class PinError(RuntimeError):
    """A graph is not the pinned one, or has no pin."""


LOCK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "graphs.lock")
_pins = None


def read_lock(path: str = LOCK) -> dict:
    """{name: {n, m, directed, sha256}} of a lock file: one line per graph, `name n m directed sha256`."""
    pins = {}
    with open(path) as f:
        for ln in f:
            ln = ln.split("#", 1)[0].split()
            if not ln:
                continue
            if len(ln) != 5 or not re.fullmatch(r"[0-9a-f]{64}", ln[4]) or ln[3] not in ("0", "1") or ln[0] in pins:
                raise PinError(f"{path}: bad or repeated line for {ln[0]}")
            pins[ln[0]] = {"n": int(ln[1]), "m": int(ln[2]), "directed": ln[3] == "1", "sha256": ln[4]}
    return pins


def pin_of(name: str):
    global _pins
    if _pins is None:
        _pins = read_lock() if os.path.exists(LOCK) else {}
    return _pins.get(name)


def lock_line(name: str, path: str) -> str:
    n, directed = common.read_header(path)
    return f"{name} {n} {(os.path.getsize(path) - common.HEADER) // 8} {int(directed)} {sha256(path)}"


def check_pin(name: str, path: str, allow_unpinned: bool = False, pin="lock") -> None:
    """Refuse (PinError) the edge file at `path` unless it is the pinned graph `name`."""
    pin = pin_of(name) if pin == "lock" else pin
    if pin is None:
        if allow_unpinned:
            return
        raise PinError(f"graph {name} has no pin in graphs.lock ({lock_line(name, path)}); pass --allow-unpinned to use it")
    got = sha256(path)
    if got != pin["sha256"]:
        raise PinError(f"graph {name}: the file's sha256 {got} differs from the pin {pin['sha256']} ({path})")


def materialize(name: str, spec: dict, seed: int, cache: str, allow_unpinned: bool = False) -> str:
    """Path of graph `name` in `cache`, built on first use (with PATH.sources, the search sources),
    checked against its pin (check_pin). A download is pinned by the sha256 of the file as served."""
    os.makedirs(cache, exist_ok=True)
    path = os.path.join(cache, name + ".edges")
    if not os.path.exists(path):
        if spec.get("family") == "gnm":
            info = generate_gnm(int(spec["nodes"]), float(spec["degree"]), seed + int(spec["nodes"]), path)
        elif spec.get("family") == "rdata":
            info = export_rdata(spec["dataset"], path)
        elif "family" in spec:
            fam, scale = spec["family"], int(spec["scale"])
            info = generate(fam, scale, seed + scale, path)
        else:
            info = download(spec["download"], path, allow_unpinned)
        with open(path + ".txt", "w") as f:
            f.write(info["source"] + "\n")
    if "download" not in spec:
        check_pin(name, path, allow_unpinned)
    if not os.path.exists(path + ".sources"):
        n, directed, edges = common.read_edges(path)
        src = common.pick_sources(edges, n, os.path.basename(path), directed=directed)
        with open(path + ".sources", "w") as f:
            f.write("\n".join(map(str, src)) + "\n")
    return path


def check_downloads(argv=None) -> int:
    """Fetch every download of graphs.yaml and print its sha256 against the pin (the bench workflow runs
    this): a pinned file that differs fails; an unpinned file or an unreachable host is a warning."""
    import argparse
    import yaml
    ap = argparse.ArgumentParser(prog="graphs.py downloads")
    ap.add_argument("--cache", default=os.environ.get("BENCH_CACHE", os.path.expanduser("~/.cache/net-oracles-bench")))
    a = ap.parse_args(argv)
    gr = yaml.safe_load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "graphs.yaml")))
    bad = 0
    for name, spec in gr["graphs"].items():
        if "download" not in spec:
            continue
        d = spec["download"]
        raw = os.path.join(a.cache, "downloads", name + ".edges.download")  # the raw file download() reads
        try:
            got = fetch(d, raw, allow_unpinned=True)
        except RuntimeError as e:
            print(f"::error title=bench download {name}::{e}", flush=True)
            bad += 1
            continue
        except OSError as e:
            print(f"::warning title=bench download {name}::not fetched ({type(e).__name__}: {e})", flush=True)
            continue
        state = "pinned" if d.get("sha256") == got else "UNPINNED"
        print(f"download {name}: sha256 {got} ({state}), {os.path.getsize(raw)} bytes, {d['url']}", flush=True)
        if state == "UNPINNED":
            print(f"::warning title=bench download {name}::unpinned, sha256 {got}", flush=True)
        if d["url"].endswith(".zip"):
            import zipfile
            with zipfile.ZipFile(raw) as z:
                print(f"  members: {', '.join(z.namelist())}")
                for member in ("gprops.csv",):
                    if member in z.namelist():
                        print("  " + z.read(member).decode("utf-8", "replace")[:600].replace("\n", "\n  "))
        lines = 0
        for ln in edge_lines(d, raw):
            if lines < 3:
                print("  " + ln.rstrip()[:120])
            lines += 1
        print(f"  {lines} lines in the edge list")
        info = download(d, os.path.join(a.cache, "downloads", name + ".edges"), allow_unpinned=True)  # the conversion runs too
        print(f"  edge file: {info['nodes']} nodes, {info['edges']} {'arcs' if info['directed'] else 'edges'}")
    return 1 if bad else 0


def print_lock(argv=None) -> int:
    """Build the named graphs (every generated graph without names) and print their lock lines."""
    import argparse
    import yaml
    ap = argparse.ArgumentParser(prog="graphs.py lock")
    ap.add_argument("names", nargs="*")
    ap.add_argument("--cache", default=os.environ.get("BENCH_CACHE", os.path.expanduser("~/.cache/net-oracles-bench")))
    a = ap.parse_args(argv)
    gr = yaml.safe_load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "graphs.yaml")))
    for name in a.names or [n for n, s in gr["graphs"].items() if "download" not in s]:
        print(lock_line(name, materialize(name, gr["graphs"][name], gr["seed"], a.cache, allow_unpinned=True)), flush=True)
    return 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["downloads"]:
        sys.exit(check_downloads(sys.argv[2:]))
    if sys.argv[1:2] == ["lock"]:
        sys.exit(print_lock(sys.argv[2:]))
    sys.exit("usage: graphs.py downloads [--cache DIR] | lock [NAME...] [--cache DIR]")
