"""A small candidate written from runner/JUDGE_YOUR_LIBRARY.md alone, for the tests of what an author sees on a first run:
plain Python, right by default, with the slips an author makes switched on in entries.toml."""
import contextlib
import io
import json
import os
import tempfile

from runner import config, verify

REFS = os.path.join(config.REPO, "harness")
TOML = ('name = "first"\nprotocol = 1\ncmd = ["{python}", "-P", "-m", "runner.adapters.host", "--tool", "first", '
        '"--file", "{dir}/adapter.py", "--offline"]\n')
ADAPTER = '''import csv
from itertools import combinations

NAME = "first"


def version():
    return "1"


class G:
    pass


def prepare(graph):
    g = G()
    g.n, g.directed = graph["n"], graph["directed"]
    with open(graph["path"], newline="") as f:
        g.edges = [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1)) for r in csv.DictReader(f)]
    return g


def describe(g):
    return {"n": g.n, "edges": g.edges}


def degree(g, call):
    d = [0.0] * g.n
    for u, v, _w in g.edges:
        if u == v and call.get("loops_once"):
            d[u] += 1
            continue
        d[u] += 1
        d[v] += 1
    return d


def pagerank(g, call):
    out = [[] for _ in range(g.n)]
    for u, v, w in ((u, v, w if call.get("weighted") else 1.0) for u, v, w in g.edges):
        out[u].append((v, w))
        if not g.directed and u != v:
            out[v].append((u, w))
        elif not g.directed:
            out[u].append((u, w))
    x = [1.0 / g.n] * g.n
    for _ in range(400):
        new = [0.0] * g.n
        lost = 0.0
        for u in range(g.n):
            total = sum(w for _v, w in out[u])
            if not total:
                lost += x[u]
            for v, w in out[u]:
                new[v] += 0.85 * x[u] * w / total
        x = [a + (0.15 + 0.85 * lost) / g.n for a in new]
    size = {"n": g.n, "n*n": g.n * g.n}.get(call.get("times"), 1)
    return [size * a for a in x]


def matching(g, call):
    ties = {(min(u, v), max(u, v)) for u, v, _w in g.edges if u != v}
    best = 0
    for k in range(g.n // 2, 0, -1):
        if any(len({x for t in c for x in t}) == 2 * k for c in combinations(sorted(ties), k)):
            best = k
            break
    return [best, best, 1] if call.get("shape") == "flat" else [[best], [best], [1]] if call.get("shape") == "columns" else [[best, best, 1]]


def filled(g, call):
    return [float(call["value"])] * g.n


def mean_distance(g, call):
    near = [set() for _ in range(g.n)]
    for u, v, _w in g.edges:
        near[u].add(v)
        if not g.directed:
            near[v].add(u)
    total = pairs = 0
    for s in range(g.n):
        seen, level, d = {s}, [s], 0
        while level:
            d += 1
            level = sorted({v for u in level for v in near[u]} - seen)
            seen |= set(level)
            total += d * len(level)
            pairs += len(level)
    return [total / pairs if pairs else call.get("empty", float("nan"))]


def measure(entry, settings, g):
    call = settings["call"]
    return globals()[call["fn"]](g, call)
'''


def write(entries, documented=None, adapter=ADAPTER, toml=TOML):
    """A candidate directory with these lines of entries.toml [verify] and this expect/documented.toml."""
    d = tempfile.mkdtemp()
    for name, text in (("adapter.py", adapter), ("candidate.toml", toml), ("entries.toml", entries)):
        if text is not None:
            with open(os.path.join(d, name), "w") as f:
                f.write(text)
    if documented is not None:
        os.makedirs(os.path.join(d, "expect"))
        with open(os.path.join(d, "expect", "documented.toml"), "w") as f:
            f.write(documented)
    return d


def run(cand, *args, main=verify.main):
    """(exit code, the printed lines, summary.json or None, the output directory)."""
    out, text = tempfile.mkdtemp(), io.StringIO()
    with contextlib.redirect_stdout(text), contextlib.redirect_stderr(io.StringIO()):
        code = main(["--candidate", cand, "--out", out, "--jobs", "1", *args])
    path = os.path.join(out, "summary.json")
    summary = None
    if os.path.exists(path):
        with open(path) as f:
            summary = json.load(f)
    return code, text.getvalue().splitlines(), summary, out
