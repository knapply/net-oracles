"""The runner selftest's plant count has one source: runner/selftest.py PLANTS. The workflows read it
with `python -m runner selftest --count` and never write the number themselves (runner.yml and
platforms.yml each wrote theirs, the two drifted to 77 and 84, and main failed), and a full selftest
fails when the plants it runs are not exactly PLANTS. Each rule has a plant."""
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
from runner import selftest  # noqa: E402

# a count written into a workflow: "plants 84, flagged 84", in any spacing
HARD_CODED = re.compile(r"plants\s+\d+\s*,\s*flagged\s+\d+")
FROM_LIST = re.compile(r"\$\(python3? -m runner selftest --count\b")


def workflows() -> list[Path]:
    return sorted((ROOT / ".github" / "workflows").glob("*.yml")) + sorted((ROOT / ".github" / "workflows").glob("*.sh"))


def count_problems(text: str) -> list[str]:
    """Lines that write a plant count, and a selftest whose count is checked without reading it from
    the list."""
    bad = [f"line {n}: {line.strip()}" for n, line in enumerate(text.splitlines(), 1) if HARD_CODED.search(line)]
    if re.search(r"-m runner selftest(?! --count)", text) and "plants $" in text and not FROM_LIST.search(text):
        bad.append("checks the selftest's plants without `python -m runner selftest --count`")
    return bad


class OneSource(unittest.TestCase):
    def test_no_workflow_writes_the_count(self):
        bad = {p.name: count_problems(p.read_text(encoding="utf-8")) for p in workflows()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_the_selftest_workflows_read_the_count(self):
        for name in ("runner.yml", "platforms.yml"):
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertRegex(text, FROM_LIST, name)
            self.assertIn('grep -qx "plants $n, flagged $n', text, name)

    def test_count_prints_the_list_length(self):
        out = subprocess.run([sys.executable, "-m", "runner", "selftest", "--count"], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
        self.assertEqual(out.strip(), str(len(selftest.PLANTS)))

    def test_plants_are_unique(self):
        self.assertEqual(len(selftest.PLANTS), len(set(selftest.PLANTS)))

    def test_plant_a_hard_coded_count(self):
        for line in ("grep -qx 'plants 84, flagged 84  ([0-9]* s)' selftest.txt",
                     "grep -q 'plants 77,flagged 77' x"):
            self.assertTrue(count_problems(line), line)

    def test_plant_a_count_not_read_from_the_list(self):
        text = "python -m runner selftest | tee s.txt\nn=84\ngrep -qx \"plants $n, flagged $n\" s.txt\n"
        self.assertTrue(count_problems(text))

    def test_plant_a_lost_an_unlisted_and_a_repeated_plant(self):
        ids = list(selftest.PLANTS)
        self.assertEqual(selftest.id_mismatch(ids), [])
        self.assertEqual(selftest.id_mismatch(ids[1:]), [f"not run: {ids[0]}"])
        self.assertEqual(selftest.id_mismatch(ids + ["PX"]), ["not in the list: PX"])
        self.assertEqual(selftest.id_mismatch(ids + [ids[3]]), [f"run more than once: {ids[3]}"])


if __name__ == "__main__":
    unittest.main()
