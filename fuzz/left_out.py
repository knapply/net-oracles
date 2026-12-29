"""Which entries a script answers from a network without its loops, or with an undirected edge as two arcs, and what the
tool says when it gets the network as it is.

    python fuzz/left_out.py [SCRIPT ...]    one line an entry, tool and function: what was left out, and the outcome

A user who runs the call printed for a value must get that value. A script that takes the loops out before it asks, or
makes arcs of the edges, asks something else than the call says, unless the call says so too. Each script of a tool
that is a Python library (NetworkX, graphblas-algorithms, python-igraph, rustworkx) is asked for its entries on small
networks with loops; every call into the tool is read, and where the network in it has lost its loops or its
direction the call is made once more with them. The outcome is one of

    same      the tool leaves them out itself: nothing is hidden
    refuses   the tool takes no such network: the script had to
    differs   the tool answers something else, and the call has to say what the script did, or a row of
              harness/left_out.tsv, whose words the page of the measure or of the tool prints

An auxiliary network, whose nodes or edges are not those of the network, is not compared."""
import collections
import copy
import importlib
import itertools
import math
import os
import random
import re
import signal
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORACLES = ROOT / "harness" / "oracles"
sys.path[:0] = [p for p in (str(ORACLES), str(ROOT / "harness"), str(ROOT), str(ROOT / "scripts")) if p not in sys.path]
import left_out_rows  # noqa: E402
SCRIPTS = ("*networkx_oracle.py", "*pyigraph_oracle.py", "*rustworkx_oracle.py", "graphblas_oracle.py")
# rewiring sends its work to processes of its own, and the file readers get a file
NOT_WATCHED = {"rewiring_networkx_oracle.py", "io_formats_networkx_oracle.py", "io_formats_pyigraph_oracle.py"}
SECONDS = 5             # for the calls of one entry on one network of at most seven nodes
# the words of a call that say so
SAYS = {"loops": re.compile(r"\bsimple\b|simplif|simplify|loop|distinct nodes|DAG|acyclic|a < b|projection", re.I),
        "arcs": re.compile(r"each way|both ways|both directions|two arcs|arc of each|DAG|a < b|DiGraph|digraph|\bdirected|to_directed|symmetri[cs]", re.I)}
# loops and edges with weights that tell them apart; the last has no parallel edges, which many functions refuse
NETWORKS = {
    "ring": (6, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (0, 2), (0, 1), (1, 1), (4, 4)]),
    "plain": (6, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (0, 2), (1, 1), (4, 4)]),
    "order": (6, [(0, 1), (0, 2), (1, 3), (2, 3), (3, 4), (3, 5), (4, 5), (3, 3)]),
    "bipartite": (6, [(0, 3), (0, 4), (1, 3), (1, 5), (2, 4), (2, 5), (1, 1)]),
}
WEIGHTS = (3.0, 7.0, 2.0, 6.0, 5.0, 4.0, 1.5, 2.5, 3.5, 8.0, 9.0)


def networks():
    import common
    for (name, (n, edges)), directed, weighted in itertools.product(NETWORKS.items(), (False, True), (False, True)):
        if directed and name != "order":
            edges = [*edges, edges[2][::-1]]            # a pair joined both ways
        w = list(WEIGHTS[:len(edges)]) if weighted else None
        tags = sorted(common.structure_tags(n, list(edges), directed, w, None) | {"directed" if directed else "undirected"})
        yield common.Fixture(f"{name}_{directed}_{weighted}", n, directed, weighted, tags, [a for a, _ in edges], [b for _, b in edges], w)


class Slow(BaseException):         # no `except Exception` of a script holds it
    pass


def plain(x, depth=0):
    """A result as numbers, words and lists of them, so that two can be compared; None where it cannot be read."""
    if x is None or isinstance(x, (bool, str, int)):
        return x
    if hasattr(x, "tolist"):
        return plain(x.tolist(), depth + 1)
    if hasattr(x, "toarray"):
        return plain(x.toarray(), depth + 1)
    if isinstance(x, float):
        return "nan" if x != x else x
    if depth > 6:
        return None
    if isinstance(x, dict) or hasattr(x, "items"):
        return sorted(([repr(plain(k, depth + 1)), plain(v, depth + 1)] for k, v in x.items()), key=lambda p: p[0])
    if isinstance(x, (set, frozenset)):
        return sorted((plain(v, depth + 1) for v in x), key=repr)
    if hasattr(x, "membership"):
        return plain(list(x.membership), depth + 1)
    if hasattr(x, "value"):
        return plain(x.value, depth + 1)
    if hasattr(x, "__iter__"):
        return [plain(v, depth + 1) for v in itertools.islice(x, 5000)]
    return f"<{type(x).__name__}>"


def alike(a, b) -> bool:
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(map(alike, a, b))
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b)) < math.inf
    return a == b


class Library:
    """How one tool holds a network: `edges` with their attributes, and the same network with more or other edges."""

    def __init__(self, tool):
        self.tool = tool

    def is_graph(self, g) -> bool:
        if self.tool == "networkx":
            import networkx as nx
            return isinstance(g, nx.Graph)
        if self.tool == "igraph":
            import igraph as ig
            return isinstance(g, ig.Graph)
        import rustworkx as rx
        return isinstance(g, (rx.PyGraph, rx.PyDiGraph))

    def read(self, g):
        """(directed, nodes, edges as (a, b, attribute)), None where the nodes are not 0 to n - 1."""
        if self.tool == "networkx":
            if not all(isinstance(v, int) for v in g):
                return None
            return g.is_directed(), sorted(g), list(g.edges(data=True))
        if self.tool == "igraph":
            return g.is_directed(), list(range(g.vcount())), [(e.source, e.target, e.attributes()) for e in g.es]
        return hasattr(g, "successors"), sorted(g.node_indexes()), [(a, b, x) for a, b, x in g.weighted_edge_list()]

    def looped(self, g, loops):
        h = copy.deepcopy(g) if self.tool != "igraph" else g.copy()
        for v, w in loops:
            if self.tool == "networkx":
                like = next((d for _, _, d in g.edges(data=True)), {})
                h.add_edge(v, v, **{k: w if isinstance(x, (int, float)) else x for k, x in like.items()})
            elif self.tool == "igraph":
                h.add_edges([(v, v)], attributes={k: [w] for k in g.es.attributes()})
            else:
                h.add_edge(v, v, w)
        return h

    def undirected(self, g):
        """(the network of `edges` without direction, the positions in `g` of the arcs its edges come from): one edge for
        each arc from the smaller to the larger node, or for each arc back where there is none."""
        arcs = self.read(g)[2]
        both = {(a, b) for a, b, _ in arcs}
        kept = [i for i, (a, b, _) in enumerate(arcs) if a <= b or (b, a) not in both]
        if self.tool == "networkx":
            import networkx as nx
            h = nx.MultiGraph() if g.is_multigraph() else nx.Graph()
            h.add_nodes_from(g.nodes(data=True))
            h.add_edges_from((*arcs[i][:2], dict(arcs[i][2])) for i in kept)
        elif self.tool == "igraph":
            import igraph as ig
            h = ig.Graph(n=g.vcount(), edges=[arcs[i][:2] for i in kept], directed=False,
                         edge_attrs={k: [arcs[i][2][k] for i in kept] for k in g.es.attributes()})
            for k in g.vs.attributes():
                h.vs[k] = g.vs[k]
        else:
            import rustworkx as rx
            h = rx.PyGraph()
            h.add_nodes_from(g.nodes())
            h.add_edges_from([arcs[i] for i in kept])
        return h, kept


def outcome(lib, f, g, h, args, kw, list_of):
    """What f answers on h, beside what it answers on g. `list_of`: a list with a number for each edge of g, for h."""
    def ask(x):
        m = lib.read(g)[2]
        def swap(y):
            if y is g:
                return x
            if x is h and isinstance(y, list) and len(y) == len(m) > 0 and isinstance(y[0], (int, float)):
                return list_of(y)
            return copy.deepcopy(y)
        return plain(f(*map(swap, args), **{k: swap(y) for k, y in kw.items()}))
    before = random.getstate()
    try:
        was = ask(g if lib.tool != "networkx" else g.copy())
        random.setstate(before)
        try:
            now = ask(h)
        except Slow:
            raise
        except Exception:
            return "refuses"
        return "same" if alike(was, now) else "differs"
    except Slow:
        raise
    except Exception:
        return None                 # the call itself fails: the script says so
    finally:
        random.setstate(before)


def watch(script: Path):
    """The script as a module whose calls into the tool are recorded in `seen` for the network `now[0]`."""
    now, seen, kept = [None], [], []
    busy = [False]

    def wrapped(f, name, lib):
        def call(*args, **kw):
            fx = now[0]
            if fx is not None and not busy[0] and sys._getframe(1).f_code.co_filename == str(script):
                busy[0] = True
                try:
                    for g in (*args, *kw.values()):
                        if lib.is_graph(g):
                            compare(f, name, lib, g, args, kw, fx, seen)
                finally:
                    busy[0] = False
            return f(*args, **kw)
        call.__name__ = name
        return call

    def wrap(m, names, lib):
        for k in names:
            f = getattr(m, k)
            kept.append((m, k, vars(m).get(k)))
            setattr(m, k, wrapped(f, k, lib))

    text = script.read_text()
    if re.search(r"^\s*import networkx", text, re.M):
        import networkx as nx
        importlib.import_module("networkx.algorithms.approximation")
        lib = Library("networkx")
        for m in [nx] + [m for k, m in sorted(sys.modules.items()) if k.startswith("networkx.") and k.split(".")[-1] in (
                "approximation", "community", "bipartite", "isomorphism", "flow", "connectivity", "quality", "link_prediction", "tournament")]:
            wrap(m, [k for k, f in vars(m).items() if not k.startswith("_") and (
                isinstance(f, types.FunctionType) or type(f).__name__ == "_dispatchable")], lib)
    if re.search(r"^\s*import igraph", text, re.M):
        import igraph as ig
        skip = {"copy", "simplify", "es", "vs", "ecount", "vcount", "degree", "strength", "get_edgelist", "get_eid", "neighbors", "successors",
                "predecessors", "incident", "summary", "is_directed", "is_simple", "is_dag", "adjacent", "are_adjacent", "are_connected"}
        wrap(ig.Graph, [k for k in dir(ig.Graph) if not k.startswith("_") and k not in skip and k[0].islower() and not k.startswith((
            "add_", "delete_", "to_", "as_", "write", "layout", "Read")) and callable(getattr(ig.Graph, k))
            and not isinstance(vars(ig.Graph).get(k), (classmethod, staticmethod))], Library("igraph"))
    if re.search(r"^\s*import rustworkx", text, re.M):
        import rustworkx as rx
        wrap(rx, [k for k, f in vars(rx).items() if not k.startswith("_") and callable(f) and not isinstance(f, type)], Library("rustworkx"))
    sys.modules.pop(script.stem, None)
    sys.path.insert(0, str(script.parent))
    try:
        module = importlib.import_module(script.stem)
    finally:
        sys.path.remove(str(script.parent))

    def restore():
        for m, k, f in reversed(kept):
            setattr(m, k, f) if f is not None else delattr(m, k)
        sys.modules.pop(script.stem, None)
    return module, now, seen, restore


def compare(f, name, lib, g, args, kw, fx, seen):
    read = lib.read(g)
    if read is None:
        return
    directed, nodes, edges = read
    pairs = {(a, b) if fx.directed else (min(a, b), max(a, b)) for a, b in zip(fx.src, fx.tgt) if a != b}
    held = {(a, b) if fx.directed else (min(a, b), max(a, b)) for a, b, _ in edges if a != b}
    if nodes != list(range(fx.n)) or held != pairs or fx.directed and not directed:
        return                      # another network than the one asked about
    loops = [(a, fx.weights[i] if fx.weighted else 1.0) for i, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a == b]
    if loops and not any(a == b for a, b, _ in edges):
        r = outcome(lib, f, g, lib.looped(g, loops), args, kw, lambda y: y + [w for _, w in loops])
        if r:
            seen.append((name, "loops", r))
    if directed and not fx.directed:
        h, kept = lib.undirected(g)
        r = outcome(lib, f, g, h, args, kw, lambda y: [y[i] for i in kept])
        if r:
            seen.append((name, "arcs", r))


def left_out(scripts) -> dict:
    """{(entry, tool, what): {function: the outcomes}} of the scripts, on every network they apply to."""
    import common
    areas = common.load_manifest_by_area()
    found = collections.defaultdict(lambda: collections.defaultdict(set))

    def late(*_):
        raise Slow
    old = signal.signal(signal.SIGALRM, late)
    os.chdir(ROOT / "harness")
    for script in scripts:
        module, now, seen, restore = watch(script)
        tool = getattr(module, "ORACLE", None)
        area = getattr(module, "AREA", None)
        try:
            wanted = areas if area is None else [area] if isinstance(area, str) else area
            for entry, spec in ((e, s) for a in wanted for e, s in areas[a].items()):
                if tool not in spec["oracles"] or not hasattr(module, "cell"):
                    continue
                for fx in networks():
                    if not common.applies(spec, fx) or common.declared_undefined(spec, tool, fx):
                        continue
                    seen.clear()
                    now[0] = fx
                    signal.setitimer(signal.ITIMER_REAL, SECONDS)
                    try:
                        module.cell(entry, spec, fx)
                    except (Slow, Exception):       # noqa: B014  (what the script refuses is not asked here)
                        pass
                    finally:
                        signal.setitimer(signal.ITIMER_REAL, 0)
                        now[0] = None
                    for name, what, r in seen:
                        found[entry, tool, what][name].add(r)
        finally:
            restore()
    signal.signal(signal.SIGALRM, old)
    return {k: {f: sorted(v) for f, v in sorted(fs.items())} for k, fs in found.items()}


def defined_without_loops(entries) -> dict:
    """{entry: whether its definition gives one value with the loops and without them}, on every network it applies to
    and has a value for on both; None where there is no definition to ask or it has none."""
    import common
    of = {e: (a, s) for a, es in common.load_manifest_by_area().items() for e, s in es.items()}
    out = {}
    for e in entries:
        area, spec = of[e]
        out[e] = None
        if "definition" not in spec["oracles"]:
            continue
        try:
            cell = importlib.import_module(f"{area}_definition_oracle").cell
        except ImportError:
            continue
        for fx in networks():
            if not common.applies(spec, fx) or common.declared_undefined(spec, "definition", fx):
                continue
            keep = [i for i, (a, b) in enumerate(zip(fx.src, fx.tgt)) if a != b]
            bare = common.Fixture(f"{fx.name}_bare", fx.n, fx.directed, fx.weighted, [t for t in fx.tags if t != "loops"],
                                  [fx.src[i] for i in keep], [fx.tgt[i] for i in keep], [fx.weights[i] for i in keep] if fx.weighted else None)
            try:
                a, b = plain(cell(e, spec, fx)), plain(cell(e, spec, bare))
            except Exception:       # noqa: BLE001  (declined on a network: nothing to compare)
                continue
            if a is None or b is None:
                continue
            out[e] = out[e] is not False and alike(a, b)
    return out


def said(what: str, spec: dict, tool: str) -> bool:
    return bool(SAYS[what].search(spec["oracles"][tool]["call"]))


def register() -> dict:
    """{(entry, tool, what): (found, words)} of harness/left_out.tsv."""
    return {(r["entry"], r["tool"], r["what"]): (r["found"], r["words"]) for r in left_out_rows.rows(ROOT)}


def misplaced(rows: list[dict], links: dict) -> list[str]:
    """The rows printed with another measure than the one their entry belongs to (`links`: scripts/agreement.py)."""
    due = [links.get((r["entry"], r["tool"]), left_out_rows.NO_MEASURE) for r in rows]
    return [f"harness/left_out.tsv: {r['entry']}/{r['tool']}: its measure is {m}, not {r['measure']}" for r, m in zip(rows, due)
            if r["measure"] != m]


def links(manifest: dict) -> dict:
    import json
    import agreement
    measures = {m["id"] for m in json.loads((ROOT / "data" / "measures.json").read_text())}
    return agreement.measure_links(manifest, measures, *agreement.load_map())


def problems(found: dict, manifest: dict, rows: dict, whole: bool = True) -> list[str]:
    """The entries whose tool answers otherwise on the network as it is, where neither the call nor a row says what was
    done; and the rows that nothing calls for (`whole`: every script was asked)."""
    other = {k: [f for f, v in fs.items() if "differs" in v] for k, fs in found.items()}
    open_ = {k for k, fs in other.items() if fs and not said(k[2], manifest[k[0]], k[1])}
    out = [f"{e}/{t}: {what} left out before {', '.join(other[e, t, what])}, and neither the call nor harness/left_out.tsv says so"
           for e, t, what in sorted(open_ - set(rows))]
    for (e, t, what), (how, words) in sorted(rows.items()):
        if t not in manifest.get(e, {"oracles": {}})["oracles"] or how not in ("run", "read") or what not in SAYS or not words:
            out.append(f"harness/left_out.tsv: {e}/{t}: no such side, or a word it does not know")
        elif said(what, manifest[e], t):
            out.append(f"harness/left_out.tsv: {e}/{t}: the call says it already")
        elif whole and how == "run" and (e, t, what) not in open_:
            out.append(f"harness/left_out.tsv: {e}/{t}: the tool answers the same on the network as it is")
    return out


def scripts_of(names=()) -> list[Path]:
    if names:
        return [(ORACLES / n).resolve() for n in names]
    return sorted({p.resolve() for s in SCRIPTS for p in ORACLES.glob(s) if p.name not in NOT_WATCHED})


if __name__ == "__main__":
    import common
    real, sys.stdout = sys.stdout, open(os.devnull, "w")
    got = left_out(scripts_of(sys.argv[1:]))
    M = common.load_manifest()
    without = defined_without_loops({e for (e, _, what), fs in got.items() if what == "loops" and any("differs" in v for v in fs.values())})
    rows = register()
    for (e, t, what), fs in sorted(got.items()):
        for f, v in fs.items():
            print(e, t, what, f, "+".join(v), "" if "differs" not in v else "said" if said(what, M[e], t) else "row" if (e, t, what) in rows else "UNSAID",
                  without.get(e, "") if "differs" in v and what == "loops" else "", sep="\t", file=real)
    bad = problems(got, M, rows, whole=not sys.argv[1:]) + misplaced(left_out_rows.rows(ROOT), links(M))
    print(*bad, f"{len(got)} entries and tools, {len(rows)} rows, {len(bad)} problems", sep="\n", file=real)
    sys.exit(1 if bad else 0)
