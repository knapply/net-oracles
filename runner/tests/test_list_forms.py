"""Lists in any order, and what is free inside one: the forms `sorted`, `sets`, `edges`, `cycles`.

Every list of every reference file of an entry that is compared as lists is written another way
(read from its end, begun at its second number, its first two numbers changed over, its last
two), and the comparison of the verify lane (references.received against references.mode_values)
must take the changed answer for the reference exactly where it is the same answer. What "the
same answer" is, is said here a second time and in another way than runner/references.py says
it: by the arcs, edges and cycles themselves, each cycle as the set of all its readings.
"""
import collections
import json
import os
import unittest

from runner import references as refs, replay

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HARNESS = os.path.join(REPO, "harness")

# Why an entry is compared as true sets, so that the order of the numbers of a list says nothing.
# An entry whose lists are arcs, edges with weights, cycles or paths does not belong here.
TRUE_SETS = {
    "nx_cliques_order": "cliques", "max_cliques": "cliques", "max_cliques_min3": "cliques",
    "max_cliques_as_graphtool": "cliques", "st_chordal_order": "cliques",
    "n_cliques_2": "sets of nodes", "n_cliques_3_min4": "sets of nodes", "n_clans_2": "sets of nodes",
    "k_plexes_2": "sets of nodes", "k_plexes_3_min5": "sets of nodes", "lambda_sets": "sets of nodes",
    "nx_k_clique_communities": "sets of nodes", "bicomponents": "components", "nxo_kosaraju": "components",
    "conn_k_components": "components, each number k 1000 + node",
    "bridges": "the two ends of an edge without direction", "bridges_as_rustworkx": "the two ends of an edge without direction",
    "paths_predecessors_unweighted": "each number names the node and its predecessor: v (n + 1) + u",
    "paths_predecessors_weighted": "each number names the node and its predecessor: v (n + 1) + u",
    "paths_predecessors_weighted_tight": "each number names the node and its predecessor: v (n + 1) + u",
    "paths_predecessors_weighted_no_source": "each number names the node and its predecessor: v (n + 1) + u",
    "paths_all_shortest_unweighted": "each number names the node and its place on the path: i n + v",
    "paths_all_shortest_weighted": "each number names the node and its place on the path: i n + v",
    # two whose form is settled apart from this file
    "conn_st_edge_cut": "settled apart", "flow_gomory_hu_tree": "settled apart",
}
ARCS = ("dag_closure_cycles", "dag_closure_never", "dag_closure_always", "dag_closure_never_as_graphtool", "dag_reduction")
EDGES = ("tree_mst_edges_kruskal", "tree_maxst_edges_kruskal")
CYCLES = ("cyc_simple", "cyc_simple_bound4", "cyc_chordless", "cyc_chordless_bound5")


def tup(v):
    return v if isinstance(v, tuple) else (v,)


def readings(c, both):
    """Every way to write the cycle c: begun at each node, and both ways round where `both`."""
    ways = (c, c[::-1]) if both else (c,)
    return frozenset(w[i:] + w[:i] for w in ways for i in range(len(w)))


def meaning(lines, mode, directed):
    """The answer itself, as a multiset of arcs (whole lists), edges or cycles."""
    lines = [tup(v) for v in lines]
    if mode == "sorted":
        return collections.Counter(lines)
    if mode == "sets":
        return collections.Counter(frozenset(collections.Counter(g).items()) for g in lines)
    if mode == "edges":
        return collections.Counter((frozenset(collections.Counter(g[:2]).items()), g[2:]) for g in lines)
    return collections.Counter(readings(g, not directed) for g in lines)


def goldens(entry, spec):
    """(source, network, directed, lines) of every reference file of the entry that holds a value."""
    for oracle in spec.get("oracles") or {}:
        base = os.path.join(HARNESS, "golden", oracle)
        for fx in sorted(os.listdir(base)) if os.path.isdir(base) else ():
            path = os.path.join(base, fx, entry + ".csv")
            if not os.path.exists(path):
                continue
            raw = refs.parse_golden(path)
            if raw is None or any(x != x for v in raw for x in tup(v)):
                continue
            with open(os.path.join(HARNESS, "fixtures", fx, "meta.json")) as f:
                yield oracle, fx, bool(json.load(f)["directed"]), raw


class Forms(unittest.TestCase):
    def test_what_each_form_leaves_free(self):
        same = lambda a, b, mode, d=None: refs.received(refs.flatten(a), mode, d) == refs.mode_values(b, mode, d)   # noqa: E731
        arcs = [(0.0, 1.0), (2.0, 1.0)]
        self.assertTrue(same(arcs[::-1], arcs, "sorted"))
        self.assertFalse(same([(1.0, 0.0), (2.0, 1.0)], arcs, "sorted"))            # an arc reversed
        self.assertTrue(same([(1.0, 0.0), (2.0, 1.0)], arcs, "sets"))               # which `sets` cannot see
        edges = [(0.0, 1.0, 5.0), (1.0, 2.0, 0.0)]
        self.assertTrue(same([(2.0, 1.0, 0.0), (1.0, 0.0, 5.0)], edges, "edges"))   # either end first, any order
        self.assertFalse(same([(0.0, 5.0, 1.0), (1.0, 2.0, 0.0)], edges, "edges"))  # a weight where a node stands
        self.assertFalse(same([(0.0, 1.0, 5.0), (0.0, 2.0, 1.0)], edges, "edges"))
        self.assertTrue(same([(0.0, 5.0, 1.0), (1.0, 2.0, 0.0)], edges, "sets"))
        ring = [(0.0, 1.0, 2.0, 3.0)]
        for d in (True, False):
            self.assertTrue(same([(2.0, 3.0, 0.0, 1.0)], ring, "cycles", d))        # begun elsewhere
            self.assertFalse(same([(0.0, 2.0, 1.0, 3.0)], ring, "cycles", d))       # through the nodes in another order
        self.assertTrue(same([(1.0, 0.0, 3.0, 2.0)], ring, "cycles", False))        # the other way round
        self.assertFalse(same([(1.0, 0.0, 3.0, 2.0)], ring, "cycles", True))        # which on arcs is another cycle
        self.assertFalse(same([(1.0, 0.0, 3.0, 2.0)], ring, "cycles", None))        # and unknown is never taken for it
        self.assertTrue(same([(0.0, 2.0, 1.0, 3.0)], ring, "sets"))

    def test_a_file_is_in_the_form_of_its_network(self):
        """A reference read without its network (directed None) is what it is with it: every cycle of an
        undirected network stands in the one form, so no file is refused for the way it walks a cycle."""
        for _stem, key, spec in refs.load_manifest(HARNESS):
            if spec.get("compare") == "cycles":
                for oracle, fx, directed, raw in goldens(key, spec):
                    self.assertEqual(refs.mode_values(raw, "cycles"), refs.mode_values(raw, "cycles", directed), (key, oracle, fx))

    def test_received_takes_any_order_and_no_broken_vector(self):
        self.assertEqual(refs.received([3.0, 1.0, 2.0], "sets"), [1.0, 2.0, 3.0])
        self.assertEqual(refs.received([-float("inf"), 2.0, 2.0, 5.0], "sets"), [-float("inf"), 2.0, 2.0, 5.0])   # left to differ
        self.assertEqual(refs.received(refs.flatten([(2.0, 1.0), (0.0, 3.0)]), "sorted"), refs.flatten([(0.0, 3.0), (2.0, 1.0)]))
        self.assertEqual(refs.lists_of(refs.flatten([(1.0, 2.0), ()])), [(1.0, 2.0), ()])

    def test_every_entry_has_the_form_of_its_question(self):
        manifest = {key: spec for _stem, key, spec in refs.load_manifest(HARNESS)}
        self.assertEqual({k for k, s in manifest.items() if s.get("compare") == "sets"}, set(TRUE_SETS))
        for names, mode in ((ARCS, "sorted"), (EDGES, "edges"), (CYCLES, "cycles")):
            for key in names:
                self.assertEqual(manifest[key].get("compare"), mode, key)
        self.assertEqual({k for k, s in manifest.items() if s.get("compare") in ("edges", "cycles")}, set(EDGES + CYCLES))

    def test_every_list_written_another_way(self):
        manifest = {key: spec for _stem, key, spec in refs.load_manifest(HARNESS)}
        for key in ARCS + EDGES + CYCLES + tuple(TRUE_SETS):
            spec = manifest[key]
            mode = spec["compare"]
            refused = passed = files = 0
            for oracle, fx, directed, raw in goldens(key, spec):
                if mode == "sets" and (files >= 8 or len(raw) > 2000):      # a true set: a few files show that nothing is refused
                    continue
                files += 1
                ref, mean = refs.mode_values(raw, mode, directed), meaning(raw, mode, directed)
                self.assertEqual(refs.mode_values(raw, mode), ref, (key, oracle, fx))
                self.assertEqual(refs.received(refs.flatten([tup(v) for v in raw][::-1]), mode, directed), ref, (key, oracle, fx))
                for how in replay.TURNS:
                    new = [replay.turn(tup(v), how) for v in raw]
                    if new == [tup(v) for v in raw]:
                        continue
                    same = meaning(new, mode, directed) == mean
                    got = refs.received(refs.flatten(new[::-1]), mode, directed) == ref
                    self.assertEqual(got, same, f"{key} on {fx} ({oracle}), every list {how}: "
                                     + ("another answer passes" if got else "the same answer is refused"))
                    refused += not got
                    passed += got
                    if not same and mode != "sets":     # what passed while every entry was compared as sets
                        self.assertEqual(refs.mode_values(new, "sets"), refs.mode_values(raw, "sets"))
            self.assertGreater(files, 0, key)
            if mode != "sorted":        # an arc has one way to be written; its list may stand anywhere (above)
                self.assertGreater(passed, 0, key)
            if mode != "sets":
                self.assertGreater(refused, 0, key)

    def test_a_number_that_names_its_place_is_free_to_stand_anywhere(self):
        """The paths and the predecessors: the order of a list is free, and a path walked from its end
        or a node taken for its predecessor is other numbers, which are refused."""
        manifest = {key: spec for _stem, key, spec in refs.load_manifest(HARNESS)}
        for key, why in TRUE_SETS.items():
            if not why.startswith("each number names"):
                continue
            refused = 0
            for _oracle, fx, _d, raw in goldens(key, manifest[key]):
                with open(os.path.join(HARNESS, "fixtures", fx, "meta.json")) as f:
                    n = json.load(f)["n"]
                ref = refs.mode_values(raw, "sets")
                if "place" in why:
                    paths = [[int(x) % n for x in sorted(tup(v))] for v in raw]
                    self.assertEqual(refs.mode_values([tuple(float(i * n + v) for i, v in enumerate(p)) for p in paths], "sets"), ref)
                    new = [tuple(float(i * n + v) for i, v in enumerate(p[::-1])) for p in paths]
                    differs = any(len(p) > 1 for p in paths)
                else:
                    pairs = [[divmod(int(x), n + 1) for x in tup(v)] for v in raw]
                    new = [tuple(float(u * (n + 1) + v) if u < n else float(v * (n + 1) + u) for v, u in g) for g in pairs]
                    differs = any(u < n and u != v for g in pairs for v, u in g)
                got = refs.received(refs.flatten(new), "sets") == ref
                self.assertEqual(got, not differs, (key, fx))
                refused += not got
            self.assertGreater(refused, 0, key)


if __name__ == "__main__":
    unittest.main()
