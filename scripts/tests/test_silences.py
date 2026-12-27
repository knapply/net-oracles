"""scripts/silences.py: a known silence that says more than is so is found, and so is one that no line lists."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import silences as s

ENTRY, SCRIPT = "pagerank_weighted", "sknetwork_oracle.py"
WORDS = "refused: ValueError: The input matrix is empty."
EMPTY, FULL, OTHER = "path3--zero", "path3--whole", "pair--whole"         # every weight 0, and not


class Lines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.area, spec = next((a, es[ENTRY]) for a, es in s.common.load_manifest_by_area().items() if ENTRY in es)
        cls.spec = {ENTRY: dict(spec, oracles={"sknetwork": spec["oracles"]["sknetwork"]})}

    def asked(self, wrote, said=(), errors=(), stopped=()):
        """The check after a run on three networks: the graphs with an answer, [graph, reason], [graph, error], [graph, why it stopped]."""
        with tempfile.TemporaryDirectory() as d:
            out, nets = Path(d), s.networks()
            for g in (EMPTY, FULL, OTHER):
                s.run.write_fixture(out / "graphs", g, nets[g], "a test")
            (out / "ran").mkdir()
            (out / "ran" / f"{SCRIPT}.json").write_text(json.dumps({
                "away": "", "said": [[ENTRY, "sknetwork", g, x] for g, x in said], "errors": [[ENTRY, g, x] for g, x in errors],
                "stopped": list(stopped), "wrote": {"sknetwork": {ENTRY: [OTHER, *wrote]}}}))
            text = io.StringIO()
            with mock.patch.object(s.common, "load_manifest", return_value=self.spec), \
                    mock.patch.object(s.common, "load_manifest_by_area", return_value={self.area: self.spec}), contextlib.redirect_stdout(text):
                return s.check(out), text.getvalue()

    def test_a_silence_as_its_line_says_is_no_problem(self):
        self.assertEqual(self.asked([FULL], [[EMPTY, WORDS]])[0], 0)

    def test_an_answer_under_the_condition_of_a_line_is_one(self):
        rc, text = self.asked([FULL, EMPTY])
        self.assertEqual(rc, 1)
        self.assertIn(f"stops.tsv: sknetwork {ENTRY} when weights_sum_to_0: the tool answers on 1 networks, e.g. {EMPTY}", text)

    def test_a_silence_an_error_and_a_stop_outside_every_line_are_ones(self):
        for more in ({"said": [[FULL, WORDS]]}, {}, {"errors": [[FULL, "ValueError: a new one"]]}, {"stopped": [[FULL, "time limit"]]}):
            rc, text = self.asked([], **dict(more, said=[[EMPTY, WORDS], *more.get("said", [])]))
            self.assertEqual(rc, 1, more)
            self.assertIn(FULL, text)

    def test_the_networks_hold_each_kind_of_weight(self):
        nets = s.networks()
        self.assertGreater(len(nets), 400)
        self.assertEqual({k.partition("--")[2] for k in nets}, set(s.WEIGHTS))
        self.assertTrue(all(len(g.weights or ()) in (0, len(g.edges)) for g in nets.values()))


if __name__ == "__main__":
    unittest.main()
