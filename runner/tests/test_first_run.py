"""What an author sees who follows runner/JUDGE_YOUR_LIBRARY.md for the first time (runner/tests/first_run_world.py): each
test is a run of a small candidate, right or with one slip, and what the run says of it."""
import contextlib
import io
import os
import tomllib
import unittest
from unittest import mock

from runner import randomized, readings, references as refs, verify
from runner.judge import Row
from runner.schema import Outcome
from runner.tests.first_run_world import ADAPTER, REFS, run, write


class Plants(unittest.TestCase):
    """A plant without a row of its kind is not planted and fails nothing; one that a row could carry must be planted."""

    def test_a_selection_without_a_row_of_the_kind_passes_and_says_so(self):
        code, lines, s, _o = run(write('[verify]\nmatching_max = {fn = "matching"}\n[randomized]\nlabel_prop_seeds = {fn = "x"}\n'),
                                 "--fixtures", "kite,pair")
        self.assertEqual((code, s["exit"], s["passed"], s["says"]), (0, 0, True, "passes"), lines[-3:])
        self.assertEqual((s["canaries"], s["canaries_expected"]), (4, 4))        # a report of another load, and a value dropped
        self.assertTrue(any("not planted (no row of their kind agreed in this run" in x and "P1," in x for x in lines), lines)
        self.assertTrue(lines[-1].startswith("verify passes with "), lines[-1])
        self.assertTrue(any(x.startswith("not judged by this command: label_prop_seeds") and "runner randomized" in x for x in lines))

    def test_a_plant_a_passed_row_could_carry_must_be_planted(self):
        cand = write('[verify]\ndegree_all = {fn = "degree"}\n')
        pick = verify._pick_canary
        with mock.patch.object(verify, "_pick_canary", lambda pid, *a, **k: (None, None, None) if pid == "P1" else pick(pid, *a, **k)):
            code, lines, s, _o = run(cand, "--fixtures", "karate")
        self.assertEqual((code, s["exit"], s["passed"]), (1, 1, False))
        self.assertTrue(lines[-1].startswith("verify fails: 1 problem beside the rows, the first: planted wrong answers: P1 "
                                             "planted nowhere"), lines[-1])
        self.assertEqual(run(cand, "--fixtures", "karate")[0], 0)

    def test_the_line_the_code_and_the_summary_agree_on_a_failure(self):
        code, lines, s, _o = run(write('[verify]\ndegree_all = {fn = "degree", loops_once = true}\n'), "--fixtures", "multi_loops_und,karate")
        self.assertEqual((code, s["exit"], s["passed"], s["says"]), (1, 1, False, "fails"))
        self.assertRegex(lines[-1], r"^verify fails: \d+ rows failed")
        self.assertRegex(s["why"][0], r"^\d+ rows failed$")


class ExitCodes(unittest.TestCase):
    """0 is a pass and nothing else is; what is wrong with the candidate's own files is exit 2 with the name of the file."""
    DEGREE = '[verify]\ndegree_all = {fn = "degree"}\n'

    def test_a_run_that_does_not_pass_is_not_0(self):
        d = write('[verify]\npagerank = {fn = "pagerank", times = "n"}\n',
                  '[[documented]]\nfixture = "karate"\nmeasure = "pagerank"\noracle = "definition"\nreason = "x"\n')
        with open(d + "/expect/documented.toml") as f:
            one = f.read()
        oracles = refs.load_manifest(REFS, {"pagerank"})[0][2]["oracles"]
        with open(d + "/expect/documented.toml", "w") as f:
            f.write("".join(one.replace('"definition"', f'"{o}"') for o in oracles))
        code, lines, s, _o = run(d, "--fixtures", "karate")
        self.assertEqual((code, s["exit"], s["passed"], s["says"]), (3, 3, False, "does not pass"), lines[-3:])
        self.assertTrue(any(x.startswith("verify does not pass: no row failed, and ") for x in lines), lines[-3:])

    def test_an_adapter_that_does_not_start_is_exit_2(self):
        for adapter in ("import a_module_that_is_not_there\n", "def (\n", None):
            code, lines, s, _o = run(write(self.DEGREE, adapter=adapter), "--fixtures", "karate")
            self.assertEqual((code, s["exit"], s["passed"]), (2, 2, False), lines[-1])
            self.assertIn("verify fails: the candidate could not be started, which is a matter of its own files", lines[-1])

    def test_a_file_that_cannot_be_read_is_named_and_is_no_error_of_the_runner(self):
        for name, text, said in (("candidate.toml", "name = ", "candidate.toml"), ("entries.toml", "[verify\n", "entries.toml"),
                                 ("entries.toml", "verify = 3\n", "table of measure"), ("expect/documented.toml", "[[documented]]\n", "no 'reason'"),
                                 ("expect/declined.toml", "declined = 1\n", "declined.toml"), ("expect/budget.toml", "[verify]\na = 'x'\n", "budget.toml"),
                                 ("expect/reasons.toml", "[[reason]]\n", "no 'fixtures'"), ("expect/pins.tsv", "a\tb\tvalues\tx\n", "pins.tsv")):
            with self.subTest(name + text):
                d = write(self.DEGREE, documented="")
                with open(f"{d}/{name}", "w") as f:
                    f.write(text)
                code, lines, _s, _o = run(d, "--fixtures", "karate")
                self.assertEqual(code, 2)
                self.assertTrue(lines[-1].startswith("INFRA verify: ") and said in lines[-1], lines[-1])

    def test_a_reading_that_cannot_be_tested_is_the_files_fault_and_no_check_of_the_runner_breaks(self):
        d = write('[verify]\npagerank = {fn = "pagerank", times = "n"}\n', '[[documented]]\nfixture = "karate"\nmeasure = "pagerank"\n'
                  'oracle = "definition"\nreason = "x"\nreading = [{scale = "nodes"}]\n')
        code, lines, s, _o = run(d, "--fixtures", "karate")
        self.assertEqual(code, 1)
        self.assertFalse([x for x in lines if "CHECK FAILED" in x])
        self.assertTrue(any(x.startswith("FAIL expect/documented.toml: karate/pagerank/definition: reading: ") for x in lines))

    def test_nothing_is_left_in_the_candidates_directory(self):
        d = write(self.DEGREE, adapter="import os, sys\nsys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))\nimport helper\n"
                  + ADAPTER)
        with open(d + "/helper.py", "w") as f:
            f.write("X = 1\n")
        before = sorted(os.listdir(d))
        with mock.patch.dict(os.environ):
            os.environ.pop("PYTHONDONTWRITEBYTECODE", None)
            self.assertEqual(run(d, "--fixtures", "karate")[0], 0)
        self.assertEqual(sorted(os.listdir(d)), before)


class WhereItFails(unittest.TestCase):
    def test_the_kinds_of_input_are_named(self):
        cand = write('[verify]\ndegree_all = {fn = "degree", loops_once = true}\n')
        _code, lines, _s, _o = run(cand, "--fixtures", "karate,kite,multi_loops_und,multi_loops_dir,cut_node_multi,gnp_dir_sparse")
        (wrong,) = [x for x in lines if x.startswith("WRONG degree_all")]
        self.assertRegex(wrong, r"All 3 graphs it fails on are with loops or .*, and none of the 3 on which it agrees is\.")


class Shapes(unittest.TestCase):
    def test_the_shape_expected_and_the_one_given_are_told_as_the_author_writes_them(self):
        given = r"3 numbers \(a list of one number is read as the number, .*\): return the form \[\[(\d), \1, 1\]\], not \[\1, \1, 1\]"
        for shape in ("columns", "flat"):
            code, lines, _s, _o = run(write(f'[verify]\nmatching_max = {{fn = "matching", shape = "{shape}"}}\n'), "--fixtures", "kite,complete6")
            self.assertEqual(code, 1)
            (wrong,) = [x for x in lines if x.startswith("WRONG")]
            self.assertRegex(wrong, "the reference is 1 list of 3 numbers, and you returned " + given)

    def test_plain_lists_and_lists_of_other_lengths(self):
        inf = float("-inf")
        self.assertEqual(readings.told_shape([1.0, 2.0], [1.0, 2.0, 3.0, 4.0], 4), "the reference is 4 numbers, one per node, and you returned "
                         "2 numbers: return the form [1, 2, 3, ...], not [1, 2]")
        self.assertIn("the reference is lists of 1, 2 numbers, and you returned lists of 2, 1 numbers",
                      readings.told_shape([inf, 2, 2, 5.0, 6.0, 1, 7.0], [inf, 2, 1, 5.0, 2, 6.0, 7.0]))
        self.assertIn("you returned 0 numbers", readings.told_shape([], [1.0]))

    def test_no_vector_breaks_the_words(self):
        """The plant that drops the last value leaves a list that breaks off, and a candidate of any language can send one."""
        inf, nan = float("-inf"), float("nan")
        whole = [inf, 2.0, 2.0, 5.0, 6.0, 1.0, 7.0]
        some = [whole[:k] for k in range(len(whole) + 1)] + [[inf, nan], [inf, -1.0], [inf, 1.0, 9.0, 1.0], [inf, 0.5, 1.0], [nan], [1.0, inf]]
        for ours in some:
            for ref in some:
                self.assertIn("the reference is ", readings.told_shape(ours, ref, 3), (ours, ref))
        self.assertIn("you returned lists of which one breaks off before its length", readings.told_shape(whole[:-1], whole))


class WhatIsNotJudged(unittest.TestCase):
    def test_the_true_reasons_stand_without_a_pin_and_a_number_for_no_value_is_apart(self):
        """One arc has no leading eigenvector: every source declares it so but one, which departs. 1 there is neither right nor wrong, NaN is right."""
        text = '[verify]\nmean_distance = {fn = "mean_distance"}\neigenvector = {fn = "filled", value = "%s"}\n'
        got = {}
        for value in ("1", "nan"):
            code, lines, s, _o = run(write(text % value), "--fixtures", "pair")
            self.assertEqual(code, 0, lines[-3:])
            self.assertNotIn("unpinned", str(s["verdict"]))                 # each row under its reason, pinned or not
            self.assertIn("declared without a value there", "".join(x for x in lines if x.startswith("NO SOURCE THERE")))
            self.assertTrue(lines[-1].startswith("verify passes with "), lines[-1])
            got[value] = s["cells"], [x for x in lines if x.startswith("A NUMBER WHERE THERE IS NO VALUE")], lines[-1]
        self.assertEqual(got["1"][0], {verify.NUMBER_NO_VALUE: 1, "value": 1})
        self.assertIn("1 of 2 cells (a measure on a network) held to a value, 1 answered with a number where the sources declare no value; of ", got["1"][2])
        self.assertIn("1 cell of eigenvector (pair): the sources declare no value there", got["1"][1][0])
        self.assertEqual((got["nan"][0].get(verify.NUMBER_NO_VALUE, 0), got["nan"][1]), (0, []))


class Conventions(unittest.TestCase):
    """A convention is found on every row it explains, told with what follows for a pass, and declared once for the measure."""
    N_TIMES = '[verify]\npagerank = {fn = "pagerank", times = "n"}\n'
    ONCE = '[[documented]]\nmeasure = "pagerank"\nreason = "sums to n"\nreading = [{scale = "%s"}]\n'
    GRAPHS = ("--fixtures", "karate,kite,multi_loops_und")

    def test_one_convention_that_explains_every_row_is_told_as_one(self):
        code, lines, _s, out = run(write(self.N_TIMES), *self.GRAPHS)
        wrong = [x for x in lines if x.startswith("WRONG pagerank")]
        self.assertEqual((code, len(wrong)), (1, 1))
        self.assertIn("All equal n times the reference", wrong[0])
        self.assertIn("no run with it declared passes", wrong[0])
        with open(os.path.join(out, "readings.toml"), "rb") as f:
            self.assertEqual(tomllib.load(f)["documented"], [{"measure": "pagerank", "reason": "", "reading": [{"scale": "n"}]}])

    def test_it_is_declared_once_for_the_measure_and_tested_on_every_row(self):
        code, lines, s, _o = run(write(self.N_TIMES, self.ONCE % "n"), *self.GRAPHS)
        self.assertEqual((code, set(s["classes"])), (3, {"own_unlisted"}), lines[-3:])
        self.assertIn("fit a reading that the manifest does not know for the measure", lines[-1])
        # against sknetwork too, which departs from the established value: 1 of it is n times the established
        code, lines, s, _o = run(write(self.N_TIMES.replace('"n"', '"n*n"'), self.ONCE % "n"), *self.GRAPHS)
        self.assertEqual((code, s["classes"].get("own_unlisted", 0)), (1, 0))
        self.assertTrue(any("the reading its author declared for the measure does not hold here either" in x for x in lines))

    def test_such_a_declaration_is_pinned_and_held_to_its_pin(self):
        d = write(self.N_TIMES, self.ONCE % "n")
        code, lines, s, _o = run(d, "--fixtures", "karate", "--pin")
        self.assertEqual((code, set(s["classes"]), s["problems"]), (3, {"own_unlisted"}, []), lines[-3:])
        with open(os.path.join(d, "expect", "pins.tsv")) as f:
            pins = f.read()
        self.assertEqual(pins.count("karate/pagerank/"), s["classes"]["own_unlisted"])
        code, _lines, s, _o = run(d, "--fixtures", "karate")
        self.assertEqual((code, set(s["classes"]), s["problems"]), (3, {"own_unlisted"}, []))
        # the value moves, by a factor that the reading still holds within the tolerance or not: another one is wrong or has drifted
        with open(os.path.join(d, "entries.toml"), "w") as f:
            f.write(self.N_TIMES.replace('"n"', '"n*n"'))
        self.assertEqual(run(d, "--fixtures", "karate")[0], 1)

    def test_a_right_value_stays_agreed_beside_such_a_declaration(self):
        d = write(self.N_TIMES.replace('times = "n"', "x = 1"), self.ONCE % "n")
        code, _lines, s, _o = run(d, *self.GRAPHS)
        self.assertEqual((code, s["problems"]), (0, []))                    # a narrowed run does not call it stale
        self.assertNotIn("own_unlisted", s["classes"])
        self.assertEqual(len(verify.stale_declarations({("", "e", ""): verify.Declaration("x")}, [{"id": "g/e/o", "entry": "e"}], {"g/e/o"}, True)), 1)

    def test_an_entry_for_the_measure_needs_a_reading_and_a_count_that_is_known(self):
        for text, said in ((self.ONCE.split("reading")[0], "needs a reading"), (self.ONCE % "nodes", "none of the counts n, 1/n, n - 1")):
            code, lines, _s, _o = run(write(self.N_TIMES, text), "--fixtures", "kite")
            self.assertEqual(code, 1)
            self.assertTrue(any(x.startswith("FAIL expect/documented.toml: pagerank (the whole measure): ") and said in x for x in lines), lines)


class RandomizedPlants(unittest.TestCase):
    TARGETS = dict.fromkeys(("RQ", "RDIS", "RCONST", "RTURN", "RUNIF", "RWORST", "RNOND"))

    def rows(self, *names, **info):
        return [Row(f"candidate/e/g/{x}", "randomized", Outcome.match, "", info=dict(info)) for x in names]

    def left(self, rows, whole=True, **targets):
        return set(randomized.not_planted(dict(self.TARGETS, **targets), rows, whole))

    def test_a_method_without_a_reported_quality_owes_no_plant_on_one(self):
        rows = self.rows("determinism", "dominant", "dist:definition", worst_of=False)
        self.assertEqual(self.left(rows), {"RQ", "RWORST"})                  # the other five are owed: a hole each
        self.assertEqual(self.left(self.rows("determinism", "recompute", "dominant", "dist:x", worst_of=True)), set())

    def test_jobs_is_taken_as_verify_takes_it(self):
        cand, asked = write('[randomized]\nlabel_prop_seeds = {fn = "x"}\n'), []

        def lane(_cand, _refs, cfg, *_a, **_k):
            asked.append(cfg["pool"]["jobs"])
            raise KeyboardInterrupt
        with mock.patch.object(randomized, "run_lane", lane):
            for n in ("1", "3"):
                with self.assertRaises(KeyboardInterrupt), contextlib.redirect_stdout(io.StringIO()):
                    randomized.main(["--candidate", cand, "--jobs", n])
        self.assertEqual(asked, [1, 3])

    def test_a_narrowed_run_owes_none(self):
        rows = self.rows("determinism", "dominant", "dist:definition", worst_of=False)
        self.assertEqual(self.left(rows, whole=False), set(self.TARGETS))
        self.assertEqual(self.left(rows, whole=False, RDIS=("e", "g")), set(self.TARGETS) - {"RDIS"})


if __name__ == "__main__":
    unittest.main()
