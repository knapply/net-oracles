"""igraph's leading-eigenvector division is written only where the method has one (r_groups.R, leading_division):
where the largest eigenvalue of a community's modularity matrix is repeated, the vector and the division follow
ARPACK's random start, and the script gives that reason in place of a value. Needs R with igraph."""
import importlib.util
import shutil
import subprocess
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "harness"))
# A ring of n nodes, all weights 1 but two: 1 + e and 1 + e / 2. With e = 0 its modularity matrix has the largest
# eigenvalue twice (a rotation of the ring turns one vector into another); e parts the two by about e / 4.
RINGS = {"repeated": (12, 0.0), "simple, too close": (9, 1e-10), "simple": (11, 1e-2)}
SCRIPT = """
for (x in parse("harness/oracles/r_groups.R"))
  if (is.call(x) && identical(x[[1]], quote(`<-`)) &&
      as.character(x[[2]])[1] %in% c("divided", "leading_division", "two_divisions", "SIGN_MARGIN")) eval(x)
say <- function(n, e) {
  w <- rep(1, n); w[1] <- 1 + e; w[3] <- 1 + e / 2
  r <- leading_division(igraph::make_ring(n), w)
  cat(if (is.character(r)) r else igraph::membership(r), "\\n")
}
""" + "".join(f"say({n}, {e})\n" for n, e in RINGS.values())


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


def definition(n: int, e: float):
    """The definition oracle's division of the ring, None where it finds none."""
    spec = importlib.util.spec_from_file_location("groups_def", ROOT / "harness/oracles/groups_definition_oracle.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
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
        spec = importlib.util.spec_from_file_location("groups_def", ROOT / "harness/oracles/groups_definition_oracle.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        fx = types.SimpleNamespace(n=n, directed=False, weighted=True, weights=[1.0] * 24 + [1e-9],
                                   src=[u for u, _ in edges], tgt=[v for _, v in edges], tags=[], name="rings")
        with self.assertRaises(mod.Degenerate):
            mod.leading_eigen(fx, True, "membership")


if __name__ == "__main__":
    unittest.main()
