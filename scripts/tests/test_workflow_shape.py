"""scripts/workflow_shape.py: each way a check can stop checking is planted in a small workflow."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import workflow_shape as W  # noqa: E402

GOOD = """name: t
on:
  workflow_dispatch:
  schedule:
    - cron: "1 2 * * 3"
  push:
defaults:
  run:
    shell: bash
jobs:
  a:
    if: ${{ github.event_name != 'schedule' }}
    strategy:
      matrix:
        shard: [0, 1]
    steps:
      - name: One
        run: python scripts/one.py check | tee out.txt
      - name: Two
        if: ${{ !cancelled() && matrix.shard == 0 }}
        run: |
          python scripts/two.py \\
            check
      - name: Three
        id: three
        if: always()
        continue-on-error: true
        run: python scripts/three.py check
      - name: Result
        if: ${{ steps.three.outcome != 'success' }}
        run: exit 1
      - name: Publish
        run: gh release create x
"""


def tree(text, listed=None):
    d = tempfile.TemporaryDirectory()
    root = Path(d.name)
    (root / ".github" / "workflows").mkdir(parents=True)
    f = root / ".github" / "workflows" / "t.yml"
    f.write_text(GOOD if listed is None else listed)
    rows, _ = W.survey(root)
    (root / W.LIST).write_text("head\n" + "".join("\t".join(r) + "\n" for r in rows))
    f.write_text(text)
    return d, root


class Shape(unittest.TestCase):
    def planted(self, old, new, says):
        self.assertEqual(GOOD.count(old), 1, old)
        d, root = tree(GOOD.replace(old, new))
        with d:
            self.assertRegex("\n".join(W.problems(root)), says)

    def test_the_good_one_has_no_problem(self):
        d, root = tree(GOOD)
        with d:
            self.assertEqual(W.problems(root), [])
            self.assertEqual([r for r in W.survey(root)[0] if "two" in r[3]], [("t.yml", "a", "push,workflow_dispatch", "python scripts/two.py check")])

    def test_a_failure_thrown_away(self):
        for tail in ("|| true", "|| :", "; true", "|| echo failed", "; echo done", "|| exit 0"):
            with self.subTest(tail):
                self.planted("        run: python scripts/one.py check | tee out.txt",
                             f"        run: |\n          python scripts/one.py check | tee out.txt {tail}", "a failure is thrown away")

    def test_no_pipefail(self):
        self.planted("defaults:\n  run:\n    shell: bash\n", "", "without pipefail")
        self.planted("      - name: One\n", "      - name: One\n        shell: sh\n", "without pipefail")
        self.planted("        run: python scripts/one.py check | tee out.txt", "        run: |\n          set +o pipefail\n          python scripts/one.py check", "turns pipefail off")

    def test_a_status_nobody_reads(self):
        self.planted("        run: python scripts/one.py check | tee out.txt",
                     "        run: |\n          set +e\n          python scripts/one.py check", "no line reads a status")

    def test_a_condition_that_never_holds(self):
        self.planted("if: ${{ github.event_name != 'schedule' }}", "if: false", "job a runs on no event")
        self.planted("if: ${{ github.event_name != 'schedule' }}", "if: ${{ github.event_name == 'pusch' }}", "job a runs on no event")
        self.planted("matrix.shard == 0", "matrix.shard == 2", "'Two' runs on no event")
        self.planted("!cancelled() && matrix.shard == 0", "!cancelled() && github.event_name == 'schedule'", "'Two' runs on no event")

    def test_fewer_events(self):
        self.planted("!cancelled() &&", "!cancelled() && github.event_name == 'push' &&", "no longer runs on push,workflow_dispatch: python scripts/two.py check")

    def test_a_command_gone_changed_or_out_of_reach(self):
        gone = r"no longer runs on push,workflow_dispatch: python scripts/one.py check \| tee out.txt"
        run = "        run: python scripts/one.py check | tee out.txt"
        self.planted(run, "        run: echo later", gone)
        self.planted(run, "        run: |\n          # python scripts/one.py check | tee out.txt\n          echo x", gone)
        self.planted(run, run + " --only a", gone)
        self.planted(run, "        run: |\n          exit 0\n          python scripts/one.py check | tee out.txt", "a line that never runs")
        self.planted(run, "        run: |\n          if false; then\n          python scripts/one.py check\n          fi", "a line that never runs")
        self.planted('    - cron: "1 2 * * 3"\n', '    - cron: "1 2 1 1 *"\n', r"no longer runs on schedule: cron 1 2 \* \* 3")

    def test_continue_on_error(self):
        self.planted("steps.three.outcome != 'success'", "steps.other.outcome != 'success'", "no later step fails on its outcome")
        self.planted("        run: exit 1\n", "        run: echo red\n", "no later step fails on its outcome")
        self.planted("  a:\n", "  a:\n    continue-on-error: true\n", "a red job leaves the run green")

    def test_a_red_check_hides_the_next(self):
        self.planted("!cancelled() && matrix.shard", "matrix.shard", "'Two' does not run when 'One' before it is red")

    def test_a_publication_after_a_red_check(self):
        self.planted("      - name: Publish\n", "      - name: Publish\n        if: always()\n", "publishes although")

    def test_a_publication_after_a_job_that_was_cut_off(self):
        """A job past its time limit ends as `cancelled`, not as `failure`: neither may lead to a publication, not
        through a job in between that is skipped for it either."""
        chain = GOOD + "".join(f"""  {j}:
    needs: [{', '.join(needs)}]
    if: ${{{{ {cond} }}}}
    steps:
      - run: {run}
""" for j, needs, cond, run in (("b", ["a"], "always() && needs.a.result == 'success'", "echo"),
                                ("c", ["a", "b"], "COND", "gh release create y")))
        for cond, says in (("always()", {"a cancelled", "a failure", "b cancelled", "b failure"}),
                           ("!cancelled() && needs.b.result != 'skipped'", {"b cancelled", "b failure"}),
                           ("always() && needs.b.result != 'skipped' && needs.b.result != 'cancelled'", {"b failure"}),
                           ("always() && needs.b.result == 'success'", set()), ("success()", set())):
            with self.subTest(cond):
                _rows, faults = W.shape("t.yml", chain.replace("COND", cond))
                self.assertEqual({k[2] for k, s in faults if k and "it needs ended in" in s}, says)

    def test_a_reason_is_needed_and_used(self):
        text = GOOD.replace("one.py check | tee out.txt", "one.py check || true")
        d, root = tree(text, listed=text)
        with d:
            row = "t.yml\ta\tmay fail\tpython scripts/one.py check || true\t"
            p = root / W.LIST
            base = p.read_text()
            p.write_text(base + row + "x\n")
            self.assertIn("a failure is thrown away", "\n".join(W.problems(root)))
            p.write_text(base + row + "the next step reads out.txt and fails\n")
            self.assertEqual(W.problems(root), [])
            (root / ".github/workflows/t.yml").write_text(GOOD)
            self.assertIn("a reason for what no workflow holds", "\n".join(W.problems(root)))


class Conditions(unittest.TestCase):
    def test_values(self):
        k = {"github.event_name": "push", "matrix.x": {"a", "b"}}
        for cond, want in (("true", True), (False, False), ("${{ !cancelled() }}", True), ("cancelled()", False),
                           ("needs.a.result == 'success'", W.U), ("needs.a.result == 'success' && false", False),
                           ("needs.a.result == 'success' || always()", True), ("matrix.x == 'c'", False), ("matrix.x == 'a'", W.U),
                           ("matrix.x != 'c'", True), ("!(github.event_name == 'push')", False), ("github.event_name == 'PUSH'", True),
                           ("contains(fromJSON('[\"a\"]'), matrix.x)", W.U), ("github.event.inputs.mode", W.U), ("''", False)):
            with self.subTest(cond):
                self.assertIs(W.evaluate(cond, k), want)

    def test_what_cannot_be_read_is_refused(self):
        with self.assertRaises(ValueError):
            W.evaluate("a ? b", {})


class Tree(unittest.TestCase):
    def test_the_workflows_hold_their_shape(self):
        self.assertEqual(W.problems(ROOT), [])


if __name__ == "__main__":
    unittest.main()
