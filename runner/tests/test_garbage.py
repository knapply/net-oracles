"""runner/garbage.py: the worst candidate, judged by the lane's own rules."""
import os
import tomllib
import unittest

from runner import config, garbage


class Garbage(unittest.TestCase):
    def test_no_cell_is_held_on_it(self):
        states, n = garbage.survey(os.path.join(config.REPO, "harness"), {"complete6"})
        self.assertGreater(n, 100)
        self.assertEqual(garbage.problems(states, len(states)), [])

    def test_the_number_may_only_fall(self):
        with open(garbage.PIN, "rb") as f:
            self.assertGreater(tomllib.load(f)["cells"], 0)
        two = {("g", "a"): "not_judged:pinned", ("g", "b"): "not_judged:undefined"}
        self.assertEqual(garbage.problems(two, 2), [])
        self.assertIn("the pin allows 1", garbage.problems(two, 1)[0])
        self.assertIn("lower it", garbage.problems(two, 3)[0])
        self.assertIn("g/a is held (reading)", garbage.problems({("g", "a"): "reading"}, 1)[0])

    def test_it_is_no_answer(self):
        self.assertEqual(garbage.nonsense([0.0, 2.0], "values"), [7.0, 10.0])
        self.assertEqual(garbage.nonsense([-14.0], "values"), [28.0])
        self.assertEqual(garbage.nonsense([0.0, 1.0], "values", True), [7.0, 7.0])
        self.assertEqual(garbage.nonsense([0.0, 0.0], "partition"), [0.0, 1.0])
        self.assertEqual(garbage.nonsense([0.0, 1.0], "partition"), [0.0, 0.0])
        self.assertIsNone(garbage.nonsense([0.0], "partition"))


if __name__ == "__main__":
    unittest.main()
