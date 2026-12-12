"""Units and the golden writer on the adapter protocol (harness/unit.py, harness/unit_adapter.py,
runner/emit.py): the one codec, the golden answer of a fetch, and a tracked tool written through
the protocol byte for byte as its in-process loop writes it."""
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

from runner import config, emit, references as refs

HARNESS = os.path.join(config.REPO, "harness")


def _unit():
    spec = importlib.util.spec_from_file_location("harness_unit_t", os.path.join(HARNESS, "unit.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _tree(d):
    out = {}
    for root, _dirs, files in os.walk(d):
        for name in files:
            p = os.path.join(root, name)
            with open(p, "rb") as f:
                out[os.path.relpath(p, d).replace(os.sep, "/")] = f.read()
    return out


class Codec(unittest.TestCase):
    ROWS = [1, 2.5, (3, 4.25), (), -0.0, 1e-300, (7,), 0.1 + 0.2, float("inf"), float("nan")]

    def test_runner_text_is_the_harness_codec(self):
        self.assertEqual(emit.text_of(self.ROWS), _unit().golden_text(self.ROWS))

    def test_text_reads_back(self):
        back = refs.parse_golden_text(emit.text_of(self.ROWS))
        self.assertEqual(len(back), len(self.ROWS))
        self.assertEqual(back[2], (3.0, 4.25))
        self.assertEqual(back[3], ())
        self.assertTrue(math.isnan(back[-1]))
        self.assertEqual(back[7], 0.1 + 0.2)

    def test_unflatten_inverts_flatten(self):
        for rows in ([1.0, 2.0], [(1.0, 2.0), (), (3.0,)], [], [(), ()], [-math.inf, 2.0]):
            flat = refs.flatten(rows)
            self.assertEqual(refs.flatten(emit.unflatten(flat)), flat)

    def test_parse_golden_file_and_text_agree(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "g.csv")
            with open(p, "w", newline="") as f:
                f.write("value\n1\nNA\n\n2 3\n")
            got = refs.parse_golden(p)
        self.assertEqual(got[0], 1.0)
        self.assertTrue(math.isnan(got[1]))
        self.assertEqual(got[2:], [(), (2.0, 3.0)])


class Units(unittest.TestCase):
    def test_every_networkx_script_is_a_unit(self):
        files = _unit().unit_files().get("networkx", [])
        scripts = [n for n in os.listdir(os.path.join(HARNESS, "oracles")) if n.endswith("_networkx_oracle.py")]
        self.assertEqual(sorted(p.name for p in files), sorted(scripts))

    def test_every_oracle_script_is_a_unit(self):
        self.assertEqual(_unit().not_units(), [])

    def test_a_script_with_its_own_loop_is_refused(self):
        """The plant: a copy of oracles/ where one unit ends in a loop of its own (the form of the
        scripts before units) is reported, and `unit.py check` fails on it."""
        from pathlib import Path
        src = Path(HARNESS, "oracles")
        with tempfile.TemporaryDirectory() as d:
            for p in list(src.glob("*_oracle.py")) + list(src.glob("*.R")):
                text = p.read_text()
                if p.name == "paths_networkx_oracle.py":
                    text = text.replace("sys.exit(unit.main(__name__))", "main()")
                Path(d, p.name).write_text(text)
            self.assertEqual(_unit().not_units(Path(d)), ["paths_networkx_oracle.py"])
            r = subprocess.run([sys.executable, os.path.join(HARNESS, "unit.py"), "check", d],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("not a unit: paths_networkx_oracle.py", r.stdout)

    def test_protocol_writes_what_the_loop_writes(self):
        """The paths unit: its own loop (the script run directly) and the protocol driver write the
        same bytes, and those are the committed goldens (exact distances and counts)."""
        fixtures = ["florentine", "karate", "cycle7_dir"]
        with tempfile.TemporaryDirectory() as d:
            loop, proto = os.path.join(d, "loop"), os.path.join(d, "proto")
            env = config.child_env(config.load(), None, {"NETORACLES_GOLDEN_DIR": loop})
            subprocess.run([sys.executable, os.path.join(HARNESS, "oracles", "paths_networkx_oracle.py")],
                           check=True, env=env, cwd=HARNESS, capture_output=True)
            report = os.path.join(d, "report.json")
            keys = [k for area, k, _s in refs.load_manifest(HARNESS) if area == "paths"]
            rc = emit.main(["--tool", "networkx", "--out", proto, "--fixtures", ",".join(fixtures),
                            "--entries", "^(" + "|".join(keys) + ")$", "--report", report])
            self.assertEqual(rc, 0)
            a, b = _tree(loop), _tree(proto)
            with open(report) as f:
                rep = json.load(f)
        self.assertEqual(rep["refused"], [])
        self.assertIn("networkx", rep["packages"])
        self.assertEqual(b["networkx/VERSION"], a["networkx/VERSION"])
        mine = {k: v for k, v in a.items() if k.split("/")[1] in fixtures}
        self.assertGreater(len(mine), 40)
        self.assertEqual({k: v for k, v in b.items() if k != "networkx/VERSION"}, mine)
        committed = _tree(os.path.join(HARNESS, "golden", "networkx"))
        for k, v in mine.items():
            # a checkout may have translated the committed file's line ends
            self.assertEqual(v, committed[k.split("/", 1)[1]].replace(b"\r\n", b"\n"), k)

    def test_a_refusal_writes_nothing_and_is_listed(self):
        with tempfile.TemporaryDirectory() as d:
            report = os.path.join(d, "report.json")
            rc = emit.main(["--tool", "networkx", "--out", os.path.join(d, "o"), "--fixtures", "empty",
                            "--entries", "^nxs_euler_circuit$", "--report", report])
            self.assertEqual(rc, 0)
            with open(report) as f:
                rep = json.load(f)
            self.assertEqual(rep["written"], [])
            self.assertEqual([(r["fixture"], r["entry"]) for r in rep["refused"]], [("empty", "nxs_euler_circuit")])
            self.assertIn("refused", rep["refused"][0]["reason"])

    def test_a_declared_cell_of_a_real_network_is_not_run(self):
        """As unit.emit (common.declared_skip): a pair declared undefined on a real small network
        is refused with its reason, not computed. NetworkX's automorphism group of senate_month is
        declared (no result within 240 s); were it run, this test would not end."""
        with tempfile.TemporaryDirectory() as d:
            report = os.path.join(d, "report.json")
            rc = emit.main(["--tool", "networkx", "--out", os.path.join(d, "o"),
                            "--fixtures", "real_small_senate_month",
                            "--entries", "^automorphism_order$", "--report", report])
            self.assertEqual(rc, 0)
            with open(report) as f:
                rep = json.load(f)
            self.assertEqual(rep["written"], [])
            self.assertEqual([(r["fixture"], r["entry"]) for r in rep["refused"]],
                             [("real_small_senate_month", "automorphism_order")])
            self.assertIn("declared undefined", rep["refused"][0]["reason"])

    def test_a_candidate_that_answers_values_is_a_reference_source(self):
        """The example candidate answers flat values only; emit writes them with the one codec, and
        its degree vector is NetworkX's committed golden."""
        cand = os.path.join(config.REPO, "examples", "candidate-networkx")
        with tempfile.TemporaryDirectory() as d:
            rc = emit.main(["--candidate", cand, "--name", "example", "--out", d, "--fixtures", "karate",
                            "--entries", "^degree_all$"])
            self.assertEqual(rc, 0)
            with open(os.path.join(d, "example", "karate", "degree_all.csv"), "rb") as f:
                got = f.read()
        with open(os.path.join(HARNESS, "golden", "networkx", "karate", "degree_all.csv"), "rb") as f:
            self.assertEqual(got, f.read().replace(b"\r\n", b"\n"))


if __name__ == "__main__":
    unittest.main()
