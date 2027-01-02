"""What two large numbers leave when they cancel (runner/cancels.py): a program that does what the entry says, both sides in
double precision and then the difference, is accepted, and wrong methods are not."""
import csv
import json
import math
import os
import unittest

import networkx as nx
import numpy as np

from runner import cancels, config, judge, objects, references as refs, verify
from runner.schema import Outcome

REFS = os.path.join(config.REPO, "harness")


def network(name):
    d = os.path.join(REFS, "fixtures", name)
    with open(os.path.join(d, "meta.json")) as f:
        meta = json.load(f)
    with open(os.path.join(d, "edges.csv"), newline="") as f:
        return dict(meta, path=os.path.join(d, "edges.csv")), [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1)) for r in csv.DictReader(f)]


def counted(meta, edges, terms, decay=0.5, own=0):
    """Every geometrically weighted term of `terms` counted with and without each tie, in double precision, the weights added one after
    another. `own`: a wrong count of the degrees, larger by that."""
    n, directed = meta["n"], meta["directed"]
    x = np.zeros((n, n))
    for a, b, _w in edges:
        if a != b:
            x[a, b] = 1
            if not directed:
                x[b, a] = 1
    r, top = 1 - math.exp(-decay), math.exp(decay)
    pairs = ~np.eye(n, dtype=bool) if directed else np.triu(np.ones((n, n), dtype=bool), 1)

    def weights(k):
        return float(np.cumsum(top * (1 - r ** k))[-1])

    def count(x):
        out = []
        for name in terms:
            if name in ("gwesp", "gwdsp"):
                shared = (x @ x)[pairs]
                out.append(weights(shared * x[pairs] if name == "gwesp" else shared))
            else:
                out.append(weights(x.sum(axis=0 if name == "gwidegree" else 1) + own))
        return np.array(out)
    total = np.zeros(len(terms))
    for i, j in np.argwhere(pairs):
        was = x[i, j]
        ends = ((i, j),) if directed else ((i, j), (j, i))
        for e in ends:
            x[e] = 1
        high = count(x)
        for e in ends:
            x[e] = 0
        low = count(x)
        for e in ends:
            x[e] = was
        total += high - low
    return total


class Judged(unittest.TestCase):
    """As the runner judges a row: the entry's tolerance, with and without what cancelling leaves."""

    def row(self, entry, name):
        spec = {k: s for _a, k, s in refs.load_manifest(REFS)}[entry]
        meta, edges = network(name)
        ref = refs.mode_values(refs.parse_golden(refs.golden_path(REFS, "definition", name, entry)), "values")
        flat = {k: float(v) for k, v in spec["tolerance"].items()}
        more = verify.left_by_cancelling(spec, meta, len(ref))
        self.assertEqual(len(more["more"]), len(ref))
        return spec, meta, edges, ref, flat, dict(flat, **more)

    def verdicts(self, ours, ref, flat, tol):
        """What the lane says of the row: the judge's comparison, and the second one that settles it, which has the last word."""
        said = [(judge.compare(ours, ref, [], x)[0], verify.row_raw({"special": None}, ours, ref, verify._tol(x))[0]) for x in (flat, tol)]
        for one, settled in said:
            self.assertEqual(one, settled)
        return said[0][0], said[1][0]

    def change_sums(self, name, terms, **wrong):
        meta, _edges = network(name)
        entry = "ergm_change_sums_" + ("directed" if meta["directed"] else "undirected")
        spec, meta, edges, ref, flat, tol = self.row(entry, name)
        at = {t.split(":")[0]: i for i, t in enumerate(spec["params"]["terms"])}
        ours = list(ref)
        for t, v in zip(terms, counted(meta, edges, terms, **wrong)):
            ours[at[t]] = float(v)
        return self.verdicts(ours, ref, flat, tol)

    def test_both_networks_counted_in_full(self):
        for name, terms in (("gnp_dir_dense", ("gwidegree", "gwodegree", "gwesp", "gwdsp")), ("real_small_bea_use71", ("gwidegree",)),
                            ("gnp_und_dense", ("gwdegree", "gwesp", "gwdsp"))):
            self.assertEqual(self.change_sums(name, terms), (Outcome.mismatch_value, Outcome.match), name)

    def test_wrong_weights_are_seen(self):
        for name, term, wrong in (("gnp_dir_dense", "gwidegree", {"own": 1}), ("gnp_dir_dense", "gwidegree", {"decay": 0.5001}),
                                  ("gnp_und_dense", "gwdegree", {"own": 1}), ("gnp_und_dense", "gwdsp", {"decay": 0.5001})):
            self.assertEqual(self.change_sums(name, (term,), **wrong)[1], Outcome.mismatch_value, (name, term, wrong))

    def test_a_number_past_its_own_room_is_refused_and_whole_numbers_have_none(self):
        _spec, _meta, _edges, ref, flat, tol = self.row("ergm_change_sums_directed", "gnp_dir_dense")
        for i, more in enumerate(tol["more"]):
            at = flat["abs"] + flat["rel"] * abs(ref[i]) + more
            for k, want in ((0.9, Outcome.match), (1.1, Outcome.mismatch_value)):
                ours = list(ref)
                ours[i] += k * at
                if more:
                    self.assertEqual(judge.compare(ours, ref, [], tol)[0], want, (i, k))
            if not more:
                self.assertEqual(ref[i], int(ref[i]))
                self.assertIs(judge.at(tol, i), tol)
        self.assertEqual(sum(map(bool, tol["more"])), 4)

    def test_the_vitality_from_two_sums(self):
        _spec, meta, edges, ref, flat, tol = self.row("dm_closeness_vitality_weighted", "real_small_activsg200")
        g = nx.Graph()
        for a, b, w in edges:
            if a != b:
                g.add_edge(a, b, weight=min(w, g[a][b]["weight"] if g.has_edge(a, b) else math.inf))

        def index(g):
            total = 0.0                                             # both orders of every pair, the longest first
            for d in sorted((x for _v, ds in nx.all_pairs_dijkstra_path_length(g) for x in ds.values()), reverse=True):
                total += d
            return total / 2
        ours = list(ref)
        whole = index(g)
        for v in (82, 0):
            if math.isfinite(ref[v]):
                ours[v] = whole - index(g.subgraph(set(g) - {v}))
        self.assertGreater(abs(ours[82] - ref[82]), flat["abs"])
        self.assertEqual(self.verdicts(ours, ref, flat, tol), (Outcome.mismatch_value, Outcome.match))
        ours[82] = ref[82] * (1 + 1e-6)
        self.assertEqual(self.verdicts(ours, ref, flat, tol)[1], Outcome.mismatch_value)

    def test_an_eigenvalue_of_zero_beside_a_large_one(self):
        """real_small_osm_village: the largest eigenvalue of classical scaling is 6822.36 and some are 0, which a solver in
        doubles gives as rounding of the largest. One rounding of 6822.36 is 7.6e-13, and the entry's own tolerance 1e-12."""
        _spec, meta, edges, ref, flat, tol = self.row("classical_mds_eigenvalues", "real_small_osm_village")
        self.assertEqual(len(tol["more"]), meta["n"])
        self.assertLess(tol["more"][0], 5e-14 * ref[0])
        sq = np.array(objects.scaling_distances(objects.Graph(meta["n"], False, edges).simple_adj()), float) ** 2
        j = np.eye(len(sq)) - 1 / len(sq)
        self.assertEqual(judge.compare(list(np.linalg.eigvalsh(-j @ sq @ j / 2)[::-1]), ref, [], tol)[0], Outcome.match)
        zero = min(range(len(ref)), key=lambda i: abs(ref[i]))
        for off, want in ((1.604e-12, (Outcome.mismatch_value, Outcome.match)), (1.1 * tol["more"][0] + 1e-12, (Outcome.mismatch_value,) * 2)):
            ours = list(ref)
            ours[zero] += off
            self.assertEqual(self.verdicts(ours, ref, flat, tol), want, off)

    def test_the_same_allowance_for_a_solver_as_in_the_fuzz_comparison(self):
        from fuzz import compare
        for n in (2, 31, 32, 33, 400):
            self.assertEqual(cancels.dense(n), compare.tau(n))

    def test_an_answer_judged_as_an_object_gets_no_room_by_number(self):
        points = {"conditioned": "classical_scaling", "object": {"check": "classical_scaling"}, "params": {"output": "points", "k": 2}}
        self.assertIsNone(cancels.room(points, 5, lambda: [(i, i + 1, 1.0) for i in range(4)], False, 2))

    def test_no_bound_where_nothing_follows(self):
        p = {"fn": "dm_closeness_vitality", "weighted": True}
        self.assertIsNone(cancels.bound("vitality", 3, [(0, 1, 1.0), (1, 2, -1.0)], False, p))
        self.assertIsNone(cancels.bound("vitality", 3, [(0, 1, 1.0)], False, p))                 # every value is infinite
        self.assertIsNone(cancels.bound("vitality", cancels.MAX_NODES + 1, [], False, p))
        self.assertEqual(verify.left_by_cancelling({"tolerance": {}}, {}, 3), {})


if __name__ == "__main__":
    unittest.main()
