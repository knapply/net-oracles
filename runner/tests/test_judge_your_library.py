"""runner/JUDGE_YOUR_LIBRARY.md works as printed: its three files are taken from the page and judged,
the finding it promises is found, and declaring it as the page says leaves nothing wrong."""
import contextlib
import glob
import io
import os
import re
import tempfile
import textwrap
import tomllib
import unittest
from pathlib import Path

from runner import config, declined, graphio, known_run, references as refs, run, verify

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

    @staticmethod
    def page():
        with open(PAGE) as f:
            return f.read()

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
        self.assertIn("All equal 2 times the reference", wrong[0])
        self.assertIn("a reading the manifest knows for this measure", wrong[0])
        failed = int(re.search(r"WRONG betweenness: (\d+) of", wrong[0])[1])
        with open(os.path.join(self.out, "readings.toml")) as f:
            found = f.read()
        os.makedirs(os.path.join(self.lib, "expect"))
        with open(os.path.join(self.lib, "expect", "documented.toml"), "w") as f:
            f.write(found.replace('reason = ""', 'reason = "ordered pairs are counted"'))
        self.run_verify("--pin")
        rc, text = self.run_verify()
        self.assertNotIn("WRONG", text)
        self.assertNotIn("FAIL", text)
        self.assertEqual(rc, 3, text)
        # what the page says of it: no pass, some rows as a tool here documents, the others on the author's word
        self.assertIn('"verify does not pass: no row failed, and ..."', self.page())
        self.assertEqual(self.verdict(text), "does not pass")
        classes = re.search(r"^classes: (.*)$", text, re.M)[1]
        tested, unlisted = (int(re.search(rf"(\d+) {c}\b", classes)[1]) for c in ("own_tested", "own_unlisted"))
        self.assertGreaterEqual(tested + unlisted, failed)          # and the rows that only the run with --pin judged
        self.assertEqual(found.count("[[documented]]"), 1)
        self.assertGreater(tested, unlisted)
        self.assertIn("more than 10%", text)

    @staticmethod
    def verdict(text):
        return re.search(r"^verify (passes|does not pass|fails)\b", text, re.M)[1]

    def test_every_word_of_the_classes_line_is_explained(self):
        """Those of these runs, with a declaration that has no reading among them."""
        said = set(re.findall(r"`([a-z_.]+)`", "".join(re.findall(r"^\| (`.*?) \|", self.page().split("## 4. ")[0], re.M))))
        seen = set()
        for args in ([], ["--pin"], []):
            text = self.run_verify(*args)[1]
            seen |= set(re.findall(r"\d+ ([a-z_.]+)", re.search(r"^classes: (.*)$", text, re.M)[1]))
            os.makedirs(os.path.join(self.lib, "expect"), exist_ok=True)
            with open(os.path.join(self.lib, "expect", "documented.toml"), "w") as f:
                f.write("".join(f'[[documented]]\nfixture = "karate"\nmeasure = "betweenness"\noracle = "{o}"\nreason = "x"\n{r}\n'
                                for o, r in (("definition", ""), ("networkx", 'reading = [{same_as = "bct"}]'), ("gephi", "reading = [{scale = 2.0}]"))))
        self.assertLessEqual({"match", "unpinned", "documented", "undefined", "own_tested", "own_untested", "own_unlisted"}, seen)
        self.assertEqual(seen - said, set())

    def test_the_change_printed_for_the_gate_takes_the_finding_away(self):
        with open(PAGE) as f:
            shown = re.search(r"Halve it first \(`(return total .*?)`\)", f.read())[1]
        path = os.path.join(self.lib, "adapter.py")
        with open(path) as f:
            text = f.read()
        self.assertEqual(text.count("    return total\n"), 1)
        with open(path, "w") as f:
            f.write(text.replace("    return total\n", f"    {shown}\n"))
        rc, text = self.run_verify()
        self.assertNotIn("WRONG", text)
        self.assertEqual(rc, 0, text)
        self.assertEqual(self.verdict(text), "passes")

    def test_the_files_printed_for_the_gate_are_read_as_they_stand(self):
        shown = {re.match(r"# gate file: (\S+)\n", x)[1]: tomllib.loads(x)
                 for x in (textwrap.dedent(b) for b in re.findall(r"^ *```toml\n( *# gate file: .*?)^ *```$", self.page(), re.M | re.S))}
        self.assertEqual(sorted(shown), ["expect/budget.toml", "pin.toml"])
        self.assertEqual(sorted(shown["pin.toml"]), ["commit", "refpack_sha256", "tag"])
        source = "".join(Path(p).read_text(encoding="utf-8") for p in glob.glob(os.path.join(config.REPO, "runner", "*.py")))
        for kind in shown["expect/budget.toml"]["verify"]:
            self.assertRegex(source, rf'"{kind}"')
        for flag in set(re.findall(r"`?(--[a-z][a-z0-9-]+)", self.page().split("## 8. ")[1])) - {"--require-hashes", "--commit"}:
            self.assertIn(f'"{flag}"', source, flag)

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
        self.assertEqual(sorted(shown), ["measure", "reading", "reason"])
        self.assertIn("bct", spec["oracles"])
        self.run_verify()
        with open(os.path.join(self.out, "readings.toml"), "rb") as f:
            self.assertEqual(tomllib.load(f)["documented"], [dict(shown, reason="")])

    def test_the_counts_printed_are_those_a_factor_may_name(self):
        from runner import declared
        said = re.search(r"A factor may be a count of the network, as a word: (.*?)\.\n", self.page(), re.S)[1]
        named = {x: declared.size_named(x) for x in re.findall(r"`([^`]+)`", said)}
        self.assertNotIn(None, named.values(), named)
        self.assertEqual({x for x in declared.SIZES if x[:2] not in ("1/", "2/")} - set(named.values()), set())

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


class OtherLanguage(unittest.TestCase):
    """Section 9: the adapter in JavaScript as printed, the fields and the digests."""

    def files(self):
        return {m[1]: b for _l, b in blocks() for m in [re.match(r"(?://|#) node file: (\S+)\n", b)] if m}

    def judged(self, change=lambda text: text):
        d = tempfile.mkdtemp()
        lib = os.path.join(d, "mynode")
        os.makedirs(lib)
        for name, body in self.files().items():
            with open(os.path.join(lib, name), "w") as f:
                f.write(change(body) if name == "adapter.mjs" else body)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = verify.main(["--candidate", lib, "--out", os.path.join(d, "out"), "--fixtures", GRAPHS + ",uniform_weights"])
        return rc, out.getvalue()

    def test_the_printed_adapter_passes(self):
        self.assertEqual(sorted(self.files()), ["adapter.mjs", "candidate.toml", "entries.toml"])
        rc, text = self.judged()
        self.assertEqual(rc, 0, text)
        self.assertEqual(Page.verdict(text), "passes", text)

    def test_planted_a_field_left_out_a_wrong_digest_and_a_wrong_value(self):
        for old, new, said in (("pid: process.pid, ", "", "bad or missing field 'pid'"), ("x + 0", "x + 1", "edge digest differs"),
                               ("? g.into[u].length", "? 0", "NO ANSWER"), ("label[u] = s;", "label[u] = u;", "WRONG components_weak")):
            with self.subTest(old):
                self.assertIn(old, self.files()["adapter.mjs"])
                rc, text = self.judged(lambda t: t.replace(old, new))
                self.assertEqual(rc, 1)
                self.assertIn(said, text)

    def test_the_table_names_every_field_that_is_asked_for(self):
        with open(PAGE) as f:
            rows = {m[1]: m[2] for m in re.finditer(r"^\| `(\w+)`, [^|]*\|[^|]*\| ([^|]*) \|", f.read().split("## 9. ")[1], re.M)}
        for op in ("hello", "load", "call", "fetch"):
            self.assertLessEqual(set(run.SHAPES[op]), set(re.findall(r"`(\w+)`", rows[op])), op)

    def test_the_digests_printed_for_three_nodes(self):
        with open(PAGE) as f:
            text = f.read()
        d = graphio.describe(3, [(0, 1)])
        self.assertIn(f"| `degree_digest` | `{d['degree_digest']}` |", text)
        self.assertIn(f"| `edge_digest` | `{d['edge_digest']}` |", text)
        two = graphio.describe(3, [(2, 0), (0, 1)], True), graphio.describe(3, [(2, 1, 0.5), (0, 1, 2.0)], False, True)
        for k in ("degree_digest", "edge_digest"):
            self.assertIn(f"| `{k}` | `{two[0][k]}` | `{two[1][k]}` |", text)
        self.assertIn(f"An answer has {config.load()['limits']['wall_s']:g} seconds", text)


class DrawnAtRandom(unittest.TestCase):
    """Section 10: the adapter and the entry as printed, on one network."""

    def test_the_printed_files_pass(self):
        from runner import randomized
        d = tempfile.mkdtemp()
        lib = os.path.join(d, "mylib")
        os.makedirs(lib)
        shown = {m[1]: b for _l, b in blocks() for m in [re.match(r"# random file: (\S+)\n", b)] if m}
        self.assertEqual(sorted(shown), ["adapter.py", "entries.toml"])
        toml = next(b for _l, b in blocks() if b.startswith("# file: candidate.toml"))
        for name, body in {**shown, "candidate.toml": toml}.items():
            with open(os.path.join(lib, name), "w") as f:
                f.write(body)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            codes = [randomized.main(["--candidate", lib, "-q", "--fixtures", "karate", "--jobs", "1", *x]) for x in (["--write-expect"], [])]
        last = out.getvalue().splitlines()[-1]
        self.assertEqual((codes, last.split("  (")[0]), ([0, 0], "randomized passes"), out.getvalue())
        self.assertIn("plant canary-RQ: not planted", out.getvalue())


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
