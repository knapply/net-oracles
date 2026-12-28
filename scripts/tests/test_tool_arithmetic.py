"""scripts/tool_arithmetic.py: a script that rescales a tool's answer says so where the call is printed.

    python3 -m unittest discover -s scripts/tests -p 'test_tool_arithmetic.py'
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "harness")]
import tool_arithmetic as ta  # noqa: E402
from common import load_manifest  # noqa: E402

HALVES = '''import networkit as nk

ORACLE = "networkit"


def scores(c):
    c.run()
    return c.scores()


def compute(g, fx):
    b = scores(nk.centrality.Betweenness(g))
    return b if fx.directed else [x / 2 for x in b]
'''
LINE = "return b if fx.directed else [x / 2 for x in b]"


class Planted(unittest.TestCase):
    """One script that halves; what the register and the manifest say about it varies."""

    def problems(self, script=HALVES, rows=(), call="Betweenness(G), halved when undirected", page=None, name="networkit_oracle.py"):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "harness" / "oracles").mkdir(parents=True)
            (root / "harness" / "oracles" / name).write_text(script)
            (root / ta.REGISTER).write_text("\n".join([ta.HEAD, *("\t".join(r) for r in rows)]) + "\n")
            manifest = {"betweenness": {"oracles": {"networkit": {"call": call}}}}
            pages = [{"variant": "betweenness", "tool": "networkit", "call": call if page is None else page}]
            return ta.problems(root, manifest, pages)

    ROW = ("networkit_oracle.py", LINE, "scale", "betweenness", "halved when undirected", "halved", "twice the value")

    def test_a_declared_scale_passes(self):
        self.assertEqual(self.problems(rows=[self.ROW]), [])

    def test_a_scale_without_what_the_tool_returns_is_refused(self):
        """The pages print both; a row that lacks one would say "agrees" with half of the reason."""
        self.assertIn("without its step", self.problems(rows=[(*self.ROW[:6], " ")])[0])
        self.assertIn("5 fields, not 7", self.problems(rows=[self.ROW[:5]])[0])

    def test_an_unregistered_scale_is_found(self):
        self.assertIn("computes with a tool's answer", self.problems()[0])

    def test_a_scale_the_call_does_not_say_is_refused(self):
        bad = self.problems(rows=[self.ROW], call="Betweenness(G)")
        self.assertEqual(len(bad), 1)
        self.assertIn("does not say", bad[0])

    def test_a_page_that_prints_another_call_is_refused(self):
        bad = self.problems(rows=[self.ROW], page="Betweenness(G)")
        self.assertEqual(len(bad), 1)
        self.assertIn("is not the manifest's", bad[0])

    def test_a_row_without_its_line_is_stale(self):
        bad = self.problems(HALVES.replace("[x / 2 for x in b]", "b"), rows=[self.ROW])
        self.assertIn("no such line", bad[0])

    def test_answers_are_followed_through_names_loops_and_functions(self):
        for body, hit in (("    return [1 - x for x in scores(nk.B(g))]\n", True),
                          ("    c = scores(nk.B(g))\n    c = c[::-1]\n    c[0] -= 1\n    return c\n", True),
                          ("    out = []\n    for x in scores(nk.B(g)):\n        out.append(x)\n    return [-x for x in out]\n", True),
                          ("    c = scores(nk.B(g))\n    return c[len(c) - 1]\n", False),
                          ("    return [x for x in scores(nk.B(g)) if x - 1 > 0]\n", False),
                          ("    n = 3\n    k = n / 2\n    return scores(nk.B(g, k))\n", False)):
            text = HALVES.split("def compute")[0] + "def compute(g, fx):\n" + body
            self.assertEqual(bool(ta.python_lines(text)), hit, body)

    def test_a_value_put_in_the_place_of_an_answer_is_found(self):
        """NetworkX's infinite assortativity was written as nan, and NetworKit's negative scores in absolute value."""
        for body, hit in (("    r = nk.B(g)\n    return [r if math.isfinite(r) else float('nan')]\n", True),
                          ("    return np.nan_to_num(scores(nk.B(g)))\n", True), ("    return [abs(x) for x in scores(nk.B(g))]\n", True),
                          ("    return np.clip(scores(nk.B(g)), 0, 1)\n", True), ("    return [max(x, 0) for x in scores(nk.B(g))]\n", True),
                          ("    return [round(x, 6) for x in scores(nk.B(g))]\n", True),
                          ("    return [math.inf if x > 1e300 else x for x in scores(nk.B(g))]\n", True),
                          ("    c = np.array(scores(nk.B(g)))\n    c[np.isnan(c)] = 0\n    return c\n", True),
                          ("    return mark(nk.B(g))\n\n\ndef mark(x):\n    if math.isinf(x):\n        return 0.0\n    return x\n", True),
                          ("    return max(scores(nk.B(g)))\n", False), ("    n = abs(fx.n)\n    return scores(nk.B(g, n))\n", False),
                          ("    r = scores(nk.B(g))\n    return None if r is None else r\n", False)):
            text = HALVES.split("def compute")[0] + "def compute(g, fx):\n" + body
            self.assertEqual(bool(ta.python_lines(text)), hit, body)
        for line, mark, hit in (("x[is.infinite(x)] <- 0", "#", True), ("s <- pmax(s, 0)", "#", True), ("v <- round(v, 8)", "#", True),
                                ("v <- abs(v)", "#", True), ("s <- max(s, 0)", "#", True), ('out[is.na(x)] <- "nan"', "#", False),
                                ("best <- max(v)", "#", False), ("r = std::isinf(r) ? 0.0 : r;", "//", True),
                                ("return Math.max(x, 0);", "//", True), ("return Double.isNaN(x) ? 0 : x;", "//", True),
                                ('return Double.isNaN(x) ? "nan" : Double.toString(x);', "//", False),
                                ("x(isnan(x)) = 0;", "%", True), ("if isnan(x), s = 'nan';", "%", False)):
            self.assertEqual(bool(ta.text_lines(line, mark)), hit, line)

    def test_other_languages_are_read_by_their_text(self):
        for line, hit in (("betweenness = agg(rel(g), \"sum\") / 2,", True), ("n * agg(g)", True), ("v <- -v", True),
                          ("reach = igraph::ego_size(g) - 1", True), ("s$x[k] - y", True),
                          ("keep <- seq_len(n) - 1L", False), ("# half: x / 2", False), ("call(g)  # x / 2", False),
                          ("stop(\"a / b\")", False), ("v %% 3", False), ("m <- (m != 0) * 1", False)):
            self.assertEqual(bool(ta.text_lines(line, "#")), hit, line)


class Repository(unittest.TestCase):
    def test_every_scale_is_printed(self):
        pages = json.loads((ROOT / "data" / "conventions.json").read_text())
        self.assertEqual(ta.problems(ROOT, load_manifest(), pages), [])

    def test_betweenness_says_that_it_is_halved(self):
        """NetworKit, bctpy and netrankr count an undirected pair twice; the call printed gives the value printed."""
        m = load_manifest()
        for entry, oracle, words in (("betweenness", "networkit", "halved when undirected"),
                                     ("betweenness_weighted", "networkit", "halved when undirected"),
                                     ("betweenness", "bctpy", "halved when undirected"),
                                     ("betweenness_weighted", "bctpy", "halved when undirected"),
                                     ("betweenness", "netrankr", "/ 2"), ("cx_cfb_raw", "netrankr", "/ 2")):
            self.assertIn(words, " ".join(m[entry]["oracles"][oracle]["call"].split()), (entry, oracle))


if __name__ == "__main__":
    unittest.main()
