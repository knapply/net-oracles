#!/usr/bin/env python3
"""Seed-sample laws of candidate second sources, side by side (the evidence of harness/randomized.md,
"Entries and their sources" and "Leiden: three sources, judged on the guarantees and the objective").

    python3 harness/tools/seed_laws.py REF CAND[,CAND...] OBJECTIVE RESOLUTION u|w PROPERTIES SLACK
    e.g. python3 harness/tools/seed_laws.py ig_leiden leidenalg,nk_leiden modularity 1.0 u \
             connected,node_optimal,merge_optimal 1e-10

For each lane fixture of the entry (louvain_seeds' fixtures; `w` for the weighted ones) it draws the
reference tool's sample and each candidate's for seeds 0..SEEDS-1 (environment SEEDS, default 200),
counts the seeds whose partition fails a property of layer (b), and tests the two laws of quality
and groups with the lane's two tests per statistic, Holm at 0.001 over the four. Tools: python-igraph
1.0.0, NetworkX 3.7, NetworKit 11.3, scikit-network 0.33.5, leidenalg 0.12.0 (GPL, run as a black box,
its source never read), Infomap 2.16.0 (the `infomap` package, AGPL, run as a black box), R igraph
through Rscript (GPL, a black box; r_infomap), and the label propagation rules of
harness/oracles/communities_definition_oracle.py. OBJECTIVE is any of runner/layers.py's
(modularity, cpm, spinglass_energy, map_equation, map_equation_teleport); for Infomap it also picks
the flow Infomap is run with. CANDS `-` runs the reference alone (its property counts). Examples of
the evidence harness/randomized.md cites:

    python3 harness/tools/seed_laws.py ig_louvain nx_louvain,nk_plm modularity 1.0 w merge_optimal 1e-7
    python3 harness/tools/seed_laws.py ig_louvain nx_louvain,nk_plm modularity 0.5 u merge_optimal 1e-7
    python3 harness/tools/seed_laws.py ig_infomap infomap map_equation 1.0 u connected,node_optimal,merge_optimal 1e-10
    python3 harness/tools/seed_laws.py r_infomap infomap map_equation_teleport 1.0 u connected,node_optimal,merge_optimal 1e-10
    SEEDS=20 python3 harness/tools/seed_laws.py ig_spinglass - modularity 1.0 u connected,node_optimal,merge_optimal 1e-10

Not run by any job: a research tool whose output the text cites.
"""
import sys, random, os, copy
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from runner import references as refs, randomized, layers, objects

HARNESS = os.path.join(ROOT, "harness")
SEEDS = int(os.environ.get("SEEDS", "200"))

def fixtures(weighted):
    specs = {k: s for _a, k, s in refs.load_manifest(HARNESS)}
    s = copy.deepcopy(specs["louvain_seeds"])
    s["randomized"]["weighted"] = weighted
    if weighted:
        s["requires_weights"] = True
    out = {}
    for gid, g in sorted(randomized.lane_fixtures(HARNESS, s).items()):
        og = objects.Graph.from_csv(g["path"], g["n"], g["directed"], g["weighted"])
        out[gid] = og
    return out

def simple_edges(og, weighted):
    d = {}
    for e in og.edges:
        a, b = int(e[0]), int(e[1])
        if a == b:
            continue
        k = (min(a, b), max(a, b))
        d[k] = d.get(k, 0.0) + (float(e[2]) if weighted and len(e) > 2 else 1.0)
    return d

# ---- tools: each returns labels (list) for (og, weighted, seed, objective, res)

def t_igraph_leiden(og, w, s, obj, res):
    import igraph as ig
    d = simple_edges(og, w)
    g = ig.Graph(n=og.n, edges=list(d), directed=False)
    ww = list(d.values()) if w else None
    random.seed(s)
    if obj == "cpm":
        cl = g.community_leiden(objective_function="CPM", weights=ww, n_iterations=-1, resolution=res)
    else:
        cl = g.community_leiden(objective_function="modularity", weights=ww, n_iterations=-1, resolution=res)
    return cl.membership

def t_leidenalg(og, w, s, obj, res):
    import igraph as ig, leidenalg as la
    d = simple_edges(og, w)
    g = ig.Graph(n=og.n, edges=list(d), directed=False)
    ww = list(d.values()) if w else None
    if obj == "cpm":
        p = la.find_partition(g, la.CPMVertexPartition, weights=ww, resolution_parameter=res, n_iterations=-1, seed=s)
    else:
        p = la.find_partition(g, la.ModularityVertexPartition, weights=ww, n_iterations=-1, seed=s)
    return p.membership

def t_nk_leiden(og, w, s, obj, res):
    import networkit as nk
    nk.setNumberOfThreads(1)
    nk.setSeed(s, False)
    d = simple_edges(og, w)
    G = nk.Graph(og.n, weighted=w)
    for (a, b), x in d.items():
        G.addEdge(a, b, x) if w else G.addEdge(a, b)
    alg = nk.community.ParallelLeiden(G, iterations=int(os.environ.get("NKIT", "100")), randomize=True, gamma=res)
    alg.run()
    return alg.getPartition().getVector()

def t_igraph_lpa(variant):
    def go(og, w, s, obj, res):
        import igraph as ig
        d = simple_edges(og, w)
        g = ig.Graph(n=og.n, edges=list(d), directed=False)
        ww = list(d.values()) if w else None
        random.seed(s)
        return ig.GraphBase.community_label_propagation(g, weights=ww, variant=variant)
    return go

def nxlabels(comms, n):
    lab = [0] * n
    for i, c in enumerate(comms):
        for v in c:
            lab[v] = i
    return lab

def nxg(og, w):
    import networkx as nx
    d = simple_edges(og, w)
    G = nx.Graph()
    G.add_nodes_from(range(og.n))
    for (a, b), x in d.items():
        G.add_edge(a, b, weight=x)
    return G, ("weight" if w else None)

def t_nx_asyn(og, w, s, obj, res):
    import networkx as nx
    G, ww = nxg(og, w)
    return nxlabels(nx.community.asyn_lpa_communities(G, weight=ww, seed=s), og.n)

def t_nx_fast(og, w, s, obj, res):
    import networkx as nx
    G, ww = nxg(og, w)
    return nxlabels(nx.community.fast_label_propagation_communities(G, weight=ww, seed=s), og.n)

def t_nk_plp(og, w, s, obj, res):
    import networkit as nk
    nk.setNumberOfThreads(1)
    nk.setSeed(s, False)
    d = simple_edges(og, w)
    G = nk.Graph(og.n, weighted=w)
    for (a, b), x in d.items():
        G.addEdge(a, b, x) if w else G.addEdge(a, b)
    alg = nk.community.PLP(G, updateThreshold=0)
    alg.run()
    return alg.getPartition().getVector()

def t_sk_leiden(og, w, s, obj, res):
    import sknetwork
    from scipy import sparse
    d = simple_edges(og, w)
    r = [a for a, b in d] + [b for a, b in d]
    c = [b for a, b in d] + [a for a, b in d]
    v = list(d.values()) * 2
    A = sparse.csr_matrix((v, (r, c)), shape=(og.n, og.n))
    alg = sknetwork.clustering.Leiden(resolution=res, shuffle_nodes=True, random_state=s,
                                      tol_optimization=0, tol_aggregation=0)
    return list(alg.fit_predict(A))

TOOLS = {"ig_leiden": t_igraph_leiden, "leidenalg": t_leidenalg, "nk_leiden": t_nk_leiden,
         "ig_lpa_dom": t_igraph_lpa("dominance"), "ig_lpa_ret": t_igraph_lpa("retention"),
         "ig_lpa_fast": t_igraph_lpa("fast"), "nx_asyn": t_nx_asyn, "nx_fast": t_nx_fast,
         "nk_plp": t_nk_plp, "sk_leiden": t_sk_leiden}

def sample(tool, og, w, obj, res, props, slack):
    g = layers.SimpleGraph.from_objects_graph(og, w)
    spec = {"objective": obj, "resolution": res, "properties": props, "slack": slack, "weighted": w}
    out, bad = [], {}
    for s in range(SEEDS):
        lab = [float(x) for x in TOOLS[tool](og, w, s, obj, res)]
        for name, ok, det in layers.property_checks(g, lab, spec):
            if not ok:
                bad[name] = bad.get(name, 0) + 1
        out.append((layers.statistic("quality", g, lab, spec), layers.statistic("groups", g, lab, spec)))
    return out, bad

def compare(a, b, alpha=0.001):
    tests = []
    for j, name in enumerate(["quality", "groups"]):
        tests += [(name, t, x, p) for t, x, p in layers.two_sample([t[j] for t in a], [t[j] for t in b])]
    rej = layers.holm([p for *_r, p in tests], alpha)
    minp = min(p for *_r, p in tests)
    return any(rej), minp, [f"{n} {t} p={p:.2g}" for (n, t, x, p), r in zip(tests, rej) if r]

def main():
    ref, cands, obj, res, w, props, slack = sys.argv[1], [c for c in sys.argv[2].split(",") if c != "-"], sys.argv[3], float(sys.argv[4]), sys.argv[5] == "w", sys.argv[6].split(",") if sys.argv[6] != "-" else [], float(sys.argv[7])
    for gid, og in fixtures(w).items():
        try:
            a, ba = sample(ref, og, w, obj, res, props, slack)
        except Exception as e:      # a tool that refuses the input (fluid: a disconnected graph)
            print(f"{gid:24s} {ref}: refused ({str(e)[:80]})")
            continue
        line = [f"{gid:24s} {ref}: bad={ba} meanQ={sum(t[0] for t in a)/len(a):.5f}"]
        for c in cands:
            b, bb = sample(c, og, w, obj, res, props, slack)
            rej, minp, det = compare(a, b)
            line.append(f"  {c}: {'DIFF' if rej else 'ok'} minp={minp:.2g} bad={bb} meanQ={sum(t[0] for t in b)/len(b):.5f} {det}")
        print("\n".join(line), flush=True)

sys.path.insert(0, os.path.join(HARNESS, "oracles"))
import communities_definition_oracle as defn  # noqa: E402


class _Fx:
    def __init__(self, og):
        self.n, self.weighted = og.n, og.weighted
        self.src = [a for a, _b, _w in og.edges]
        self.tgt = [b for _a, b, _w in og.edges]
        self.weights = [w for _a, _b, w in og.edges]


def definition(rule, **kw):
    def go(og, w, s, obj, res):
        return defn.RULES[rule](defn.adjacency(_Fx(og), w), random.Random(s), **kw) if not kw else \
            defn.fast(defn.adjacency(_Fx(og), w), random.Random(s), **kw)
    return go


def t_ig_fluid(og, w, s, obj, res):
    import igraph as ig
    d = simple_edges(og, False)
    g = ig.Graph(n=og.n, edges=list(d), directed=False)
    random.seed(s)
    return g.community_fluid_communities(3).membership


def t_nx_fluid(og, w, s, obj, res):
    import networkx as nx
    G, _ww = nxg(og, False)
    return nxlabels(nx.community.asyn_fluidc(G, 3, seed=s), og.n)


def t_ig_infomap(og, w, s, obj, res):
    import igraph as ig
    d = simple_edges(og, w)
    g = ig.Graph(n=og.n, edges=list(d), directed=False)
    random.seed(s)
    return g.community_infomap(edge_weights=list(d.values()) if w else None, trials=10).membership


def t_infomap(og, w, s, obj, res):
    # Infomap's seeds start at 1: seed s + 1 for the lane's seed s
    import warnings
    from infomap import Infomap
    warnings.simplefilter("ignore")
    d = simple_edges(og, w)
    im = Infomap(two_level=True, directed=obj == "map_equation_teleport", silent=True, num_trials=10, seed=s + 1,
                 **({"recorded_teleportation": True, "teleportation_probability": 0.15, "to_nodes": True}
                    if obj == "map_equation_teleport" else {}))
    for v in range(og.n):
        im.add_node(v)
    for (a, b), x in d.items():
        im.add_link(a, b, x)
        if obj == "map_equation_teleport":
            im.add_link(b, a, x)
    im.run()
    mods = im.get_modules()
    return [mods[v] for v in range(og.n)]


def t_ig_louvain(og, w, s, obj, res):
    import igraph as ig
    d = simple_edges(og, w)
    g = ig.Graph(n=og.n, edges=list(d), directed=False)
    random.seed(s)
    return g.community_multilevel(weights=list(d.values()) if w else None, resolution=res).membership


def t_nx_louvain(og, w, s, obj, res):
    import networkx as nx
    G, ww = nxg(og, w)
    return nxlabels(nx.community.louvain_communities(G, weight=ww, resolution=res, seed=s), og.n)


def t_nk_plm(og, w, s, obj, res):
    import networkit as nk
    nk.setNumberOfThreads(1)
    nk.setSeed(s, False)
    d = simple_edges(og, w)
    G = nk.Graph(og.n, weighted=w)
    for (a, b), x in d.items():
        G.addEdge(a, b, x) if w else G.addEdge(a, b)
    alg = nk.community.PLM(G, refine=False, gamma=res, par="none randomized", turbo=False)
    alg.run()
    return alg.getPartition().getVector()


def t_sk_louvain(og, w, s, obj, res):
    import sknetwork
    from scipy import sparse
    d = simple_edges(og, w)
    r = [a for a, b in d] + [b for a, b in d]
    c = [b for a, b in d] + [a for a, b in d]
    v = list(d.values()) * 2
    A = sparse.csr_matrix((v, (r, c)), shape=(og.n, og.n))
    alg = sknetwork.clustering.Louvain(resolution=res, modularity="newman", shuffle_nodes=True, random_state=s,
                                       tol_optimization=0, tol_aggregation=0)
    return list(alg.fit_predict(A))


def t_ig_spinglass(og, w, s, obj, res):
    import igraph as ig
    d = simple_edges(og, w)
    g = ig.Graph(n=og.n, edges=list(d), directed=False)
    random.seed(s)
    return g.community_spinglass(weights=list(d.values()) if w else None, gamma=res).membership


TOOLS.update({"ig_louvain": t_ig_louvain, "nx_louvain": t_nx_louvain, "nk_plm": t_nk_plm,
              "sk_louvain": t_sk_louvain, "ig_spinglass": t_ig_spinglass})
_R_CACHE = {}
_R_INFOMAP = r"""
suppressPackageStartupMessages(library(igraph))
a <- commandArgs(TRUE); L <- readLines(a[1]); h <- as.integer(strsplit(L[1], " ")[[1]])
g <- make_empty_graph(n = h[1], directed = FALSE)
if (length(L) > 1) g <- add_edges(g, as.integer(unlist(strsplit(L[-1], " "))) + 1L)
for (s in 0:(h[2] - 1)) { set.seed(s); cat(membership(cluster_infomap(g, nb.trials = 10)), "\n") }
"""


def t_r_infomap(og, w, s, obj, res):
    # R igraph's cluster_infomap(nb.trials = 10) after set.seed(s), one Rscript run per fixture for
    # all seeds (unweighted); R igraph before C core 1.0 reads an undirected network as directed with
    # teleportation (objective map_equation_teleport)
    import subprocess, tempfile
    if id(og) not in _R_CACHE:
        d = simple_edges(og, False)
        with tempfile.TemporaryDirectory() as tmp:
            ef, rf = os.path.join(tmp, "edges.txt"), os.path.join(tmp, "infomap.R")
            with open(ef, "w") as f:
                f.write(f"{og.n} {SEEDS}\n" + "".join(f"{a} {b}\n" for a, b in d))
            with open(rf, "w") as f:
                f.write(_R_INFOMAP)
            out = subprocess.run(["Rscript", rf, ef], capture_output=True, text=True, check=True).stdout
        _R_CACHE[id(og)] = [[int(x) for x in line.split()] for line in out.splitlines() if line.strip()]
    return _R_CACHE[id(og)][s]


def r_version():
    import subprocess
    return subprocess.run(["Rscript", "-e", 'cat(as.character(packageVersion("igraph")))'],
                          capture_output=True, text=True).stdout


def t_nx_leiden(og, w, s, obj, res):
    import networkx as nx
    G = nx.Graph()
    G.add_nodes_from(range(og.n))
    G.add_weighted_edges_from((a, b, x) for (a, b), x in simple_edges(og, w).items())
    groups = nx.community.leiden_communities(G, weight="weight" if w else None, resolution=res, seed=s,
                                             metric="cpm" if obj == "cpm" else "modularity")
    lab = [0] * og.n
    for i, c in enumerate(groups):
        for v in c:
            lab[v] = i
    return lab

TOOLS["nx_leiden"] = t_nx_leiden
TOOLS["r_infomap"] = t_r_infomap
TOOLS["ig_infomap"] = t_ig_infomap
TOOLS["infomap"] = t_infomap
TOOLS["ig_fluid"] = t_ig_fluid
TOOLS["nx_fluid"] = t_nx_fluid
TOOLS["def_dom"] = definition("dominance")
TOOLS["def_ret"] = definition("retention")
TOOLS["def_fast"] = definition("fast")
TOOLS["def_fast_index"] = definition("fast", start="index")

if __name__ == "__main__":
    main()
