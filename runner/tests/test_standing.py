"""The lazy candidate (runner/lazy.py) against every object check: nothing it answers may count as agreed, except
where the idle object is the right answer of that graph. Which graphs those are is computed here (Right), with
code that shares nothing with runner/standing.py and runner/optima.py, never listed by hand."""
import itertools
import math
import os
import tempfile
import unittest
from fractions import Fraction

import networkx as nx

from runner import candidate, config, layers, lazy, objects, references as refs, standing, verify
from runner.tests.test_objects import HARNESS, _harness, graph_of, object_entries


def partitions(n):
    def grow(done, k):
        if len(done) == n:
            yield tuple(done)
            return
        for x in range(k + 1):
            yield from grow(done + [x], max(k, x + 1))
    return grow([], 0)


class Right:
    """Whether an idle object that passes its check is the right answer on `g`, by brute force or by a fact of the
    graph that a reader can see."""

    def __init__(self, g):
        self.g, self.n = g, g.n
        self.near = {v: set() for v in range(g.n)}
        for a, c, _w in g.edges:
            if a != c:
                self.near[a].add(c)
                self.near[c].add(a)
        self.edgeless = not any(self.near.values())
        self.complete = all(len(x) == g.n - 1 for x in self.near.values())
        self.comp = list(range(g.n))
        for _ in range(g.n):
            for a, c, _w in g.edges:
                self.comp[a] = self.comp[c] = min(self.comp[a], self.comp[c])
        self.parts = len(set(self.comp))
        self.kept = {}

    # -- feedback arcs: at least one arc of every disjoint pair u -> v, v -> u and every loop; else every order

    def fewest_arcs(self, arcs, directed):
        if not directed:
            return len(arcs) - self.n + self.parts
        count = {}
        for a, c in arcs:
            count[a, c] = count.get((a, c), 0) + 1
        low = sum(k if a == c else min(k, count.get((c, a), 0)) / 2 for (a, c), k in count.items())
        if self.n > 9:
            return low                                       # a bound: equal sizes prove the optimum
        best = [0] + [math.inf] * ((1 << self.n) - 1)         # the arcs that run back into the nodes placed
        for s in range(1 << self.n):
            for v in range(self.n):
                if not s >> v & 1:
                    back = sum(k for (a, c), k in count.items() if a == v and (s >> c & 1 or c == v))
                    best[s | 1 << v] = min(best[s | 1 << v], best[s] + back)
        return best[-1]

    # -- partitions

    def largest(self, weight, lab):
        """No partition has a larger sum of `weight` over the pairs inside groups than `lab`."""
        n = self.n
        w = [[weight(a, c) for c in range(n)] for a in range(n)]            # whole numbers
        both = [(a, c, w[a][c] + w[c][a]) for a in range(n) for c in range(a)]
        total = lambda x: sum(k for a, c, k in both if x[a] == x[c])  # noqa: E731
        inside = [w[a][c] for a in range(n) for c in range(n) if a != c and lab[a] == lab[c]]
        across = [w[a][c] for a in range(n) for c in range(n) if lab[a] != lab[c]]
        if min(inside, default=0) >= 0 and max(across, default=0) <= 0:
            return True
        return n <= 10 and total(lab) >= max(map(total, partitions(n)))

    def modularity(self, lab, directed):
        pairs = {(a, c) for a, c, _w in self.g.edges if a != c}
        if not directed:
            pairs |= {(c, a) for a, c in pairs}
        if not pairs:
            return True
        out, into = [0] * self.n, [0] * self.n
        for a, c in pairs:
            out[a] += 1
            into[c] += 1
        m = len(pairs)
        return self.largest(lambda a, c: m * ((a, c) in pairs) - out[a] * into[c], lab)

    def fixed(self, near, lab):
        for v, x in near.items():
            count = {}
            for u in x:
                count[lab[u]] = count.get(lab[u], 0) + 1
            if count and count.get(lab[v], 0) < max(count.values()):
                return False
        return all(self.comp[a] == self.comp[c] for a in range(self.n) for c in range(a) if lab[a] == lab[c])

    def only_fixed(self, near):
        """The network has one state that label propagation can end in."""
        if self.edgeless or self.complete:
            return True
        key = str(near)
        if self.n <= 8 and key not in self.kept:
            self.kept[key] = sum(self.fixed(near, x) for x in partitions(self.n)) == 1
        return self.kept.get(key, False)

    # -- tours

    def shortest(self, weighted):
        if self.n > 10 or self.parts != 1:
            return None
        n = self.n
        d = [[0 if a == c else math.inf for c in range(n)] for a in range(n)]
        for a, c, w in self.g.edges:
            if a != c:
                d[a][c] = d[c][a] = min(d[a][c], w if weighted else 1)
        for k, a, c in itertools.product(range(n), repeat=3):
            d[a][c] = min(d[a][c], d[a][k] + d[k][c])
        best = {(1, 0): 0}
        for s in range(1, 1 << n, 2):
            for v in range(n):
                if (s, v) in best:
                    for u in range(n):
                        if not s >> u & 1:
                            k = s | 1 << u, u
                            best[k] = min(best.get(k, math.inf), best[s, v] + d[v][u])
        index = sum(d[v][(v + 1) % n] for v in range(n))
        return index <= min(best.get(((1 << n) - 1, v), math.inf) + d[v][0] for v in range(n)) + 1e-9

    def lightest(self, forest, weighted):
        for a, c, w in self.g.edges:
            reach = {a}                                      # what the lighter or equal edges of the forest join
            for _ in forest:
                for x, y, k in forest:
                    if k <= (w if weighted else 1) and (x in reach) != (y in reach):
                        reach |= {x, y}
            if c not in reach:
                return False
        return True

    def answer(self, check, params, name, lines):
        g, n = self.g, self.n
        flat = [x for ln in lines for x in objects.group(ln)]
        arcs = [(a, c) for a, c, _w in g.edges]
        loose = {(a, c) for a, c in arcs if a != c}
        if check == "feedback_arc_set":
            return len(flat) == self.fewest_arcs(arcs, g.directed)
        if check == "fas_eades_bound":
            return len(lines) == self.fewest_arcs([(a, c) for a, c in loose if (c, a) not in loose or a < c], True)
        if check == "feedback_vertex_set":                   # a node with a loop is in every set: equal sizes prove it
            return len(flat) == len({a for a, c in arcs if a == c})
        if check in ("mis_check", "threshold_order"):
            return self.edgeless if check == "mis_check" or name == "nobody joins" else self.complete
        if check in ("greedy_color_valid", "st_coloring_valid"):
            return len(set(flat)) == (n if self.complete else 1 if self.edgeless else 0)
        if check == "kernighan_lin_valid":                   # no edge between the sides: no cut is smaller
            return all(flat[a] == flat[c] for a, c in arcs)
        if check == "hamiltonian_path_valid":
            ties = loose if g.directed else loose | {(c, a) for a, c in loose}
            return all((v, v + 1) in ties for v in range(n - 1)) if name == "index order" else self.no_path(ties)
        if check in ("planar_rotation", "planar_darts", "kuratowski_subdivision", "kuratowski_in_the_graph",
                     "nonplanar_part", "outerplanar_obstacle", "planar_drawing"):
            apex = [(v, n) for v in range(n)] if check == "outerplanar_obstacle" else []
            plane = lambda edges: nx.check_planarity(nx.Graph(list(edges) + apex))[0]  # noqa: E731
            sound = check in ("planar_rotation", "planar_darts", "planar_drawing")
            if name == "none":
                return plane(loose) != sound
            if sound:                                        # NetworkX traces the faces of the same rotations
                return plane(loose) and (check != "planar_rotation" or self.traced(flat))
            once = sorted({(min(e), max(e)) for e in loose})
            return not plane(once) and all(plane(once[:i] + once[i + 1:]) for i in range(len(once)))
        if check == "asteroidal_triple_found":
            h = self.simple()
            if name == "none":
                return nx.find_asteroidal_triple(h) is None
            return all(nx.has_path(h.subgraph(set(h) - set(h[c]) - {c}), a, x) and not h.has_edge(a, x)
                       for a, x, c in ((0, 1, 2), (0, 2, 1), (1, 2, 0)))
        if check in ("tree_decomposition", "junction_tree"):
            return self.complete
        if check == "minimal_fill":
            return nx.is_chordal(self.simple()) if name == "nothing added" else self.complete
        if check == "walks_that_meet_every_node":
            return self.parts > 1 or n < 2 if name == "none" else self.along_the_index()
        if check == "best_cycle":
            return name == "none" and nx.is_directed_acyclic_graph(nx.MultiDiGraph(arcs))
        if check == "spanner":
            return self.edgeless if name == "empty lists" else self.no_edge_can_go(params["stretch"])
        if check == "three_bmatchings":
            at = [sum((a == v) + (c == v) for a, c in arcs) for v in range(n)]
            return not loose if name == "empty lists" else all(x <= 1 + v % 3 for v, x in enumerate(at))
        if check == "three_best_matchings":
            h = self.simple()
            one = set() if name == "empty lists" else set(zip(*[iter(int(x) for x in flat[1:1 + 2 * int(flat[0])])] * 2))
            much = lambda m: sum(h.edges[e]["weight"] for e in m)  # noqa: E731
            best, most, least = nx.max_weight_matching(h), nx.max_weight_matching(h, True), nx.min_weight_matching(h)
            near = lambda x, y: abs(x - y) <= 1e-9 * max(1, abs(y))  # noqa: E731
            return near(much(one), much(best)) and len(one) == len(most) and near(much(one), much(most)) and near(much(one), much(least))
        if check == "two_factors":
            h = self.simple()
            ring = [(v, (v + 1) % n) for v in range(n)]
            if name == "index order":
                return n > 2 and n % 2 == 0 and all(h.has_edge(*e) for e in ring)
            if name == "empty lists":
                return False
            for k in (1, 2):
                if min((d for _v, d in h.degree), default=0) >= k:
                    try:
                        nx.k_factor(h, k)
                        return False
                    except nx.NetworkXUnfeasible:
                        pass
            return True
        if check == "random_approximations":
            return n <= 1
        if check == "two_colouring":
            return all(flat[a] != flat[c] for a, c in arcs) and set(flat) <= {0.0, 1.0}
        if check in ("maximal_matching", "two_matchings_valid"):
            return self.edgeless if name == "empty lists" else all(len(x) <= 1 for x in self.near.values())
        if check == "cycle_basis":
            return len(arcs) - n + self.parts == 0 or not loose
        if check in ("biconnected_components", "clique_removal_valid", "nx_ramsey_valid"):
            return self.edgeless if check == "biconnected_components" else n <= 1
        if check == "euler_circuit":
            steps = [tuple(ln) for ln in lines]
            return ({frozenset(e) for e in steps} == {frozenset(e) for e in arcs}
                    and all(e[1] == f[0] for e, f in zip(steps, steps[1:] + steps[:1])))
        if check == "maximum_flow":
            return self.comp[0] != self.comp[n - 1] or n == 1 or (
                g.directed and not self.reaches(0, n - 1))
        if check == "girvan_newman":
            return len(set(self.comp)) >= (params.get("k") or 2) and name in (
                "one group per component", "every node alone" if self.edgeless else "one group per component")
        if check == "spanning_trees_valid":
            return len(loose) == len([e for e in arcs if e[0] != e[1]]) == n - 1
        if check == "spanning_forest":                       # no edge left out is lighter than one it could replace
            return self.edgeless if name == "no edges" else self.lightest(lines, params.get("weighted") and g.weighted)
        if check == "fluid_group_count":
            size = {x: flat.count(x) for x in set(flat)}
            for v in range(n):
                d = {x: sum(Fraction(1, size[x]) for u in self.near[v] | {v} if flat[u] == x) for x in size}
                if d[flat[v]] < max(d.values()):
                    return False
            return len(size) == params["k"]
        if check in ("closed_tour", "five_closed_tours", "anneal_tours_valid"):
            return self.shortest(g.weighted and check != "anneal_tours_valid")
        if check == "label_prop_fixed_point":
            return self.only_fixed(self.near) and not (params.get("weighted") and g.weighted)
        if check == "seeded_labels_valid":
            if not g.directed:
                return self.only_fixed(self.near)
            out = {v: {c for a, c in loose if a == v} for v in range(n)}
            both = {v: [c for a, c in loose if a == v] + [a for a, c in loose if c == v] for v in range(n)}
            return self.only_fixed(out) and self.only_fixed(both)
        if check in ("louvain_partition", "two_connected_partitions"):
            groups = [ln[1:] for ln in lines if ln[0] == 1] if check == "two_connected_partitions" else lines
            lab = {v: i for i, x in enumerate(groups) for v in x}
            return self.modularity([lab[v] for v in range(n)], g.directed)
        if check == "groups_connected":
            if params.get("objective") == "cpm":
                pairs, res = loose | {(c, a) for a, c in loose}, Fraction(str(params["resolution"]))
                return self.largest(lambda a, c: (a != c) * (res.denominator * ((a, c) in pairs) - res.numerator), flat)
            return self.modularity(flat, False)
        if check == "energy_of_partition":
            return self.modularity(flat[1:], False)
        if check == "codelength_of_partition":
            flow = objects.walk_flow(g)
            return n <= 8 and flat[0] <= 1e-9 + min(layers.map_equation_of(flow, list(x)) for x in partitions(n))
        return False

    def simple(self):
        g = nx.Graph()
        g.add_nodes_from(range(self.n))
        for a, c, w in self.g.edges:
            if a != c and not g.has_edge(a, c):
                g.add_edge(a, c, weight=w)
        return g

    def traced(self, flat):
        emb, i = nx.PlanarEmbedding(), 0
        for v in range(self.n):
            k = int(flat[i])
            emb.add_node(v)
            for j, w in enumerate(flat[i + 1:i + 1 + k]):
                emb.add_half_edge(v, int(w), **({"cw": int(flat[i + j])} if j else {}))
            i += 1 + k
        emb.check_structure()                                # raises where the faces do not fit
        return True

    def along_the_index(self):
        g = self.simple()
        steps = [(v, (v + 1) % self.n) for v in range(self.n)]
        return nx.is_connected(g) and all(g.has_edge(*e) for e in steps) and sum(g.edges[e]["weight"] for e in steps) <= (
            2 * nx.minimum_spanning_tree(g).size("weight") + 1e-9)

    def no_edge_can_go(self, stretch):
        g = self.simple()
        for a, c, w in list(g.edges(data="weight")):
            g.remove_edge(a, c)
            if nx.has_path(g, a, c) and nx.dijkstra_path_length(g, a, c) <= stretch * w:
                return False
            g.add_edge(a, c, weight=w)
        return True

    def no_path(self, ties):
        """A reason a reader can follow why no path meets every node: it would pair n - 1 nodes with a next one of their
        own, and the ties allow fewer pairs; or the network is in several parts."""
        if self.parts > 1:
            return True
        before = {}

        def pair(v, seen):
            for a, c in ties:
                if a == v and c not in seen:
                    seen.add(c)
                    if c not in before or pair(before[c], seen):
                        before[c] = v
                        return True
            return False
        return sum(pair(v, set()) for v in range(self.n)) < self.n - 1

    def reaches(self, a, b):
        seen, todo = {a}, [a]
        while todo:
            v = todo.pop()
            for x, y, w in self.g.edges:
                if x == v and y not in seen and w > 0:
                    seen.add(y)
                    todo.append(y)
        return b in seen


class LazyCandidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.common, cls.entries = _harness(), object_entries()

    def reference(self, entry, fixture):
        for o in self.entries[entry]["oracles"]:
            p = refs.golden_path(HARNESS, o, fixture, entry)
            if os.path.exists(p):
                got = refs.mode_values(refs.parse_golden(p), "values")
                if not got or any(x == x for x in got):
                    return got
        return None

    def test_no_idle_object_counts_as_agreed_unless_it_is_the_right_answer(self):
        count = {"wrong": 0, "valid only": 0, "agreed": 0, "undecided": 0}
        not_right = []
        for fixture in self.common.fixture_names():
            g = graph_of(self.common.load_fixture(fixture))
            right = Right(g)
            for entry, spec in self.entries.items():
                ref = self.reference(entry, fixture)
                if ref is None:
                    continue
                check, params = spec["object"]["check"], spec.get("params") or {}
                for name, lines in lazy.answers(check, g, params):
                    try:
                        got, why = objects.judged(spec["object"], g, params, refs.mode_values(lines, "values"))
                    except objects.ObjectError:
                        count["wrong"] += 1
                        continue
                    except objects.NotDecided:
                        count["undecided"] += 1
                        continue
                    got = refs.mode_values(got, "values")
                    if len(got) != len(ref) or any(x != y and (x == x or y == y) for x, y in zip(got, ref)):
                        count["wrong"] += 1
                    elif why:
                        count["valid only"] += 1
                    else:
                        count["agreed"] += 1
                        if not right.answer(check, params, name, lines):
                            not_right.append((entry, fixture, name))
        self.assertEqual(not_right, [])
        # both sides of the test were met: idle objects that prove nothing, and idle objects that are right
        self.assertGreater(count["valid only"], 300, count)
        self.assertGreater(count["agreed"], 100, count)
        self.assertGreater(count["wrong"], 1000, count)

    def test_every_check_has_an_idle_answer_and_every_rule_a_check(self):
        g = graph_of(self.common.load_fixture("karate"))
        for entry, spec in self.entries.items():
            self.assertTrue(lazy.answers(spec["object"]["check"], g, spec.get("params") or {}), entry)
        self.assertEqual(set(standing.STANDING) - set(objects.CHECKS), set())

    def test_the_lazy_candidate_in_the_verify_lane(self):
        """The whole lane, a candidate process included. karate has none of the graphs on which an idle object is the
        right answer, spanning forests apart (without weights any of them is a least one), and "there is none" where
        that is so: karate is not planar and has no such embedding or drawing, and it has no 1-factor and no 2-factor,
        since 11 of its nodes would share neighbours that are too few."""
        seen, none_there, entries = {}, set(), {k: v for k, v in self.entries.items() if v["object"]["check"] != "spanning_forest"}
        for turn in range(4):
            d, out = tempfile.mkdtemp(), tempfile.mkdtemp()
            lazy.write_candidate(d, entries, turn)
            _v, items, summary = verify.run_verify(config.load(), candidate.load(d), HARNESS, out,
                                                   fixtures={"karate"}, canaries=False, emit=lambda s: None)
            for it in items:
                if self.reference(it["entry"], "karate") is None and it["class"] == verify.OBJECT_CHECKED:
                    none_there.add(it["entry"])
                    continue
                self.assertNotIn(it["class"], verify.AGREED, (turn, it["id"], it["detail"]))
                seen[it["class"]] = seen.get(it["class"], 0) + 1
            if turn < 2:
                self.assertLessEqual(none_there, {"st_kfactor_edges_valid"})
        self.assertEqual(none_there, {"st_kfactor_edges_valid", "pl_embedding_darts", "pl_embedding_valid", "pl_layout_valid", "st_embedding_euler"})
        self.assertGreater(seen.get(verify.VALID_ONLY, 0), 20, seen)
        self.assertGreater(seen.get("mismatch.value", 0), 50, seen)


if __name__ == "__main__":
    unittest.main()
