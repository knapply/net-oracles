"""scripts/unsaid.py: a sentence about the silence of a source has a recorded reading, and a line nobody needs is refused."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("unsaid", ROOT / "scripts" / "unsaid.py")
u = importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)

HEAD = "\t".join(u.HEADER) + "\n"
ROW = "finding F1\tdoes not say what a loop is\tdegree, NetworkX 3.7\t2026-12-25\tthe docstring read whole\n"


class Unsaid(unittest.TestCase):
    def test_the_tree(self):
        self.assertEqual(u.main(["check"]), 0)

    def test_claims_about_a_source_are_found(self):
        for s in ("Newman's (2002, 2003) papers do not treat loops, so this is a convention.",
                  "of one size is kept (Boppana and Halldorsson 1992 do not say), and the order",
                  "Breiger, Boorman and Arabie (1975) do not say what CONCOR does then.",
                  "The help page states no formula.", "its documentation does not say so.", "No published directed form exists.",
                  "a rule which NetworkX's documentation does not state", "The conventions where the papers are silent or differ.",
                  "The order is undocumented.", "an order, which no paper gives", "Kermarrec et al. 2009 has no weights.",
                  "no rule of the literature", "Clauset, Shalizi and Newman (2009) give no such correction"):
            self.assertEqual(len(u.silent([("manifest x", s)])), 1, s)

    def test_what_is_ours_or_unread_is_free(self):
        for s in ("An undirected self-loop is one pair, a convention of this catalogue (method.md).",
                  "Which merge goes first is no part of the rule as this catalogue writes it.",
                  "The chapter was not read, so what it does not say is unknown.", "No written weighted form is known here.",
                  "The definition does not say it.", "No expression is stated in the documentation read.",
                  "The value is the same number on every network, so agreeing with it says nothing of the papers."):
            self.assertEqual(u.silent([("manifest x", s)]), [], s)

    def test_a_survey_note_of_the_definitions_is_free_and_a_paper_is_not(self):
        self.assertEqual(u.silent([("definitions x.note", "Its definition and source are not stated.")]), [])
        self.assertEqual(len(u.silent([("definitions x.note", "The paper does not discuss them.")])), 1)

    def test_a_sentence_without_a_line_and_a_line_without_a_sentence(self):
        rows, bad = u.read_ledger(HEAD + ROW)
        self.assertEqual(bad, [])
        found = [("finding F1", "The documentation does not say what a loop is.")]
        self.assertEqual(u.problems(found, rows), [])
        self.assertIn("no line of", u.problems(found, [])[0])
        self.assertIn("no line of", u.problems([("finding F2", found[0][1])], rows)[0])        # another place
        self.assertIn("no sentence needs the line", u.problems([], rows)[0])
        rows[0]["where"] = "*"
        self.assertEqual(u.problems([("finding F2", found[0][1])], rows), [])

    def test_a_line_says_what_was_read_and_when(self):
        for a, b in (("2026-12-25", "yesterday"), ("NetworkX 3.7", "NetworkX"), ("the docstring read whole", ""), ("degree, NetworkX 3.7", " ")):
            rows, bad = u.read_ledger(HEAD + ROW.replace(a, b))
            self.assertEqual((rows, len(bad)), ([], 1), b)
        self.assertTrue(u.read_ledger("where\tsays\n")[1])


if __name__ == "__main__":
    unittest.main()
