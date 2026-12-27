"""The record of what a job reads (scripts/trace_opens, scripts/opened.py) and the paths it is held to."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import opened  # noqa: E402

WORKFLOWS = ROOT / ".github" / "workflows"


class Record(unittest.TestCase):
    def test_every_open_of_a_program_and_its_children_is_on_the_record(self):
        child = "open('findings.md').read()"
        code = ("import multiprocessing as m, subprocess, sys\n"
                "def f(p):\n    open(p).read()\n"
                "if __name__ == '__main__':\n"
                "    open('README.md').read()\n"
                "    q = m.get_context('fork').Process(target=f, args=('llms.txt',)); q.start(); q.join()\n"
                f"    subprocess.run([sys.executable, '-c', {child!r}], check=True)\n")
        with tempfile.TemporaryDirectory() as d:
            script = Path(d) / "s.py"
            script.write_text(code)
            env = dict(os.environ, PYTHONPATH=str(ROOT / "scripts" / "trace_opens"), OPENED=f"{d}/rec", GITHUB_WORKSPACE=str(ROOT))
            subprocess.run([sys.executable, str(script)], cwd=ROOT, env=env, check=True)
            got = {ln for p in Path(d, "rec").glob("*.txt") for ln in p.read_text().splitlines()}
        self.assertLessEqual({"README.md", "llms.txt", "findings.md"}, got)

    def test_an_empty_record_is_no_pass(self):
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.run([sys.executable, "scripts/opened.py", "check", "runner.yml", "--record", d], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn("the trace did not run", p.stdout)


class Filter(unittest.TestCase):
    def test_a_file_read_that_starts_nothing_is_named(self):
        """The plant: the filter as it stood, which named five files of agreement/ and missed two that are read."""
        old = ["scripts/**", "agreement/lineage.toml", "agreement/map.toml"]
        read = {"agreement/lineage.toml", "agreement/delivers.tsv", "agreement/no_value.toml", "scripts/corroboration.py"}
        self.assertEqual(opened.unstarted(read, old), ["agreement/delivers.tsv", "agreement/no_value.toml"])
        self.assertEqual(opened.unstarted(read, ["scripts/**", "agreement/**"]), [])
        self.assertEqual(opened.unstarted(read, None), [])

    def test_the_last_pattern_decides(self):
        self.assertFalse(opened.starts("a/b.md", ["a/**", "!a/*.md"]))
        self.assertTrue(opened.starts("a/c/b.md", ["a/**", "!a/*.md"]))

    def test_missing_paths_are_added_to_the_list(self):
        more = ["x/new.tsv", "y/other.toml"]
        for p in sorted(WORKFLOWS.glob("*.yml")):
            text = p.read_text()
            if "trace_opens" not in text:           # those that are held to their record
                continue
            new = opened.with_paths(text, more)
            self.assertEqual(opened.push_paths(new), opened.push_paths(text) + more, p.name)
            self.assertEqual(opened.unstarted(set(more), opened.push_paths(new)), [], p.name)
            self.assertEqual([ln for ln in new.splitlines() if not any(m in ln for m in more)], text.splitlines(), p.name)

    @unittest.skipIf(yaml is None, "needs PyYAML")
    def test_the_line_reader_reads_as_yaml_does(self):
        for p in sorted(WORKFLOWS.glob("*.yml")):
            on = yaml.safe_load(p.read_text())[True]
            want = [] if "push" not in on else (on["push"] or {}).get("paths")
            self.assertEqual(opened.push_paths(p.read_text()), want, p.name)

    def test_a_traced_workflow_ends_every_job_with_the_check(self):
        for p in sorted(WORKFLOWS.glob("*.yml")):
            text = p.read_text()
            if "trace_opens" not in text:
                continue
            jobs = text.split("\njobs:\n")[1].count("    steps:\n")
            self.assertEqual(text.count(f"opened.py check {p.name}\n"), jobs, p.name)


if __name__ == "__main__":
    unittest.main()
