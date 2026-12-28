"""A check of a candidate's object never ends the run, whatever the answer: runner/guarded.py, and the row
outcomes of runner/verify.py for answers that break, stall or outgrow a check."""
import contextlib
import functools
import math
import os
import subprocess
import sys
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from runner import guarded, judge as judgemod, objects, schema, verify
from runner.tests.test_objects import _harness, graph_of

PATH = objects.Graph(6, False, [(i, i + 1, 1.0) for i in range(5)])
ONE_EMPTY_LINE = [-math.inf, 1.0, 0.0]


# Planted checks and functions stand in the module, not in a test: where no process can be forked, the process of a
# check gets them by name (guarded.py).

def spins(*_):
    while True:
        pass


def cannot(g, params, lines):
    raise objects.NotDecided("90 edge sets")


def breaks(fault, *_):
    raise fault


def one_more(x):
    return x + 1


def one():
    return 1


def holds(mb):
    kept = b"x" * (mb << 20)        # written to, so that it is resident
    time.sleep(20)
    return len(kept)


def ignores_the_limit():
    """A check of a system that sets no limit on address space, as macOS."""
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (resource.RLIM_INFINITY,) * 2)


def writes(n):
    """To standard output by every way: Python's, the descriptor's and that of a program it starts."""
    print("x" * n, flush=True)
    os.write(1, b"x" * n)
    subprocess.run([sys.executable, "-c", f"print('x' * {n})"], check=True)
    return n


def reads():
    return sys.stdin.read(), os.read(0, 10)


def leaves_a_mark():
    leaves_a_mark.calls = getattr(leaves_a_mark, "calls", 0) + 1
    return os.getpid(), leaves_a_mark.calls


def _plant(fn):
    objects.CHECKS["planted"] = fn


def _short_search():
    objects.GN_WORK = 1000


@contextlib.contextmanager
def limits(**kw):
    """The limits of every check in here, and `first`, what its process does before it."""
    with mock.patch.dict(guarded.call.__kwdefaults__, kw):
        yield


@contextlib.contextmanager
def planted(fn, **kw):
    """The object check `planted`, here and in the process of a check."""
    with mock.patch.dict(objects.CHECKS, {"planted": fn}), limits(first=(functools.partial(_plant, fn),), **kw):
        yield


def settle(check, answer, ref, graph=PATH, params=None, decl=None):
    """The row of one answer, as verify.settle_rows leaves it."""
    b = verify.Built()
    b.object_graphs["g"] = graph
    b.meta["r"] = {"fixture": "g", "entry": "e", "oracle": "o", "decl": decl, "special": None, "waiver": None,
                   "has_golden": True, "pin_id": "r", "other_side": None, "object": {"check": check},
                   "params": params or {}, "mode": "values"}
    answer = [float(x) for x in answer]
    rec = {"key": "r", "status": "ok", "detail": "",
           "value": {"len": len(answer), "blob": "a", "digest": schema.values_digest(answer)}}
    j = SimpleNamespace(id="r", subject="r", ref={"value": [float(x) for x in ref]}, tol={"abs": 0.0, "rel": 0.0})
    row = judgemod.Row("r", "value", "mismatch.value")
    verify.settle_rows([row], SimpleNamespace(judgements=[j]), {"r": rec}, {"a": answer}.get, b)
    return row


class Rows(unittest.TestCase):
    def test_coordinates_beyond_the_range_of_a_square(self):
        row = settle("classical_scaling", [-math.inf, 6.0] + [2.0, 1e200, 1e200, 2.0, 1e200, -1e200] * 3, [0.0] * 4,
                     params={"k": 2})
        self.assertEqual(row.klass, "FAIL")

    def test_an_empty_line(self):
        for check in ("closed_tour", "five_closed_tours", "fluid_group_count", "two_matchings_valid", "maximum_flow",
                      "christofides_tour_valid", "junction_tree_valid", "planar_embedding_valid", "tour_walks_valid"):
            for answer in (ONE_EMPTY_LINE, [-math.inf, 6.0] + [0.0] * 6, [-math.inf, 2.0, 1.0, 1.0, 0.0]):
                row = settle(check, answer, [1.0])
                self.assertEqual(row.klass, "FAIL", check)
                self.assertNotIn("fails on this answer", row.detail, check)       # read, not stumbled over
        self.assertEqual(settle("tree_decomposition_valid", [-math.inf, 2.0, 1.0, 1.0, 0.0], [1.0, 1.0]).klass, "FAIL")

    def test_a_size_that_the_answer_states_is_not_allocated(self):
        params = {"cases": [[1, 1]], "family": "undirected"}
        for n in (1e18, 1e200, 1e9, -1.0, 0.5):
            t = time.monotonic()
            row = settle("degree_realization_valid", [-math.inf, 1.0, 2.0, n, 0.0], [-math.inf, 1.0, 2.0, 1.0, 1.0],
                         params=params)
            self.assertEqual(row.klass, "FAIL", n)
            self.assertLess(time.monotonic() - t, 60)

    def test_an_answer_too_large(self):
        row = settle("maximal_matching", [0.0] * 1_000_000, [1.0, 1.0])
        self.assertEqual((row.klass, str(row.outcome)), ("FAIL", "mismatch.shape"))
        self.assertIn("refused: ", row.detail)

    def test_one_arc_over_and_over_is_read_in_time_in_step_with_its_length(self):
        ring = objects.Graph(500, True, [(i, (i + k) % 500, 1.0) for i in range(500) for k in range(1, 21)])
        t = time.process_time()
        try:
            objects.evaluate({"check": "fas_eades_bound"}, ring, {}, [-math.inf, 90_000.0] + [2.0, 0.0, 1.0] * 90_000)
        except objects.ObjectError:
            pass
        self.assertLess(time.process_time() - t, 5)


class Undecided(unittest.TestCase):
    """The runner's own limit is no verdict on the answer."""

    def settle(self, **kw):
        with planted(cannot):
            return settle("planted", [1.0], [1.0], **kw)

    def test_is_an_outcome_of_its_own(self):
        row = self.settle()
        self.assertEqual((str(row.outcome), row.info["class"], row.klass), ("undecided", verify.UNDECIDED, "pass"))
        self.assertIn("90 edge sets", row.detail)
        self.assertIn(verify.UNDECIDED, verify.NOT_VALUE_CHECKED)
        self.assertNotIn(verify.UNDECIDED, verify.AGREED)
        self.assertEqual(verify.row_group(verify.UNDECIDED, {}), ("undecided", "undecided"))

    def test_a_declared_undefined_cell_stays_undefined(self):
        row = self.settle(decl="undefined")
        self.assertEqual((str(row.outcome), row.info["class"]), ("undefined", "undefined"))

    def test_a_search_cut_short_is_not_an_error_of_the_answer(self):
        """state_migration: so many edges tie that not every choice can be followed, and an answer was called wrong
        where the search stopped."""
        g = graph_of(_harness().load_fixture("real_small_state_migration"))
        with mock.patch.object(objects, "GN_WORK", 1000), limits(first=(_short_search,)):
            row = settle("girvan_newman", [0.0] * (g.n - 1) + [1.0], [1.0], graph=g, params={"k": 2})
        self.assertEqual(str(row.outcome), "undecided", row.detail)

    def test_the_summary_counts_both(self):
        groups = {g: {} for g in verify.GROUPS}
        groups["agreed"]["match"], groups["valid_only"]["valid_only"], groups["undecided"]["undecided"] = 5, 3, 2
        line = verify.verdict_line("run", True, groups)
        for words in ("5 rows agreed", "3 valid only", "2 undecided"):
            self.assertIn(words, line)


class CheckFailed(unittest.TestCase):
    """A fault of the runner's own check is the runner's: the run fails, and nothing counts against the candidate."""

    def settle(self, fault, **kw):
        with planted(functools.partial(breaks, fault)):
            return settle("planted", [1.0], [1.0], **kw)

    def test_is_an_outcome_of_its_own_that_no_run_survives(self):
        for fault in (ZeroDivisionError("planted"), RecursionError("planted"), KeyError("planted")):
            row = self.settle(fault)
            self.assertEqual((str(row.outcome), row.info["class"], row.klass), ("check_failed", verify.CHECK_FAILED, "INFRA"))
            self.assertIn(type(fault).__name__, row.detail)
        self.assertEqual(str(self.settle(KeyError("planted"), decl="undefined").outcome), "check_failed")
        self.assertFalse(judgemod.Verdict([row], 1, 1).passed)

    def test_the_run_is_red_as_the_runner_s_error(self):
        row = self.settle(ZeroDivisionError("planted"))
        other = judgemod.Row("s", "value", "mismatch.value", info={"class": "mismatch.value"})
        b = SimpleNamespace(meta={"r": {"fixture": "g", "entry": "e"}, "s": {"fixture": "g", "entry": "f"}})
        for rows, words, code in (([row], ["broke on 1 rows", "nothing of the candidate"], verify.EXIT_INFRA),
                                  ([row, other], ["1 rows failed", "broke on 1 rows"], verify.EXIT_INFRA),
                                  ([other], ["1 rows failed"], verify.EXIT_FAIL)):
            verdict = judgemod.Verdict(rows, len(rows), len(rows))
            groups = verify.verdict_groups(verdict, b)
            line = verify.verdict_line("run", verdict.passed, groups)
            for w in words:
                self.assertIn(w, line)
            self.assertEqual("broke" in line, row in rows)
            self.assertEqual(verify.exit_code(False, verdict.passed, groups), code)
        self.assertEqual(verify.cell_states(judgemod.Verdict([row, other], 2, 2), b),
                         {("g", "e"): "check_failed", ("g", "f"): "failed"})

    @unittest.skipUnless(hasattr(os, "fork"), "the worker's own test is Apart.test_no_worker_no_check")
    def test_a_process_that_cannot_be_started(self):
        for name in ("fork", "pipe"):
            with mock.patch.object(os, name, side_effect=BlockingIOError(11, "no processes left")):
                row = settle("mis_check", [0.0, 2.0, 4.0], [1.0, 1.0, 1.0])
            self.assertEqual(str(row.outcome), "check_failed", name)
            self.assertIn("no processes left", row.detail)

    def test_the_screen_names_it_apart_from_the_wrong_rows(self):
        from runner import readings
        item = {"id": "r", "fixture": "g", "entry": "e", "oracle": "o", "canary": False, "klass": "INFRA",
                "outcome": "check_failed", "class": "check_failed", "detail": "", "decl": None}
        with mock.patch.object(readings, "explain", return_value=({}, {})):
            lines, _declare = readings.screen([item], None, None)
        self.assertIn("0 with wrong rows", lines[0])
        self.assertTrue(any(x.startswith("CHECK FAILED: 1 row of e") for x in lines), lines)


class Limits(unittest.TestCase):
    def test_what_a_call_gives(self):
        self.assertEqual(guarded.call(one_more, 2), (guarded.OK, 3))
        self.assertEqual(guarded.call(breaks, KeyError("a"), known=(KeyError,)), ("KeyError", "'a'"))
        how, why = guarded.call(breaks, ZeroDivisionError("b"), known=(KeyError,))
        self.assertEqual((how, why), (guarded.FAILED, "ZeroDivisionError: b"))

    def test_time_and_memory_have_an_end(self):
        how, why = guarded.call(spins, cpu=1)
        self.assertEqual((how, why), (guarded.STOPPED, "more than 1 s of processor time"))
        self.assertEqual(guarded.call(time.sleep, 60, wall=1), (guarded.STOPPED, "more than 1 s"))
        t = time.monotonic()
        self.assertEqual(guarded.call(holds, 1024, extra=1 << 28), (guarded.STOPPED, "more memory than a check is given"))
        self.assertLess(time.monotonic() - t, 15)
        self.assertEqual(guarded.call(one), (guarded.OK, 1))                 # the caller is under no limit
        self.assertEqual(guarded.call(len, b"x" * (8 << 20)), (guarded.OK, 8 << 20))

    def test_a_check_that_dies_is_a_fault(self):
        self.assertEqual(guarded.call(os._exit, 7), (guarded.FAILED, f"the check ended with status {7 << 8 if guarded.FORK else 7}"))

    def test_a_check_at_its_limit_is_undecided_and_no_pass(self):
        with planted(spins, cpu=1):
            row = settle("planted", [1.0], [1.0])
        self.assertEqual((str(row.outcome), row.info["class"]), ("undecided", verify.UNDECIDED))
        self.assertIn("stopped at its limit on this answer (planted): more than 1 s of processor time", row.detail)
        self.assertNotIn(verify.UNDECIDED, verify.AGREED)


@unittest.skipUnless(hasattr(os, "fork"), "as the worker does it here")
class WatchedMemory(unittest.TestCase):
    """macOS forks and limits no address space: the run reads what the check holds."""

    def test_the_run_ends_a_check_that_holds_too_much(self):
        first = (ignores_the_limit,) if guarded.portable.OS == "linux" else ()
        with mock.patch.object(guarded, "WATCH", True):
            self.assertEqual(guarded.call(holds, 1024, extra=1 << 28, first=first), (guarded.STOPPED, "more memory than a check is given"))
            self.assertEqual(guarded.call(one, extra=1 << 28, first=first), (guarded.OK, 1))
            self.assertEqual(guarded.call(time.sleep, 60, wall=1, first=first), (guarded.STOPPED, "more than 1 s"))


class Apart(Limits):
    """The same where no process can be forked (Windows), and what the worker is besides."""

    def setUp(self):
        patch = mock.patch.object(guarded, "FORK", False)
        patch.start()
        self.addCleanup(patch.stop)
        guarded._end_worker()
        self.addCleanup(guarded._end_worker)

    def test_one_worker_serves_the_checks_until_one_is_stopped(self):
        pid, n = guarded.call(leaves_a_mark)[1]
        self.assertNotEqual(pid, os.getpid())
        self.assertEqual((guarded.call(leaves_a_mark), n), ((guarded.OK, (pid, 2)), 1))
        self.assertEqual(guarded.call(spins, cpu=1)[0], guarded.STOPPED)
        self.assertIsNone(guarded._worker)
        self.assertEqual(guarded.call(leaves_a_mark)[1][1], 1)               # another one
        with planted(cannot):
            self.assertEqual(str(settle("planted", [1.0], [1.0]).outcome), "undecided")
        self.assertEqual(str(settle("planted", [1.0], [1.0]).outcome), "mismatch.shape")   # none of it is left

    def test_what_a_check_prints_is_no_answer(self):
        pid = guarded.call(os.getpid)[1]
        for n in (1, 100, 5_000):
            self.assertEqual(guarded.call(writes, n), (guarded.OK, n))
        self.assertEqual(guarded.call(reads), (guarded.OK, ("", b"")))            # nor does it read the next check
        self.assertEqual(guarded.call(os.getpid), (guarded.OK, pid))

    def test_a_stream_with_anything_else_in_it_is_no_answer(self):
        import io
        import pickle
        good = io.BytesIO()
        guarded._send(good, pickle.dumps((guarded.OK, 1)))
        self.assertEqual(pickle.loads(guarded._receive(io.BytesIO(good.getvalue()))), (guarded.OK, 1))
        for bad in (b"x" + good.getvalue(), b"planted\n" + good.getvalue(), good.getvalue()[:-1], b""):
            with self.assertRaises(EOFError):
                guarded._receive(io.BytesIO(bad))

    def test_no_worker_no_check(self):
        """Without a process that can be held to its limits, no check runs, and the row names it."""
        here = []
        for name, fault in (("Popen", mock.patch.object(guarded.subprocess, "Popen", side_effect=OSError("no processes left"))),
                            ("limit", mock.patch.object(guarded._Worker, "ask", return_value=(guarded.FAILED, "no limit can be set")))):
            with fault, mock.patch.object(guarded, "_tried", side_effect=lambda *a: here.append(a)):
                row = settle("mis_check", [0.0, 2.0, 4.0], [1.0, 1.0, 1.0])
            self.assertEqual((str(row.outcome), row.info["class"]), ("check_failed", verify.CHECK_FAILED), name)
            self.assertIn("(mis_check)", row.detail)
            self.assertIn("no process for the check: no", row.detail)
        self.assertEqual(guarded.call(lambda: 1)[0], guarded.FAILED)             # what cannot be handed over is not run here instead
        self.assertEqual(here, [])

    def test_the_worker_ends_with_the_run(self):
        code = "import os\nfrom runner import guarded\nguarded.FORK = False\nprint(guarded.call(os.getpid)[1])\n"
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        p = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, timeout=120)
        self.assertEqual((p.returncode, p.stderr), (0, ""))
        if os.name != "nt":                 # there os.kill ends a process, whatever the signal
            with self.assertRaises(ProcessLookupError):
                os.kill(int(p.stdout), 0)


if __name__ == "__main__":
    unittest.main()
