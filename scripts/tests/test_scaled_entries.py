"""The absolute part of a tolerance on light weights (runner/scaled.py), in every place that gives a verdict, and the check
that holds the marks of the manifest to what the definitions do (scripts/scaled_entries.py)."""
import copy
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "fuzz"), str(ROOT / "harness"), str(ROOT)]
import agreement as ag  # noqa: E402
import check_manifest  # noqa: E402
import corroboration as co  # noqa: E402
import fuzzpack  # noqa: E402
import refpack  # noqa: E402
import scaled_entries as se  # noqa: E402
import sized_agreement as sa  # noqa: E402
import triage  # noqa: E402
from common import load_manifest  # noqa: E402
from runner import candidate, config, scaled, sized, verify  # noqa: E402
from runner.schema import Outcome  # noqa: E402

ENTRY = "paths_sssp_weighted"
BOUND = 1e-9
LIGHT = (3e-9, 5e-9)                        # a path 0 - 1 - 2
RIGHT = [0.0, 3e-9, 8e-9]
WRONG = [0.0, 3e-9, 8.5e-9]                 # off by a sixteenth, and by less than the bound of the manifest


def spec(mark=1, **more) -> dict:
    return {"params": {"fn": "paths_sssp"}, "applies_to": "any", "requires_weights": True, "tolerance": {"rel": 1e-12, "abs": BOUND},
            "oracles": {"definition": {"call": "d"}, "networkx": {"call": "n"}}, **({"scaled": mark} if mark else {}), **more}


class Places(unittest.TestCase):
    """The same wrong answer on weights near 1e-9 in each place that gives a verdict: it passed without the mark, and fails with it."""

    def tree(self, sp: dict, values: dict, weights=LIGHT, dirs=("fixtures", "golden", "manifest")) -> Path:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        meta = {"n": 3, "directed": False, "weighted": True, "tags": ["weighted", "fractional_weights"]}
        files = {f"{dirs[0]}/g/meta.json": json.dumps(meta),
                 f"{dirs[0]}/g/edges.csv": "from,to,weight\n" + "".join(f"{i},{i + 1},{w!r}\n" for i, w in enumerate(weights)),
                 f"{dirs[2]}/area.yaml": yaml.safe_dump({ENTRY: sp}),
                 **{f"{dirs[1]}/{o}/g/{ENTRY}.csv": "value\n" + "".join(f"{x!r}\n" for x in v) for o, v in values.items()}}
        for name, text in files.items():
            (tmp / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp / name).write_text(text)
        return tmp

    def triaged(self, sp, a, b, **more) -> str:
        root = self.tree(sp, {"definition": a, "networkx": b}, dirs=("graphs", "values", "m"), **more)
        got = {r["outcome"] for r in triage.triage(root, {ENTRY: sp}, {})["rows"]}
        return "differs" if "differs" in got else "agree"

    def agreed(self, sp, a, b, **more) -> str:
        root = self.tree(sp, {"definition": a, "networkx": b}, **more)
        files = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        pairs, _sides = ag.judge_pairs(str(root), refpack.rows(files), {}, {})
        return pairs[0]["outcome"]

    def verified(self, sp, a, b, **more) -> str:
        root = self.tree(sp, {"definition": a}, **more)
        cand = candidate.load(os.path.join(config.REPO, "examples", "candidate-networkx"))
        cand.verify_entries, cand.overlay, cand.randomized_entries, cand.estimates = {ENTRY: {"fn": "x"}}, None, {}, {}
        cand.expect_path = lambda name: str(root / "none" / name)
        plan = verify.build(cand, str(root), "0" * 64, {}, "r", emit=lambda *_: None)
        (row,) = [r for r in plan.spec["rows"] if plan.meta[r["id"]]["entry"] == ENTRY and plan.meta[r["id"]].get("oracle") == "definition"]
        m = plan.meta[row["id"]]
        return "agree" if verify.settle(m, b, plan.flats[m["ref"]["cell"]], row["tol"], None, None)[0] == Outcome.match else "differs"

    def counted(self, sp, a, b, **more) -> str:
        """The corroboration count: one source where the two do not agree."""
        root = self.tree(sp, {"definition": a, "networkx": b}, **more)
        harness = root / "harness"
        harness.mkdir()
        for d in ("fixtures", "golden", "manifest"):
            (root / d).rename(harness / d)
        (harness / "oracles").mkdir()
        (root / "answers").mkdir()
        got = [t["status"] for t in co.build(harness=harness, adir=root / "answers")["table"] if t["entry"] == ENTRY]
        self.assertEqual(len(got), 1)
        return "agree" if got[0].startswith("corroborated") else "differs"

    def large(self, sp, a, b, weights=LIGHT) -> str:
        """The lane of the large networks, whose rows have the entry's own bound."""
        asset = type("A", (), {"tags": {"g": set()}, "nodes": {"g": 3}, "bounds_of": lambda *_: None, "weights": lambda *_: weights})()
        row = {"class": "value", "compare": "values", "flags": "-", "abs": BOUND, "rel": 1e-12}
        got = sa.judge_pair(asset, "g", ENTRY, dict(sp, compare="values"), "p", "q", {"p": (row, ("full", a)), "q": (row, ("full", b))}, {}, [])
        return got["outcome"].split("_")[0]

    def packed(self, sp, a, b, **more) -> str:
        """The rows of a published fuzz pack, whose bounds a reader takes."""
        root = self.tree(sp, {"definition": a}, dirs=("graphs", "values", "manifest"), **more)
        files = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        (row,) = [r for r in fuzzpack.rows(files) if r["class"] == "value"]
        return "agree" if all(abs(x - y) <= row["abs"] + row["rel"] * abs(x) for x, y in zip(a, b)) else "differs"

    PLACES = ("triaged", "agreed", "verified", "counted", "large", "packed")

    def test_a_wrong_answer_on_light_weights_fails(self):
        for place in self.PLACES:
            with self.subTest(place):
                said = getattr(self, place)
                self.assertEqual(said(spec(mark=None), RIGHT, WRONG), "agree")          # the hole, as it was
                self.assertEqual(said(spec(), RIGHT, WRONG), "differs")
                self.assertEqual(said(spec(), RIGHT, [0.0, 3e-9, 8e-9 * (1 + 1e-13)]), "agree")

    def test_heavy_weights_widen_nothing(self):
        """Beside a distance of 1e6 the bound of 1e-9 stays what it was: an error of 1e-8 on the short distance is one."""
        for place in self.PLACES:
            with self.subTest(place):
                right, heavy = [0.0, 0.5, 1e6 + 0.5], (0.5, 1e6)
                self.assertEqual(getattr(self, place)(spec(), right, [0.0, 0.5 + 1e-8, 1e6 + 0.5], weights=heavy), "differs")
                self.assertEqual(getattr(self, place)(spec(), right, [0.0, 0.5 + 1e-10, 1e6 + 0.5], weights=heavy), "agree")

    def test_a_row_of_zeros_has_the_size_of_the_largest_weight(self):
        """All weights here are 0 but one, 4e-9: 5e-10 beside a row of zeros is no rounding of theirs."""
        weights = (4e-9, 0.0)
        for place in self.PLACES:
            with self.subTest(place):
                said, zeros = getattr(self, place), [0.0] * 3
                self.assertEqual(said(spec(mark=None), zeros, [0.0, 0.0, 5e-10], weights=weights), "agree")
                self.assertEqual(said(spec(), zeros, [0.0, 0.0, 5e-10], weights=weights), "differs")
                self.assertEqual(said(spec(), zeros, [0.0, 0.0, 1e-18], weights=weights), "agree")


class ZeroBesideATie(unittest.TestCase):
    """Two ties of 1e-13 and one of 5 that no shortest path takes: the size of a row of zeros is 5, and the zeros passed beside the
    right distances."""
    WS = (1e-13, 1e-13, 5.0)
    PLACES = ("triaged", "large", "packed_judged")

    def places(self):
        """The places of the class above, for one question of this one: the files go with it."""
        p = Places()
        self.addCleanup(p.doCleanups)
        return p

    def packed_judged(self, sp, a, b, weights):
        """A candidate held to a published fuzz pack."""
        root = self.places().tree(sp, {"definition": a}, weights, dirs=("graphs", "values", "manifest"))
        files = {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
        files |= {"rows.tsv": fuzzpack.rows_tsv(fuzzpack.rows(files)), "PACK.json": b'{"name": "p"}',
                  **{f"known/{p.name}": p.read_bytes() for p in (ROOT / "fuzz" / "known").iterdir() if p.is_file()}}
        out = root / "cand" / "g"
        out.mkdir(parents=True)
        (out / f"{ENTRY}.csv").write_text("value\n" + "".join(f"{x!r}\n" for x in b))
        got = fuzzpack.replay(fuzzpack.Files(files), root / "cand")
        return "agree" if got["counts"] == {"match": 1} else "differs"

    def said(self, place, *args):
        *a, weights = args
        return (self.packed_judged if place == "packed_judged" else getattr(self.places(), place))(*a, weights=weights)

    def test_zeros_are_no_distances(self):
        for place in self.PLACES:
            with self.subTest(place):
                for right, wrong in (([0.0, 1e-13, 2e-13], [0.0] * 3), ([0.0, 2e-13, 5.0], [0.0, 0.0, 5.0])):
                    self.assertEqual(self.said(place, spec(), right, wrong, self.WS), "differs", (right, wrong))
                    self.assertEqual(self.said(place, spec(), right, right, self.WS), "agree")

    def test_what_rounding_leaves_beside_a_zero_is_no_number(self):
        for place in self.PLACES:
            with self.subTest(place):
                self.assertEqual(self.said(place, spec(), [0.0, 0.0, 5.0], [0.0, 1e-15, 5.0], (1e-17, 1.0, 5.0)), "agree")
                self.assertEqual(self.said(place, spec(), [0.0] * 3, [0.0, 1e-16, -1e-16], (1.0, 1.0, 1.0)), "agree")

    def test_the_least_number(self):
        self.assertEqual(scaled.least({"scaled": 1}, (0.0, -2e-3, 5)), {1: 2e-3})
        self.assertEqual(scaled.least({"scaled": -1}, (0.5, 4)), {-1: 0.25})
        self.assertEqual(scaled.least({"scaled": [0, 0, 2]}, (0.5, 4)), {2: 0.25})
        self.assertEqual(scaled.least({"scaled": 1}, (1e-30, 1.0)), {1: scaled.ROUNDING})
        for mark, ws in (("eigenvalues", (1.0,)), (1, ()), (None, (1.0,))):
            self.assertEqual(scaled.least({"scaled": mark}, ws), {})
        # nodes and lengths by place are no numbers of a tie, and an entry of a set is found wherever it stands
        self.assertEqual(scaled.zero_apart({"scaled": [0, 1]}, [(0, 2.0)], [(1, 2.0)], {1: 1.0}), "")
        self.assertIn("number 3", scaled.zero_apart({"scaled": [0, 1], "compare": "sets"}, [(1, 2.0), (0, 3.0)], [(0, 3.0), (1, 0.0)], {1: 1.0}))

    def test_no_network_of_the_corpus_has_so_light_a_tie(self):
        """The lanes of the small corpus do not ask: a bound of 1e-9 times the heaviest tie stays far below the lightest there."""
        import csv
        for p in sorted((ROOT / "harness").glob("fixtures*/*/edges.csv")):
            with p.open(newline="") as f:
                ws = [abs(float(r["weight"])) for r in csv.DictReader(f) if r.get("weight") and float(r["weight"])]
            if ws:
                self.assertGreater(min(ws), 1e3 * 1e-9, p)


class Size(unittest.TestCase):
    def size(self, mark, values, weights=(), **params):
        return scaled.size({"scaled": mark, "params": params}, values, weights)

    def test_the_size_of_a_row(self):
        self.assertEqual(self.size(None, [1e-9]), 1.0)
        self.assertEqual(self.size(1, [1e-9, -4e-9, math.nan, math.inf]), 4e-9)
        self.assertEqual(self.size(1, [1e6, 1e-9]), 1.0)                                # never more than 1
        self.assertEqual(self.size([0, 0, 1], [7, 8, 2e-9, 9, 5, 1e-9]), 2e-9)          # nodes are no size
        self.assertEqual(self.size([1, 0, "..."], [2e-9, 7, 8, 9]), 2e-9)
        self.assertEqual(self.size([1, 2], [1e-3, 1e-6]), 1e-6)                         # the smaller of the two sizes
        self.assertEqual(self.size("eigenvalues", [1e-9, 2e-9, 1, 1, 1, 0, 0, 0, 1, 0], count=2), 2e-9)
        self.assertEqual(self.size("eigenvalues", [3e-9, 1, 1], count=2), 3e-9)         # a single node

    def test_a_row_of_zeros_or_without_a_number(self):
        for values in ([0.0, 0.0], [math.nan, math.inf], [], None):
            self.assertEqual(self.size(1, values, (0.0, -2e-9, 1e-9)), 2e-9)
            self.assertAlmostEqual(self.size(-1, values, (4.0, 2.0)), 0.5)
            self.assertEqual(self.size(1, values, (0.0,)), 1.0)
        self.assertEqual(self.size(1, [0.0], lambda: (3e-9,)), 3e-9)

    def test_the_digest_of_a_large_answer(self):
        v = [1e-9 * (1 + i / 5000) for i in range(5000)]
        self.assertAlmostEqual(self.size(1, sized.summarize(v)), max(v), delta=1e-24)
        self.assertEqual(self.size([0, 1], sized.summarize(v), (6e-9,)), 6e-9)          # no places in a digest

    def test_each_side_by_its_own_values(self):
        """One side far too large does not lend its size to the other."""
        got = scaled.settled(spec(), {"definition": [1e-9], "networkx": [1.0]}, ())
        self.assertEqual(got["oracles"]["definition"]["tolerance"]["abs"], 1e-18)
        self.assertEqual(got["oracles"]["networkx"]["tolerance"]["abs"], 1e-9)
        self.assertEqual(got["tolerance"]["abs"], 1e-18)

    def test_what_is_no_mark(self):
        for said in (0, True, 5, 1.0, "lengths", [], [0, 0], ["...", 1], [1, "...", 0], None):
            self.assertIsNotNone(scaled.problem(said), said)
        for said in (1, -1, 2, [0, 0, 1], [1, 0, "..."], "eigenvalues"):
            self.assertIsNone(scaled.problem(said), said)

    def test_no_other_bound_with_an_absolute_part(self):
        self.assertEqual(check_manifest.scaled_problems(spec()), [])
        for more in ({"other_side": {"abs": 1e-9}}, {"oracles": {"definition": {"precision": {"abs": 1e-9}}}}, {"oracles": {"definition": {"rerun": {"abs": 1}}}}):
            self.assertEqual(len(check_manifest.scaled_problems(spec(**more))), 1)
        self.assertEqual(len(check_manifest.scaled_problems(spec(mark=[0, 0]))), 1)


class Marks(unittest.TestCase):
    """scripts/scaled_entries.py on entries of the manifest: as they are, and with a mark forgotten, wrong or not needed."""
    ENTRIES = (ENTRY, "dag_longest_length_weighted", "rws_visits_weighted", "bonacich_weighted")

    @classmethod
    def setUpClass(cls):
        cls.manifest = load_manifest()

        def ran(*args):         # in a process of its own: the definitions read the networks' folder at import
            return subprocess.run([sys.executable, str(ROOT / "scripts" / "scaled_entries.py"), *args], capture_output=True, text=True)
        cls.checked = ran("check", *cls.ENTRIES)
        shown = [x.split(" ", 2) for x in ran("show", *cls.ENTRIES).stdout.splitlines()]
        cls.found, cls.kinds = {e: json.loads(got) for e, _k, got in shown}, {e: k for e, k, _got in shown}

    def said(self, entry, got, row=None, **change):
        sp = {k: v for k, v in {**self.manifest[entry], **change}.items() if v is not None}
        return se.judge(entry, sp, got, row)

    def test_the_manifest_as_it_is(self):
        self.assertEqual(self.checked.returncode, 0, self.checked.stdout + self.checked.stderr)
        self.assertEqual([self.kinds[e] for e in self.ENTRIES], ["scaled", "scaled", "fixed", "mixed"])

    def test_plants(self):
        sp, got = self.manifest[ENTRY], self.found[ENTRY]
        self.assertEqual(sp["scaled"], 1)
        self.assertIn("does not say `scaled`", self.said(ENTRY, got, scaled=None)[0])
        self.assertIn("goes with the power", self.said(ENTRY, got, scaled=-1)[0])
        self.assertIn("the row goes", self.said(ENTRY, got, ["fixed", "why"], scaled=None)[0])
        self.assertIn("no bound of it has an absolute part", self.said(ENTRY, got, tolerance={"rel": 1e-9, "abs": 0}, oracles={"definition": {}})[0])
        fixed = {"u": [0, 0, None]}
        self.assertEqual(self.said(ENTRY, fixed, scaled=None), [])
        self.assertIn("do not go with the weights", self.said(ENTRY, fixed)[0])
        self.assertIn("do not settle", self.said(ENTRY, {"u": "Late"}, scaled=None)[0])
        self.assertIn("harness/scaled.tsv says", self.said(ENTRY, {"u": "Late"}, ["1", "why"], scaled=None)[0])

    def test_a_script_that_never_reads_a_weight(self):
        class Fx:
            weights, directed, name = [1.0], False, "u"
        calls = []

        def cell(fx):
            calls.append(fx)
            return [2.0, 0.0]
        self.assertEqual(se.found(cell, {"applies_to": "any"}, [Fx()]), {"u": [0, None]})
        self.assertEqual(len(calls), 1)
        self.assertEqual(se.found(lambda fx: [sum(fx.weights)], {"applies_to": "any"}, [copy.copy(Fx())]), {"u": [1]})


if __name__ == "__main__":
    unittest.main()
