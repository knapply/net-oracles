"""igraph's leading-eigenvector division is written only where the method has one (r_groups.R, leading_division):
where the largest eigenvalue of a community's modularity matrix is repeated, the vector and the division follow
ARPACK's random start, and the script gives that reason in place of a value. Needs R with igraph."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = """
for (x in parse("harness/oracles/r_groups.R"))
  if (is.call(x) && identical(x[[1]], quote(`<-`)) &&
      as.character(x[[2]])[1] %in% c("divided", "leading_division", "two_divisions")) eval(x)
say <- function(g) { r <- leading_division(g, NULL); cat(if (is.character(r)) r else length(r), "\\n") }
say(igraph::make_ring(12))
say(igraph::make_graph("Zachary"))
"""


def has_igraph() -> bool:
    return bool(shutil.which("Rscript")) and subprocess.run(
        ["Rscript", "-e", "stopifnot(requireNamespace('igraph', quietly = TRUE))"], capture_output=True).returncode == 0


@unittest.skipUnless(has_igraph(), "R with igraph is not installed")
class LeadingDivision(unittest.TestCase):
    def test_a_repeated_eigenvalue_gives_a_reason_and_a_simple_one_the_division(self):
        """A ring's modularity matrix has its largest eigenvalue twice (a rotation of the ring turns one vector
        into another); the karate club's divisions all have a simple one."""
        r = subprocess.run(["Rscript", "-e", SCRIPT], cwd=ROOT, capture_output=True, text=True, check=True)
        ring, karate = r.stdout.splitlines()
        self.assertIn("is repeated", ring)
        self.assertEqual(karate.strip(), "4")


if __name__ == "__main__":
    unittest.main()
