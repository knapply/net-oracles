"""`{dir}` in a candidate's cmd is written with forward slashes (runner/candidate.py cmd_arg), so a
Windows candidate directory inside a JSON option still parses. The replay candidate's --options
carries "{dir}/picks.json": with the native path (C:\\Users\\...\\Temp\\tmpx) its \\U and \\T read as
JSON escapes, the adapter could not parse its options and died before hello, and every replay cell
on Windows was blocked:missing_tool. Runs on any platform: the Windows separator is passed in.

    python3 -m unittest runner.tests.test_candidate_dir
"""
import json
import os
import tempfile
import unittest

from runner import candidate, replay

WIN_DIR = r"C:\Users\runneradmin\AppData\Local\Temp\tmpabc"
REFS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "harness")


class DirInJson(unittest.TestCase):
    def options(self):
        d = tempfile.mkdtemp()
        replay.write_candidate(d, REFS, ["degree_all"])
        cmd = candidate.load(d).cmd
        raw = next(a for a in _raw_cmd(d) if a.startswith('{"'))
        return cmd, raw

    def test_windows_dir_parses_inside_the_replay_options(self):
        _cmd, raw = self.options()
        opts = json.loads(candidate.cmd_arg(raw, WIN_DIR, sep="\\"))
        self.assertEqual(opts["picks"], "C:/Users/runneradmin/AppData/Local/Temp/tmpabc/picks.json")

    def test_the_native_path_would_not(self):
        # planted: the substitution as it was (the native directory as is)
        _cmd, raw = self.options()
        with self.assertRaises(json.JSONDecodeError):
            json.loads(raw.replace("{dir}", WIN_DIR))

    def test_posix_dir_unchanged(self):
        cmd, _raw = self.options()
        opts = json.loads(cmd[cmd.index("--options") + 1])
        self.assertTrue(opts["picks"].endswith("/picks.json"))
        self.assertEqual(candidate.cmd_arg("{dir}/a.py", "/x/y", sep="/"), "/x/y/a.py")


def _raw_cmd(d):
    import tomllib
    with open(os.path.join(d, "candidate.toml"), "rb") as f:
        return tomllib.load(f)["cmd"]


if __name__ == "__main__":
    unittest.main()
