"""Networks that stand in no file: made in the run, and answered by the definitions.

    python3 -m runner verify --candidate DIR ...      # the `fresh networks` line of a run (runner/verify.py run_fresh)

Every reference of the corpus stands in a public file, and a candidate that looks answers up can find a network there also when its
nodes are renamed (runner/verify.py run_relabel), by matching its structure. So the run draws a few small networks of its own
(`draw`), has the definition scripts of the harness compute the answers on them (`definitions`: exact and slow, this repository's own
code, which needs Python, NumPy, SciPy and PyYAML and nothing else), and asks the candidate the same measures there. The seed is
drawn from the system just before they are made (runner/verify.py run_fresh). No option sets it, and it is told only once the candidate
has answered, so that nothing written before can hold the answers. A run is repeated with the networks themselves, which it leaves in
its output (fresh/NAME.csv), and not with a seed.

The networks are plain on purpose: one simple connected network of each kind of KINDS, 9 to 12 nodes, no two nodes alike to colour
refinement, weights from 0.25 to 4 that are all different. A definition of the measures asked (runner/catalog/renaming.tsv: those whose answer does not
hang on the numbers of the nodes) has one answer there, and no convention about loops, parallel ties, zero weights or parts enters.
Such cases are judged on the corpus.

Beside them stand the networks of PARTING, each for the few entries it names: those where every network of the corpus gives a
cheaper method the right answer (harness/simple_answers.tsv; scripts/simple_answers.py looks for them and shows that each kind
here parts the two). They are not plain: colour refinement sees one class of nodes in a union of cycles, whatever their lengths,
and a loop alone tells one of two equal cycles from the other.
"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from runner import cells, config, references as refs

KINDS = (("und", False, False), ("dir", True, False), ("und_w", False, True), ("dir_w", True, True))
NODES = (9, 12)
AUTOMORPHISMS = tuple(f"automorphism_{what}{how}" for what in ("order", "orbits", "count") for how in ("", "_colored", "_multi")
                      ) + ("automorphism_generators",)
PAIRS = ("canonical_pairs", "canonical_pairs_colored", "canonical_pairs_multi")
COULD_BE = ("could_be_iso_d_perturbed", "could_be_iso_dt_perturbed", "could_be_iso_dtc_perturbed")
SECONDS = 120               # for one script on all the networks
HARNESS = os.path.join(config.REPO, "harness")
ORACLES = os.path.join(HARNESS, "oracles")


def _common():
    if HARNESS not in sys.path:
        sys.path.append(HARNESS)
    import common
    return common


def _reached(n, arcs):
    seen, stack = {0}, [0]
    while stack:
        v = stack.pop()
        for a, b in arcs:
            if a == v and b not in seen:
                seen.add(b)
                stack.append(b)
    return len(seen) == n


def draw(rng, directed, weighted):
    """(n, edges, weights or None, tags): a simple connected (strongly, where directed) network without two nodes alike."""
    common = _common()
    while True:
        n = rng.randint(*NODES)
        pairs = [(a, b) for a in range(n) for b in range(n) if (a != b if directed else a < b)]
        edges = rng.sample(pairs, rng.randint(2 * n, 3 * n) if directed else rng.randint(n + 3, 2 * n))
        both = edges + ([] if directed else [(b, a) for a, b in edges])
        if not _reached(n, both) or not _reached(n, [(b, a) for a, b in both]):
            continue
        weights = [x / 16 for x in rng.sample(range(4, 64), len(edges))] if weighted else None
        tags = common.structure_tags(n, edges, directed, weights, None)
        if not tags & {"symmetric_nodes", "bipartite", "periodic"}:
            return n, edges, weights, sorted(tags)


def _ring(nodes):
    return list(zip(nodes, nodes[1:] + nodes[:1]))


def _numbered(rng, n):
    return rng.sample(range(n), n)


def _twice(rng, size):
    """Numbers for two copies of a figure of `size` nodes, the even ones to one copy and the odd ones to the other: the colours
    v mod 2 of the coloured entries then say no more of a node than which copy it is in."""
    return [rng.sample(range(p, 2 * size, 2), size) for p in (0, 1)]


def cycles(rng, directed):
    """Two cycles of different lengths, twice: every node has two neighbours, so colour refinement leaves one class, and the
    orbits are the lengths."""
    a, b = rng.sample((3, 4, 5), 2)
    return 2 * (a + b), [e for name in _twice(rng, a + b) for e in _ring(name[:a]) + _ring(name[a:])]


def few_cycles(rng, directed):
    """A triangle and a longer cycle, of 8 nodes at most: for definitions that try every permutation."""
    n = rng.choice((7, 8))
    name = _numbered(rng, n)
    return n, _ring(name[:3]) + _ring(name[3:])


def looped(rng, directed):
    """Two cycles of one length with a loop at one node, twice: without the loop all nodes of a copy are one orbit."""
    a = rng.choice((3, 4, 5))
    return 4 * a, [e for name in _twice(rng, 2 * a) for e in _ring(name[:a]) + _ring(name[a:]) + [(name[0], name[0])]]


def tour(rng, directed):
    """Cycles through one node: a closed walk passes every edge once."""
    lengths = [rng.randint(3, 5) for _ in range(rng.randint(2, 4))]
    n = 1 + sum(x - 1 for x in lengths)
    name, at, edges = _numbered(rng, n), 1, []
    for x in lengths:
        edges += _ring([name[0]] + name[at:at + x - 1])
        at += x - 1
    return n, edges


def ring(rng, directed):
    """A cycle whose length neither 2 nor 3 divides (nor 4): its nodes have no two roles, each node with a neighbour of every
    role that its own role has one of."""
    n = rng.choice((5, 7, 11))
    return n, _ring(_numbered(rng, n))


def matched(rng, directed):
    """A path, its edges in their order and each arc in either direction: every second edge of the file is a matching that no edge can be added
    to, and a perfect one where the number of nodes is even."""
    n = rng.randint(*NODES)
    name = _numbered(rng, n)
    return n, [rng.choice(((a, b), (b, a))) for a, b in zip(name, name[1:])]


def _moved(rng, k):
    """A tie between two cycles of length k beside a cycle of length 2 k, and, once the first edge of the file is taken out and
    one from node 0 to node n - 1 put in, two such cycles beside one of length 2 k with a tie between opposite nodes. The two
    are not isomorphic, and refinement cannot tell: each is two copies, joined in another way, of one cycle of length k
    whose first node has a tie of its own. The copies of a place in that cycle have numbers of one parity, 0 and n - 1 are copies of the
    first place, and a node without ties makes n odd where that needs it."""
    n = 4 * k + (k == 4)
    inner = rng.sample(range(1, n - 1), n - 2)
    parity = [0] + rng.sample((0, 1, 1), 3) if k == 4 else [None] * k
    at = []
    for i, p in enumerate(parity):
        at.append([v for v in inner if p is None or v % 2 == p][:4 if i else 2])
        inner = [v for v in inner if v not in at[-1]]
    long, two = [[0, n - 1]] + [x[:2] for x in at[1:]], [at[0]] + [x[2:] for x in at[1:]]
    big = _ring([x[0] for x in long] + [x[1] for x in long])
    rest = big + _ring([x[0] for x in two]) + _ring([x[1] for x in two])
    rng.shuffle(rest)
    return n, [tuple(at[0])] + rest


def moved_triangles(rng, directed):
    """_moved with triangles: the degrees agree, the triangles do not."""
    return _moved(rng, 3)


def moved_squares(rng, directed):
    """_moved with cycles of length 4: the degrees, the triangles and the cliques agree, and with them the parities."""
    return _moved(rng, 4)


def settled(rng, directed):
    """Nodes added one after another, each joined to all before it or to none, the last to all: no other network has its
    degrees, so no two edges can change their ends, and it is no star and not complete."""
    n = rng.randint(6, 9)
    joined = [True, False] + [rng.random() < 0.5 for _ in range(n - 5)]
    rng.shuffle(joined)
    name = _numbered(rng, n)
    return n, [(name[a], name[b]) for b, all_before in enumerate([False, True, *joined, True]) if all_before for a in range(b)]


# (name, directed, how it is drawn, the entries asked on it)
PARTING = (("cycles_und", False, cycles, AUTOMORPHISMS),
           ("cycles_dir", True, cycles, AUTOMORPHISMS),
           ("few_cycles_und", False, few_cycles, ("automorphic_equivalence", "vf2pp_iso")),
           ("few_cycles_dir", True, few_cycles, ("automorphic_equivalence", "vf2pp_iso")),
           ("looped_und", False, looped, AUTOMORPHISMS),
           ("looped_dir", True, looped, AUTOMORPHISMS),
           ("tour_und", False, tour, ("gb_is_eulerian",)),
           ("settled_und", False, settled, ("swap_double",)),
           ("ring_und", False, ring, ("blockmodel_least_regular",)),
           ("matched_dir", True, matched, ("matching_check_candidate",)),
           ("moved_triangles", False, moved_triangles, PAIRS[::2] + COULD_BE),
           ("moved_squares", False, moved_squares, PAIRS + COULD_BE))


# The structure of each kind that a convention of a candidate may read another way (runner/verify.py PLAIN_NOT)
MARKS = {"cycles_und": {"disconnected"}, "cycles_dir": {"disconnected", "not_strongly_connected"},
         "few_cycles_und": {"disconnected"}, "few_cycles_dir": {"disconnected", "not_strongly_connected"},
         "looped_und": {"disconnected", "loops"}, "looped_dir": {"disconnected", "loops", "not_strongly_connected"},
         "tour_und": set(), "settled_und": set(), "ring_und": set(), "matched_dir": {"not_strongly_connected"},
         "moved_triangles": {"disconnected"}, "moved_squares": {"disconnected", "isolates"}}


def parting(rng, directed, how):
    """One network of PARTING, its lines in any order but where an entry asks of the lines: the first of a `_moved` one is the edge taken
    out, and every second one of a `matched` one is asked of."""
    n, edges = how(rng, directed)
    if how not in (moved_triangles, moved_squares, matched):
        rng.shuffle(edges)
    return {"n": n, "directed": directed, "weighted": False, "edges": edges,
            "tags": sorted(_common().structure_tags(n, edges, directed, None, None))}


def script(area):
    """The path of the definition script that answers a manifest area, None where there is none here."""
    p = os.path.join(ORACLES, f"{area}_definition_oracle.py")
    return p if os.path.exists(p) else None


def network(rng, directed, weighted):
    """One network drawn: {n, directed, weighted, tags, edges: (from, to[, weight])}."""
    n, edges, weights, tags = draw(rng, directed, weighted)
    return {"n": n, "directed": directed, "weighted": weighted, "tags": tags,
            "edges": [(a, b) + ((weights[i],) if weighted else ()) for i, (a, b) in enumerate(edges)]}


def write_edges(path, net):
    with open(path, "w", newline="") as f:
        f.write("from,to" + (",weight" if net["weighted"] else "") + "\n")
        f.writelines(",".join(map(repr, e)) + "\n" for e in net["edges"])


def definitions(where, nets, wanted, jobs=1, seconds=SECONDS):
    """The definitions of `wanted` ({area: entries}) on `nets` ({name: network}), computed under the directory `where`: ({(name,
    entry): values}, {"broken": [what failed], "late": [areas not done in `seconds`]}). An entry that a definition declines on a
    network is absent."""
    fixtures, golden = os.path.join(where, "fixtures"), os.path.join(where, "golden")
    for name, net in nets.items():
        os.makedirs(os.path.join(fixtures, name))
        write_edges(os.path.join(fixtures, name, "edges.csv"), net)
        with open(os.path.join(fixtures, name, "meta.json"), "w", encoding="utf-8") as f:
            json.dump({"source": "drawn in the run", **{k: net[k] for k in ("n", "directed", "weighted", "tags")}}, f)
    os.makedirs(golden)
    cells.write_format(golden)
    notes = {"broken": [], "late": []}

    def answer(area):
        env = config.child_env(config.load(), 1, {"NETORACLES_FIXTURES_DIR": fixtures, "NETORACLES_GOLDEN_DIR": golden,
                                                  "NETORACLES_MANIFEST_ONLY": ",".join(wanted[area])})
        try:
            p = subprocess.run([sys.executable, script(area)], cwd=HARNESS, env=env, capture_output=True, text=True, timeout=seconds)
        except subprocess.TimeoutExpired:
            notes["late"].append(area)
            return
        if p.returncode:
            notes["broken"].append(f"the definitions of {area} end with status {p.returncode}: {p.stderr.strip()[-200:]}")
    with ThreadPoolExecutor(max(1, jobs)) as pool:
        list(pool.map(answer, sorted(wanted)))
    got = {}
    for name in nets:
        for key in (k for ks in wanted.values() for k in ks):
            path = refs.golden_path(where, "definition", name, key)
            if os.path.exists(path):
                got[name, key] = refs.parse_golden(path)
    return got, notes
