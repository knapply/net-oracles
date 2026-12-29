#!/usr/bin/env python3
"""Whether the NetworkX call that the manifest prints is the one that gives the numbers it stands beside.

    python3 scripts/printed_calls.py check [ENTRY ...]    # fail on a printed call that gives other numbers
    python3 scripts/printed_calls.py list                 # which calls can be run as printed, and what became of each

A reader who runs `nx.effective_size(G, weight = 'weight')`, as was printed for the weighted effective size, got other numbers than
the reference on every weighted network: the script names the nodes, and without them NetworkX takes another path (finding F025).
Each printed call that is an expression in the network alone is run here on the small networks of the corpus, on the graphs that a reader
would build of the edge list (BUILDS: with parallel edges or without, with self-loops or without, with the directions or without). It is
as printed where one of these gives the committed numbers on every network; where some numbers can be compared and none of the graphs
gives them all, it is a problem.

The words around a call are read in three ways. Words for a set or a graph that the harness takes the same way everywhere have
their Python here (GLOSSARY: "even nodes", "for every v"). Words that say which graph is meant ("H the undirected graph of the mutual weights")
name it (GRAPHS), and then that graph alone has to give the numbers. Other words after the call (an order, a flag, a halving) may
say how the numbers are made of the answer: numbers that differ beside them are no problem and are counted apart as `with words`.
An answer in another form than a list or a value by node (a dict of dicts, pairs, sets) is as printed where the committed numbers
are in it on every network, by one way of reading it out per network; where they are not, its form is not known: `no numbers`.
What still holds another name, a placeholder or a sentence is `not a call` and is counted. A call that needs a module which is not
installed was not tried: `no module`, a problem that names the module.

An entry of NetworkX that a finding names is never passed over in silence: where its call is not `as printed`, it has a line in
ledgers/printed_calls.tsv that says why nobody ran it, and a line that is no longer needed is a problem as well.

Needs the NetworkX of the lock and pandas, which prominent_group imports (harness/tools/locks/main.txt); scripts/tests/test_printed_calls.py plants a wrong call.
"""
from __future__ import annotations

import ast
import collections
import copy
import json
import math
import re
import signal
import sys
import warnings
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "harness"), str(ROOT)]
import common  # noqa: E402

GOLDEN = ROOT / "harness" / "golden" / "networkx"
MOST, SECONDS = 20, 2            # nodes of a network, time of a call
NAMES = {"G": "the network", "D": "the network, directed", "M": "the network with parallel edges", "H": "the graph that the words say", "n": "its nodes"}
BESIDE = {"E", "P", "NA"}        # what else a call may name: the edges as the file lists them, the ordered pairs of nodes with a tie, sorted, and no value
LEDGER = ROOT / "ledgers" / "printed_calls.tsv"
GLOSSARY = [                     # (words, Python)
    (r"MultiGraph ?[|/] ?MultiDiGraph", "G"), (r"nx\.Graph\(G\) \| nx\.DiGraph\(G\)", "G"), (r"(?<![\w.])DiGraph\(G\)", "nx.DiGraph(G)"), (r"\bG_sorted\b", "G"),
    (r"\beven nodes\b|(?<=, )even(?=, )", "list(range(0, n, 2))"), (r"(?<=, )thirds(?=[,)])", "list(range(0, n, 3))"),
    (r"^(\S*nx\..*\)) for every (v|s|t)\b", r"[\1 for \2 in range(n)]"),
    (r"^(\S*nx\..*\)) for every pair u < v\b", r"[\1 for u in range(n) for v in range(u + 1, n)]"),
    (r"^(nx\..*\)) / number of distinct neighbours other than the node\b", r"[\1[v] / (len(set(H[v]) - {v}) or NA) for v in range(n)]"),
    (r"^(nx\..*\[\(u, v\)\]) for every edge$", r"[\1 for u, v in E]"),
    (r"^(nx\..*)(\[u\]\[v\]) for every ordered pair of adjacent nodes$", r"[x\2 for x in [\1] for u, v in P]"),
]
GRAPHS = [                       # (words, the graphs they mean: a pattern of the names of `builds`)
    (r"H the undirected graph of the mutual weights z_ij = a_ij \+ a_ji \(parallel ties added up, a self-loop once\), each tie of weight 1|H as in effective_size\b", "^mutual, each tie of weight 1$"),
    (r"H the undirected graph of the mutual weights z_ij = a_ij \+ a_ji \(parallel ties added up, a self-loop once\)", "^mutual$"),
    (r"H the simple graph with the heaviest of parallel edges", "^simple, heaviest,.*its directions$"),
    (r"G without weights|G the simple Graph or DiGraph without weights", "^without weights,.*its directions$"),
    (r"the weight of a pair the number of its parallel edges", "^simple, counted,.*its directions$"),
    (r"the weight of a pair the sum of its parallel edges' weights|D with the parallel arcs of a pair as one arc of their summed weight|"
     r"G the graph whose edges have the summed weight of the parallel ones( \(the function takes no multigraph\))?|"
     r"parallel edges, which the function does not take, as one edge with the sum of their weights", "^simple, summed,.*its directions$"),
    (r"(on |G )?the simple undirected graph without (self-)?loops", "^simple,.*no loops, undirected$"),
    (r"on the simple undirected graph", "^simple,.*undirected$"), (r"on the simple ((di)?graph|Graph or DiGraph|DiGraph)", "^simple,.*its directions$"),
    (r"(on |G )the multigraph, each edge of weight 1|graph read without weights", "^parallel, each edge of weight 1,.*its directions$"),
    (r"on the multigraph", "^parallel, (no )?loops, its directions$"),
]
OTHERS = {"label", "group", "value", "community", "len", "capacity", "bipartite"}      # attributes that the scripts set themselves
SAFE = {"len", "list", "sorted", "min", "max", "sum", "range", "set", "dict", "float", "int", "tuple"}


def python(call: str) -> str | None:
    """The text as Python where it names nothing but NetworkX and the network; None where it is a sentence or names more."""
    text = call.replace(" = ", "=")
    try:
        tree = ast.parse(text, mode="eval")
    except (SyntaxError, ValueError):
        return None
    bound = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store)}
    names = {x.id for x in ast.walk(tree) if isinstance(x, ast.Name)} - bound
    if any(isinstance(x, ast.Constant) and x.value in OTHERS for x in ast.walk(tree)):
        return None
    if "nx" not in names or not names & set(NAMES) or names - set(NAMES) - BESIDE - SAFE - {"nx"} or not any(isinstance(x, ast.Call) for x in ast.walk(tree)):
        return None
    return text


def readable(call: str) -> tuple[str, str, str] | None:
    """(the call as Python, the graphs it is asked on as a pattern of the names of `builds`, the words that are left); None where
    there is no call to run. A call is the longest beginning of the text that is one; H has to be said."""
    for words, code in GLOSSARY:
        call = re.sub(words, code, call)
    ends = [len(call), *(m.start() for m in reversed(list(re.finditer(r"[,;:]? ", call))))]
    # `nx.f(H), H the graph ...`: a call and the next word read as a pair, which is no call unless it is all of the text
    text, rest = next(((t, call[i:]) for i in ends if (t := python(call[:i])) and (i == len(call) or not isinstance(ast.parse(t, mode="eval").body, ast.Tuple))),
                      (None, ""))
    if text is None:
        return None
    graphs = ""
    for words, which in GRAPHS:
        if m := re.search(words, rest):
            graphs, rest = which, rest[:m.start()] + rest[m.end():]
            break
    if not graphs and re.search(r"\bH\b", text):
        return None
    return text, graphs, rest.strip(" ,;:")


def builds(fx, nx) -> dict:
    """{name: graph}: what a reader may make of the edge list."""
    given_weights = fx.weights if fx.weights is not None else [1.0] * len(fx.src)
    rows = [(int(a), int(b), float(w)) for a, b, w in zip(fx.src, fx.tgt, given_weights)]
    out, ends = {}, [(int(a), int(b)) if fx.directed else (min(int(a), int(b)), max(int(a), int(b))) for a, b in zip(fx.src, fx.tgt)]
    for form in ("parallel", "simple", "parallel where a pair has more than one edge"):
        many = form == "parallel" or form != "simple" and len(set(ends)) < len(ends)
        for loops in (True, False):
            for given in (True, False):
                directed = given and bool(fx.directed)
                kind = {(True, True): nx.MultiDiGraph, (True, False): nx.MultiGraph, (False, True): nx.DiGraph, (False, False): nx.Graph}[many, directed]
                g = kind()
                g.add_nodes_from(range(fx.n))
                g.add_weighted_edges_from((a, b, w) for a, b, w in rows if loops or a != b)
                out[f"{form}, {'loops' if loops else 'no loops'}, {'its directions' if given else 'undirected'}"] = g
    pairs = collections.defaultdict(list)
    for (a, b), (_a, _b, w) in zip(ends, rows):
        pairs[a, b].append(w)
    for name, weight in (("simple, heaviest", max), ("simple, counted", len), ("simple, summed", sum), ("without weights", None)):
        for loops in (True, False):
            for given in (True, False):
                g = nx.DiGraph() if given and fx.directed else nx.Graph()
                g.add_nodes_from(range(fx.n))
                # where the directions go, the two arcs of a pair fall together and the last one stands
                g.add_edges_from((a, b, {"weight": float(weight(ws))} if weight else {}) for (a, b), ws in pairs.items() if loops or a != b)
                out[f"{name}, {'loops' if loops else 'no loops'}, {'its directions' if given else 'undirected'}"] = g
    if any(w != 1 for _a, _b, w in rows):
        for given in (True, False):
            g = (nx.MultiDiGraph if given and fx.directed else nx.MultiGraph)()
            g.add_nodes_from(range(fx.n))
            g.add_weighted_edges_from((a, b, 1.0) for a, b, _w in rows)
            out[f"parallel, each edge of weight 1, {'its directions' if given else 'undirected'}"] = g
    else:
        out |= {f"parallel, each edge of weight 1, {d}": out[f"parallel, loops, {d}"] for d in ("its directions", "undirected")}
    for name, weighted in (("mutual", True), ("mutual, each tie of weight 1", False)):
        g = nx.Graph()
        g.add_nodes_from(range(fx.n))
        for a, b, w in rows:                     # an undirected tie is a_ij and a_ji, a loop is one
            more = (w if weighted else 1.0) * (1 if fx.directed or a == b else 2)
            g.add_edge(a, b, z=g[a][b]["z"] + more if g.has_edge(a, b) else more)
        out[name] = g
    return out


def plain(made: dict) -> dict:
    """The graphs that a reader builds of a call without words: those that keep the weights as the file gives them."""
    return {k: g for k, g in made.items() if re.match("(parallel|simple|parallel where .*), (no )?loops, ", k)}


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


def by_edge(x, ties: list, pairs: list) -> list[list]:
    """A dict by pair of nodes, or by node and then by node, as a value file of edges has it: one value for each edge in the order
    of the file, and one for each ordered pair with a tie."""
    out = []
    for asked in (ties, pairs):
        run, way = collections.Counter(), []
        for a, b in asked:
            i = run[a, b]
            run[a, b] += 1
            found = [x[k] for k in ((a, b), (b, a), (a, b, i), (b, a, i)) if k in x] or (
                [x[a][b]] if isinstance(x.get(a), dict) and b in x[a] else [])
            if not found:
                return out
            way.append(found[0])
        out.append(way)
    return out


def unfolded(x, n: int, depth: int = 0, ties: list | None = None, pairs: list | None = None) -> list[list[float]]:
    """The numbers in an answer of another form (a dict of dicts, pairs, sets, words as keys), in the orders that a value file may
    hold them: as they come, by key, with the keys, by group of nodes, and by edge. For an answer that `numbers` does not take: where one of them is the
    committed list the call is as printed, and where none is, the form is not known and nothing is said."""
    if depth > 4:
        return []
    if isinstance(x, (bool, int, float)) or hasattr(x, "dtype") and not getattr(x, "ndim", 1):
        return [[float(x)]]
    if hasattr(x, "nodes") or isinstance(x, (str, bytes)):
        return []
    if hasattr(x, "toarray"):
        x = x.toarray()
    ways = []
    if isinstance(x, dict):
        by_key = sorted(x) if len({type(k) for k in x}) == 1 else list(x)
        ways = [[x[k] for k in x], [x[k] for k in by_key], [v for k in by_key for v in (k, x[k])]]
        if not depth and x and ties:
            ways += by_edge(x, ties, pairs or [])
    elif isinstance(x, (set, frozenset)):
        ways = [sorted(x)]
    else:
        try:
            ways = [list(x)]
        except TypeError:
            return []
    out = []
    if not depth and not isinstance(x, dict) and all(isinstance(y, (set, frozenset, list)) for y in ways[0]):
        at = {v: i for i, y in enumerate(ways[0]) for v in y}               # groups of nodes: the number of each node's group
        if set(at) == set(range(n)) and sum(map(len, ways[0])) == n:
            out.append([float(at[v]) for v in range(n)])
    for way in ways:
        parts = [unfolded(y, n, depth + 1) for y in way]
        if all(parts):
            for i in range(max(map(len, parts), default=0)):
                flat = [z for part in parts for z in part[min(i, len(part) - 1)]]
                if flat not in out:
                    out.append(flat)
    return out


def close(got, want, rel: float, abs_: float) -> bool:
    return len(got) == len(want) and all(x == y or (x != x and y != y) or abs(x - y) <= abs_ + rel * max(abs(x), abs(y)) < math.inf for x, y in zip(got, want))


def edges(fx) -> tuple[list, list]:
    """(the edges as the file lists them, the ordered pairs of nodes with a tie, sorted)"""
    ties = list(zip(map(int, fx.src), map(int, fx.tgt)))
    return ties, sorted({*ties, *(() if fx.directed else ((b, a) for a, b in ties))})


class NoModule(Exception):
    """The call needs a module that is not installed: it was not tried, which is not the same as a call without numbers."""


def called(text: str, g, n: int, nx, fx, form=numbers):
    """The numbers of the call on a graph; None where it raises, takes too long or gives no numbers. `form` takes them of the answer.
    A module that is not there is told (NoModule)."""
    def late(*_):
        raise TimeoutError
    beside = dict(zip(("E", "P"), edges(fx)), NA=math.nan)
    g = copy.deepcopy(g)                # some calls change their graph (the swaps); g.copy() would give the neighbours another order
    was = signal.signal(signal.SIGALRM, late)
    signal.alarm(SECONDS)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return form(eval(text, {"nx": nx, "G": g, "D": g, "M": g, "H": g, "n": n, **beside}), n)      # noqa: S307 (the repository's own manifest)
    except ModuleNotFoundError as e:
        raise NoModule(e.name or str(e)) from e
    except Exception:                                   # noqa: BLE001 (a refusal of the tool is no other number)
        return None
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, was)


def verdict(call: str, spec: dict, networks: list, wanted, nx) -> tuple[str, str]:
    """(as printed | other numbers | with words | no numbers | not a call | no module, what was seen). networks: [(name, fixture, builds)]; wanted(name):
    the committed numbers there, or None."""
    read = readable(call)
    if read is None:
        return "not a call", ""
    text, graphs, words = read
    tol, left, shown, unlike, seen, first = spec.get("tolerance") or {}, None, set(), set(), 0, ""
    rel, abs_ = max(1e-7, float(tol.get("rel", 0))), max(1e-9, float(tol.get("abs", 0)))
    none = ((spec.get("oracles") or {}).get("networkx") or {}).get("undefined_on") or ()
    for name, fx, made in networks:
        want = wanted(name)
        made = {k: g for k, g in made.items() if re.search(graphs, k)} if graphs else plain(made)
        if want is None or fx.n < 2 or name in none:             # no second node to name, by the harness's own rule no value, or none of NetworkX
            continue
        def form(x, n, want=want):
            """The numbers; of an answer in another form the committed ones where they are in it, else the word that it has another."""
            x = list(x) if hasattr(x, "__next__") else x       # it is read twice
            v = numbers(x, n)
            if v is not None and len(v) == len(want):
                return v
            return next((v for v in unfolded(x, n, 0, *edges(fx)) if close(v, want, rel, abs_)), "another form")
        try:
            said = {k: called(text, g, fx.n, nx, fx, form) for k, g in made.items()}
        except NoModule as e:
            return "no module", str(e)
        unlike |= {k for k, v in said.items() if v == "another form"}
        got = {k: v for k, v in said.items() if isinstance(v, list)}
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
    if left and not (left := left & shown - unlike):          # refused where it is right, or in a form that is not known somewhere
        return "no numbers", ""
    return ("as printed", f"{sorted(left)[0]}, {seen} networks") if left else ("with words" if words else "other numbers", words or first)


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


def named(manifest: dict, findings: list[dict]) -> dict[str, list[str]]:
    """{entry: the findings on NetworkX that name it}: by its measure, or in the block that NetworkX has in the manifest."""
    ours, out = {f["id"]: f["measure"] for f in findings if f["tool"] == "networkx"}, {}
    for e, spec in manifest.items():
        if block := spec["oracles"].get("networkx"):
            said = set(re.findall(r"\bF\d{3}\b", json.dumps(block)))
            if ids := sorted(i for i, m in ours.items() if m == e or i in said):
                out[e] = ids
    return out


def silent(got: dict, names: dict, listed: dict) -> list[str]:
    """What the ledger says against the verdicts: an entry of a finding whose call was not held to its numbers has a line, and no other."""
    missing = {e for e in names if e in got and got[e][0] not in ("as printed", "other numbers", "no module")}
    return ([f"{e}: {', '.join(names[e])} names it and its printed call is `{got[e][0]}`: make it one that runs, or say in {LEDGER.name} why not"
             for e in sorted(missing - set(listed))]
            + [f"{LEDGER.name}: {e}: its call is run, or no finding names it: remove the line" for e in sorted(set(listed) & set(got) - missing) if got[e][0] != "no module"]
            + [f"{LEDGER.name}: {e}: no entry of NetworkX" for e in sorted(set(listed) - set(got))])


def ledger(path: Path = LEDGER) -> dict[str, str]:
    rows = [ln.split("\t") for ln in path.read_text(encoding="utf-8").splitlines() if ln and not ln.startswith("#")][1:]
    if bad := [r[0] for r in rows if len(r) != 2 or not r[1].strip()] or [e for e, k in collections.Counter(r[0] for r in rows).items() if k > 1]:
        raise SystemExit(f"{path}: {bad[0]}: takes entry and reason, once")
    return dict(rows)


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
    lost = {e: why for e, (k, why) in got.items() if k == "no module"}
    for e, why in lost.items():
        print(f"PROBLEM {e}: the printed call was not tried: the module {why} is not installed here")
    quiet = [] if argv[1:] else silent(got, named(common.load_manifest(), json.loads((ROOT / "data" / "findings.json").read_text())), ledger())
    for x in quiet:
        print("PROBLEM", x)
    print("printed calls of NetworkX:", ", ".join(f"{k} {c}" for k, c in sorted(collections.Counter(k for k, _w in got.values()).items())))
    return 1 if bad or quiet or lost else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
