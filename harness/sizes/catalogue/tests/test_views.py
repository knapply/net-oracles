"""The generated views: the committed ones follow from the entries, and the one key of the lock that
is not an entry's (graph_sha256, which binds a real network to the graph the reader makes of its
pinned file) survives a regeneration."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from catalogue import entries as E  # noqa: E402
from catalogue import views  # noqa: E402


class Views(unittest.TestCase):
    def test_committed_views_follow_from_the_entries(self):
        self.assertEqual([p.name for p, text in views.render().items() if p.read_text() != text], [])

    def test_every_pinned_network_is_bound_to_its_graph(self):
        lock = json.loads(views.LOCK.read_text())
        self.assertGreater(len(lock), 10)
        self.assertEqual([k for k, v in lock.items() if len(v.get("graph_sha256", "")) != 64], [])

    def test_a_regeneration_keeps_the_graph_pin(self):
        """The plant: the lock regenerated from the entries alone had no graph_sha256, and the
        committed lock then differed from its own generator (nothing ran the check)."""
        es = E.load_all()
        have = json.loads(views.LOCK.read_text())
        self.assertEqual(json.loads(views.lock_json(es, have)), have)
        bare = json.loads(views.lock_json(es, {}))
        self.assertTrue(all("graph_sha256" not in v for v in bare.values()))

    def test_a_repin_drops_the_graph_pin(self):
        es = E.load_all()
        have = json.loads(views.LOCK.read_text())
        name = sorted(have)[0]
        have[name] = dict(have[name], sha256="0" * 64)      # the committed pin was of another file
        new = json.loads(views.lock_json(es, have))
        self.assertNotIn("graph_sha256", new[name])
        self.assertTrue(all("graph_sha256" in v for k, v in new.items() if k != name))


if __name__ == "__main__":
    unittest.main()
