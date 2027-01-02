"""What the words of a block that states its difference without an `expect` leave of an answer: the rules of
runner/in_words.py, and those of runner/at_least.py for the other blocks. The judges read this module. runner/in_words.py stays
as it is, for the oracle scripts import it (runner/objects.py reads runner/tool_rules.py), and a change to it would call for their
values anew."""
import math

from runner import again, at_least, in_words, proven


def coloured(strategy):
    """A proper colouring that the strategy gives (runner/objects.py greedy_color_valid)."""
    proved = again.proved("greedy_color_valid", {"strategy": strategy})
    return lambda g, v: proved(g, v)


# most of these ask a range, a shape or a sum (at_least.bounded): they refuse, and pass nothing
AT_LEAST = {
    ("bcapprox_all_weighted", "networkx"): in_words.passed(in_words._paths_networkx, True, raw=2),
    ("cx_voterank", "networkx"): at_least.elected,
    ("dm_barycenter_weighted", "networkx"): at_least.nearest_all,
    ("cx_reaching_local_weighted", "networkx"): at_least.reaching(False),
    ("cx_reaching_global_weighted", "networkx"): at_least.reaching(True),
    ("nxo_prominent_group_members", "networkx"): at_least.prominent_members,
    ("nxo_prominent_greedy", "networkx"): at_least.prominent_greedy(3),
    ("network_lag_model", "sna"): at_least.autocorrelation_model("lag"),
    ("network_error_model", "sna"): at_least.autocorrelation_model("error"),
    ("paths_goldberg_radzik_shift", "networkx"): at_least.goldberg_radzik_shift,
    ("color_saturation_largest_first", "definition"): coloured("saturation_largest_first"),
    # a first free colour for every node in some order, whichever: that the order is a connected one is not asked
    ("color_connected_sequential_bfs", "definition"): at_least.bounded(coloured("connected_sequential_bfs")),
    ("color_connected_sequential_dfs", "definition"): at_least.bounded(coloured("connected_sequential_dfs")),
    ("ap_clique_removal", "networkx"): at_least.bounded(at_least.clique_removal),
    ("ap_large_clique_size", "networkx"): at_least.bounded(at_least.clique_size),
    ("css_consensus_romney_batchelder", "definition"): at_least.bounded(at_least.reports),
    ("cx_load_weighted_definition", "sna"): at_least.bounded(at_least.loads),
    ("epi_sir_continuous", "igraph"): at_least.bounded(at_least.spreading(5)),
    ("ergm_terms_change_sums_undirected_contested", "ergm"): at_least.bounded(at_least.contested_changes),
    ("infomap_codelength", "infomap"): at_least.bounded(at_least.code_length),
    ("infomap_quality", "igraph"): at_least.code_length_igraph,
    ("voronoi_radius1", "pyigraph"): at_least.bounded(at_least.labels),
    ("louvain_quality", "gephi"): at_least.bounded(at_least.mean_modularity),
}
SAMPLES = {("label_prop_fast_seeds", "pyigraph"): at_least.outcomes()}
SAMPLES |= {("leiden_seeds", x): at_least.outcomes() for x in ("leidenalg", "networkit", "networkx", "pyigraph")}
SAMPLES |= {("leiden_seeds_weighted", x): at_least.outcomes(weighted=True) for x in ("leidenalg", "networkit", "pyigraph")}
SAMPLES |= {("leiden_seeds_cpm", x): at_least.outcomes(resolution=0.1, cpm=True) for x in ("leidenalg", "networkx", "pyigraph")}
SAMPLES |= {("louvain_seeds", x): at_least.outcomes() for x in ("networkx", "pyigraph")}
SAMPLES |= {("louvain_seeds_resolution", x): at_least.outcomes(resolution=0.5) for x in ("networkx", "pyigraph")}
AT_LEAST |= SAMPLES
# These blocks have an `expect`, a reading. JGraphT's has no value where the tool's changes from run to run: the rule lists what it can be.
# Gephi's is off where another node takes the largest sum late in the iteration: the rule follows it past that step
BESIDE = {("transitivity", "jgrapht"): at_least.triples_with_parallels,
          ("eigenvector", "gephi"): at_least.gephi_eigenvector(),
          ("eigenvector_undirected", "gephi"): at_least.gephi_eigenvector(either=True)}
AT_LEAST |= BESIDE
# NetworKit's eigenpairs: the rule of runner/in_words.py passes a vector that leaves little beside whatever other eigenvalue
# (runner/proven.py pairs_near); this one holds it to the distance of the nearest.
NEAR = {(e, "networkit"): in_words.reads(in_words.one_a_pair, proven.pairs_near(e.endswith("weighted"), drops=True))
        for e in ("eig_laplacian_smallest", "eig_laplacian_smallest_lanczos", "eig_laplacian_weighted")}
OWN = {**in_words.OWN, **AT_LEAST, **NEAR}
OF_ROWS = (*in_words.OF_ROWS, *SAMPLES.values())        # these read the rows of an answer, not one list of all its numbers
# why no rule judges the others of harness/declared_unchecked.tsv
_FIT = "a partial table of a fit whose optimizer stops short of its own maximum: how far is known by example only"
NO_RULE = {("rem_fit_activity", "remstats"): _FIT, ("rem_fit_basic", "remstats"): _FIT, ("rem_fit_closure", "remstats"): _FIT,
           ("rem_fit_ties", "remstats"): "a partial table of a fit of another likelihood, which the optimizer does not always bring to its maximum"}
# Blocks whose `expect` is a distance around the other side's value (`within`), wide as a tenth of it where the answer hangs on ties or
# on a random start: what else is known of the side's answer. The first four work out whether some run of the method ends there; the
# others refuse what no division into groups has.
WITHIN = {("fast_greedy" + x, side): at_least.merged(bool(x)) for x in ("", "_weighted") for side in ("definition", "networkx")}
WITHIN |= {("fast_greedy_resolution", side): at_least.bounded(at_least.merged(False, 0.5)) for side in ("definition", "networkx")}
WITHIN |= {("leiden_modularity", "pyigraph"): at_least.bounded(at_least.of_groups()),
           ("leiden_cpm", "pyigraph"): at_least.bounded(at_least.of_groups(0.1, True)),
           ("spinglass_energy", "pyigraph"): at_least.bounded(at_least.energy(False)),
           ("spinglass_energy_simple", "pyigraph"): at_least.bounded(at_least.energy(True))}
# The other tools' sides of the same searches, which hold an answer from one side only (`compare: ge`, `le`): the same rules
WITHIN |= {("leiden_modularity", side): at_least.bounded(at_least.of_groups()) for side in ("leidenalg", "networkit")}
WITHIN |= {("leiden_cpm", "leidenalg"): at_least.bounded(at_least.of_groups(0.1, True))}
WIDE = 1e-3                     # a distance of more than this share of the largest value is a window, and no test of the value
WALKTRAP = {"walktrap": False, "walktrap_steps2": False, "walktrap_weighted": True}         # entry: weighted


NOT_FINITE = "a value that is not finite, which no answer of this measure has"


def verdict(entry, side, g, values) -> str | None:
    """What the rule of (entry, side) says of its values as they are read from a file, a list of numbers or of rows: "", what is
    wrong with them, or None where there is no rule or it does not decide. A rule that cannot be worked out because it reads nodes, groups or a
    fraction where the answer has an infinity or no number refuses the answer; any other error is raised."""
    try:
        return _verdict(entry, side, g, values)
    except (OverflowError, ValueError):
        if all(isinstance(x, (int, float)) and math.isfinite(x) for r in values for x in (r if isinstance(r, (list, tuple)) else (r,))):
            raise
        return NOT_FINITE


# (weights, how often an undirected loop counts, along the arcs into a node, parallel ties as one) of the rules of runner/in_words.py
# that take the largest eigenvalue from a solver
EIGEN = {(e, s): (e.startswith("eigenvector_weighted"), 2, True, False) for e, s in in_words.OWN if e in ("eigenvector", "eigenvector_weighted") and s != "networkit"}
EIGEN |= {(e, "graphtool"): (e == "eigenvector_weighted_networkx", 2, True, False) for e in ("eigenvector_networkx", "eigenvector_weighted_networkx")}
EIGEN |= {("eigenvector_networkx", "definition"): (False, 1, True, False), ("eigenvector_sna", "sna"): (False, 0, False, True),
          ("eigenvector_sna", "definition"): (False, 0, False, True)}


def on_proven_root(g, values, why, weighted, loops, into=True, simple=False) -> str | None:
    """`why`, what a rule that trusts a solver's eigenvalue says of a vector, where the proven bounds bear that eigenvalue out; else
    what they say by themselves (runner/perron.py). Weights that lie far apart round a cycle are where a solver is off, and a right
    vector was called wrong. What the rule says of the size or the length of the answer holds either way."""
    if why and not why.startswith(("leaves ", "belongs to another eigenvalue: ", "no eigenvector")):
        return why
    import numpy as np

    from runner import perron
    v = [x[0] if isinstance(x, (list, tuple)) else x for x in values]
    if not 0 < g.n <= in_words.MOST or len(v) != g.n or not all(isinstance(x, (int, float)) and math.isfinite(x) for x in v):
        return why
    a = np.zeros((g.n, g.n))
    for s, t, w in g.edges:
        w = w if weighted else 1.0
        if s == t:
            a[s, s] += w * (bool(loops) if g.directed else loops)
        else:
            a[s, t] = 1.0 if simple else a[s, t] + w
            if not g.directed:
                a[t, s] = a[s, t]
    if not g.directed or not a.any() or not perron.solver_is_off(a.T if into else a):
        return why
    return perron.judged(a.T if into else a, v) if any(v) else None


def _verdict(entry, side, g, values) -> str | None:
    rule = AT_LEAST.get((entry, side)) or NEAR.get((entry, side))
    if rule is None:
        why = in_words.verdict(entry, side, g, values)
        if (entry, side) in EIGEN:
            why = on_proven_root(g, values, why, *EIGEN[entry, side])
        if why is None and entry in WALKTRAP and (entry, side) in in_words.OWN and len(values) == 1 and g.edges \
                and all(w >= 0 for *_e, w in g.edges):
            x = values[0][0] if isinstance(values[0], (list, tuple)) else values[0]         # of a run or not: is it a modularity?
            return at_least.quality(g, x, g.n, 1.0, False, WALKTRAP[entry]) or None if isinstance(x, (int, float)) else why
        return why
    rows = [[math.nan if x is None or isinstance(x, str) else float(x) for x in (r if isinstance(r, (list, tuple)) else (r,))]
            for r in values]
    return rule(g, rows if rule in OF_ROWS else [x for r in rows for x in r])


def width(forms, values) -> float:
    """The distance that the `within` of a block (its forms on this network) leaves, over the largest value; 0 where the block has
    another form too, by which the value can be tested, or none."""
    if not forms or any(set(f) != {"within"} for f in forms):
        return 0.0
    top = max((abs(x) for x in values if math.isfinite(x)), default=0.0)
    return max(float(f["within"].get("rel", 0)) + (float(f["within"].get("abs", 0)) / top if top else math.inf) for f in forms)


def within(entry, side, g, values, forms) -> tuple[str | None, str]:
    """(verdict, what to say) of an answer that a `within` lets pass, a list of numbers: "" where it is no window or a rule finds the
    answer to be of the method, what is wrong with it, or None: it lies inside the window, and that is all that is known."""
    share = width(forms, values)
    if share <= WIDE:
        return "", ""
    rule = WITHIN.get((entry, side))
    why = rule(g, values) if rule is not None and g is not None else None
    if why is not None:
        return why, why or "some run of the method gives it"
    return None, f"{WINDOW} of {share:.1%} of the value" if math.isfinite(share) else f"{WINDOW} around 0"


WINDOW = "inside a declared window"


def one_sided(entry, side, g, values) -> str | None:
    """What is wrong with an answer that a row holds from one side only, the result of a search: within the bound it can still be
    the quality or the energy of no division into groups (the rules of WITHIN). None: nothing found, or no rule."""
    rule = WITHIN.get((entry, side))
    if rule is None or g is None:
        return None
    try:
        return rule(g, [float(x) for x in values]) or None
    except (TypeError, ValueError):
        return "no list of numbers"


def judged(entry, side, table=None) -> str:
    """What a rule makes of a side's answer: "worked out" (right or wrong, where it reaches), "refused" (only what no answer
    can be is told; none is found right), or "" without a rule."""
    rule = (OWN if table is None else table).get((entry, side))
    return "" if rule is None else "refused" if getattr(rule, "refuses_only", False) or rule is at_least.code_length_igraph else "worked out"


def told(entry, side, g, values, block, fixture) -> str | None:
    """`verdict`, on a fixture of the manifest. Where the side's block names the network itself (`differs_on`), its words
    speak of the tool's fault there (walktrap, F010; the prominent group, F115), and the answer that the fault gives is the
    one documented."""
    why = verdict(entry, side, g, values)
    return "" if why in (in_words.STALE, at_least.OVERSTATED) and fixture in ((block or {}).get("differs_on") or ()) else why
