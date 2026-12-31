"""scripts/pins.py: one pack for every pin, and an alarm when it no longer holds the tree's networks.
Every alarm is planted here.

    python3 -m unittest discover -s scripts/tests -p test_pins.py
"""
import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agreement  # noqa: E402
import pins  # noqa: E402
import refpack  # noqa: E402

EDGES = {"a": b"from,to\n0,1\n", "b": b"from,to\n0,1\n1,2\n"}
META = {"version": "2026.12.9", "harness_commit": "c" * 40, "tool_versions": {"networkx": "networkx 3.7", "gephi": 'v "1"'}}


class Tree(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "tree"
        self.dist = Path(tmp.name) / "dist"
        for d in (self.root / "agreement", self.root / "examples" / "cand", self.dist):
            d.mkdir(parents=True)
        for g, b in EDGES.items():
            self.network(g, b)
        (self.root / "examples" / "cand" / "pin.toml").write_text('tag = "2026.12.1"\n[sized.mid]\ntag = "2026.12.1"\n')
        self.archives()
        pins.move(self.dist, self.root)

    def network(self, name, edges):
        d = self.root / "harness" / "fixtures" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "edges.csv").write_bytes(edges)

    def archives(self):
        files = {f"fixtures/{g}/edges.csv": b for g, b in EDGES.items()} | {"PACK.json": json.dumps(META).encode()}
        refpack.write_tar_zst(self.dist / "refpack-2026.12.9.tar.zst", files, set(), 0)
        refpack.write_tar_zst(self.dist / "harness-2026.12.9.tar.zst", {"HARNESS.json": b"{}"}, set(), 0)
        for tier in pins.TIERS:
            refpack.write_tar_zst(self.dist / f"sized-{tier}-2026.12.9.tar.zst", {"SIZED.json": tier.encode()}, set(), 0)

    def listing(self, *names, why="added after the pack was cut"):
        (self.root / pins.LIST).write_text("".join(
            f'[[fixture]]\nname = "{n}"\nwhy = "{why}"\nadded = "2026-12-23"\n' for n in names))

    def expect(self, words, **kw):
        got = pins.check(self.root, **kw)
        self.assertTrue(any(words in w for w in got), got)

    def test_a_move_leaves_every_pin_on_the_pack(self):
        self.assertEqual(pins.check(self.root), [])
        pin = tomllib.loads((self.root / "agreement" / "pin.toml").read_text())
        self.assertEqual(pin["tool_versions"], META["tool_versions"])
        cand = tomllib.loads((self.root / "examples" / "cand" / "pin.toml").read_text())
        self.assertEqual((cand["refpack_sha256"], cand["sized"]["mid"]["tag"]), (pin["refpack_sha256"], "2026.12.9"))

    def test_a_network_added_to_the_tree_is_caught_until_listed(self):
        self.network("new", b"from,to\n0,2\n")
        self.expect("fixture new is not in the pinned pack")
        self.listing("new")
        self.assertEqual(pins.check(self.root), [])
        self.expect("lists new", lock=True)
        self.listing("new", why=" ")
        self.expect("needs name, why and added")

    def test_changed_edges_and_a_lost_network_are_caught(self):
        self.network("b", EDGES["b"] + b"2,0\n")
        self.expect("fixture b is another network")
        (self.root / "harness" / "fixtures" / "a" / "edges.csv").unlink()
        self.expect("fixture a is in the pinned pack but not in harness/fixtures")

    def test_a_network_missing_from_the_published_list_is_caught(self):
        (self.root / "data").mkdir()
        for names, bad in ((["a", "b"], []), (["a"], ["b"]), (["a", "b", "c"], ["c"])):
            (self.root / "data" / "fixtures.json").write_text(json.dumps(
                [{"name": n, "tier": "small"} for n in names] + [{"name": "m", "tier": "mid"}]))
            self.assertEqual([w.rsplit(" ", 1)[1] for w in pins.check(self.root)], bad)

    def test_a_stale_listing_is_caught(self):
        self.listing("a")
        self.expect("drop the listing")
        self.listing("gone")
        self.expect("gone is not in harness/fixtures")

    def test_a_pin_left_behind_is_caught(self):
        p = self.root / "examples" / "cand" / "pin.toml"
        text = p.read_text()
        p.write_text(text.replace("2026.12.9", "2026.12.8", 1))
        self.expect("one pack for every pin")
        p.write_text(text.replace("[sized.mid]\ntag = \"2026.12.9\"", "[sized.mid]\ntag = \"2026.12.8\""))
        self.expect("[sized.mid] tag")

    def test_an_archive_that_is_not_its_sha256_is_refused(self):
        p = self.dist / "sized-mid-2026.12.9.tar.zst"
        p.write_bytes(p.read_bytes() + b"\0")
        with self.assertRaises(SystemExit):
            pins.move(self.dist, self.root)

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.root), "-c", "user.name=t", "-c", "user.email=t@example.org", *a],
                              check=True, capture_output=True, text=True).stdout.strip()

    def pinned_to_its_own_commit(self):
        """The tree committed, then the pins that name that commit."""
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.git("commit", "-qm", "one")
        commit = self.git("rev-parse", "HEAD")
        for p in (self.root / "agreement" / "pin.toml", self.root / "examples" / "cand" / "pin.toml"):
            p.write_text(p.read_text().replace("c" * 40, commit))
        self.git("commit", "-qam", "pins")

    def test_a_branch_pins_its_own_commit_and_a_squash_is_caught(self):
        self.pinned_to_its_own_commit()
        start = self.git("commit-tree", "HEAD^{tree}", "-m", "another beginning")
        self.git("checkout", "-q", "-b", "merged", start)
        self.expect("is not in the history of HEAD")                # what a squash or a rebase leaves
        self.git("merge", "-q", "--allow-unrelated-histories", "-m", "merge", "main")
        self.assertEqual(pins.check(self.root), [])
        for p in (self.root / "agreement" / "pin.toml", self.root / "examples" / "cand" / "pin.toml"):
            p.write_text(p.read_text().replace(self.git("rev-parse", "main~1"), "d" * 40))
        self.expect(f"commit {'d' * 40} is not in the history")     # a commit nobody has

    def test_the_lock_holds_the_harness_to_the_pinned_commit(self):
        git = self.git
        self.pinned_to_its_own_commit()
        self.assertEqual(pins.check(self.root, lock=True), [])
        (self.root / "harness" / "x.py").write_text("1\n")
        git("add", "-A")
        git("commit", "-qm", "two")
        self.assertEqual(pins.check(self.root), [])
        self.expect("1 files of harness/ differ", lock=True)


class Published(unittest.TestCase):
    def test_what_the_readme_says_of_the_release_is_what_the_tags_show(self):
        says = "Pack 2026.12.6, which the example candidate is\npinned to, is not published: there is no release"
        ask = lambda tags, text: pins.published_problem(set(tags), "2026.12.6", text)
        self.assertIsNone(ask({"2026.12.5"}, says))
        self.assertIsNone(ask({"2026.12.5", "2026.12.6"}, "Pack 2026.12.6 is a release"))
        self.assertIn("its tag exists", ask({"2026.12.6"}, says))
        self.assertIn("no tag of it", ask({"2026.12.5"}, "Pack 2026.12.6 is a release"))
        self.assertIsNone(ask({"sized-sources"}, ""))


class Pack(unittest.TestCase):
    def test_a_pack_with_other_networks_than_the_pin_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            for g, b in EDGES.items():
                (Path(d) / "fixtures" / g).mkdir(parents=True)
                (Path(d) / "fixtures" / g / "edges.csv").write_bytes(b)
            pin = {"fixtures": {g: pins.digest(b) for g, b in EDGES.items()}}
            self.assertEqual(agreement.pack_fixtures_problems(d, pin), [])
            pin["fixtures"].pop("a")
            self.assertIn("on a", agreement.pack_fixtures_problems(d, pin)[0])
            self.assertEqual(agreement.pack_fixtures_problems(d, {}), ["pin.toml: no [fixtures]"])


if __name__ == "__main__":
    unittest.main()
