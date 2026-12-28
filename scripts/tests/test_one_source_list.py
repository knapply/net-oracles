"""harness/one_source.tsv as scripts/corroboration.py writes it and the judge reads it (runner/references.py one_source)."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import corroboration  # noqa: E402
from runner import references as refs  # noqa: E402


class List(unittest.TestCase):
    def test_the_list_is_written_from_the_rows(self):
        row = lambda e, g, s, li: {"entry": e, "fixture": g, "status": s, "lineages": li}
        text = corroboration.one_source_text([
            row("a", "g", "single", "definition"), row("a", "h", "single", "definition"), row("a", "i", "corroborated", "definition;sna"),
            row("b", "g", "split", "definition;sna"), row("b", "h", "single", "sna"), row("c", "g", "reading", "sna")])
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "one_source.tsv")
            with open(p, "w") as f:
                f.write(text)
            self.assertEqual(refs.one_source(p), {("a", "g"): "definition", ("a", "h"): "definition", ("b", "*"): "definition;sna",
                                                  ("b", "g"): "definition;sna", ("b", "h"): "sna"})

    def test_a_case_that_repeats_a_convention_of_the_manifest_is_no_source(self):
        """The known-answer case of information_centrality without a tie quotes the manifest's own 0."""
        marked = {(c["entry"], c["graph"]) for f in corroboration.load_families() for c in f["cases"] if c.get("convention")}
        have = refs.one_source()
        for g in ("empty", "single_node"):
            self.assertIn(("information_centrality", g), marked)
            self.assertIn(("information_centrality", g), have)
        self.assertNotIn(("information_centrality", "karate"), have)


if __name__ == "__main__":
    unittest.main()
