"""ledgers/ records why something was changed and decides nothing: no judge reads it.

Two proofs. The jobs that judge (runner.yml, replay.yml, agreement.yml, corroboration.yml) record every file their
programs open and fail on one that does not start them (scripts/opened.py); no ledger starts them, so a judge that read
one would turn its job red. And here a run of the runner is repeated with every ledger replaced by nonsense: it opens
none of them and gives the same verdicts. The lock (scripts/pins.py check --lock) compares harness/ alone, so what stands
in ledgers/ may change after the pack is cut."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import judging  # noqa: E402
import loosening  # noqa: E402
import opened  # noqa: E402
import printed_calls  # noqa: E402
import unsaid  # noqa: E402

JUDGES = ("runner.yml", "replay.yml", "agreement.yml", "corroboration.yml")
LEDGERS = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "ledgers").iterdir())


class Ledgers(unittest.TestCase):
    def test_the_folder_holds_the_four(self):
        self.assertEqual(LEDGERS, sorted((judging.RECORD, loosening.LEDGER, printed_calls.LEDGER.relative_to(ROOT).as_posix(), unsaid.LEDGER)))

    def test_a_judge_that_read_one_would_fail_its_job(self):
        for w in JUDGES:
            text = (ROOT / ".github/workflows" / w).read_text()
            with self.subTest(w):
                self.assertIn(f"scripts/opened.py check {w}", text)
                self.assertEqual(opened.unstarted(set(LEDGERS), opened.push_paths(text)), LEDGERS)

    def run_of(self, root: Path, out: Path):
        """({row: (outcome, class)}, the files of the repository that were opened) of the example candidate on two networks."""
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "OPENED": str(out / "opened"), "GITHUB_WORKSPACE": str(root),
               "PYTHONPATH": str(ROOT / "scripts" / "trace_opens")}
        r = subprocess.run([sys.executable, "-m", "runner", "verify", "--candidate", "examples/candidate-networkx", "--refs", "harness",
                            "--fixtures", "karate,multi_loops_dir", "--jobs", "1", "--relabel-seed", "1", "--out", str(out / "run")],
                           cwd=root, env=env, capture_output=True, text=True)
        rows = {x["id"]: (x["outcome"], x["class"]) for x in map(json.loads, (out / "run" / "rows.jsonl").read_text().splitlines())}
        read = {ln for f in (out / "opened").glob("*.txt") for ln in f.read_text().splitlines()}
        self.assertGreater(len(rows), 50, r.stdout + r.stderr)
        self.assertTrue(any(f.startswith("harness/manifest/") for f in read), "the trace did not run")
        return rows, read

    def test_nonsense_in_every_ledger_moves_no_verdict(self):
        with tempfile.TemporaryDirectory() as d:
            d, tree = Path(d), Path(d) / "tree"
            tree.mkdir()
            for p in ROOT.iterdir():
                if p.name not in ("ledgers", ".git"):
                    (tree / p.name).symlink_to(p)
            (tree / "ledgers").mkdir()
            for f in LEDGERS:
                (tree / f).write_text("nonsense\n")
            (d / "a").mkdir()
            (d / "b").mkdir()
            was, read = self.run_of(ROOT, d / "a")
            now, _ = self.run_of(tree, d / "b")
            self.assertEqual([f for f in read if f.startswith("ledgers/")], [])
            self.assertEqual(now, was)


if __name__ == "__main__":
    unittest.main()
