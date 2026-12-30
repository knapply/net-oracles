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
"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from runner import cells, config, references as refs

KINDS = (("und", False, False), ("dir", True, False), ("und_w", False, True), ("dir_w", True, True))
NODES = (9, 12)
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
