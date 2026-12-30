"""Shared helpers for fixtures, golden files, and the manifest.

Every Python oracle and candidate adapter imports from here, so the layout of
the corpus is defined once:

    fixtures/<name>/edges.csv, meta.json   the corpus (fixtures.py)
    manifest/<area>.yaml                 what is compared, and how
    golden/<oracle>/<fixture>/<variant>.csv  one oracle's answers
    golden/<oracle>/VERSION                the oracle version that wrote them
    golden/FORMAT                          the reference format (runner/cells.py): how a cell
                                           spells a number, NaN, an infinity and no value
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
import sys  # noqa: E402
if str(HERE.parent) not in sys.path:
    sys.path.append(str(HERE.parent))
from runner import cells  # noqa: E402  (stdlib only: the one codec of a reference cell)

NA = cells.NA            # no value: written as NA (an oracle returns it where the measure has none)
# The differential fuzzer (fuzz/) points the oracles at generated
# graphs and a scratch golden directory with these variables; unset, the
# committed corpus and golden files are used.
FIXTURES = Path(os.environ.get("NETORACLES_FIXTURES_DIR") or HERE / "fixtures")
GOLDEN = Path(os.environ.get("NETORACLES_GOLDEN_DIR") or HERE / "golden")
# Comma-separated manifest keys: when set, load_area / load_manifest /
# load_manifest_by_area return only these entries, so an oracle script
# computes only what the fuzzer is shrinking.
_ONLY = {k for k in os.environ.get("NETORACLES_MANIFEST_ONLY", "").split(",") if k}


def _only(entries: dict) -> dict:
    return {k: v for k, v in entries.items() if k in _ONLY} if _ONLY else entries
MANIFEST_DIR = HERE / "manifest"

# Fixture tags that manifest entries may name in `differs_when` and
# `undefined_when`. `directed` and `undirected` are added from meta.json;
# the rest are written by fixtures.py (and computed the same way
# for generated graphs by fuzz/generators.py), all but
# `edge_case` by `structure_tags`.
TAGS = {"directed", "undirected", "weighted", "integer_weights", "loops",
        "multi_edges", "disconnected", "edge_case", "twomode",
        "null_graph", "one_node", "two_nodes", "three_nodes", "edgeless", "isolates",
        "negative_weights", "negative_cycle", "zero_weights", "not_strongly_connected", "bipartite",
        "symmetric_nodes", "unsorted_edges", "onemode", "no_two_paths",
        "fractional_weights", "complete", "periodic"}


def closes_negative_cycle(n: int, edges: list[tuple[int, int]], directed: bool, weights: list[float]) -> bool:
    """Whether a walk between two different nodes can pass a cycle of negative length, the weights taken as
    lengths, in exact arithmetic (Bellman and Ford's relaxation from every node at once)."""
    if not any(float(w) < 0 for w in weights):
        return False
    exact = [Fraction(w) for w in weights]
    unit = math.lcm(*{w.denominator for w in exact})
    least: dict[tuple[int, int], int] = {}
    for (a, b), w in zip(edges, exact):
        x = int(w * unit)
        for arc in ((a, b),) if directed else ((a, b), (b, a)):
            least[arc] = min(x, least.get(arc, x))
    joined = {v for a, b in least if a != b for v in (a, b)}
    for (a, b), x in least.items():         # a loop below 0, or there and back
        if x + (0 if a == b else least.get((b, a), -x)) < 0 and a in joined:
            return True
    d = [0] * n
    for _ in range(n):
        nearer = False
        for (a, b), x in least.items():
            if a != b and d[a] + x < d[b]:
                d[b], nearer = d[a] + x, True
        if not nearer:
            return False
    return True


def structure_tags(n: int, edges: list[tuple[int, int]], directed: bool,
                   weights: list[float] | None, types: list[int] | None) -> set[str]:
    """The tags a graph's structure implies (every tag of TAGS except
    `directed`, `undirected` and `edge_case`), so that a convention declared
    with `differs_when` / `undefined_when` applies alike to the corpus and to
    generated graphs:

    weighted, integer_weights, fractional_weights, negative_weights,
    zero_weights       weights given; all whole numbers; some not a whole
                       number; some < 0; some == 0
    negative_cycle     with the weights as lengths, a walk between two different
                       nodes can pass a cycle of negative length, so that they
                       have no shortest distance: an undirected edge below 0
                       (walked along it and back), a loop below 0 on a node
                       with an edge to another one, or a directed cycle whose
                       lengths add up to less than 0 (closes_negative_cycle)
    loops, multi_edges self-loops; parallel edges (same direction if directed)
    disconnected       more than one weak component (n > 0)
    not_strongly_connected  directed, n > 0, not strongly connected
    null_graph, one_node, two_nodes, three_nodes   n = 0, 1, 2, 3
    edgeless           no edges (the null graph included)
    isolates           a node without edges to other nodes (n > 0)
    no_two_paths       no node has two distinct neighbours (ignoring
                       direction and loops): no connected triple
    bipartite          no self-loop and no odd cycle ignoring direction
                       (n > 0)
    complete           n >= 3 and every pair of distinct nodes joined (every
                       ordered pair when directed)
    periodic           directed, n > 1, strongly connected, and with the
                       self-loops left out the cycle lengths have a common
                       divisor above 1: that many eigenvalues share the
                       largest modulus, so plain power iteration alternates
    symmetric_nodes    colour refinement (1-dimensional Weisfeiler-Leman on
                       the multigraph: loops, out- and in-neighbour colours
                       with multiplicity; weights ignored), on the graph or,
                       for a directed one, on its undirected reading, leaves
                       two nodes with the same colour. Every nontrivial automorphism
                       does (regular graphs, twins, mirror images), so
                       spectra with repeated eigenvalues and exact ties
                       between symmetric positions are covered, together
                       with some graphs that only look alike to refinement
    unsorted_edges     the edge list is not in increasing order of (source,
                       target), (min, max) when undirected: NetworkX then
                       lists some node's neighbours out of node order
    twomode, onemode   node types given or not
    """
    tags: set[str] = set()
    if weights is not None:
        tags.add("weighted")
        if all(float(w).is_integer() for w in weights):
            tags.add("integer_weights")
        else:
            tags.add("fractional_weights")
        if any(float(w) < 0 for w in weights):
            tags.add("negative_weights")
        if any(float(w) == 0 for w in weights):
            tags.add("zero_weights")
        if closes_negative_cycle(n, edges, directed, weights):
            tags.add("negative_cycle")
    tags.add("twomode" if types is not None else "onemode")
    if n == 0:
        tags.add("null_graph")
    elif n == 1:
        tags.add("one_node")
    elif n == 2:
        tags.add("two_nodes")
    elif n == 3:
        tags.add("three_nodes")
    if not edges:
        tags.add("edgeless")
    keys = [(a, b) if directed else (min(a, b), max(a, b)) for a, b in edges]
    if any(a == b for a, b in edges):
        tags.add("loops")
    if len(set(keys)) < len(keys):
        tags.add("multi_edges")
    if keys != sorted(keys):
        tags.add("unsorted_edges")
    nbrs: list[set[int]] = [set() for _ in range(n)]
    for a, b in edges:
        if a != b:
            nbrs[a].add(b)
            nbrs[b].add(a)
    if n > 0:
        if any(not s for s in nbrs):
            tags.add("isolates")
        if _components(n, nbrs) > 1:
            tags.add("disconnected")
        if directed:
            succ: list[set[int]] = [set() for _ in range(n)]
            pred: list[set[int]] = [set() for _ in range(n)]
            for a, b in edges:
                succ[a].add(b)
                pred[b].add(a)
            if not (_reaches_all(n, succ) and _reaches_all(n, pred)):
                tags.add("not_strongly_connected")
            elif n > 1 and _period(n, succ) > 1:
                tags.add("periodic")
        if "loops" not in tags and _two_colourable(n, nbrs):
            tags.add("bipartite")
    if all(len(s) <= 1 for s in nbrs):
        tags.add("no_two_paths")
    if n >= 3 and len({k for k in keys if k[0] != k[1]}) == (n * (n - 1) if directed else n * (n - 1) // 2):
        tags.add("complete")
    if _refinement_ties(n, edges, directed) or (directed and _refinement_ties(n, edges, False)):
        tags.add("symmetric_nodes")
    return tags


def _components(n: int, nbrs) -> int:
    seen, count = [False] * n, 0
    for start in range(n):
        if seen[start]:
            continue
        count += 1
        seen[start] = True
        stack = [start]
        while stack:
            v = stack.pop()
            for u in nbrs[v]:
                if not seen[u]:
                    seen[u] = True
                    stack.append(u)
    return count


def _reaches_all(n: int, adj) -> bool:
    seen = [False] * n
    seen[0] = True
    stack = [0]
    while stack:
        v = stack.pop()
        for u in adj[v]:
            if not seen[u]:
                seen[u] = True
                stack.append(u)
    return all(seen)


def _period(n: int, succ) -> int:
    """The greatest common divisor of the cycle lengths of a strongly connected digraph: of
    level(u) + 1 - level(v) over its arcs u -> v but the self-loops, the
    levels a breadth-first search gives."""
    level = [-1] * n
    level[0] = 0
    queue = [0]
    for v in queue:
        for u in succ[v]:
            if level[u] < 0:
                level[u] = level[v] + 1
                queue.append(u)
    return math.gcd(*(level[v] + 1 - level[u] for v in range(n) for u in succ[v] if u != v))


def _two_colourable(n: int, nbrs) -> bool:
    side = [-1] * n
    for start in range(n):
        if side[start] >= 0:
            continue
        side[start] = 0
        stack = [start]
        while stack:
            v = stack.pop()
            for u in nbrs[v]:
                if side[u] < 0:
                    side[u] = 1 - side[v]
                    stack.append(u)
                elif side[u] == side[v]:
                    return False
    return True


def _refinement_ties(n: int, edges, directed: bool) -> bool:
    """Whether colour refinement leaves two nodes with the same colour."""
    if n < 2:
        return False
    out: list[list[int]] = [[] for _ in range(n)]
    inc: list[list[int]] = [[] for _ in range(n)]
    loops = [0] * n
    for a, b in edges:
        if a == b:
            loops[a] += 1
        elif directed:
            out[a].append(b)
            inc[b].append(a)
        else:
            out[a].append(b)
            out[b].append(a)
    colour = [0] * n
    signature = [(loops[v], len(out[v]), len(inc[v])) for v in range(n)]
    classes = 0
    while True:
        ids: dict = {}
        colour = [ids.setdefault(sig, len(ids)) for sig in signature]
        if len(ids) == classes:
            break
        classes = len(ids)
        signature = [(colour[v], tuple(sorted(colour[u] for u in out[v])),
                      tuple(sorted(colour[u] for u in inc[v]))) for v in range(n)]
    return classes < n

# Comparison modes a manifest entry may ask for (see compare.py).
LISTS = ("sets", "edges", "cycles")     # lists in any order, by what is free inside one (runner/references.py)
COMPARE_MODES = {"values", "sorted", "partition", *LISTS, "ge", "le", "distribution"}


@dataclass
class Fixture:
    name: str
    n: int
    directed: bool
    weighted: bool
    tags: list[str]
    src: list[int]
    tgt: list[int]
    weights: list[float] | None


def load_fixture(name: str) -> Fixture:
    d = FIXTURES / name
    meta = json.loads((d / "meta.json").read_text())
    src, tgt, w = [], [], []
    with open(d / "edges.csv", newline="") as fh:
        for row in csv.DictReader(fh):
            src.append(int(row["from"]))
            tgt.append(int(row["to"]))
            if meta["weighted"]:
                w.append(float(row["weight"]))
    return Fixture(name, meta["n"], meta["directed"], meta["weighted"], meta["tags"],
                   src, tgt, w if meta["weighted"] else None)


SMALL_NODES = 20      # the tag `small`, which like `directed` is not written in meta.json but read from it


def generated(name: str) -> bool:
    """Whether a graph is none of the committed corpus: a random graph or a saved case of the fuzz lane."""
    return not (HERE / "fixtures" / name / "meta.json").exists()


def all_tags(tags, n: int, directed: bool) -> set[str]:
    """The tags of a graph with those its size and its direction give."""
    return set(tags) | {"directed" if directed else "undirected"} | ({"small"} if n <= SMALL_NODES else set())


def elsewhere(ospec: dict, fx: Fixture) -> bool:
    """Whether a side's `only_on` leaves this graph out. `only_on` names networks of the committed corpus, so
    it leaves out every random graph, unless `random_graphs` beside it names the tags of those the side
    answers too (all of them; the tag `small`: at most SMALL_NODES nodes)."""
    if "only_on" not in ospec or fx.name in ospec["only_on"]:
        return False
    want = ospec.get("random_graphs")
    return not (want and generated(fx.name) and set(want) <= all_tags(fx.tags, fx.n, fx.directed))


def declared_undefined(spec: dict, oracle: str, fx: Fixture) -> bool:
    """Whether the manifest declares entry `spec`'s value undefined for `oracle` on this fixture:
    `undefined_on` names it, or `undefined_when` names one of its tags (`directed` or
    `undirected` included). Such a pair writes no value (its `undefined_reason` says why)."""
    o = (spec.get("oracles") or {}).get(oracle)
    if not isinstance(o, dict):
        return False
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    return fx.name in (o.get("undefined_on") or []) or bool(tags & set(o.get("undefined_when") or []))


def over_size_limit(size_limit, n: int, m: int) -> bool:
    """Whether a graph of n nodes and m edge rows is over an oracle's `size_limit` (nodes, edges,
    nm = n * m, n_plus_m = n + m); the rule of the sized tiers (harness/sizes/sized.py admitted)."""
    if not size_limit:
        return False
    inf = float("inf")
    return (n > size_limit.get("nodes", inf) or m > size_limit.get("edges", inf)
            or n * m > size_limit.get("nm", inf) or n + m > size_limit.get("n_plus_m", inf))


def size_skip(spec: dict, oracle: str, fx: Fixture) -> bool:
    """Whether the oracle's `size_limit` keeps it off this real small network (a computation the
    runner's memory cannot hold, its measured peak in `size_reason`). The older fixtures are
    small by construction and keep every pair."""
    o = (spec.get("oracles") or {}).get(oracle)
    return (fx.name.startswith("real_small_") and isinstance(o, dict)
            and over_size_limit(o.get("size_limit"), fx.n, len(fx.src)))


def declared_skip(spec: dict, oracle: str, fx: Fixture) -> bool:
    """`declared_undefined`, for the real small networks only: a pair the manifest declares
    undefined is not run on them (the computation can fail or not end), while the goldens
    of the older fixtures stay as they are. A pair over the oracle's `size_limit` (size_skip)
    is not run either."""
    return fx.name.startswith("real_small_") and (declared_undefined(spec, oracle, fx)
                                                  or size_skip(spec, oracle, fx))


def drop_zero_strength(fx: Fixture) -> Fixture:
    """`fx` without its edges of weight 0. A weight read as the strength of a tie gives the
    length 1 / w, which is +infinity at w = 0 (IEEE division; the measures are then the limit
    of the lengths going to infinity): such an edge is on no path, and igraph likewise ignores
    edges of infinite length. Only the weighted fixtures carry weights."""
    if fx.weights is None or 0 not in fx.weights:
        return fx
    keep = [i for i, w in enumerate(fx.weights) if w != 0]
    from dataclasses import replace
    return replace(fx, src=[fx.src[i] for i in keep], tgt=[fx.tgt[i] for i in keep],
                   weights=[fx.weights[i] for i in keep])


def fixture_names() -> list[str]:
    return sorted(p.name for p in FIXTURES.iterdir() if (p / "meta.json").exists())


# Convention checks (README "Convention presets"): candidate runs with a
# reference tool's convention, compared with the golden files of another
# entry. Their oracle keys name `<oracle>/<variant>`, so no oracle script
# computes them; only compare.py and check_manifest.py read this file.
PRESETS = "presets"


def manifest_files(include_presets: bool = False) -> list[Path]:
    """Every manifest file, in name order (presets.yaml only on request)."""
    return sorted(p for p in MANIFEST_DIR.glob("*.yaml")
                  if include_presets or p.stem != PRESETS)


def golden_source(oracle: str, variant: str) -> tuple[str, str]:
    """The (oracle, variant) whose golden files an oracle key reads: a key
    `<oracle>/<variant>` reads another entry's files."""
    if "/" in oracle:
        base, other = oracle.split("/", 1)
        return base, other
    return oracle, variant


def _read_manifest_file(path: Path) -> dict:
    return yaml.safe_load(path.read_text()) or {}



def load_area(area: str) -> dict:
    """The manifest entries of one area (manifest/<area>.yaml)."""
    return _only(_read_manifest_file(MANIFEST_DIR / f"{area}.yaml"))


def load_manifest(include_presets: bool = False) -> dict:
    """Every manifest entry, in file order; a key may appear only once."""
    manifest: dict = {}
    for path in manifest_files(include_presets):
        for key, spec in _read_manifest_file(path).items():
            if key in manifest:
                raise ValueError(f"measure {key!r} is defined twice (in {path.name})")
            manifest[key] = spec
    return _only(manifest)


def load_manifest_by_area(include_presets: bool = False) -> dict[str, dict]:
    """Area (manifest file stem) -> its entries, in file order."""
    areas: dict[str, dict] = {}
    seen: set[str] = set()
    for path in manifest_files(include_presets):
        entries = _read_manifest_file(path)
        for key in entries:
            if key in seen:
                raise ValueError(f"measure {key!r} is defined twice (in {path.name})")
            seen.add(key)
        areas[path.stem] = _only(entries)
    return areas


def applies(variant: dict, fx: Fixture) -> bool:
    kind = variant.get("applies_to", "any")
    if kind == "directed" and not fx.directed:
        return False
    if kind == "undirected" and fx.directed:
        return False
    if variant.get("requires_weights") and not fx.weighted:
        return False
    return True


def write_values(oracle: str, fixture: str, variant: str, values) -> None:
    """Writes one value per line. A value may be a number or a sequence of
    numbers (written space-separated, e.g. one clique per line). Cells are
    written by runner/cells.py (reference format 2): a finite number at 17
    significant digits, or nan, inf, -inf, or NA (no value: common.NA). The file is
    written whole or not at all: every line is formed first (`values` may be a
    generator that fails part way), written beside the file and renamed over
    it, so a run that fails or is killed never leaves the first rows of a
    vector, which would read as a valid shorter one."""
    d = GOLDEN / oracle / fixture
    d.mkdir(parents=True, exist_ok=True)
    lines = ["value\n"]
    for v in values:
        lines.append(cells.format_line(v) + "\n")
    tmp = d / f".{variant}.csv.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", newline="") as fh:
            fh.writelines(lines)
        os.replace(tmp, d / f"{variant}.csv")
    finally:
        if tmp.exists():
            tmp.unlink()


def sets_digest(groups) -> list[float]:
    """A collection of groups of node indices (cycles, cliques), as a set comparison sees it,
    in nine exact numbers: the number of groups, then the sha256 of its canonical text as eight
    32-bit words, most significant first. The canonical text is the `sets` form: each group's
    nodes sorted increasing, the groups sorted lexicographically (repeats kept), one group per
    line as decimal integers separated by one space, each line ending in a newline, ASCII. Two
    collections get the same nine numbers exactly when a `sets` comparison finds them equal (up to
    a sha256 collision), and every number is an integer below 2^32, so a zero-tolerance value
    comparison judges the digest exactly."""
    rows = sorted(tuple(sorted(int(x) for x in (g if isinstance(g, (list, tuple)) else (g,))))
                  for g in groups)
    h = hashlib.sha256()
    for r in rows:
        h.update((" ".join(str(x) for x in r) + "\n").encode("ascii"))
    d = h.digest()
    return [float(len(rows))] + [float(int.from_bytes(d[i:i + 4], "big")) for i in range(0, 32, 4)]


def write_version(oracle: str, version: str) -> None:
    """Records which oracle version produced golden/<oracle>/ (shown in
    REPORT.md). Every oracle script calls this once, after writing."""
    (GOLDEN / oracle).mkdir(parents=True, exist_ok=True)
    (GOLDEN / oracle / "VERSION").write_text(version.rstrip("\n") + "\n", newline="")


DEFINITION_VERSION = "definition (direct evaluation, exact arithmetic)"


def parse_golden_text(text: str, fmt: int = cells.FORMAT):
    """The values of a reference file's text: the first line is the header; then one value per line,
    a number, or a tuple of numbers for a line holding several; an empty line is an empty group (e.g.
    no members). Cells are read by runner/cells.py, the one codec, in reference format `fmt` (2: a
    finite number or one of nan, inf, -inf, NA; 1, the packs up to 2026.12.5: NA reads as NaN). This
    is the one reader of the harness: read_values, read_golden and sizes/sized.read_csv all read
    through it, and scripts/tests/test_golden_readers.py holds it equal to the judge's reader
    (runner/references.parse_golden_text) on every committed reference file and on every edge case."""
    return cells.parse_text(text, fmt)


def read_golden(path):
    """The values of the reference file at `path` (parse_golden_text) in the reference format of its
    golden/ directory (golden/FORMAT, runner/cells.py format_of), None if it does not exist."""
    try:
        with open(path) as fh:
            text = fh.read()
    except (FileNotFoundError, NotADirectoryError):      # no such file, or a parent is a file
        return None
    return parse_golden_text(text, cells.format_of(cells.golden_dir_of(path)))


def read_values(oracle: str, fixture: str, variant: str):
    """Numbers, or tuples of numbers for lines holding several values (read_golden), None if the
    oracle wrote no such file."""
    return read_golden(GOLDEN / oracle / fixture / f"{variant}.csv")
