"""data/keys.csv leads from the names people use to the manifest keys, and shows what to return (scripts/keys.py)."""
import ast
import csv
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import keys  # noqa: E402
from runner import cells, references as refs  # noqa: E402


class Table(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(ROOT / keys.OUT, newline="", encoding="utf-8") as f:
            cls.rows = {r["key"]: r for r in csv.DictReader(f)}

    def found(self, words):
        """The keys of the rows that hold the words, as a reader's search of the page finds them."""
        return {k for k, r in self.rows.items() if words in " ".join(r.values()).lower()}

    def test_the_names_people_use_lead_to_the_keys(self):
        for words, key in (("k-core", "coreness_all"), ("triangle", "nxo_triangles"), ("spanning tree", "tree_mst_weight"),
                           ("connected components", "components_weak"), ("betweenness", "betweenness"), ("matching", "matching_max")):
            self.assertIn(key, self.found(words), words)

    def test_the_form_and_the_example(self):
        r = self.rows["matching_max"]
        self.assertEqual((r["returns"], r["example"]), ("a list that holds one list of 3 numbers", "[[3, 3, 1]]"))
        self.assertEqual(self.rows["degree_all"]["returns"], "a list, one number per node")
        self.assertEqual(self.rows["tree_mst_weight"]["returns"], "a number")
        self.assertIn("any label", self.rows["components_weak"]["returns"])

    def test_an_example_shown_whole_is_the_reference(self):
        """What the table prints, returned by an adapter, is what the runner reads from the reference, to the digits printed."""
        manifest, _meta, sides = keys.entries(ROOT)
        seen = 0
        for _area, key, spec in manifest:
            r = self.rows.get(key)
            if not r or not r["example"] or "..." in r["example"]:
                continue
            mode = spec.get("compare", "values")
            answer = ast.literal_eval(r["example"].replace("-inf", "-1e999").replace("inf", "1e999").replace("nan", '"nan"'))
            fix = lambda x: [fix(y) for y in x] if isinstance(x, list) else float(x) if x is not None else None     # noqa: E731
            cut = lambda xs: [keys.number(float(keys.number(x))) if x == x else keys.number(x) for x in xs]     # noqa: E731
            got = cut(refs.as_answer(fix(answer), mode))
            want = [cut(refs.mode_values(refs.parse_golden(p), mode)) for g, _t, p in sides[key] if g == r["network"] and p.exists()]
            self.assertIn(got, want, key)
            seen += 1
        self.assertGreater(seen, 1000)

    def test_the_forms(self):
        for cases, mode, want in (
                ([(3, 2, [1]), (5, 4, [1])], "values", "a number"),
                ([(3, 2, [1] * 3), (5, 4, [1] * 5)], "values", "a list, one number per node"),
                ([(3, 2, [1] * 2), (5, 4, [1] * 4)], "values", "a list, one number per edge"),
                ([(3, 2, [3] * 3), (5, 4, [5] * 5)], "values", "a list of lists, one per node, each with one number per node"),
                ([(3, 2, [3]), (5, 4, [3])], "values", "a list that holds one list of 3 numbers"),
                ([(3, 2, [2, 1]), (5, 4, [4])], "sets", "a list of lists of numbers, how many depends on the network; the order of the lists, and in them, is free"),
                ([(3, 2, [1] * 3)], "values", "a list of 3 numbers (on the one network with a reference)"),
                ([], "values", "no reference holds a value")):
            self.assertEqual(keys.form(cases, mode), want)
        self.assertIsNone(keys.widths("value\nNA\n"))
        self.assertEqual(keys.widths("value\n1 2\n\n3\n"), [2, 0, 1])

    def test_no_value_is_none(self):
        self.assertEqual(keys.literal(keys.shown([1.0, cells.NA], "values"), False), "[1, None]")


if __name__ == "__main__":
    unittest.main()
