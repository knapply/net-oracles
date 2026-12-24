"""runner/JUDGE_YOUR_LIBRARY.md works as printed: its three files are taken from the page and judged,
the finding it promises is found, and declaring it as the page says leaves nothing wrong."""
import contextlib
import io
import os
import re
import tempfile
import tomllib
import unittest

from runner import config, declined, known_run, references as refs, verify

PAGE = os.path.join(config.REPO, "runner", "JUDGE_YOUR_LIBRARY.md")
GRAPHS = "karate,kite,les_miserables,gnp_dir_sparse,multi_loops_und,multi_loops_dir,two_triangles_isolate"


def blocks():
    with open(PAGE) as f:
        return re.findall(r"^```(\w+)\n(.*?)^```$", f.read(), re.M | re.S)


def printed_files():
    out = {}
    for _lang, body in blocks():
        m = re.match(r"# file: (\S+)\n", body)
        if m:
            out[m[1]] = body
    return out


class Page(unittest.TestCase):
    def run_verify(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = verify.main(["--candidate", self.lib, "--out", self.out, "--fixtures", GRAPHS, *args])
        return rc, out.getvalue()

    def setUp(self):
        d = tempfile.mkdtemp()
        self.lib, self.out = os.path.join(d, "mylib"), os.path.join(d, "mylib-out")
        os.makedirs(self.lib)
        for name, body in printed_files().items():
            with open(os.path.join(self.lib, name), "w") as f:
                f.write(body)

    def test_the_printed_library_is_judged_and_its_finding_declared(self):
        self.assertEqual(sorted(os.listdir(self.lib)), ["adapter.py", "candidate.toml", "entries.toml"])
        rc, text = self.run_verify()
        self.assertEqual(rc, 1)
        self.assertNotIn("NO ANSWER", text)
        planted = re.search(r"canaries at their planted outcome (\d+) of (\d+)", text)
        self.assertEqual(planted[1], planted[2], text)
        wrong = [x for x in text.splitlines() if x.startswith("WRONG")]
        self.assertEqual(len(wrong), 1, text)               # the components' labels are the library's own
        self.assertIn("WRONG betweenness", wrong[0])
        self.assertIn("declare it or change it", wrong[0])
        with open(os.path.join(self.out, "readings.toml")) as f:
            found = f.read()
        os.makedirs(os.path.join(self.lib, "expect"))
        with open(os.path.join(self.lib, "expect", "documented.toml"), "w") as f:
            f.write(found.replace('reason = ""', 'reason = "ordered pairs are counted"'))
        self.run_verify("--pin")
        rc, text = self.run_verify()
        self.assertNotIn("WRONG", text)
        self.assertNotIn("FAIL", text)
        self.assertEqual(rc, 0, text)

    @unittest.skipUnless(hasattr(verify, "EXIT_UNVERIFIED"), "this tree has no exit code of its own for unverified rows")
    def test_the_exit_codes_printed_are_those_of_verify(self):
        with open(PAGE) as f:
            codes = re.findall(r"^\| (\d) \| (.*) \|$", f.read(), re.M)
        self.assertEqual([int(c) for c, _ in codes],
                         [verify.EXIT_PASS, verify.EXIT_FAIL, verify.EXIT_INFRA, verify.EXIT_UNVERIFIED])
        self.assertIn("author's word alone", codes[3][1])

    def test_the_known_answer_lane_runs_with_the_additions_printed(self):
        os.makedirs(os.path.join(self.lib, "expect"))
        for _lang, body in blocks():
            m = re.match(r"# add to: (\S+)\n", body)
            if m:
                with open(os.path.join(self.lib, m[1]), "a") as f:
                    f.write("\n" + body)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(known_run.main(["--candidate", self.lib, "--write-expect"]), 0)
            rc = known_run.main(["--candidate", self.lib, "--tools", "", "--out", self.out])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertRegex(out.getvalue(), r"candidate: \d+ match\n")

    def test_the_declaration_printed_is_one_the_run_writes(self):
        shown = next(tomllib.loads(b)["documented"][0] for _l, b in blocks() if b.startswith("[[documented]]"))
        spec = refs.load_manifest(os.path.join(config.REPO, "harness"), {shown["measure"]})[0][2]
        self.assertIn(shown["oracle"], spec["oracles"])
        self.assertEqual(shown["reading"], [{"same_as": "bct"}])

    def test_the_refusal_printed_is_one_the_runner_takes_and_the_kinds_are_all_there(self):
        shown = next(tomllib.loads(b)["declined"] for _l, b in blocks() if b.startswith("[[declined]]"))
        self.assertEqual(declined.problems(shown, set(shown[0]["measures"])), [])
        with open(PAGE) as f:
            text = f.read()
        self.assertEqual([k for k in declined.INPUTS if f"`{k}`" not in text], [])

    def test_the_commands_and_files_named_exist(self):
        with open(PAGE) as f:
            text = f.read()
        for p in set(re.findall(r"`?((?:runner|bench|harness)/[\w./-]+\w)", text)):
            self.assertTrue(os.path.exists(os.path.join(config.REPO, p)), p)
        with open(os.path.join(config.REPO, "README.md")) as f:
            self.assertIn("(runner/JUDGE_YOUR_LIBRARY.md)", f.read().split("\n## ")[0])


class OwnLabels(unittest.TestCase):
    def test_labels_and_order_are_the_candidates_own(self):
        self.assertEqual(refs.received([7.0, 7.0, 3.0], "partition"), [0.0, 0.0, 1.0])
        self.assertNotEqual(refs.received([7.0, 3.0, 3.0], "partition"), [0.0, 0.0, 1.0])
        self.assertEqual(refs.received([3.0, 1.0], "sorted"), [1.0, 3.0])
        self.assertEqual(refs.received([3.0, 1.0], "values"), [3.0, 1.0])

    def test_an_answer_already_in_the_form_is_unchanged(self):
        for raw, mode in (([5, 5, 2], "partition"), ([[2, 1], [0]], "sets"), ([[3, 1], [2]], "sorted"), ([2, 1], "sorted")):
            flat = refs.as_answer(raw, mode)
            self.assertEqual(refs.as_answer(flat, mode), flat)
            self.assertEqual(refs.received(flat, mode), flat)

    def test_a_dict_is_refused_with_what_to_return(self):
        with self.assertRaisesRegex(ValueError, "return a list"):
            refs.as_answer({0: 1.0}, "values")


if __name__ == "__main__":
    unittest.main()
