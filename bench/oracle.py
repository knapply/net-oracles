#!/usr/bin/env python3
"""Oracle first: before any timing, every subject's answers on small directed graphs are checked
against definitions evaluated by brute force, and against each other.

    python3 bench/oracle.py --graphs dgnm8,dkron8 --tools networkx,pyigraph,igraph,sna --require
    python3 bench/oracle.py --graphs dgnm8 --tools networkx --candidate bench/example_candidate

- triad_census: Holland and Leinhardt's census by enumeration of every triple i < j < k (the type of
  each of the 64 arc patterns of a triple is classified once from the definition, then every triple
  is looked up); every subject's 16 counts must equal it exactly, in MAN order.
- closeness: the nodes whose closeness is 0 or undefined (`unreached`, `unreached_id_sum` in the
  digest) must be the nodes that reach no other node along out-arcs, i.e. the nodes without out-arcs
  on a directed graph (isolated nodes when undirected). A subject searching in-arcs, or ignoring
  direction, reports another set. Subjects whose digest has no such keys are listed, not failed.

Each subject is started as a session (bench/PROTOCOL.md) on each graph, its load answer is checked
against the file, and the result is fetched outside any clock. Exit 1 on any disagreement; a subject
that is not installed is skipped unless --require.
"""
from __future__ import annotations

import argparse
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common  # noqa: E402

MAN = common.MAN
# bits of the arc pattern of a triple (i, j, k)
BITS = {(0, 1): 1, (1, 0): 2, (0, 2): 4, (2, 0): 8, (1, 2): 16, (2, 1): 32}


def man_type(code: int) -> str:
    """MAN type of a triple from its arc pattern (BITS), by the definition: counts of mutual,
    asymmetric and null dyads, then, where those leave a choice, the orientation."""
    arc = {pair for pair, bit in BITS.items() if code & bit}
    dyads = [(0, 1), (0, 2), (1, 2)]
    mutual = [d for d in dyads if d in arc and d[::-1] in arc]
    asym = [d if d in arc else d[::-1] for d in dyads if (d in arc) != (d[::-1] in arc)]
    m, a = len(mutual), len(asym)
    label = f"{m}{a}{3 - m - a}"
    out = {x: sum((x, y) in arc for y in range(3)) for x in range(3)}
    inn = {x: sum((y, x) in arc for y in range(3)) for x in range(3)}
    if label == "021":  # two arcs: out-star (Down), in-star (Up), or a path (Cycle class)
        if 2 in out.values():
            return "021D"
        return "021U" if 2 in inn.values() else "021C"
    if label == "111":  # A<->B<-C is D (the arc enters the mutual dyad), A<->B->C is U
        return "111D" if asym[0][1] in mutual[0] else "111U"
    if label == "030":  # transitive, or the 3-cycle (every node sends one arc)
        return "030C" if all(v == 1 for v in out.values()) else "030T"
    if label == "120":  # the node outside the mutual dyad sends both, receives both, or one of each
        third = ({0, 1, 2} - set(mutual[0])).pop()
        if out[third] == 2:
            return "120D"
        return "120U" if inn[third] == 2 else "120C"
    return label


TYPE_OF_CODE = [MAN.index(man_type(c)) for c in range(64)]


def adjacency(n, edges, directed):
    import numpy as np
    A = np.zeros((n, n), dtype=np.uint8)
    e = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    e = e[e[:, 0] != e[:, 1]]
    A[e[:, 0], e[:, 1]] = 1
    if not directed:
        A[e[:, 1], e[:, 0]] = 1
    return A


def triad_census_brute(n, edges, directed=True):
    """The 16 counts in MAN order, by looking up every triple i < j < k (n^3 / 6 triples)."""
    import numpy as np
    A = adjacency(n, edges, directed).astype(np.int64)
    table = np.array(TYPE_OF_CODE, dtype=np.int64)
    counts = np.zeros(16, dtype=np.int64)
    for i in range(n - 2):
        r = np.arange(i + 1, n)
        aij, aji = A[i, r], A[r, i]  # i -> j, j -> i for every j > i (also i -> k, k -> i)
        sub = A[np.ix_(r, r)]  # j -> k
        code = (aij[:, None] * 1 + aji[:, None] * 2 + aij[None, :] * 4 + aji[None, :] * 8 + sub * 16 + sub.T * 32)
        upper = np.triu(np.ones((len(r), len(r)), dtype=bool), 1)  # j < k
        counts += np.bincount(table[code[upper]], minlength=16)
    return [int(x) for x in counts]


def unreached_out(n, edges, directed=True):
    """(count, id sum) of the nodes that reach no other node: no out-arc (directed) or no edge."""
    import numpy as np
    e = np.asarray(edges, dtype=np.int64).reshape(-1, 2)
    e = e[e[:, 0] != e[:, 1]]
    touched = np.zeros(n, dtype=bool)
    touched[e[:, 0]] = True
    if not directed:
        touched[e[:, 1]] = True
    dead = np.flatnonzero(~touched)
    return int(len(dead)), int(dead.sum())


def ask(cmd, env, cwd, path, proof, entries, spec=None, timeout=300):
    """Start a session, load `path`, and fetch the digest of each entry: {entry: digest or status}."""
    from session import Session
    s = Session(cmd, env=env, cwd=cwd)
    out = {}
    try:
        h, _, _ = s.request({"op": "hello", "protocol": 1}, timeout)
        if not h or not h.get("ok"):
            note = (h or {}).get("note") or s.stderr_tail(300)
            return {"_status": "not-installed" if "ModuleNotFound" in note or "no package called" in note else "error", "_note": note}
        ld, _, _ = s.request({"op": "load", "path": path, "format": "netedge1", "n": proof["n"], "m": proof["m"],
                              "directed": proof["directed"], "sha256": "", "bytes": os.path.getsize(path), "threads": 1}, timeout)
        keys = ("n", "m", "deg_sq", "out_sq") if proof["directed"] else ("n", "m", "deg_sq")
        if not ld or not ld.get("ok") or any(int(ld.get(k, -1)) != proof[k] for k in keys):
            return {"_status": "wrong-graph" if ld and ld.get("ok") else "error", "_note": str(ld)[:300]}
        for e in entries:
            if e not in h.get("entries", []):
                continue
            req = {"op": "call", "cell": f"oracle/{e}", "entry": e, "params": {}, "threads": 1, "repeats": 1, "keep": True}
            if spec and spec.get(e):
                req["spec"] = spec[e]
            ans, _, _ = s.request(req, timeout)
            if not ans or ans.get("status") != "ok":
                out[e] = {"_status": (ans or {}).get("status") or s.dead or "error", "_note": str((ans or {}).get("note", ""))[:200]}
                continue
            f, _, _ = s.request({"op": "fetch", "handle": ans["handle"]}, timeout)
            out[e] = (f or {}).get("digest") or {}
    finally:
        s.close()
    return out


def main():
    import run as R
    from rounds import load_candidate
    from session import graph_proof, scrubbed_env, thread_env
    import graphs as G
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--graphs", default="dgnm8,dkron8", help="comma-separated graph names (small: the census is n^3)")
    ap.add_argument("--tools", default="networkx,pyigraph,igraph,sna", help="comma-separated adapter names")
    ap.add_argument("--candidate", action="append", default=[], help="candidate directory (repeatable)")
    ap.add_argument("--entries", default="triad_census,closeness")
    ap.add_argument("--require", action="store_true", help="fail when a tool is not installed")
    ap.add_argument("--max-nodes", type=int, default=2048, help="refuse larger graphs (brute force)")
    ap.add_argument("--cache", default=os.environ.get("BENCH_CACHE", os.path.expanduser("~/.cache/net-oracles-bench")))
    a = ap.parse_args()
    gr = R.load_yaml("graphs.yaml")
    adapters = R.discover([])
    entries = a.entries.split(",")
    subjects = []
    for t in [x for x in a.tools.split(",") if x]:
        if t not in adapters:
            sys.exit("no adapter for: " + t)
        subjects.append((t, R.command(t, adapters[t]) + ["--session"], thread_env(1), None, None))
    for d in a.candidate:
        c = load_candidate(d)
        subjects.append((c["name"], c["cmd"], scrubbed_env(1), c["dir"], c["entries"]))
    bad, seen = [], 0
    for gname in a.graphs.split(","):
        path = G.materialize(gname, gr["graphs"][gname], gr["seed"], a.cache)
        n, directed, edges = common.read_edges(path)
        if n > a.max_nodes:
            sys.exit(f"{gname}: {n} nodes, above --max-nodes {a.max_nodes}")
        proof = graph_proof(path)
        want = {}
        if "triad_census" in entries and directed:
            want["triad_census"] = triad_census_brute(n, edges, directed)
            if sum(want["triad_census"]) != math.comb(n, 3):
                bad.append(f"{gname}: brute-force census sums to {sum(want['triad_census'])}, not {math.comb(n, 3)}")
        if "closeness" in entries:
            want["closeness"] = unreached_out(n, edges, directed)
        print(f"{gname}: n {n}, m {len(edges)}, {'directed' if directed else 'undirected'}", flush=True)
        if "triad_census" in want:
            print(f"  definition census {want['triad_census']}", flush=True)
        if "closeness" in want:
            print(f"  definition: {want['closeness'][0]} nodes reach no other node along out-arcs (id sum {want['closeness'][1]})")
        censuses = {}
        for name, cmd, env, cwd, spec in subjects:
            got = ask(cmd, env, cwd, path, proof, [e for e in entries if e in want], spec)
            if "_status" in got:
                line = f"  {name:18} {got['_status']}: {got['_note'][-160:]}"
                print(line, flush=True)
                if got["_status"] != "not-installed" or a.require:
                    bad.append(f"{gname} {name}: {got['_status']} {got['_note'][-160:]}")
                continue
            for e in want:
                d = got.get(e)
                if d is None:
                    print(f"  {name:18} {e}: not offered")
                    continue
                if "_status" in d:
                    print(f"  {name:18} {e}: {d['_status']} {d['_note']}")
                    if d["_status"] != "unsupported":
                        bad.append(f"{gname} {name} {e}: {d['_status']} {d['_note']}")
                    continue
                if e == "triad_census":
                    c = [int(x) for x in d.get("census", [])]
                    censuses[name] = c
                    ok = c == want[e]
                    seen += 1
                    print(f"  {name:18} triad_census {'equal to the definition' if ok else 'DIFFERS: ' + str(c)}", flush=True)
                    if not ok:
                        bad.append(f"{gname} {name} triad_census {c} vs definition {want[e]}")
                elif e == "closeness":
                    if "unreached" not in d:
                        print(f"  {name:18} closeness: no unreached keys in the digest (not checked)")
                        continue
                    got_u = (int(d["unreached"]), int(d["unreached_id_sum"]))
                    ok = got_u == want[e]
                    seen += 1
                    print(f"  {name:18} closeness unreached {got_u} {'= out-arcs' if ok else 'DIFFERS from the out-arc definition'}", flush=True)
                    if not ok:
                        bad.append(f"{gname} {name} closeness: unreached {got_u}, out-arc definition {want[e]}")
        if len({tuple(c) for c in censuses.values()}) > 1:
            bad.append(f"{gname}: the subjects' censuses differ from each other")
    for b in bad:
        print(f"::error title=bench oracle::{b}", flush=True)
    print(f"oracle: {seen} answers checked, {len(bad)} problems", flush=True)
    return 1 if bad or not seen else 0


if __name__ == "__main__":
    sys.exit(main())
