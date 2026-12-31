"""The variables of candidate.toml: those that the runner answers for are refused, and the process that plants the canaries never
gets one."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from runner import candidate as candmod, config


def written(d, env):
    with open(os.path.join(d, "candidate.toml"), "w") as f:
        f.write('name = "c"\nprotocol = 1\nbuild = "b"\ncmd = ["{python}", "-c", "print(1)"]\n[env]\n'
                + "".join(f"{k} = {json.dumps(v)}\n" for k, v in env.items()))
    return candmod.load(d)


class Variables(unittest.TestCase):
    def test_what_the_runner_sets_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("OMP_NUM_THREADS", "RAYON_NUM_THREADS", "PYTHONPATH", "PYTHONHASHSEED"):
                with self.assertRaisesRegex(candmod.CandidateError, name):
                    written(d, {"MY_OWN": "1", name: "1"})
            self.assertEqual(written(d, {"MY_OWN": "1"}).tool()["env"], {"MY_OWN": "1"})

    def test_the_locale_is_the_candidate_s_own(self):
        """Every candidate that harness/unit.py writes for a tool in R names a UTF-8 locale."""
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(written(d, {"LC_ALL": "C.UTF-8"}).tool()["env"], {"LC_ALL": "C.UTF-8"})

    def test_the_proxy_runs_without_them_and_its_child_with_them(self):
        """PYTHONHOME would move the interpreter of the proxy itself, so a proxy that got it would not start."""
        with tempfile.TemporaryDirectory() as d:
            c = written(d, {"PYTHONHOME": "/nowhere", "MY_OWN": "7"})
            # -I: a Python that does not follow PYTHONHOME itself; there is no /bin/sh on Windows
            c.cmd = [sys.executable, "-I", "-c", "import json, os; input(); "
                     "print(json.dumps({'own': os.environ.get('MY_OWN'), 'home': os.environ.get('PYTHONHOME')}))"]
            t = c.fault_tool({"fault": "P3"})
            self.assertEqual(t["env"], {})
            p = subprocess.run(t["cmd"], input='{"op": "hello"}\n', capture_output=True, text=True, timeout=60,
                               env=config.child_env(config.load(), 1, t["env"]))
            self.assertEqual(json.loads(p.stdout), {"own": "7", "home": "/nowhere"}, p.stderr)
            self.assertEqual(sys.executable, t["cmd"][0])


if __name__ == "__main__":
    unittest.main()
