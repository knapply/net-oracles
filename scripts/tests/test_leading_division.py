"""igraph's leading-eigenvector division is written only where the method has one (r_groups.R, leading_division):
where the largest eigenvalue of a community's modularity matrix is repeated, the vector and the division follow
ARPACK's random start, and the script gives that reason in place of a value. The script starts igraph from one
community, as the method does; igraph's default start is another procedure on a disconnected network, shown here
as the manifest states it (leading_eigen, igraph, note). Needs R with igraph."""
import importlib.util
import random
import shutil
import subprocess
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "harness"), str(ROOT)]
from runner import leading_eigen  # noqa: E402
# A ring of n nodes, all weights 1 but two: 1 + e and 1 + e / 2. With e = 0 its modularity matrix has the largest
# eigenvalue twice (a rotation of the ring turns one vector into another); e parts the two by about e / 4.
RINGS = {"repeated": (12, 0.0), "simple, too close": (9, 1e-10), "simple": (11, 1e-2)}
# s007_gnp_sparse of fuzz run 51487411147: two components, {1, 2} and the rest
APART = [(0, 3), (0, 5), (0, 6), (1, 2), (3, 4), (3, 5), (3, 6), (4, 6), (5, 7)]
FUNCTIONS = """
for (x in parse("harness/oracles/r_groups.R"))
  if (is.call(x) && identical(x[[1]], quote(`<-`)) &&
      as.character(x[[2]])[1] %in% c("divided", "one_community", "leading_division", "two_divisions", "SIGN_MARGIN")) eval(x)
"""
SCRIPT = FUNCTIONS + """
say <- function(n, e) {
  w <- rep(1, n); w[1] <- 1 + e; w[3] <- 1 + e / 2
  r <- leading_division(igraph::make_ring(n), w)
  cat(if (is.character(r)) r else igraph::membership(r), "\\n")
}
""" + "".join(f"say({n}, {e})\n" for n, e in RINGS.values())


STARTS = FUNCTIONS + """
said <- function(edges, n) {
  g <- igraph::make_graph(edges + 1, n = n, directed = FALSE)
  for (cl in list(leading_division(g, NULL), leading_division(g, NULL, start = NULL),
                  igraph::cluster_leading_eigen(g)))
    cat(if (is.character(cl)) cl else igraph::membership(cl), "\\n")
}
"""


def groups(labels) -> set:
    return {frozenset(i for i, x in enumerate(labels) if x == g) for g in set(labels)}


def has_igraph() -> bool:
    return bool(shutil.which("Rscript")) and subprocess.run(
        ["Rscript", "-e", "stopifnot(requireNamespace('igraph', quietly = TRUE))"], capture_output=True).returncode == 0


@unittest.skipUnless(has_igraph(), "R with igraph is not installed")
class LeadingDivision(unittest.TestCase):
    def test_a_repeated_or_close_eigenvalue_gives_a_reason_and_a_simple_one_the_division(self):
        r = subprocess.run(["Rscript", "-e", SCRIPT], cwd=ROOT, capture_output=True, text=True, check=True)
        repeated, close, simple = r.stdout.splitlines()
        self.assertIn("is repeated or too close", repeated)
        self.assertIn("is repeated or too close", close)
        self.assertEqual(groups(simple.split()), groups(definition(*RINGS["simple"])))


def started(edges, n) -> list[set]:
    """igraph's groups as the script calls it, with the default start, and by the bare default call."""
    code = STARTS + f"said(c({', '.join(str(x) for e in edges for x in e)}), {n})\n"
    r = subprocess.run(["Rscript", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
    return [groups(x.split()) for x in r.stdout.splitlines()]


@unittest.skipUnless(has_igraph(), "R with igraph is not installed")
class Start(unittest.TestCase):
    """Newman's method divides the whole network first; igraph's default starts from the components."""

    def division(self, edges, n):
        mod = oracle()
        fx = types.SimpleNamespace(n=n, directed=False, weighted=False, weights=None, src=[u for u, _ in edges],
                                   tgt=[v for _, v in edges], tags=[], name="apart")
        return groups(mod.leading_eigen(fx, False, "membership")), mod.leading_eigen(fx, False, "modularity")[0]

    def test_the_script_divides_the_whole_network_and_the_default_does_not(self):
        script, default, bare = started(APART, 8)
        want, q = self.division(APART, 8)
        self.assertEqual(script, want)
        self.assertEqual(script, {frozenset({0, 3, 4, 5, 6}), frozenset({1, 2}), frozenset({7})})
        self.assertAlmostEqual(q, 29 / 162, places=12)
        self.assertEqual(default, bare)
        self.assertEqual(bare, {frozenset({0, 5, 7}), frozenset({3, 4, 6}), frozenset({1, 2})})

    def test_the_default_puts_each_node_without_ties_in_a_group_of_its_own(self):
        d = ROOT / "harness/fixtures/gnp_und_sparse"
        edges = [tuple(int(x) for x in line.split(",")[:2]) for line in (d / "edges.csv").read_text().splitlines()[1:]]
        alone = set(range(80)) - {v for e in edges for v in e}
        self.assertTrue(alone)
        script, default, bare = started(edges, 80)
        self.assertEqual((len(script), len(default)), (9, 14))
        self.assertEqual(default, bare)
        for v in alone:
            self.assertIn({v}, default)
            self.assertNotIn({v}, script)

    def test_a_network_without_weight_has_no_modularity(self):
        code = FUNCTIONS + ("g <- igraph::make_empty_graph(3, directed = FALSE)\n"
                            "for (w in list(NULL, numeric(0)))\n"
                            "  cat(igraph::modularity(g, igraph::membership(leading_division(g, w)), weights = w), '\\n')\n")
        r = subprocess.run(["Rscript", "-e", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.split(), ["NaN", "NaN"])

    def test_on_a_connected_network_the_two_starts_are_one(self):
        script, default, bare = started([*APART, (2, 7)], 8)
        self.assertEqual(script, default)
        self.assertEqual(script, bare)


@unittest.skipUnless(has_igraph(), "R with igraph is not installed")
class PairsStayWhole(unittest.TestCase):
    """F110: igraph never divides a community of two nodes. That is its whole difference from Newman's method,
    networks with loops included, and the reading leading_eigen_weighted_as_igraph writes it out."""

    def test_the_rule_gives_igraphs_modularity_with_loops_and_parallel_edges(self):
        mod, rng, nets = oracle(), random.Random(5), [([(0, 0), (1, 1), (0, 1)], 2, [2.0, 2.0, 2.0])]
        while len(nets) < 120:
            n = rng.randint(2, 8)
            edges = [(v, rng.randrange(n)) for v in range(n)] + [(rng.randrange(n), rng.randrange(n)) for _ in range(n // 2)]
            ws = [rng.choice([0.5, 1.0, 2.0, 3.0]) for _ in edges]
            try:
                if not leading_eigen.Divisions(n, edges, ws).free():
                    nets.append((edges, n, ws))
            except leading_eigen.Unresolved:
                pass
        vec = lambda xs: f"c({', '.join(str(x) for x in xs)})"
        code = FUNCTIONS + """
q <- function(edges, n, w) {
  g <- igraph::make_graph(edges + 1, n = n, directed = FALSE)
  cl <- leading_division(g, w)
  cat(if (is.character(cl)) "none" else sprintf("%.17g", igraph::modularity(g, igraph::membership(cl), weights = w)), "\\n")
}
""" + "".join(f"q({vec(x for e in edges for x in e)}, {n}, {vec(ws)})\n" for edges, n, ws in nets)
        r = subprocess.run(["Rscript", "-"], input=code, cwd=ROOT, capture_output=True, text=True, check=True)
        got, method = r.stdout.split(), 0
        self.assertEqual(len(got), len(nets))
        for (edges, n, ws), x in zip(nets, got):
            if x == "none":
                continue
            fx = types.SimpleNamespace(n=n, directed=False, weighted=True, weights=ws, src=[u for u, _ in edges],
                                       tgt=[v for _, v in edges], tags=[], name="loops")
            self.assertAlmostEqual(mod.leading_eigen(fx, True, "modularity", smallest=3)[0], float(x), 12, (edges, ws))
            method += abs(mod.leading_eigen(fx, True, "modularity")[0] - float(x)) > 1e-12
        self.assertGreater(method, 5)                        # Newman's method itself does not give these
        self.assertEqual(float(got[0]), 0.0)                 # two nodes with a loop each: 1/6 when divided


def oracle():
    spec = importlib.util.spec_from_file_location("groups_def", ROOT / "harness/oracles/groups_definition_oracle.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def definition(n: int, e: float):
    """The definition oracle's division of the ring, None where it finds none."""
    mod = oracle()
    w = [1.0] * n
    w[0], w[2] = 1 + e, 1 + e / 2
    fx = types.SimpleNamespace(n=n, directed=False, weighted=True, weights=w, src=list(range(n)),
                               tgt=[(i + 1) % n for i in range(n)], tags=[], name="ring")
    try:
        return mod.leading_eigen(fx, True, "membership")
    except mod.Degenerate:
        return None


class Definition(unittest.TestCase):
    def test_the_definition_follows_the_same_rule(self):
        self.assertEqual([definition(n, e) is None for n, e in RINGS.values()], [True, True, False])

    def test_the_rule_is_asked_past_the_first_division(self):
        """Two rings of 12 joined by one tie: the first division (the two rings) is simple, the next ones are of
        a ring, whose two largest eigenvalues the one joined node hardly parts."""
        import numpy as np
        n = 24
        ring = [(i, (i + 1) % 12) for i in range(12)]
        edges = ring + [(12 + a, 12 + b) for a, b in ring]
        a = np.zeros((n, n))
        for u, v in edges:
            a[u, v] = a[v, u] = 1.0
        a[0, 12] = a[12, 0] = 1e-9
        k = a.sum(1)
        top = np.linalg.eigvalsh(a - np.outer(k, k) / k.sum())[-2:]
        self.assertGreater(top[1] - top[0], 0.1)
        edges.append((0, 12))
        mod = oracle()
        fx = types.SimpleNamespace(n=n, directed=False, weighted=True, weights=[1.0] * 24 + [1e-9],
                                   src=[u for u, _ in edges], tgt=[v for _, v in edges], tags=[], name="rings")
        with self.assertRaises(mod.Degenerate):
            mod.leading_eigen(fx, True, "membership")


if __name__ == "__main__":
    unittest.main()
