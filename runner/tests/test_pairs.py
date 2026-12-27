"""runner/pairs.py: two references held to each other. Each rule with a planted wrong value on either side."""
import math
import unittest

from runner import pairs

TOL = {"abs": 0.0, "rel": 1e-9}
NAN = math.nan


def cell(sides, forms, alike=("agree", "documented")):
    """The pairs of a cell of flat vectors, judged by their values and the forms of the sides that declare some:
    {pair: the side nobody judges}."""
    from runner import declared

    def reads(tool, other):
        if tool not in forms:
            return None
        ok, _why = declared.holds(forms[tool], sides[tool], sides[other], TOL, {"reading": sides[tool]})
        return bool(ok), pairs.unread(forms[tool], sides[tool], sides[other], TOL) if ok else None
    names, out = sorted(sides), {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            out[a, b] = "agree" if sides[a] == sides[b] else "documented" if any(
                (reads(x, y) or (False,))[0] for x, y in ((a, b), (b, a))) else "differs"
    return pairs.judge_others(out, reads, lambda a, b: False)


class TheOtherSide(unittest.TestCase):
    def test_what_a_form_reads(self):
        self.assertEqual(pairs.unread([{"scale": 2}], [2.0, 4.0], [1.0, 2.0], TOL), set())
        self.assertEqual(pairs.unread([{"values": {"is": [0], "at": [0]}}], [0.0, 2.0], [1.0, 2.0], TOL), {0})
        self.assertEqual(pairs.unread([{"le": True}], [0.5, 2.0], [1.0, 2.0], TOL), {0})
        self.assertEqual(pairs.unread([{"same_as": "x"}], [5.0, 6.0], [1.0, 2.0], TOL), {0, 1})
        self.assertEqual(pairs.unread([{"within": {"abs": 0.1}}], [1.05, 2.0], [1.0, 2.0], TOL), set())
        # as wide as the range: it takes in every answer and reads none
        self.assertEqual(pairs.unread([{"within": {"abs": 1.0}}], [0.4, 0.2], [0.5, 0.2], TOL, rng=(0.0, 1.0)), {0})
        self.assertEqual(pairs.unread([{"permutation": True}], [2.0, 1.0], [1.0, 2.0], TOL), set())
        self.assertIs(pairs.unread([{"instead": [-1]}], [-1.0], [1.0, 2.0], TOL), pairs.EVERY)
        self.assertIs(pairs.unread([{"same_as": "x"}], [0.0, 1.0], [0.0, 0.0], TOL, "partition"), pairs.EVERY)

    def test_a_reading_leaves_the_definition_unjudged(self):
        """Whatever the definition holds, the tool equals its reading: only a third side can say the definition is wrong."""
        forms = {"x": [{"same_as": "reading"}]}
        for value in ([1.0, 2.0], [0.0, 0.0], [1.2, 2.4]):
            self.assertEqual(cell({"definition": value, "x": [5.0, 6.0]}, forms), {("definition", "x"): "definition"})
        self.assertEqual(cell({"definition": [1.0, 2.0], "x": [5.0, 6.0], "y": [1.0, 2.0]}, forms), {})
        got = cell({"definition": [1.2, 2.0], "x": [5.0, 6.0], "y": [1.0, 2.0]}, forms)
        self.assertEqual(got, {("definition", "x"): "definition", ("x", "y"): "y"})

    def test_two_tools_judge_it_between_them(self):
        forms = {"x": [{"values": {"is": [0], "at": [0]}}], "y": [{"values": {"is": [9], "at": [0, 1]}}]}
        self.assertEqual(cell({"definition": [1.0, 2.0], "x": [0.0, 2.0], "y": [1.0, 9.0]}, forms), {})
        got = cell({"definition": [1.0, 2.0], "x": [0.0, 2.0], "y": [9.0, 2.0]}, forms)
        self.assertEqual(set(got.values()), {"definition"})

    def test_an_answer_by_hand_judges_the_elements_it_gives(self):
        out, reads = {("definition", "x"): "documented"}, lambda t, o: (True, {0}) if t == "x" else None
        self.assertEqual(pairs.judge_others(out, reads, lambda a, b: False, lambda s: []), {("definition", "x"): "definition"})
        self.assertEqual(pairs.judge_others(out, reads, lambda a, b: False, lambda s: [{1}]), {})
        self.assertEqual(pairs.judge_others(out, reads, lambda a, b: True, lambda s: [set()] if s == "x" else []),
                         {("definition", "x"): "definition"})       # one library is one source


class Limits(unittest.TestCase):
    OWN = ("le", None, True)            # the entry's own rule: an answer is at most this number

    def test_two_statements_of_one_limit_are_equal(self):
        self.assertEqual(pairs.limited([5.0], [5.0 + 1e-12], self.OWN, self.OWN, TOL), "")
        for wrong in (4.0, 6.0, NAN, math.inf):
            self.assertTrue(pairs.limited([5.0], [wrong], self.OWN, self.OWN, TOL), wrong)
            self.assertTrue(pairs.limited([wrong], [5.0], self.OWN, self.OWN, TOL), wrong)

    def test_a_value_beyond_the_limit(self):
        value, most, least = ("values", None, False), ("le", None, False), ("ge", None, False)
        for how, inside, beyond in ((most, 4.0, 5.1), (least, 5.1, 4.0)):
            self.assertEqual(pairs.limited([inside], [5.0], value, how, TOL), "")
            self.assertEqual(pairs.limited([5.0], [inside], how, value, TOL), "")
            self.assertIn("no answer", pairs.limited([beyond], [5.0], value, how, TOL))
            self.assertIn("no answer", pairs.limited([5.0], [beyond], how, value, TOL))
        # two heuristics on one side: some answer satisfies both; a limit below the other's floor: none does
        self.assertEqual(pairs.limited([5.0], [3.0], most, most, TOL), "")
        self.assertIn("no answer", pairs.limited([5.0], [3.0], least, most, TOL))
        # the open side is limited too: at least 5 and at most 5 + 1
        self.assertIn("no answer", pairs.limited([7.0], [5.0], value, ("ge", {"abs": 1, "rel": 0}, False), TOL))

    def test_the_range_the_length_and_the_marker(self):
        value, most = ("values", None, False), ("le", None, False)
        self.assertIn("range", pairs.limited([-0.1], [5.0], value, most, TOL, (0.0, 9.0)))
        self.assertIn("range", pairs.limited([1.0], [9.5], value, most, TOL, (0.0, 9.0)))
        self.assertIn("length", pairs.limited([1.0, 2.0], [5.0], value, most, TOL))
        self.assertTrue(pairs.limited([NAN], [5.0], value, most, TOL))
        self.assertEqual(pairs.limited([NAN], [NAN], value, most, TOL), "")


class NoValue(unittest.TestCase):
    def test_a_minus_one_is_a_number(self):
        self.assertTrue(pairs.says_none([NAN, NAN]))
        for v in ([], [-1.0], [NAN, -1.0], [NAN, 0.0]):
            self.assertFalse(pairs.says_none(v), v)


if __name__ == "__main__":
    unittest.main()
