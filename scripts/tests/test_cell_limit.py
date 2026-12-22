"""harness/oracles/cell_limit.py: the per-cell time limit of the definition oracles on every platform.
The blockmodels, css, inference and signed definition scripts set it with signal.SIGALRM, which
Windows does not have, so they failed there before their first cell (harness/platforms/differences.tsv,
kind fails). Both ways of the limit are run here: the alarm (Linux, macOS) and the timer thread that
Windows takes, forced on this platform. Plants: a cell that runs over its limit must be stopped and
reported; a cell that ends in time must not be."""
import signal
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "harness" / "oracles"))
import cell_limit  # noqa: E402

SCRIPTS = ["blockmodels", "css", "inference", "signed"]


def spin(seconds: float) -> int:
    """Pure Python work (bytecodes, where both ways deliver the exception) for about `seconds`."""
    end, n = time.monotonic() + seconds, 0
    while time.monotonic() < end:
        n += 1
    return n


class Limit(unittest.TestCase):
    ways = [False] + ([True] if hasattr(signal, "SIGALRM") else [])

    def test_plant_a_cell_over_its_limit_is_stopped(self):
        for alarm in self.ways:
            t0 = time.monotonic()
            with self.assertRaises(cell_limit.TimeLimit, msg=f"alarm={alarm}"):
                with cell_limit.limit(1, use_alarm=alarm):
                    spin(30)
            self.assertLess(time.monotonic() - t0, 10, f"alarm={alarm}")

    def test_a_cell_in_time_is_not_stopped(self):
        for alarm in self.ways:
            with cell_limit.limit(5, use_alarm=alarm):
                self.assertGreater(spin(0.05), 0)
            spin(0.1)      # nothing pending fires after the cell

    def test_the_timer_is_gone_after_the_cell(self):
        import threading
        with cell_limit.limit(5, use_alarm=False):
            pass
        self.assertFalse([t for t in threading.enumerate() if t.name == "cell-limit"])

    def test_the_alarm_handler_is_restored(self):
        if not hasattr(signal, "SIGALRM"):
            self.skipTest("no SIGALRM on this platform")
        before = signal.getsignal(signal.SIGALRM)
        with cell_limit.limit(5, use_alarm=True):
            pass
        self.assertEqual(signal.getsignal(signal.SIGALRM), before)
        self.assertEqual(signal.alarm(0), 0)

    def test_no_definition_script_names_sigalrm(self):
        """The portability fault itself: a script calling signal.SIGALRM fails on Windows."""
        for name in SCRIPTS:
            text = (ROOT / "harness" / "oracles" / f"{name}_definition_oracle.py").read_text()
            self.assertNotIn("SIGALRM", text, name)
            self.assertIn("cell_limit.limit(CELL_TIME_LIMIT)", text, name)


if __name__ == "__main__":
    unittest.main()
