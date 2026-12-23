"""The list of scripts/mutation_campaign.py: every mutation applies to the runner as it is, names
plants the selftest runs, and the alarms a review found unguarded are on it."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("mutation_campaign", ROOT / "scripts" / "mutation_campaign.py")
mc = importlib.util.module_from_spec(spec)
sys.modules["mutation_campaign"] = mc
spec.loader.exec_module(mc)


def test_every_mutation_applies():
    assert mc.apply_problems() == []


def test_every_named_plant_is_run():
    assert mc.plant_problems() == []


def test_a_rewritten_check_is_reported(tmp_path):
    (tmp_path / "runner").mkdir()
    for name in {m[1] for m in mc.MUTATIONS}:
        text = (ROOT / "runner" / name).read_text()
        if name == "judge.py":
            text = text.replace("    if math.isinf(a) or math.isinf(b):\n        return False\n", "")
        (tmp_path / "runner" / name).write_text(text)
    bad = mc.apply_problems(tmp_path)
    assert len(bad) == 1 and bad[0].startswith("inf-finite: its check occurs 0 times")


def test_the_alarms_once_unguarded_are_listed():
    ids = set(mc.by_id())
    assert {"inf-finite", "undefined-length", "nothing-judged", "sum", "extremes", "order-statistics", "sample",
            "counts", "nonfinite-positions", "connected", "node-optimal", "merge-optimal", "dominant",
            "finite-labels", "opaque-input", "renamed-answer", "group-sizes", "no-variation"} <= ids
    assert len(mc.MUTATIONS) >= 58


def test_killed_survived_and_broken_are_told_apart(tmp_path, monkeypatch):
    m = mc.by_id()["inf-finite"]
    for seen, state in (({"JIF": "MISSED", "JFI": "flagged"}, "KILLED"), ({"JIF": "flagged", "JFI": "flagged"}, "SURVIVED"),
                        ({"JIF": "flagged"}, "BROKEN")):
        monkeypatch.setattr(mc, "run_selftest", lambda cwd, plants, timeout, seen=seen: (seen, "tail"))
        assert mc.run_mutant(m, tmp_path, 5)[1] == state
