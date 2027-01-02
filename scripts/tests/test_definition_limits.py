"""The definitions that go beyond 200 nodes where their cost lets them: each is held, on small random networks, to the
formula taken literally over all pairs or triples of nodes, as the scripts did before; on larger networks each entry goes as
far as its own cost, and says so where it ends. Wrong recurrences and counts are planted.

    python3 -m unittest scripts.tests.test_definition_limits
"""
import importlib
import inspect
import itertools
import math
import random
import re
import sys
import unittest
from collections import Counter
from fractions import Fraction
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles")]
import along_exact  # noqa: E402
import between_exact  # noqa: E402
import common  # noqa: E402
import contacts  # noqa: E402
import unit  # noqa: E402

core, topo, desc, pos, roles, spatial, paths, dist, readings = SCRIPTS = [importlib.import_module(f"{n}_definition_oracle") for n in (
    "core", "topography", "descriptive", "positions", "roles", "spatial", "paths", "distance_measures", "readings")]
MANIFEST = common.load_manifest()
_NAMES = iter(range(10 ** 6))


def network(n, edges, directed=False, weights=None):
    tags = sorted(common.structure_tags(n, list(edges), directed, weights, None) | {"directed" if directed else "undirected"})
    return common.Fixture(f"limits{next(_NAMES)}", n, directed, weights is not None, tags, [a for a, _ in edges], [b for _, b in edges], weights)


def drawn(rng, n, m, directed, weighted=True):
    return network(n, [(rng.randrange(n), rng.randrange(n)) for _ in range(m)], directed, [rng.choice([.1, .5, 1, 2.5]) for _ in range(m)] if weighted else None)


def small(seed, count=60):
    rng = random.Random(seed)
    for i in range(count):
        n = rng.randint(1, 8)
        yield drawn(rng, n, rng.randint(0, 3 * n), i % 2 == 0)


ANY_WEIGHT = (0, 0, 1, 1, 2.5, .1, 1 / 3, -1, -.5, -2.5)


def odd(seed, count=250):
    """Networks with weights of 0, below 0 and with many digits, loops and parallel arcs, a third of them without a weight below 0."""
    rng = random.Random(seed)
    for i in range(count):
        n = rng.randint(1, 7)
        ends = [(rng.randrange(n), rng.randrange(n)) for _ in range(rng.randint(0, 2 * n + 2))]
        yield network(n, ends, i % 2 == 0, [float(rng.choice(ANY_WEIGHT[:7] if i % 3 == 0 else ANY_WEIGHT)) for _ in ends])


def ask(module, entry, fx):
    return unit.answer(module, entry, MANIFEST[entry], fx)


def cells(fx, weighted=False):
    """The full matrix of ties without loops, parallel edges added."""
    a = [[Fraction(0)] * fx.n for _ in range(fx.n)]
    for s, t, w in zip(fx.src, fx.tgt, fx.weights if weighted else itertools.repeat(1)):
        if s != t:
            a[s][t] += Fraction(repr(float(w)))
            if not fx.directed:
                a[t][s] += Fraction(repr(float(w)))
    return a


def reached(fx, both=False):
    """The recurrence of harness/closure.py cell by cell."""
    n = range(fx.n)
    r = [[i == j for j in n] for i in n]
    for a, b in zip(fx.src, fx.tgt):
        r[a][b] = True
        if both or not fx.directed:
            r[b][a] = True
    for k, i, j in itertools.product(n, repeat=3):
        r[i][j] = r[i][j] or r[i][k] and r[k][j]
    return r


def literal(entry, fx):
    """The value of the entry from its formula over all pairs or triples of nodes."""
    n, nodes, a = fx.n, range(fx.n), cells(fx)
    if entry == "triad_census":
        arc = {(i, j) for i in nodes for j in nodes if a[i][j]}
        found = Counter(core.classify(t, arc) for t in itertools.combinations(nodes, 3))
        return [float(found[x]) for x in ("003", "012", "102", "021D", "021U", "021C", "111D", "111U", "030T", "030C", "201", "120D", "120U", "120C",
                                          "210", "300")]
    if entry.startswith("reachability"):
        r = reached(fx, entry.endswith("all"))
        return [float(sum(r[v][i] if entry.endswith("in") else r[i][v] for v in nodes if v != i)) for i in nodes]
    if entry.startswith(("components", "fragmentation")):
        r = reached(fx, not entry.endswith("strong"))
        same = [[r[i][j] and r[j][i] for j in nodes] for i in nodes]
        if entry.startswith("components"):
            return [float(same[i].index(True)) for i in nodes]
        return [float(Fraction(sum(not x for row in same for x in row), n * (n - 1)))] if n > 1 else [math.nan]
    if entry == "reciprocity_dyadic":
        same = sum(bool(a[i][j]) == bool(a[j][i]) for i, j in itertools.combinations(nodes, 2))
        return [float(Fraction(same, math.comb(n, 2)))] if n > 1 else [math.nan]
    if entry == "brokerage":
        out = [[0] * 5 for _ in nodes]
        for i, j, k in itertools.permutations(nodes, 3):
            if a[i][j] and a[j][k] and not a[i][k]:
                x, y, z = i % 3, j % 3, k % 3
                out[j][0 if x == y == z else 1 if x == z else 2 if x == y else 3 if y == z else 4] += 1
        return [tuple([*r, sum(r)]) for r in out]
    a = cells(fx, "weighted" in entry)
    z = [[a[i][j] + a[j][i] for j in nodes] for i in nodes]
    return holes(entry, fx, z)


def holes(entry, fx, z):
    """Burt's measures of the matrix z of ties, term by term. ZeroDivisionError where a share is of 0."""
    nodes, out = range(fx.n), []
    total = [sum(r) for r in z]
    p = [[x / total[i] if total[i] else Fraction(0) for x in r] for i, r in enumerate(z)]
    for i in nodes:
        near = [j for j in nodes if z[i][j]]
        through = {j: p[i][j] + sum(p[i][q] * p[q][j] for q in near if q not in (i, j)) for j in near}
        if entry.startswith("hierarchy"):
            k, all_ = len(near), sum(x ** 2 for x in through.values())
            ratios = [x ** 2 * k / all_ for x in through.values()] if k > 1 else []
            out.append(sum(float(x) * math.log(x) for x in ratios if x) / (k * math.log(k)) if k > 1 else math.nan)
        elif entry.startswith("constraint"):
            out.append(float(sum(x ** 2 for x in through.values())) if near else math.nan)
        else:
            x = sum(1 - sum(p[i][q] * (z[j][q] / max(z[j][k] for k in nodes if k != j)) for q in near if q != j) for j in near)
            out.append(float(x / len(near) if entry == "efficiency" else x) if near else math.nan)
    return out


def literal_reciprocity(entry, fx):
    a, pairs = cells(fx), list(itertools.permutations(range(fx.n), 2))
    arc = [int(a[i][j] != 0) for i, j in pairs]
    back = [int(a[j][i] != 0) for i, j in pairs]
    if entry == "reciprocity":
        return [sum(x * y for x, y in zip(arc, back)) / sum(arc) if any(arc) else math.nan]
    if entry == "reciprocity_ratio":
        return [sum(x * y for x, y in zip(arc, back)) / sum(max(x, y) for x, y in zip(arc, back)) if any(arc) else math.nan]
    m = len(pairs)
    mean = Fraction(sum(arc), max(m, 1))
    spread = sum((x - mean) ** 2 for x in arc)          # the same for the arcs turned round
    return [float(sum((x - mean) * (y - mean) for x, y in zip(arc, back)) / spread) if spread else math.nan]


def literal_igraph_constraint(entry, fx):
    """Burt's formula where a tie of weight 0 makes a contact too: the shares of a node whose total is 0 are 0 / 0."""
    nodes, z = range(fx.n), [[Fraction(0)] * fx.n for _ in range(fx.n)]
    ties = [(a, b, Fraction(w) * (1 if fx.directed else 2)) for a, b, w in zip(fx.src, fx.tgt, fx.weights)]
    for a, b, w in ties:
        if a != b:
            z[a][b] += w
            z[b][a] += w
    contact = [{b if a == i else a for a, b, _w in ties if a != b and i in (a, b)} for i in nodes]
    total = [sum(r) for r in z]
    out = []
    for i in nodes:
        if not contact[i]:
            out.append(0.0 if any(a == b == i for a, b, _w in ties) else math.nan)
            continue
        if not total[i] or any(not total[q] and contact[q] & contact[i] for q in contact[i]):
            out.append(math.nan)
            continue
        if any(z[i][q] and not total[q] and contact[i] != {q} for q in contact[i]):
            raise ZeroDivisionError
        out.append(float(sum((z[i][j] / total[i] + sum(z[i][q] / total[i] * z[q][j] / total[q] for q in contact[i] & contact[j])) ** 2 for j in contact[i])))
    return out


def literal_networkx_holes(entry, fx):
    """Burt's effective size where a loop is a tie of the node to itself, at its own weight, and every end of an edge a contact."""
    nodes, z = range(fx.n), [[Fraction(0)] * fx.n for _ in range(fx.n)]
    joined = [set() for _ in nodes]
    for a, b, w in zip(fx.src, fx.tgt, fx.weights if "weighted" in entry else itertools.repeat(1)):
        joined[a].add(b)
        joined[b].add(a)
        z[a][b] += Fraction(w) * (1 if fx.directed or a == b else 2)
        z[b][a] += Fraction(w) * (1 if fx.directed else 2) if a != b else 0
    out = []
    for i in nodes:
        if not joined[i] - {i}:
            out.append(math.nan)
            continue
        share = {q: z[i][q] / sum(z[i]) for q in joined[i] if z[i][q]}
        out.append(float(sum(1 - sum(x * (z[j][q] / max(z[j])) for q, x in share.items()) for j in joined[i])))
    return out


def literal_fagiolo(entry, fx):
    """Over all ordered pairs of other nodes: the triangles of any direction at a node, over those that its ties could make."""
    a = [[int(x != 0) for x in r] for r in cells(fx)]
    out = []
    for i in range(fx.n):
        rest = [v for v in range(fx.n) if v != i]
        either = lambda u, v: a[u][v] + a[v][u] if fx.directed else a[u][v]      # noqa: E731
        made = sum(either(i, j) * either(j, h) * either(h, i) for j, h in itertools.permutations(rest, 2))
        d = sum(either(i, j) for j in rest)
        could = d * (d - 1) - (2 * sum(a[i][j] * a[j][i] for j in rest) if fx.directed else 0)
        out.append(Fraction(made, could * (2 if fx.directed else 1)) if could else Fraction(0))
    return [float(sum(out) / fx.n)]


def literal_local_efficiency(entry, fx):
    a, total = cells(fx), Fraction(0)
    loops = {s for s, t in zip(fx.src, fx.tgt) if s == t} if entry == "dm_local_efficiency" else set()
    for v in range(fx.n):
        near = [x for x in range(fx.n) if a[v][x] or x == v in loops]
        far = {(x, y): 0 if x == y else 1 if a[x][y] else math.inf for x in near for y in near}
        for k, x, y in itertools.product(near, repeat=3):
            far[x, y] = min(far[x, y], far[x, k] + far[k, y])
        if len(near) > 1:
            total += sum(Fraction(1, d) for (x, y), d in far.items() if x != y and d < math.inf) / (len(near) * (len(near) - 1))
    return [float(total / fx.n)]


def literal_clustering(entry, fx):
    """Barrat's coefficient, or the plain one, over all pairs of other nodes."""
    a, w = cells(fx), cells(fx, True)
    out, nodes = [], range(fx.n)
    joined = [[bool(a[i][j] or a[j][i]) for j in nodes] for i in nodes]
    for i in nodes:
        k = sum(joined[i])
        pairs = [(j, h) for j, h in itertools.permutations(nodes, 2) if joined[i][j] and joined[j][h] and joined[h][i]]
        if entry == "clustering":
            out.append(len(pairs) / (k * (k - 1)) if k > 1 else math.nan)
        else:
            s = sum(w[i])
            out.append(float(sum((w[i][j] + w[i][h]) / 2 for j, h in pairs) / (s * (k - 1))) if k > 1 and s else math.nan)
    return out


# by script: {entry: its formula}, compared to 1e-12 on networks of any weights (odd)
BY_FORMULA = {
    desc: {**dict.fromkeys(("reciprocity", "reciprocity_ratio", "reciprocity_correlation"), literal_reciprocity),
           **dict.fromkeys(("clustering", "clustering_barrat"), literal_clustering)},
    pos: dict.fromkeys(("constraint", "constraint_weighted", "effective_size", "effective_size_weighted", "efficiency"), literal),
    roles: dict.fromkeys(("hierarchy", "hierarchy_weighted"), literal),
    dist: dict.fromkeys(("dm_local_efficiency", "dm_local_efficiency_definition"), literal_local_efficiency),
    readings: {"constraint_weighted_as_igraph": literal_igraph_constraint, "average_clustering_zero_as_bct": literal_fagiolo,
               **dict.fromkeys(("effective_size_as_networkx", "effective_size_weighted_as_networkx"), literal_networkx_holes)}}


def tried(f, *args):
    try:
        return f(*args)
    except (ZeroDivisionError, unit.Declined):
        return None


def alike(got, want):
    if got is None or want is None:
        return got is want
    return len(got) == len(want) and all(x == y or x != x and y != y or abs(x - y) <= 1e-12 * max(1, abs(y)) < math.inf for x, y in zip(got, want))


def off(seed=11):
    """{entry: the first drawn network on which its script differs from its formula}, and how often each was compared with a value."""
    out, seen = {}, Counter()
    for fx in odd(seed):
        for module, entries in BY_FORMULA.items():
            for e, formula in entries.items():
                own = MANIFEST[e]["oracles"]["definition"]
                if common.applies(MANIFEST[e], fx) and not (module is readings and unit.declared_undefined(own, fx)):       # a reading has no value there
                    got, want = tried(ask, module, e, fx), tried(formula, e, fx)
                    seen[e] += want is not None
                    if not alike(got, want):
                        out.setdefault(e, (fx.n, fx.directed, list(zip(fx.src, fx.tgt, fx.weights)), got, want))
    return out, seen


LITERAL = {core: ["triad_census"], desc: ["reachability", "reachability_in", "reachability_all", "reciprocity_dyadic"],
           topo: ["components_weak", "components_strong", "fragmentation", "fragmentation_strong"],
           pos: ["constraint", "constraint_weighted", "effective_size", "effective_size_weighted", "brokerage"]}


def wrong(seed=5):
    """The entries whose script differs from the literal formula on some drawn network."""
    return {e for fx in small(seed) for module, names in LITERAL.items() for e in names
            if common.applies(MANIFEST[e], fx) and repr(ask(module, e, fx)) != repr(literal(e, fx))}


class TheSameAsLiterally(unittest.TestCase):
    def test_on_small_networks(self):
        self.assertEqual(wrong(), set())

    def test_plant_a_closure_that_leaves_out_the_last_node(self):
        def short(n, arcs):
            reach = [1 << i for i in range(n)]
            for a, b in arcs:
                reach[a] |= 1 << b
            for k in range(n - 1):
                reach = [r | reach[k] if r >> k & 1 else r for r in reach]
            return reach
        with mock.patch.object(desc, "closure", short), mock.patch.object(topo, "closure", short):
            self.assertLessEqual({"reachability", "reachability_in", "reachability_all", "components_weak", "fragmentation"}, wrong())

    def test_plant_a_triad_told_wrongly(self):
        right = core.classify

        def swapped(nodes, arc):
            return {"021D": "021U", "021U": "021D"}.get(right(nodes, arc), right(nodes, arc))
        fx = network(3, [(0, 1), (0, 2)], True)
        want = literal("triad_census", fx)
        with mock.patch.object(core, "classify", swapped):
            self.assertNotEqual(ask(core, "triad_census", fx), want)

    def test_readings_over_the_ties(self):
        """NetworkX's holes and BCT's clustering, where neither has a rule of its own: a network without loops is the definition's."""
        rng = random.Random(9)
        for i in range(40):
            n = rng.randint(3, 8)
            fx = network(n, [e for e in itertools.combinations(range(n), 2) if rng.random() < .5])
            if not fx.src:
                continue
            for e in ("constraint", "effective_size"):
                got, want = ask(readings, f"{e}_as_networkx", fx), ask(pos, e, fx)
                self.assertTrue(all(x != x and y != y or abs(x - y) <= 1e-12 for x, y in zip(got, want, strict=True)), (e, got, want))
            got, want = ask(readings, "average_clustering_zero_as_bct", fx), ask(desc, "average_clustering_zero", fx)
            self.assertAlmostEqual(got[0], want[0], 12)


def without(module, function, old, new):
    """The module's function with a piece of its text replaced: a planted fault."""
    text = inspect.getsource(getattr(module, function))
    if text.count(old) != 1:
        raise AssertionError(f"{module.__name__}.{function} has {text.count(old)} times {old!r}")
    room = dict(vars(module))
    exec(compile("from __future__ import annotations\n" + re.sub(r"(?m)^@.*\n", "", text).replace(old, new), function, "exec"), room)
    return room[function]


class ByFormula(unittest.TestCase):
    """Reciprocity, structural holes, hierarchy, clustering and local efficiency on networks of any weights, loops and parallel arcs."""
    # script, function, the piece of its text, what a slip makes of it, the entries that then differ
    FAULTS = (
        (pos, "holes", "([0] if len(row) < n - 1 else [])", "[]", {"effective_size_weighted"}),
        (roles, "invested", "m[j] += u * x", "m[j] += 2 * u * x", {"hierarchy", "hierarchy_weighted"}),
        (pos, "invested", "m[j] += u * x", "m[j] += 2 * u * x", {"constraint", "constraint_weighted"}),
        (pos, "tie_cells", "(1 if fx.directed else 2)", "3", set()),            # the unit is no part of a share
        (pos, "tie_cells", "if s != t:", "if True:", {"constraint", "effective_size", "efficiency"}),
        (roles, "tie_cells", "z[s].get(t, 0) + w", "w", {"hierarchy", "hierarchy_weighted"}),
        (desc, "arc_set", "if a != b", "if True", {"reciprocity"}),
        (desc, "reciprocity", "2 * mutual, total", "mutual, total", {"reciprocity"}),
        (desc, "reciprocity", "other = ~np.eye(n, dtype=bool)", "other = np.ones((n, n), dtype=bool)", {"reciprocity_correlation"}),
        (desc, "weight_matrix", "w.get(key, Fraction(0)) + x", "x", {"clustering_barrat"}),
        (dist, "local_efficiency", "nbrs[b].add(a)", "None", {"dm_local_efficiency", "dm_local_efficiency_definition"}),
        (dist, "local_efficiency", "if k > 1 else 0", "if k > 2 else 0", {"dm_local_efficiency", "dm_local_efficiency_definition"}),
    )
    READING = (
        ("networkx_holes", "([0] if len(r) < n else [])", "([] if r else [0])", {"effective_size_weighted_as_networkx"}),
        ("igraph_constraint", "0.0 if i in loop and not contacts[i] else math.nan", "math.nan", {"constraint_weighted_as_igraph"}),
        ("fagiolo", "- 2 * both", "- both", {"average_clustering_zero_as_bct"}),
    )

    def test_each_is_its_formula(self):
        wrong_, seen = off()
        self.assertEqual(wrong_, {})
        self.assertGreater(min(seen.values()), 60, seen)
        self.assertEqual(set(seen), {e for es in BY_FORMULA.values() for e in es})

    def test_plants_every_slip_is_seen(self):
        for module, function, old, new, entries in self.FAULTS:
            with self.subTest(f"{module.__name__} {function}: {new}"):
                holder = contacts if function in ("invested", "tie_cells") else module
                with mock.patch.object(module, function, without(holder, function, old, new)):
                    found = set(off()[0])
                self.assertEqual(entries - found, set())
                self.assertTrue(entries or not found, found)
        for function, old, new, entries in self.READING:
            with self.subTest(f"readings {function}: {new}"), mock.patch.dict(readings.RULES, {function: without(readings, function, old, new)}):
                self.assertEqual(entries - set(off()[0]), set())


class Large(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = random.Random(626)
        cls.fx = drawn(rng, 626, 930, True)
        cls.und = drawn(rng, 1449, 2545, False)

    def test_degrees_and_density_are_counts(self):
        for fx in (self.fx, self.und):
            arcs = list(zip(fx.src, fx.tgt))
            self.assertTrue(any(a == b for a, b in arcs))
            ends = Counter(fx.src) + Counter(fx.tgt)
            self.assertEqual(ask(core, "degree_all", fx), [float(ends[v]) for v in range(fx.n)])
            plain = sum(a != b for a, b in arcs)
            possible = fx.n * (fx.n - 1) / (1 if fx.directed else 2)
            self.assertEqual(ask(topo, "density", fx), [plain / possible])
            self.assertEqual(ask(readings, "density_as_igraph", fx), [len(arcs) / possible])
        plain = [(a, b) for a, b in zip(self.fx.src, self.fx.tgt) if a != b]
        for way, end in (("out", 0), ("in", 1)):
            for tool, its in (("sna", plain), ("bct", set(plain))):
                count = Counter(e[end] for e in its)
                self.assertEqual(ask(readings, f"degree_{way}_as_{tool}", self.fx), [float(count[v]) for v in range(626)])

    # entry, tool: the pairs that were open beyond 200 nodes for want of a definition's value, and what the tool gives by its own convention
    GONE_ON = {("degree_all", "sna"): "degree_all_noloops", ("degree_all_noloops", "bct"): "degree_all_noloops_as_bct",
               ("degree_in", "bct"): "degree_in_as_bct", ("degree_in", "sna"): "degree_in_as_sna", ("degree_out", "bct"): "degree_out_as_bct",
               ("degree_out", "sna"): "degree_out_as_sna", ("density", "ergm"): "density_simple", ("density", "gephi"): "density_as_igraph",
               ("density", "igraph"): "density_as_igraph", ("density", "networkx"): "density_as_igraph"}

    def test_every_pair_that_was_open_for_want_of_a_count_has_its_answer(self):
        """Counted here from the edges, on a digraph and an undirected network with loops and parallel edges."""
        script = {e: m for m in (core, topo, readings) for e in unit.manifest_of(m)}
        for fx in (self.fx, self.und):
            ties = [(a, b) for a, b in zip(fx.src, fx.tgt) if a != b]
            single = {t if fx.directed else (min(t), max(t)) for t in ties}
            self.assertLess(len(single), len(ties))
            possible = fx.n * (fx.n - 1) / (1 if fx.directed else 2)
            count = lambda its, ends: [float(Counter(e[k] for e in its for k in ends)[v]) for v in range(fx.n)]     # noqa: E731,B023
            due = {"degree_all_noloops": count(ties, (0, 1)), "degree_all_noloops_as_bct": count(single, (0, 1)), "degree_in_as_bct": count(single, (1,)),
                   "degree_out_as_bct": count(single, (0,)), "degree_in_as_sna": count(ties, (1,)), "degree_out_as_sna": count(ties, (0,)),
                   "density_simple": [len(single) / possible], "density_as_igraph": [len(fx.src) / possible]}
            for (entry, tool), own in self.GONE_ON.items():
                with self.subTest(entry=entry, tool=tool, n=fx.n):
                    self.assertIn({"same_as": f"definition/{own}"}, MANIFEST[entry]["oracles"][tool]["expect"])
                    self.assertEqual(common.applies(MANIFEST[entry], fx), fx.directed or entry not in ("degree_in", "degree_out"))
                    if common.applies(MANIFEST[entry], fx):
                        self.assertIsNotNone(ask(script[entry], entry, fx))
                        self.assertEqual(ask(script[own], own, fx), due[own])

    def test_each_limit_is_where_it_says(self):
        """Every limit by the work, set to what the network takes: answered; to one less: declined, naming what was counted."""
        n = 201
        path = network(n, [(i, i + 1) for i in range(n - 1)], True, [1.0] * (n - 1))
        wide = network(n, [(i, i + 1) for i in range(n - 1)], True, [2.0 ** 50] + [1.0] * (n - 2))    # lengths past the doubles: the long way
        clique = [(a, b) for a, b in itertools.combinations(range(12), 2)]
        knot = network(n, clique + [(i, i + 1) for i in range(12, n - 1)], False, [1.0] * (len(clique) + n - 13))
        both = network(n, [*clique, *((b, a) for a, b in clique)], True)
        far = network(n, [(a, b) for k in range(0, 18, 3) for a, b in ((k, k + 1), (k, k + 2), (k + 1, k + 3), (k + 2, k + 3))] + [(18, n - 1)], True)
        pairs = 12 * 11 ** 2 + 2 + 4 * (n - 14)        # the squares of the degrees of the knot
        for module, limit, entry, fx, work, what in (
                (between_exact, "MOST_BETWEEN", "betweenness", path, math.comb(n, 3), "nodes between the pairs on their shortest paths"),
                (core, "MAX_SEARCHED", "betweenness_weighted", wide, n * (n - 1), "steps along an arc from the nodes"),
                (core, "MAX_BETWEEN", "betweenness_weighted", wide, math.comb(n + 2, 3), "nodes on the shortest paths of the pairs"),
                (core, "MAX_TIES_AT_ENDS", "triad_census", both, 66 * 11, "ties at the ends of the tied pairs"),
                (along_exact, "MOST_ALONG", "edge_betweenness", path, math.comb(n + 1, 3), "arcs on the shortest paths of the pairs"),
                (desc, "MAX_PAIRS_OF_TIES", "clustering", knot, pairs, "pairs of ties at one node"),
                (desc, "MAX_PAIRS_OF_TIES", "transitivity", knot, pairs, "pairs of ties at one node"),
                (desc, "MAX_WEIGHTED_TRIANGLES", "clustering_barrat", knot, 12 * 11 * 10, "pairs of ties whose ends are joined"),
                (desc, "MAX_WEIGHTED_TRIANGLES", "average_clustering_onnela", knot, 12 * 11 * 10, "pairs of ties whose ends are joined"),
                (desc, "MAX_DELETIONS", "bridges", path, n * (2 * n - 1), "steps to delete each node in turn"),
                (pos, "MAX_PAIRS_OF_TIES", "brokerage", both, 12 * 11 ** 2, "pairs of ties at one node"),
                (pos, "MAX_PAIRS_OF_CONTACTS", "constraint", knot, pairs, "pairs of contacts of one node"),
                (roles, "MAX_PAIRS_OF_CONTACTS", "hierarchy_weighted", knot, pairs, "pairs of contacts of one node"),
                (dist, "MAX_TRIPLES", "dm_local_efficiency", knot, 12 * 11 ** 3 + 2 + 8 * (n - 14), "triples of neighbours of one node"),
                (paths, "MAX_RELAXED", "paths_multi_source_weighted", path, n * (n - 1), "steps along an arc from one node"),
                (paths, "ENUM_MAX_PATHS", "paths_all_shortest_unweighted", far, 2 ** 6, "shortest paths between two nodes"),
                (paths, "ENUM_MAX_LISTED", "paths_all_shortest_unweighted", far, 2 ** 6 * 14, "nodes on the shortest paths between two nodes"),
                (paths, "ENUM_MAX_STEPS", "paths_all_shortest_unweighted", far, 1 + sum(4 * 2 ** k for k in range(6)), "steps to list the shortest paths between two nodes"),
                (spatial, "MAX_EDGES", "spatial_edge_lengths_pl3", path, n - 1, "edges"),
                (spatial, "MAX_NODES_PLACED", "spatial_group_geometry_pl3", path, n, "nodes")):
            with self.subTest(module=module.__name__, limit=limit, entry=entry):
                script = {"betweenness": core, "edge_betweenness": roles}[entry] if module in (between_exact, along_exact) else module
                with mock.patch.object(module, limit, work):
                    self.assertTrue(ask(script, entry, fx))
                between_exact._kept.clear()         # else the sums just made are given again
                with mock.patch.object(module, limit, work - 1), self.assertRaisesRegex(unit.Declined, f"^more than {work - 1} {what}$"):
                    ask(script, entry, fx)

    def test_reciprocals_are_declined_by_what_they_cost_and_before(self):
        """Weights in [.1, 5) at random: 1 / w has a denominator of its own, and a distance over h edges the digits of h of them."""
        rng = random.Random(3)
        at_random = lambda edges, n, directed=False: network(n, edges, directed, [rng.uniform(.1, 5) for _ in edges])       # noqa: E731
        long = at_random([(i, i + 1) for i in range(299)], 300)
        with mock.patch.object(core, "shortest", side_effect=AssertionError("the search began")), \
                self.assertRaisesRegex(unit.Declined, "^more than 6000000000 steps to add the reciprocals of the weights as fractions$"):
            ask(core, "betweenness_weighted_strength", long)
        # a star's distances are over two edges, however many digits they have: answered, and by hand
        star = at_random([(0, i) for i in range(1, 220)], 220)
        self.assertEqual(ask(core, "betweenness_weighted_strength", star), [float(math.comb(219, 2))] + [0.0] * 219)
        # weights of few digits have a common unit: a path
        short = network(225, [(i, i + 1) for i in range(224)], False, [float(rng.choice((1, 2, 4, 5))) for _ in range(224)])
        self.assertEqual(ask(core, "betweenness_weighted_strength", short), [float(i * (224 - i)) for i in range(225)])

    def test_a_list_of_long_paths_is_held_to_its_nodes(self):
        """A directed ladder of 1,982 nodes: 2^990 shortest paths of 992 nodes, few of which are 100,000 and many a gigabyte."""
        h = 990
        ladder = network(2 * h + 2, [(0, 1), (0, 2)] + [(1 + 2 * i + x, 3 + 2 * i + y) for i in range(h - 1) for x in (0, 1) for y in (0, 1)]
                         + [(2 * h - 1, 2 * h + 1), (2 * h, 2 * h + 1)], True)
        with self.assertRaisesRegex(unit.Declined, "^more than 3000000 nodes on the shortest paths between two nodes$"):
            ask(paths, "paths_all_shortest_unweighted", ladder)

    def test_entries_that_go_on(self):
        for module, names in {**LITERAL, roles: ["hierarchy", "bridging_coefficient"], dist: ["dm_local_efficiency"],
                              desc: ["clustering", "clustering_barrat", "cut_points", "bridges", "reachability", "reciprocity_correlation"],
                              paths: ["paths_count_unweighted", "paths_multi_source_weighted"], spatial: ["spatial_edge_lengths_pl3"]}.items():
            for e in names:
                fx = next((x for x in (self.fx, self.und) if common.applies(MANIFEST[e], x)), None)
                self.assertTrue(ask(module, e, fx), e)

    def test_each_ends_where_its_own_cost_does(self):
        """A clique of 201 nodes is no larger than others that are answered, and has more ties; the rest needs all pairs."""
        clique = network(201, list(itertools.permutations(range(201), 2)), True, [1.0] * 40200)
        path = network(5001, [(i, i + 1) for i in range(5000)], True, [1.0] * 5000)
        for module, e, fx, why in ((core, "betweenness", path, "1000 nodes"),
                                   (pos, "constraint", clique, "pairs of contacts"),
                                   (roles, "hierarchy", clique, "pairs of contacts"), (topo, "components_weak", path, "5000 nodes"),
                                   (desc, "reachability", path, "3000 nodes"), (desc, "cut_points", path, "steps to delete each node"),
                                   (paths, "paths_count_unweighted", path, "steps along an arc from one node"),
                                   (spatial, "spatial_edge_lengths_pl3", clique, "25000 edges"), (topo, "closeness", self.fx, "200 nodes"),
                                   (desc, "distances", self.fx, "200 nodes"), (pos, "concor", self.fx, "200 nodes"),
                                   (roles, "edge_betweenness", path, "1000 nodes"), (roles, "bridging_centrality", self.und, "200 nodes"), (dist, "dm_center", self.fx, "200 nodes"),
                                   (topo, "centralization_closeness", self.fx, "400 nodes"), (readings, "centralization_closeness_as_igraph", self.fx, None)):
            with self.assertRaisesRegex(unit.Declined, f"^more than .*{why}" if why else "^the definition of the entry it reads has no value there$"):
                ask(module, e, fx)
        # closeness centralization needs the distances in steps alone, and has them up to 400 nodes: every node of the clique is as close
        for module, e in ((topo, "centralization_closeness"), (topo, "centralization_closeness_sna"), (readings, "centralization_closeness_as_igraph"),
                          (readings, "centralization_closeness_sna_as_sna")):
            self.assertEqual(ask(module, e, clique), [0.0], e)
        for e in ("degree_all", "degree_out"):
            self.assertEqual(set(ask(core, e, clique)), {400.0 if e == "degree_all" else 200.0})
        self.assertEqual(set(ask(core, "betweenness", clique)), {0.0})          # bounded by the nodes between, and there are none
        self.assertEqual(set(ask(roles, "edge_betweenness", clique)), {1.0})
        self.assertEqual(ask(core, "triad_census", clique), [0.0] * 15 + [float(math.comb(201, 3))])


if __name__ == "__main__":
    unittest.main()
