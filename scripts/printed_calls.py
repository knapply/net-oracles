#!/usr/bin/env python3
"""Whether the NetworkX call that the manifest prints is the one that gives the numbers it stands beside.

    python3 scripts/printed_calls.py check [ENTRY ...]    # fail on a printed call that gives other numbers
    python3 scripts/printed_calls.py list                 # which calls can be run as printed, and what became of each

A reader who runs `nx.effective_size(G, weight = 'weight')`, as was printed for the weighted effective size, got other numbers than
the reference on every weighted network: the script names the nodes, and without them NetworkX takes another path (finding F025).
Each printed call that is an expression in the network alone is run here on the small networks of the corpus, on the graphs that a reader
would build of the edge list (BUILDS: with parallel edges or without, with self-loops or without, with the directions or without). It is
as printed where one of these gives the committed numbers on every network; where some numbers can be compared and none of the graphs
gives them all, it is a problem. A call with other names in it, a placeholder or a sentence, cannot be run and is counted.

Needs the NetworkX of the lock (harness/tools/locks); scripts/tests/test_printed_calls.py plants a wrong call.
"""
from __future__ import annotations

import ast
import collections
import json
import math
import signal
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "harness"), str(ROOT)]
import common  # noqa: E402

GOLDEN = ROOT / "harness" / "golden" / "networkx"
MOST, SECONDS = 20, 2            # nodes of a network, time of a call
NAMES = {"G": "the network", "D": "the network, directed", "M": "the network with parallel edges", "n": "its nodes"}
OTHERS = {"label", "group", "value", "community", "len", "capacity", "bipartite"}      # attributes that the scripts set themselves
SAFE = {"len", "list", "sorted", "min", "max", "sum", "range", "set", "dict", "float", "int", "tuple"}


def readable(call: str) -> str | None:
    """The call as Python where it names nothing but NetworkX and the network; None where it is a sentence or names more."""
    text = call.replace("MultiGraph | MultiDiGraph", "G").replace("MultiGraph/MultiDiGraph", "G").replace(" = ", "=")
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError:
        return None
    bound = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
    names = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name)} - bound
    if any(isinstance(x, ast.Constant) and x.value in OTHERS for x in ast.walk(tree)):
        return None
    if "nx" not in names or not names & set(NAMES) or names - set(NAMES) - SAFE - {"nx"} or not any(isinstance(x, ast.Call) for x in ast.walk(tree)):
        return None
    return text


def builds(fx, nx) -> dict:
    """{name: graph}: what a reader may make of the edge list."""
    out, ends = {}, [(int(a), int(b)) if fx.directed else (min(int(a), int(b)), max(int(a), int(b))) for a, b in zip(fx.src, fx.tgt)]
    for form in ("parallel", "simple", "parallel where a pair has more than one edge"):
        many = form == "parallel" or form != "simple" and len(set(ends)) < len(ends)
        for loops in (True, False):
            for given in (True, False):
                directed = given and bool(fx.directed)
                kind = {(True, True): nx.MultiDiGraph, (True, False): nx.MultiGraph, (False, True): nx.DiGraph, (False, False): nx.Graph}[many, directed]
                g = kind()
                g.add_nodes_from(range(fx.n))
                g.add_weighted_edges_from((int(a), int(b), float(w)) for a, b, w in zip(fx.src, fx.tgt, fx.weights if fx.weights is not None else [1.0] * len(fx.src))
                                          if loops or a != b)
                out[f"{form}, {'loops' if loops else 'no loops'}, {'its directions' if given else 'undirected'}"] = g
    return out


def numbers(x, n: int) -> list[float] | None:
    """An answer as the numbers of a value file: one, a list, or by node; None for anything else, a graph for one. An answer of
    another length than the committed one is in another form (verdict) and is not compared."""
    if hasattr(x, "nodes"):
        return None
    if isinstance(x, dict):
        x = [x[v] for v in range(n)] if set(x) == set(range(n)) else None
    if isinstance(x, (bool, int, float)) or hasattr(x, "dtype") and not getattr(x, "ndim", 1):
        x = [x]
    try:
        return None if x is None or isinstance(x, (str, bytes)) else [float(y) for y in x]
    except (TypeError, ValueError):
        return None


def close(got, want, rel: float, abs_: float) -> bool:
    return len(got) == len(want) and all(x == y or (x != x and y != y) or abs(x - y) <= abs_ + rel * max(abs(x), abs(y)) for x, y in zip(got, want))


def called(text: str, g, n: int, nx):
    """The numbers of the call on a graph; None where it raises, takes too long or gives no numbers."""
    def late(*_):
        raise TimeoutError
    was = signal.signal(signal.SIGALRM, late)
    signal.alarm(SECONDS)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return numbers(eval(text, {"nx": nx, "G": g, "D": g, "M": g, "n": n}), n)      # noqa: S307 (the repository's own manifest)
    except Exception:                                   # noqa: BLE001 (a refusal of the tool is no other number)
        return None
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, was)


def verdict(call: str, spec: dict, networks: list, wanted, nx) -> tuple[str, str]:
    """(as printed | other numbers | no numbers | not a call, what was seen). networks: [(name, fixture, builds)]; wanted(name):
    the committed numbers there, or None."""
    text = readable(call)
    if text is None:
        return "not a call", ""
    tol, left, shown, seen, first = spec.get("tolerance") or {}, None, set(), 0, ""
    rel, abs_ = max(1e-7, float(tol.get("rel", 0))), max(1e-9, float(tol.get("abs", 0)))
    for name, fx, made in networks:
        want = wanted(name)
        if want is None or fx.n < 2:             # no second node to name, and by the harness's own rule no value
            continue
        got = {k: v for k, g in made.items() if (v := called(text, g, fx.n, nx)) is not None and len(v) == len(want)}
        if not got:
            continue
        seen += 1
        right = {k for k, v in got.items() if close(v, want, rel, abs_)}
        if not (made.keys() if left is None else left) & (right | (made.keys() - got.keys())):
            first = first or f"{name}: {want[:4]} is committed, {next(iter(got.values()))[:4]} called"
        # a graph the call refuses, or answers in another form, has given no other number: it stays possible
        left, shown = (made.keys() if left is None else left) & (right | (made.keys() - got.keys())), shown | right
    if not seen:
        return "no numbers", ""
    if left and not left & shown:
        return "no numbers", ""
    return ("as printed", f"{sorted(left & shown)[0]}, {seen} networks") if left else ("other numbers", first)


def committed(entry: str):
    def wanted(name: str):
        p = GOLDEN / name / f"{entry}.csv"
        if not p.exists():
            return None
        try:
            return [float(x) if x not in ("", "NA") else math.nan for x in p.read_text().split()[1:]]
        except ValueError:
            return None
    return wanted


def small_networks(nx) -> list:
    out = []
    for p in sorted((ROOT / "harness" / "fixtures").glob("*/meta.json")):
        if json.loads(p.read_text())["n"] <= MOST:
            fx = common.load_fixture(p.parent.name)
            out.append((p.parent.name, fx, builds(fx, nx)))
    return out


def survey(only=()) -> dict[str, tuple[str, str]]:
    import networkx as nx
    networks, out = small_networks(nx), {}
    for e, spec in common.load_manifest().items():
        block = spec["oracles"].get("networkx")
        if block and (not only or e in only):
            out[e] = verdict(block.get("call", ""), spec, networks, committed(e), nx)
    return out


def main(argv: list[str]) -> int:
    if argv[:1] not in (["check"], ["list"]):
        print(__doc__)
        return 2
    got = survey(argv[1:])
    if argv[0] == "list":
        for e, (k, why) in got.items():
            print(f"{k}\t{e}\t{why}")
    bad = {e: why for e, (k, why) in got.items() if k == "other numbers"}
    for e, why in bad.items():
        print(f"PROBLEM {e}: the printed call gives other numbers: {why}")
    print("printed calls of NetworkX:", ", ".join(f"{k} {c}" for k, c in sorted(collections.Counter(k for k, _w in got.values()).items())))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
