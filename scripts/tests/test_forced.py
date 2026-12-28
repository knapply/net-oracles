"""The rules that say where a method leaves no choice (harness/forced.py), and the lists they give the manifest.

Each rule is tried on small random graphs against something written another way: the partitions and bisections against
plain runs of the method with the ties drawn, the matchings, factors and paths against every one listed. A rule
that claims one answer where a run gives another fails here, and so does a list that a rule did not make."""
import copy
import itertools
import random
import sys
import tomllib
import unittest
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
for p in (ROOT / "scripts", ROOT / "harness", ROOT / "harness" / "oracles", ROOT):
    sys.path.insert(0, str(p))
import check_manifest  # noqa: E402
import common  # noqa: E402
import forced  # noqa: E402
import forced_answers  # noqa: E402
from runner import cells, declared, optima, references  # noqa: E402


# ------------------------------------------------------------------ plain runs, the ties drawn

def partition(groups):
    return frozenset(frozenset(g) for g in groups if g)


def of_labels(lab):
    return partition([{v for v in range(len(lab)) if lab[v] == x} for x in set(lab)])


def bisection_run(n, w, side, rng):
    def cut(a):
        return sum(x for (i, j), x in w.items() if (i in a) != (j in a))
    a = set(side)
    while True:
        now, free, trail = set(a), set(range(n)), []
        for _ in range(min(len(a), n - len(a))):
            options = {}
            for u in now & free:
                for v in free - now:
                    options.setdefault(cut((now - {u}) | {v}), []).append((u, v))
            u, v = rng.choice(sorted(options[min(options)]))
            now, free = (now - {u}) | {v}, free - {u, v}
            trail.append((cut(now), frozenset(now)))
        least = min((c for c, _ in trail), default=0)
        if not trail or least >= cut(a):
            return partition([a, set(range(n)) - a])
        a = set(rng.choice([s for c, s in trail if c == least]))


def merging_run(adj, resolution, zero, rng):
    n, m2 = len(adj), sum(map(len, adj))
    groups = [{v} for v in range(n)]

    def quality(gs):
        return sum(Fraction(sum(len(adj[v] & g) for v in g), m2)
                   - resolution * Fraction(sum(len(adj[v]) for v in g), m2) ** 2 for g in gs)
    while m2:
        options, now = {}, quality(groups)
        for g, h in itertools.combinations(groups, 2):
            if any(adj[v] & h for v in g):
                new = [x for x in groups if x is not g and x is not h] + [g | h]
                options.setdefault(quality(new) - now, []).append(new)
        best = max(options, default=-1)
        if best < 0 or best == 0 and not (zero and rng.random() < 0.5):
            break
        groups = rng.choice(options[best])
    return partition(groups)


def propagation_run(adj, rng):
    n = len(adj)
    order, colour, spread = rng.sample(range(n), n), {}, rng.choice([1, 2, n])
    for v in order:
        colour[v] = rng.randrange(spread)
        while any(colour.get(u) == colour[v] for u in adj[v]):
            colour[v] += 1
    lab = rng.sample(range(n), n)

    def frequent(v):
        near = [lab[u] for u in adj[v]] or [lab[v]]
        return {x for x in near if near.count(x) == max(map(near.count, near))}
    while any(lab[v] not in frequent(v) for v in range(n)):
        for c in rng.sample(sorted(set(colour.values())), len(set(colour.values()))):
            for v, x in [(v, lab[v] if lab[v] in frequent(v) else max(frequent(v))) for v in range(n) if colour[v] == c]:
                lab[v] = x
    return of_labels(lab)


def louvain_run(n, arcs, rng):
    blocks, m = [{v} for v in range(n)], len(arcs)

    def gain(g, h):
        between = sum((a in g and c in h) or (a in h and c in g) for a, c in arcs)
        out, into = [[sum(arc[k] in s for arc in arcs) for s in (g, h)] for k in (0, 1)]
        return m * between - out[0] * into[1] - out[1] * into[0]
    while m:
        groups, at, moved, again = [set(x) for x in blocks], list(range(len(blocks))), False, True
        while again:
            again = False
            for i in rng.sample(range(len(blocks)), len(blocks)):
                groups[at[i]] -= blocks[i]
                gains = {j: gain(blocks[i], g) if g else 0 for j, g in enumerate(groups) if g or j == at[i]}
                if max(gains.values()) > gains[at[i]]:
                    at[i] = rng.choice([j for j in gains if gains[j] == max(gains.values())])
                    again = moved = True
                groups[at[i]] |= blocks[i]
        blocks = [g for g in groups if g]
        if not moved:
            break
    return partition(blocks)


def graphs(count, most, seed):
    """(n, directed, arcs, neighbour sets, {pair: weight}, the generator) of random graphs."""
    rng = random.Random(seed)
    for _ in range(count):
        n, p, directed = rng.randint(1, most), rng.choice([0.2, 0.4, 0.6, 0.9]), rng.random() < 0.4
        arcs = [(a, c) for a in range(n) for c in range(n) if a != c and (directed or a < c) and rng.random() < p]
        adj, high = forced.simple(n, [a for a, _ in arcs], [c for _, c in arcs]), rng.choice([1, 2, 40])
        yield n, directed, arcs, adj, {q: rng.randint(-1, high) for q in forced.pairs_of(adj)}, rng


def ruled(rule, *args, **kw):
    try:
        return rule(*args, **kw)
    except forced.Open:
        return "open"


class Rules(unittest.TestCase):
    def held(self, name, of, seed=5):
        """Every run ends in the forced answer; the rule says both, one answer and open, on some of the graphs."""
        seen = {"one": 0, "open": 0}
        for g in graphs(70, 7, seed):
            rule, run = of(*g)
            answer = ruled(rule)
            seen["open" if answer == "open" else "one"] += 1
            if answer != "open":
                self.assertEqual({run() for _ in range(8)}, {of_labels(answer)}, (name, g[:3], g[4]))
        self.assertTrue(all(x > 2 for x in seen.values()), (name, seen))

    def test_merging(self):
        for res in (1, 1.7):
            self.held(f"merges {res}", lambda n, d, arcs, adj, w, rng, res=res: (
                lambda: forced.merges(adj, res), lambda: merging_run(adj, Fraction(str(res)), True, rng)))
        self.held("strict merges", lambda n, d, arcs, adj, w, rng: (
            lambda: forced.merges(adj, zero_is_open=False), lambda: merging_run(adj, 1, False, rng)))

    def test_louvain(self):
        def of(n, d, arcs, adj, w, rng):
            both = set(arcs) | (set() if d else {(c, a) for a, c in arcs})
            return (lambda: forced.one_quality(n, [a for a, _ in arcs], [c for _, c in arcs], d),
                    lambda: louvain_run(n, both, rng))
        self.held("one_quality", of)

    def test_label_propagation(self):
        self.held("label_propagation", lambda n, d, arcs, adj, w, rng: (
            lambda: forced.label_propagation(adj), lambda: propagation_run(adj, rng)))

    def test_kernighan_lin(self):
        self.held("kernighan_lin", lambda n, d, arcs, adj, w, rng: (
            lambda: forced.kernighan_lin(n, w, set(range(n // 2))), lambda: bisection_run(n, w, set(range(n // 2)), rng)))

    def test_a_rule_blind_to_ties_is_caught(self):
        """The plant: the first of the tied merges taken for the only one."""
        blind, real = 0, forced.only
        forced.only = lambda ends, what: min(ends, key=sorted)
        try:
            with self.assertRaises(AssertionError):
                self.held("blind", lambda n, d, arcs, adj, w, rng: (
                    lambda: forced.merges(adj), lambda: merging_run(adj, 1, True, rng)))
            blind = 1
        finally:
            forced.only = real
        self.assertEqual(blind, 1)

    def test_matchings_factors_and_paths_against_every_one(self):
        keys = {"weight": lambda x: (x,), "most pairs, weight": lambda x: (1, x), "most pairs, least weight": lambda x: (1, -x)}
        seen = set()
        for n, d, arcs, adj, w, rng in graphs(120, 6, 3):
            pairs = forced.pairs_of(adj)
            every = [c for k in range(n // 2 + 1) for c in itertools.combinations(pairs, k) if len({x for q in c for x in q}) == 2 * k]
            for name, key in keys.items():
                def worth(m, key=key):
                    return tuple(sum(xs) for xs in zip(*(key(w[q]) for q in m))) or (0,) * len(key(0))
                best = max(map(worth, every))
                right = [sorted(m) for m in every if worth(m) == best]
                got = ruled(forced.only_best_matching, adj, w, key)
                self.assertEqual(got, right[0] if len(right) == 1 else "open", (name, w))
                seen.add((name, len(right) == 1))
            for k in (1, 2):
                right = [sorted(c) for c in itertools.combinations(pairs, n * k // 2)
                         if n * k % 2 == 0 and all(sum(v in q for q in c) == k for v in range(n))]
                got = ruled(forced.only_factor, adj, k)
                self.assertEqual(got, None if not right else right[0] if len(right) == 1 else "open", (k, pairs))
                seen.add((k, min(len(right), 2)))
            colour = [None] * n
            for part in forced.components(adj):
                colour[part[0]], queue = 0, [part[0]]
                for v in queue:
                    for u in adj[v]:
                        if colour[u] is None:
                            colour[u] = 1 - colour[v]
                            queue.append(u)
            if all(colour[a] != colour[c] for a, c in pairs):
                right = [m for m in every if len(m) == max(map(len, every))]
                mates = [next((x for q in right[0] if v in q for x in q if x != v), -1) for v in range(n)]
                got = ruled(forced.only_bipartite_matching, adj, {v for v in range(n) if colour[v] == 0})
                self.assertEqual(got, mates if len(right) == 1 else "open", pairs)
                seen.add(("sides", len(right) == 1))
            succ = [{c for a, c in arcs if a == v} for v in range(n)]
            right = {q for q in itertools.permutations(range(n)) if all(c in succ[a] for a, c in zip(q, q[1:]))}
            got = optima.hamiltonian_paths(succ)
            self.assertEqual((len(got), set(got) <= right), (min(2, len(right)), True), arcs)
            seen.add(("path", min(2, len(right))))
        self.assertEqual(len(seen), 17, seen)
        self.assertIsNone(optima.hamiltonian_paths([set(range(12)) - {v} for v in range(12)], 2, 5))   # cut short

    def test_objects_with_one_form(self):
        path, star = forced.simple(4, [0, 1, 2], [1, 2, 3]), forced.simple(4, [0, 0, 0], [1, 2, 3])
        square = forced.simple(4, [0, 1, 2, 3], [1, 2, 3, 0])
        self.assertEqual(forced.maximal_cliques(path), [(0, 1), (1, 2), (2, 3)])
        self.assertEqual((forced.chordal(path), forced.chordal(square)), (True, False))
        self.assertIsNone(forced.only_asteroidal_triple(square))
        legs = forced.simple(7, [0, 0, 0, 1, 2, 3], [1, 2, 3, 4, 5, 6])         # three legs of two ties: their ends
        self.assertEqual(forced.only_asteroidal_triple(legs), (4, 5, 6))
        self.assertEqual(ruled(forced.only_asteroidal_triple, forced.simple(8, [0, 0, 0, 1, 2, 3, 3], [1, 2, 3, 4, 5, 6, 7])), "open")
        self.assertEqual(forced.rings(path, True, True), [[1], [0, 2], [1, 3], [2]])
        self.assertEqual((ruled(forced.rings, path, True, False), ruled(forced.rings, star, True, True)), ("open", "open"))
        self.assertIsNone(forced.rings(star, False, False))


class Lists(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = common.load_manifest()
        cls.found = {e: forced_answers.answers(e, cls.manifest[e]) for e in forced_answers.AREA}

    def test_the_manifest_names_what_the_rules_find(self):
        for e, found in self.found.items():
            self.assertEqual(forced_answers.problems(e, self.manifest[e], found), [])
            self.assertTrue(any(not isinstance(v, str) for v in found.values()), e)

    def test_a_list_the_rules_did_not_make_is_refused(self):
        spec, found = self.manifest["nx_greedy_modularity"], self.found["nx_greedy_modularity"]
        for block, key, change, said in (
                ("definition", "only_on", lambda x: x + ["kite"], "only_on names kite, where the rule gives no answer"),
                ("definition", "only_on", lambda x: [g for g in x if g != "karate"], "the answer on karate is forced"),
                ("networkx", "held_on", lambda x: [g for g in x if g != "karate"], "otherwise: ['karate']")):
            planted = copy.deepcopy(spec)
            planted["oracles"][block][key] = change(planted["oracles"][block][key])
            self.assertIn(said, "\n".join(forced_answers.problems("nx_greedy_modularity", planted, found)))

    def test_known_answers_agree(self):
        """The cases worked by hand (answers/families) against the rules, where both speak."""
        n = 0
        for path in sorted((ROOT / "answers" / "families").glob("*.toml")):
            for case in tomllib.loads(path.read_text()).get("case", []):
                v = self.found.get(case["entry"], {}).get(case["graph"], "")
                if isinstance(v, str):
                    continue
                n += 1
                mode = self.manifest[case["entry"]].get("compare", "values")
                hand = case["value"] if isinstance(case["value"], list) else [case["value"]]
                vectors = []
                for rows in (hand, v):
                    rows = [tuple(cells.NA if x == "NA" else float(x) for x in (r if isinstance(r, (list, tuple)) else (r,)))
                            for r in rows]
                    vectors.append([("NA" if x != x else x) for x in references.mode_values(rows, mode)])
                self.assertEqual(*vectors, (path.name, case["entry"], case["graph"]))
        self.assertGreater(n, 100)

    def test_the_block_must_say_what_it_holds(self):
        spec = self.manifest["nx_kernighan_lin"]
        self.assertEqual(check_manifest.held_on_problems(spec, "networkx", spec["oracles"]["networkx"]), [])
        for change, said in ((lambda b: b.pop("differs_when"), "it needs both"),
                             (lambda b: b["held_on"].append("florentine"), "no value on (only_on): ['florentine']"),
                             (lambda b: b["held_on"].append("real_weights_und"), "declared apart on: ['real_weights_und']"),
                             (lambda b: b["held_on"].remove("karate"), "a value on ['karate']")):
            block = copy.deepcopy(spec["oracles"]["networkx"])
            change(block)
            self.assertIn(said, "\n".join(check_manifest.held_on_problems(spec, "networkx", block)))

    def test_a_held_network_is_compared_like_any_other(self):
        block = self.manifest["nx_kernighan_lin"]["oracles"]["networkx"]
        self.assertEqual(declared.difference_tags(block, "karate"), set())
        self.assertEqual(declared.difference_tags(block, "florentine"), {"undirected"})
        spec = self.manifest["nx_kernighan_lin"]
        got = {g: check_manifest.side_class(spec, "networkx", block, g, {"undirected"})
               for g in ("karate", "florentine", "real_weights_und")}
        self.assertEqual(got, {"karate": "value", "florentine": "documented", "real_weights_und": "documented"})


if __name__ == "__main__":
    unittest.main()
