"""harness/sizes/fetch.py ensure: a real network whose file cannot be fetched is reported and left
out, but a fetched file that is not the pinned one stops the build. Both used to print one line
("not available here") and leave the network out, so the event the pin exists to catch looked like
a machine without network access."""
import contextlib
import copy
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "tests"))
sys.path.insert(0, str(ROOT / "harness" / "sizes"))
import test_refpack_sized as standin  # noqa: E402  (a stand-in network, its file and its pin)
import fetch  # noqa: E402

SOURCE = {"id": "v1", "name": standin.NAME, "tier": "mid", "kind": "census_adjacency", "url": "u",
          "description": "d", "licence": "l", "cite": "c"}


class Ensure(unittest.TestCase):
    def setUp(self):
        self.keep = (fetch.sources, fetch.load_lock, fetch.catalogue.download, fetch.LOCK)
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.lock = copy.deepcopy(standin.LOCK)
        fetch.sources = lambda: [SOURCE]
        fetch.load_lock = lambda: self.lock
        fetch.LOCK = self.out / "sources.lock.json"

    def tearDown(self):
        fetch.sources, fetch.load_lock, fetch.catalogue.download, fetch.LOCK = self.keep
        self.tmp.cleanup()

    def ensure(self, data):
        def download(s, cache, pinned=None):
            if data is None:
                raise OSError("no network access")
            return data
        fetch.catalogue.download = download
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            names = fetch.ensure(["mid"], self.out, None, True)
        return names, out.getvalue()

    def test_the_pinned_file_builds_the_fixture(self):
        names, _ = self.ensure(standin.RAW)
        self.assertEqual(names, [standin.NAME])
        self.assertTrue((self.out / standin.NAME / "edges.csv").is_file())

    def test_no_network_access_leaves_the_network_out(self):
        names, text = self.ensure(None)
        self.assertEqual(names, [])
        self.assertIn("not available here (OSError: no network access)", text)

    def test_a_file_that_is_not_the_pinned_one_stops_the_build(self):
        """The plant: the fetched file differs from the pin by one byte."""
        with self.assertRaises(fetch.PinBroken) as e:
            self.ensure(standin.RAW + b"\n")
        self.assertIn("differs from sources.lock.json", str(e.exception))
        self.assertFalse((self.out / standin.NAME).exists())

    def test_a_reader_that_makes_another_graph_stops_the_build(self):
        """The plant: the pinned file, and a pin of another graph (as after a reader change)."""
        self.lock[standin.NAME]["graph_sha256"] = "0" * 64
        with self.assertRaises(fetch.PinBroken) as e:
            self.ensure(standin.RAW)
        self.assertIn("graph_sha256", str(e.exception))
        self.assertFalse((self.out / standin.NAME).exists())


if __name__ == "__main__":
    unittest.main()
