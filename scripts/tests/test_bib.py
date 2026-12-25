"""scripts/bib.py: the bibliography is read whole, and names print as a person writes them."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import bib  # noqa: E402
import page_text  # noqa: E402

TWO = """@article{holme2012temporal,
  author  = {Holme, Petter and Saram{\\"a}ki, Jari},
  title   = {Temporal Networks},
  year    = {2012}
}

@article{pan2011path,
  author  = {Pan, Raj Kumar},
  title   = {Path lengths},
  year    = {2011}
}
"""


class Bib(unittest.TestCase):
    def test_the_bibliography_has_no_fault(self):
        self.assertEqual(bib.faults((ROOT / "data" / "references.bib").read_text(encoding="utf-8")), [])

    def test_plants(self):
        self.assertEqual(bib.faults(TWO), [])
        broken = TWO.replace("{2012}\n}", "{2012}")
        self.assertIn("holme2012temporal: the entry does not close", bib.faults(broken)[0])
        self.assertEqual(sorted(bib.parse(broken)), ["holme2012temporal", "pan2011path"])   # it swallowed the next paper
        for old, new, says in (("pan2011path", "holme2012temporal", "used twice"), ("  year    = {2011}", "  note = {x}", "no year"),
                               ("  author  = {Pan, Raj Kumar},\n", "", "no author"), ("{Path lengths}", "{\\unknown lengths}", "not decoded"),
                               ("{Path lengths}", "{Path lengths},\n  title = {B}", "twice")):
            faults = bib.faults(TWO.replace(old, new))
            self.assertTrue(any(says in f for f in faults), (new, faults))

    def test_accents_and_names(self):
        for raw, read in (("Bor{\\r{u}}vka", "Borůvka"), ("P{\\v{r}}{\\'i}rodov{\\v{e}}deck{\\'e}", "Přírodovědecké"), ("Erd{\\H{o}}s", "Erdős"),
                          ("el{\\H o}{\\'\\i}rt", "előírt"), ("Mu{\\~n}oz", "Muñoz"), ("n{\\oe}uds", "nœuds"), ("$n^{5/2}$", "n^(5/2)"),
                          ("{\\v z}", "ž"), ("$\\Delta$-stepping", "Δ-stepping"), ("Meil{\\u{a}}", "Meilă"), ("Stra{\\ss}e", "Straße")):
            self.assertEqual(bib.tex(raw), read)
        for raw, read in (("Ford, Jr., L. R.", "Ford, L.R., Jr."), ("Ford, Lester R.", "Ford, L.R."), ("Goh, K.-I.", "Goh, K.I."), ("Holme, Petter", "Holme, P.")):
            self.assertEqual(bib.short(raw), read)

    def test_a_named_paper_is_listed(self):
        entries, c = bib.parse(TWO), {"id": "c", "definition": "Paths in time (Holme and Saramäki 2012).", "references": ["holme2012temporal"]}
        self.assertEqual(page_text.uncited([c], {"c": {"references": ["holme2012temporal"]}}, entries), [])
        self.assertIn("does not list it (holme2012temporal)", page_text.uncited([{**c, "references": []}], {"c": {}}, entries)[0])
        self.assertIn("references.bib does not hold", page_text.uncited([{**c, "references": [], "definition": "As Jordan 1869 has it."}], {"c": {}}, entries)[0])
        self.assertIn("references differ", page_text.uncited([{**c, "references": ["pan2011path", "holme2012temporal"]}], {"c": {"references": ["holme2012temporal"]}}, entries)[0])
        self.assertEqual(bib.named("Brandes et al. (2008) and Erdős and Rényi 1959; del Rio et al. 2009"),
                         [("Brandes et al.", "2008"), ("Erdős and Rényi", "1959"), ("del Rio et al.", "2009")])


if __name__ == "__main__":
    unittest.main()
