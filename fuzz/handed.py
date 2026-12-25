"""What the NetworkX scripts of harness/oracles hand to NetworkX, read off the calls themselves.

    python fuzz/handed.py [SCRIPT ...]      one JSON line a script and function: the treatments of parallel edges

Each script runs on two small networks, one directed, in which nodes 0 and 1 are joined four times with weights that
tell apart every way of making one edge of them: the first, last, least, largest, their sum and their number. Every
function of NetworkX that a script calls is wrapped, and a graph it gets from the script itself (not from NetworkX's
own code) is read before the call. The networks are written here, and nothing is taken from the scripts."""
import collections
import json
import os
import runpy
import sys
import tempfile
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
COPIES = (3.0, 7.0, 2.0, 6.0)
WAYS = {"first": 3.0, "last": 6.0, "least": 2.0, "largest": 7.0, "sum": 18.0, "number": 4.0, "one": 1.0}
REST = ((1, 2, 11.0), (2, 0, 13.0), (2, 3, 17.0), (3, 4, 19.0), (4, 0, 23.0))


def networks(directory: Path) -> None:
    for name, directed in (("arcs", True), ("edges", False)):
        rows = [(0, 1, COPIES[0]), *REST[:2], (0, 1, COPIES[1]), (0, 1, COPIES[2]), *REST[2:], (0, 1, COPIES[3])]
        (directory / name).mkdir(parents=True)
        (directory / name / "meta.json").write_text(json.dumps({"n": 5, "directed": directed, "weighted": True,
                                                                "tags": ["multi_edges", "weighted", *(["directed"] if directed else [])]}))
        (directory / name / "edges.csv").write_text("from,to,weight\n" + "".join(f"{a},{b},{w}\n" for a, b, w in rows))


def treatment(g) -> str | None:
    """How the graph holds the edges 0 - 1: all of them, one of a weight (WAYS, or 1 / the weight) or one without."""
    if not all(v in g for v in range(5)) or not g.has_edge(0, 1) or not g.has_edge(1, 2):
        return None                                 # not the network but something made of it
    held = [d for u, v, d in g.edges(data=True) if {u, v} == {0, 1}]
    if g.is_directed():
        held = [d for u, v, d in g.edges(data=True) if (u, v) == (0, 1)]
    if g.is_multigraph() and len(held) > 1:
        return "all" if len(held) == len(COPIES) else f"{len(held)} edges"
    values = {k: float(v) for k, v in held[0].items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    said = []
    for k, v in sorted(values.items()):
        said += [f"{w}" for w, x in WAYS.items() if v == x] + [f"1/{w}" for w, x in WAYS.items() if x != 1 and v == 1 / x]
    return "+".join(dict.fromkeys(said)) or ("one" if not values else "other")


def watch(script: Path, seen: dict) -> None:
    import networkx as nx
    where = [nx] + [m for k, m in sorted(sys.modules.items())
                    if k in ("networkx.algorithms.approximation", "networkx.algorithms.community", "networkx.algorithms.bipartite",
                             "networkx.algorithms.isomorphism", "networkx.algorithms.flow", "networkx.algorithms.connectivity")]
    made = {}

    def wrapped(f, name):
        def call(*args, **kw):
            if sys._getframe(1).f_code.co_filename == str(script):
                for x in (*args, *kw.values()):
                    if isinstance(x, nx.Graph):
                        t = treatment(x)
                        if t:
                            seen[name].add(t)
            return f(*args, **kw)
        call.__name__ = name
        return call

    kept = []
    for m in where:
        for k, f in list(vars(m).items()):
            if isinstance(f, types.FunctionType) or type(f).__name__ == "_dispatchable":
                kept.append((m, k, f))
                setattr(m, k, made.setdefault(id(f), wrapped(f, getattr(f, "__name__", k))))
    try:
        runpy.run_path(str(script), run_name="__main__")
    except SystemExit:
        pass
    finally:
        for m, k, f in kept:
            setattr(m, k, f)


# rewiring sends its work to processes of its own, which a wrapped function does not reach; its graphs have no weights
NOT_WATCHED = {"rewiring_networkx_oracle.py"}


def handed(scripts: list[Path]) -> dict:
    """{script: {function: the treatments seen}}"""
    out = {}
    sys.path[:0] = [str(ROOT / "harness" / "oracles"), str(ROOT / "harness"), str(ROOT)]
    with tempfile.TemporaryDirectory() as tmp:
        networks(Path(tmp) / "in")
        os.environ.update(NETORACLES_FIXTURES_DIR=f"{tmp}/in", NETORACLES_GOLDEN_DIR=f"{tmp}/out")
        os.chdir(ROOT / "harness")
        for s in scripts:
            seen: dict = collections.defaultdict(set)
            watch(s, seen)
            out[s.name] = {k: sorted(v) for k, v in sorted(seen.items())}
    return out


if __name__ == "__main__":
    chosen = [ROOT / "harness" / "oracles" / x for x in sys.argv[1:]] or [p for p in sorted((ROOT / "harness" / "oracles").glob("*networkx_oracle.py")) if p.name not in NOT_WATCHED]
    real, sys.stdout = sys.stdout, open(os.devnull, "w")
    found = handed([c.resolve() for c in chosen])
    json.dump(found, real, indent=1)
    real.write("\n")
