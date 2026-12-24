"""fuzz.md, "What random graphs never reach": every oracle script the lane leaves out has its line."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(ROOT / "fuzz"), str(ROOT / "scripts"), str(ROOT / "harness")]
import oracle_jobs  # noqa: E402
import run  # noqa: E402


def listed(text: str) -> list[str]:
    part = text.split("{#not-in-the-lane}", 1)[1].split("\n## ", 1)[0]
    return re.findall(r"^- \*\*[^*]+\*\*, `([^`]+)`: .+; cost .+\.$", part, re.M)


def left_out() -> list[str]:
    return sorted(s.name for scripts in oracle_jobs.groups().values() for s in scripts if not run.selected(s))


class Listed(unittest.TestCase):
    def test_every_script_left_out_has_its_line(self):
        self.assertEqual(sorted(listed((ROOT / "fuzz.md").read_text(encoding="utf-8"))), left_out())

    def test_a_missing_line_is_seen(self):
        text = (ROOT / "fuzz.md").read_text(encoding="utf-8")
        cut = re.sub(r"^- .*`jgrapht_oracle.py`.*\n", "", text, flags=re.M)
        self.assertNotEqual(sorted(listed(cut)), left_out())


if __name__ == "__main__":
    unittest.main()
