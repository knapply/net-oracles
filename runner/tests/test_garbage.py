"""runner/garbage.py: the worst candidate, judged by the lane's own rules."""
import contextlib
import io
import os
import tempfile
import unittest
from unittest import mock

from runner import config, garbage


class Garbage(unittest.TestCase):
    def test_no_cell_is_held_on_it(self):
        states, n = garbage.survey(os.path.join(config.REPO, "harness"), {"complete6"})
        self.assertGreater(n, 100)
        self.assertEqual(garbage.problems(states, {c: s for c, s in garbage.read_list().items() if c[0] == "complete6"}), [])

    def test_each_cell_is_listed_with_its_reason(self):
        two = {("g", "a"): "not_judged:pinned", ("g", "b"): "not_judged:undefined"}
        self.assertEqual(garbage.problems(two, two), [])
        # one cell for another: their number is the same
        self.assertEqual([x.split(" ")[1] for x in garbage.problems(two, {("g", "a"): "not_judged:pinned", ("g", "c"): "not_judged:undefined"})],
                         ["g/b", "g/c"])
        self.assertIn("the list says not_judged:pinned", garbage.problems(two, dict.fromkeys(two, "not_judged:pinned"))[0])
        held = garbage.problems({("g", "a"): "reading"}, {("g", "a"): "reading"})
        self.assertIn("g/a is held (reading)", held[0])

    def test_the_list_reads_back(self):
        states = {("g", "a"): "not_judged:pinned", ("h", "a"): "not_judged:pinned", ("g", "b"): "not_judged:undefined"}
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "l.tsv")
            for text, good in ((garbage.list_text(states, 9), True), (garbage.list_text(states, 9) + "a\tundefined\tg\n", False), ("a\tb\tc\n", False)):
                with open(p, "w") as f:
                    f.write(text)
                if good:
                    self.assertEqual(garbage.read_list(p), states)
                else:
                    self.assertRaises(SystemExit, garbage.read_list, p)
        self.assertGreater(len(garbage.read_list()), 0)

    def test_the_list_says_how_many_there_are_of_how_many(self):
        states = {("g", "a"): "not_judged:pinned", ("h", "a"): "not_judged:pinned", ("g", "b"): "not_judged:undefined"}
        good = garbage.list_text(states, 9)
        self.assertIn("\n# 3 of 9 cells asked: 2 pinned, 1 undefined\nmeasure\t", good)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(garbage, "LIST", os.path.join(d, "l.tsv")), \
                mock.patch.object(garbage, "survey", return_value=(states, 9)), \
                mock.patch.object(garbage, "read_list", lambda p=None, read=garbage.read_list: read(garbage.LIST)):
            for text, status in ((good, 0), (good.replace("3 of 9", "3 of 8"), 1), (good.replace("2 pinned", "1 pinned"), 1)):
                with open(garbage.LIST, "w") as f:
                    f.write(text)
                with contextlib.redirect_stdout(io.StringIO()) as said:
                    self.assertEqual(garbage.main([]), status)
                self.assertEqual("the list does not say: # 3 of 9" in said.getvalue(), bool(status))

    def test_it_is_no_answer(self):
        self.assertEqual(garbage.nonsense([0.0, 2.0], "values"), [7.0, 10.0])
        self.assertEqual(garbage.nonsense([-14.0], "values"), [28.0])
        self.assertEqual(garbage.nonsense([0.0, 1.0], "values", True), [7.0, 7.0])
        self.assertEqual(garbage.nonsense([0.0, 0.0], "partition"), [0.0, 1.0])
        self.assertEqual(garbage.nonsense([0.0, 1.0], "partition"), [0.0, 0.0])
        self.assertIsNone(garbage.nonsense([0.0], "partition"))


if __name__ == "__main__":
    unittest.main()
