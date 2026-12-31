"""What a visitor sees of a library of their own: `verdict.py report` prints its figures, or why there is no ratio, and the page
carries it. The lines printed in runner/JUDGE_YOUR_LIBRARY.md are those made here.

    python3 -m unittest discover -s bench/tests -v
"""
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
BENCH = os.path.dirname(HERE)
ROOT = os.path.dirname(BENCH)
sys.path.insert(0, BENCH)
sys.path.insert(0, HERE)
import published  # noqa: E402
import verdict as V  # noqa: E402
from test_equal_work import MEAS  # noqa: E402
from test_fairness import cell  # noqa: E402
from test_kept import asked  # noqa: E402

MEMORY = {"primed": True, "kernel_seen": True, "preload_mb": 41.0, "base_mb": 41.0, "peak_mb": 45.2, "above_preload_mb": 4.2, "call_mb": 3.0}
DEPTHS = {"depths": {"reached": 4, "sum": 6, "id_sum": 14, "at_sources": [0], "rtol": 0}}


def timed(who, ms, role="tool", entry="bfs", step=0.01, **kw):
    """A cell of seven rounds about `ms` milliseconds, in requests of 50 ms."""
    xs = [ms / 1000 * (1 + step * k) for k in (0, 1, -1, 2, -2, 1, 0)]
    reps = round(60 / ms)
    c = cell(who, role=role, entry=entry, graph="kron10", mode="one", job="adhoc", reps=reps, memory=dict(MEMORY), reference=json.loads(json.dumps(DEPTHS)), **kw)
    c.update(samples=xs, outer=[x + 0.0002 / reps for x in xs], cpu=xs, load={"before_cores": 0.04}, single=ms / 1000, unseen=asked(1.2 * ms / 1000))
    return c


def run():
    busy = timed("mylib", 7, "candidate", foreign=0.004)
    busy["graph"] = busy["graph"] | {"name": "urand10"}
    beside = timed("networkx", 4)
    beside["graph"] = busy["graph"]
    slow = timed("mylib", 3, "candidate", entry="components")
    slow.update(status="over-budget", samples=[], outer=[], cpu=[], foreign=[], memory={}, note="60 s per call")
    return [timed("networkx", 1.5, step=-0.004), timed("networkx~aa", 1.5, "control", step=0.01), timed("mylib", 2.4, "candidate"), beside, busy, slow]


class Candidate(unittest.TestCase):
    def report(self, cells):
        with tempfile.TemporaryDirectory() as d:
            path = lambda n: os.path.join(d, n)                                             # noqa: E731
            with open(path("cells.jsonl"), "w") as f:
                f.write("".join(json.dumps(c) + "\n" for c in cells))
            got = subprocess.run([sys.executable, os.path.join(BENCH, "verdict.py"), "report", path("cells.jsonl"), "--page", path("p.md"), "--csv", path("r.csv")],
                                 capture_output=True, text=True, check=True).stdout.splitlines()
            with open(path("p.md")) as f, open(path("r.csv")) as g:
                return got, f.read(), list(csv.DictReader(g))

    def test_the_report_gives_the_figures_or_the_reason_as_the_guide_prints_them(self):
        got, _page, _rows = self.report(run())
        mine = [x for x in got if x.startswith("CANDIDATE")]
        self.assertEqual(len(mine), 3, got)
        for line, words in zip(mine, ("ratio to networkx 1.6 [", "no ratio: over-budget (60 s per call)", "no ratio: busy-machine (")):
            self.assertIn(words, line)
        with open(os.path.join(ROOT, "runner", "JUDGE_YOUR_LIBRARY.md")) as f:
            guide = f.read()
        printed = [" ".join(x.split()) for x in guide.split("\nCANDIDATE ")[1:]]
        block = " ".join(guide.split("```text\nJOB adhoc one", 1)[-1].split("```", 1)[0].split())
        self.assertEqual(len(printed), 3, "the guide prints the three lines")
        for line in mine:
            self.assertIn(line, block)
        self.assertIn(" ".join(next(x for x in got if x.startswith("JOB")).split()[3:]), block)

    def test_the_page_and_the_table_carry_the_candidate(self):
        _got, page, rows = self.report(run())
        self.assertIn("# Timings with a candidate: mylib", page)
        self.assertNotIn("# Hosted comparisons", page)
        self.assertEqual(len([x for x in page.splitlines() if x.startswith("|") and "| mylib 1 |" in x]), 3)
        self.assertIn("mylib", {r["subject"] for r in rows})
        ref = next(r for r in rows if r["subject"] == "networkx" and r["graph"] == "kron10")
        self.assertEqual(ref["joint_verdict"], "reference")     # the candidate is what it is compared with

    def test_without_a_candidate_the_page_is_the_published_one(self):
        cells = [c for c in run() if c["subject"]["role"] != "candidate"]
        got, page, _rows = self.report(cells)
        self.assertIn("# Hosted comparisons", page)
        self.assertNotIn("candidate", page)
        self.assertFalse([x for x in got if x.startswith("CANDIDATE")])
        self.assertFalse([r for r in published.tools_only(run()) if r["subject"]["role"] == "candidate"])

    def test_every_reason_has_words(self):
        for mode, threads in (("one", 1), ("all", 1)):
            aa, rows, _band = V.analyse({}, [timed("mylib", 2.4, "candidate") | {"mode": mode, "threads": threads}], MEAS)
            self.assertRegex(V.candidate_lines([timed("mylib", 2.4, "candidate") | {"mode": mode}], rows)[0], "no tool that did the same work|it used one core")


if __name__ == "__main__":
    unittest.main()
