"""Shared pieces of the known-answer tests: the catalog reader, an exact
brute-force reference (Fractions, no formulas from known.py), and the
comparison loop that K1 and K2 run for an adapter."""

from __future__ import annotations

import tomllib
import unittest
from collections import deque
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

from runner import known

CATALOG = Path(known.__file__).resolve().parent / "catalog"


def load_catalog():
    graphs = tomllib.loads((CATALOG / "graphs.toml").read_text())
    rows = tomllib.loads((CATALOG / "known.toml").read_text())["known"]
    return graphs, rows


def decode(v):
    """TOML value -> Fraction or list of Fractions."""
    if isinstance(v, list):
        return [known.flat(x)[0] for x in v]
    return known.flat(v)[0]


# ---------------------------------------------------------- brute force

def adjacency(n, edges):
    adj = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    return adj


def bfs(adj, s):
    dist, sigma, order, pred = {s: 0}, {s: 1}, [], {s: []}
    q = deque([s])
    while q:
        v = q.popleft()
        order.append(v)
        for w in adj[v]:
            if w not in dist:
                dist[w] = dist[v] + 1
                sigma[w], pred[w] = 0, []
                q.append(w)
            if dist[w] == dist[v] + 1:
                sigma[w] += sigma[v]
                pred[w].append(v)
    return dist, sigma, order, pred


def det(rows):
    a = [[F(x) for x in r] for r in rows]
    n, d = len(a), F(1)
    for i in range(n):
        p = next((r for r in range(i, n) if a[r][i] != 0), None)
        if p is None:
            return F(0)
        if p != i:
            a[i], a[p] = a[p], a[i]
            d = -d
        d *= a[i][i]
        for r in range(i + 1, n):
            f = a[r][i] / a[i][i]
            for c in range(i, n):
                a[r][c] -= f * a[i][c]
    return d


def solve(a, b):
    n = len(a)
    m = [[F(x) for x in row] + [F(y)] for row, y in zip(a, b)]
    for i in range(n):
        p = next(r for r in range(i, n) if m[r][i] != 0)
        m[i], m[p] = m[p], m[i]
        piv = m[i][i]
        m[i] = [x / piv for x in m[i]]
        for r in range(n):
            if r != i and m[r][i] != 0:
                f = m[r][i]
                m[r] = [x - f * y for x, y in zip(m[r], m[i])]
    return [m[i][n] for i in range(n)]


def strong(n, arcs, gone=frozenset()) -> bool:
    """Whether the nodes outside `gone` all reach each other along the arcs."""
    left = [v for v in range(n) if v not in gone]
    for flip in (False, True):
        nxt = [[] for _ in range(n)]
        for u, v in arcs:
            nxt[v if flip else u].append(u if flip else v)
        seen, todo = {left[0]}, [left[0]]
        while todo:
            for v in nxt[todo.pop()]:
                if v not in seen and v not in gone:
                    seen.add(v)
                    todo.append(v)
        if len(seen) < len(left):
            return False
    return True


def connectivity(n, edges, directed=False) -> tuple[int, int]:
    """(node, edge) connectivity by definition, for two nodes or more. Node: the fewest nodes whose
    removal leaves a graph not (strongly) connected, n - 1 where no set does. Edge: the fewest arcs
    that leave a set of nodes, over every set, up to 13 nodes; above, the fewest edges whose
    removal disconnects, tried in sets of 0, 1, 2, ... (few are enough on the larger families)."""
    both = lambda es: list(es) if directed else [*es, *((v, u) for u, v in es)]   # noqa: E731
    arcs = both(edges)
    node = next((k for k in range(n - 1) for c in combinations(range(n), k) if not strong(n, arcs, set(c))), n - 1)
    if n > 13:
        edge = next(k for k in range(len(edges) + 1) for c in combinations(edges, k)
                    if not strong(n, both([e for e in edges if e not in c])))
    else:
        edge = min(sum(1 for u, v in arcs if mask >> u & 1 and not mask >> v & 1) for mask in range(1, (1 << n) - 1))
    return node, edge


def brute_directed(n, edges) -> dict:
    """The measures of the directed families by definition: two nodes are in one strong component when
    each reaches the other."""
    out = [[v for u, v in edges if u == s] for s in range(n)]
    reach = []
    for s in range(n):
        seen, todo = {s}, [s]
        while todo:
            for v in out[todo.pop()]:
                if v not in seen:
                    seen.add(v)
                    todo.append(v)
        reach.append(seen)
    groups = {frozenset(v for v in reach[u] if u in reach[v]) for u in range(n)}
    node, edge = connectivity(n, edges, True)
    return {"strong_components": sorted((len(g) for g in groups), reverse=True),
            "node_connectivity": node, "edge_connectivity": edge}


def tarjan(n, edges, down_nodes, down_arcs, stale) -> tuple[list[int], int]:
    """Component sizes by Tarjan's method, nodes and arcs taken upwards or downwards; `stale` plants the
    missing test: a low number is taken from a node whose component is already finished. Returns the
    sizes and the number of nodes the search put in no component."""
    out = [sorted((v for u, v in edges if u == s), reverse=down_arcs) for s in range(n)]
    index, low, stack, sizes = {}, {}, [], []

    def visit(u):
        index[u] = low[u] = len(index)
        stack.append(u)
        for v in out[u]:
            if v not in index:
                visit(v)
                low[u] = min(low[u], low[v])
            elif stale or v in stack:
                low[u] = min(low[u], index[v])
        if low[u] == index[u]:
            i = stack.index(u)
            sizes.append(len(stack) - i)
            del stack[i:]
    for s in sorted(range(n), reverse=down_nodes):
        if s not in index:
            visit(s)
    return sorted(sizes, reverse=True), len(stack)


def brute(n, edges) -> dict:
    """Every measure of known.MEASURES computed by definition, exactly (None
    where undefined by the conventions of known.py)."""
    adj = adjacency(n, edges)
    nbr = [set(a) for a in adj]
    out = {"node_count": n, "edge_count": len(edges)}
    out["density"] = known.NAN if n < 2 else F(len(edges), n * (n - 1) // 2)
    if n == 1:
        out["density_loops"] = F(len(edges), 1)
    deg = [len(a) for a in adj]
    out["degree"] = deg
    seen, comps = set(), []
    for s in range(n):
        if s not in seen:
            d = bfs(adj, s)[0]
            seen |= set(d)
            comps.append(len(d))
    out["connected_components"] = sorted(comps, reverse=True)
    D = [bfs(adj, s) for s in range(n)]
    connected = len(comps) == 1
    ecc = [max(D[s][0].values()) for s in range(n)]
    if connected:
        out["eccentricity"] = ecc
        out["diameter"], out["radius"] = max(ecc), min(ecc)
        tot = sum(sum(D[s][0].values()) for s in range(n))
        if n > 1:
            out["mean_distance"] = F(tot, n * (n - 1))
            out["closeness"] = [F(n - 1, sum(D[s][0].values())) for s in range(n)]
    out["harmonic_centrality"] = [sum((F(1, d) for d in D[s][0].values() if d), F(0)) for s in range(n)]
    bc = [F(0)] * n
    for s in range(n):
        dist, sigma, order, pred = D[s]
        delta = {v: F(0) for v in order}
        for w in reversed(order):
            for v in pred[w]:
                delta[v] += F(sigma[v], sigma[w]) * (1 + delta[w])
            if w != s:
                bc[w] += delta[w]
    bc = [x / 2 for x in bc]
    out["betweenness_raw"] = bc
    if n >= 3:
        out["betweenness_normalized"] = [x / F((n - 1) * (n - 2), 2) for x in bc]
    tri = [sum(1 for a, b in combinations(nbr[v], 2) if b in nbr[a]) for v in range(n)]
    out["triangles"] = tri
    loc = [F(2 * tri[v], deg[v] * (deg[v] - 1)) if deg[v] > 1 else F(0) for v in range(n)]
    out["local_clustering"] = loc
    triples = sum(d * (d - 1) // 2 for d in deg)
    out["transitivity"] = F(sum(tri), triples) if triples else F(0)
    out["average_clustering"] = sum(loc, F(0)) / n
    # core numbers by peeling
    core, alive, k = [0] * n, set(range(n)), 0
    dd = dict(enumerate(deg))
    while alive:
        v = min(alive, key=lambda x: dd[x])
        k = max(k, dd[v])
        core[v] = k
        alive.remove(v)
        for w in adj[v]:
            if w in alive:
                dd[w] -= 1
    out["coreness"] = core
    # pagerank: p = (1-d)/n + d (sum over neighbours p_u/deg_u + dangling mass / n)
    d = known.DAMPING
    a = [[F(0)] * n for _ in range(n)]
    for i in range(n):
        a[i][i] += 1
        for u in range(n):
            share = F(1, deg[u]) if deg[u] else F(1, n)
            if deg[u] == 0 or i in nbr[u]:
                a[i][u] -= d * share
    out["pagerank"] = solve(a, [(1 - d) / n] * n)
    if n > 1:
        out["node_connectivity"], out["edge_connectivity"] = connectivity(n, edges)
    lap = [[F(deg[i]) if i == j else F(-1 if j in nbr[i] else 0) for j in range(n)] for i in range(n)]
    out["number_of_spanning_trees"] = int(det([r[1:] for r in lap[1:]])) if n > 1 else 1
    return out


# ------------------------------------------------------ adapter runs

def compare(want_row, got_values):
    """None when equal under the row's tolerance, else a reason string."""
    want = known.flat(decode(want_row["value"]))
    if len(got_values) != len(want):
        return f"shape: got {len(got_values)} values, want {len(want)}"
    tol = float(want_row["tol"])
    for i, (g, w) in enumerate(zip(got_values, want)):
        if not known.within(g, w, tol):
            return f"value[{i}]: got {g!r}, want {float(w)!r} ({w}), tol {tol}"
    return None


def run_adapter(adapter, only=None):
    """Runs every known row on `adapter`; returns a list of dicts with
    graph, measure, family, status in ok / mismatch / unsupported / error."""
    graphs, rows = load_catalog()
    family_of = {gid: fam for fam, _, gid in known.all_graphs()}
    handles = {}
    results = []
    for row in rows:
        gid = row["graph"]
        if only and row["measure"] not in only:
            continue
        if gid not in handles:
            g = graphs[gid]
            handles[gid] = adapter.prepare({"id": gid, "n": g["n"], "source": g["source"], "params": g["params"],
                                           "directed": g["directed"]})
        h = handles[gid]
        r = {"graph": gid, "family": family_of[gid], "measure": row["measure"], "detail": ""}
        try:
            native = adapter.measure(row["entry"], row["settings"], h)
            r["status"] = "ok"
            reason = compare(row, adapter.values(row["entry"], native, h))
            if reason:
                r["status"], r["detail"] = "mismatch", reason
        except adapter.Unsupported as e:
            r["status"], r["detail"] = "unsupported", str(e)
        except Exception as e:  # noqa: BLE001
            r["status"], r["detail"] = "error", f"{type(e).__name__}: {e}"
        results.append(r)
    return results


def summary(results) -> str:
    fams = sorted({r["family"] for r in results})
    meas = sorted({r["measure"] for r in results})
    n = lambda st: sum(1 for r in results if r["status"] == st)
    return (f"{len(fams)} families x {len(meas)} measures, {len(results)} cells over "
            f"{len({r['graph'] for r in results})} graphs: ok {n('ok')}, mismatch {n('mismatch')}, "
            f"unsupported {n('unsupported')}, error {n('error')}")


class AdapterCase(unittest.TestCase):
    adapter = None
    # (graph glob or measure) pairs documented as convention differences
    documented: dict = {}

    def check(self):
        res = run_adapter(self.adapter)
        print("\n" + summary(res))
        bad = [r for r in res if r["status"] in ("mismatch", "error")
               and (r["family"], r["measure"]) not in self.documented]
        for r in bad:
            print("FAIL", r["graph"], r["measure"], r["detail"])
        self.assertEqual(bad, [], f"{len(bad)} disagreements")
        self.assertTrue(any(r["status"] == "ok" for r in res))
        return res
