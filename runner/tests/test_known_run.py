"""The known lane end to end: catalog rows through the real executor and judge."""
import contextlib
import io
import os
import tempfile
import unittest

from runner import candidate, config, known_run

EXAMPLE = os.path.join(config.REPO, "examples", "candidate-networkx")

GRAPHS = {"known_complete_n4", "known_single", "known_path_n8", "known_cycle_n8", "known_complete_n7",
          "known_stale_link_k3"}


def have_networkx():
    try:
        import networkx  # noqa: F401
        return True
    except ImportError:
        return False


class KnownRunSpec(unittest.TestCase):
    def test_documented_difference_is_a_catalog_field(self):
        spec = known_run.build_spec(graphs=GRAPHS)
        docs = {r["id"]: r["documented"] for r in spec["rows"] if r.get("documented")}
        self.assertEqual(list(docs), ["networkx/known_single/density"])
        self.assertIn("NetworkX defines density 0 for n < 2", docs["networkx/known_single/density"])
        und = [r["id"] for r in spec["rows"] if r.get("undefined")]
        self.assertEqual(sorted(und), ["networkx/known_single/density"])
        unsup = [r["id"] for r in spec["rows"] if r.get("allow_unsupported")]
        self.assertEqual(unsup, ["networkx/known_single/density_loops"])

    def test_every_catalog_row_is_planned_for_both_tools(self):
        import tomllib
        rows = tomllib.load(open(known_run.CAT + "/known.toml", "rb"))["known"]
        cand = candidate.load(EXAMPLE)
        mapped = sum(r["entry"] in cand.known_entries for r in rows)
        self.assertEqual({r["entry"] for r in rows} - set(cand.known_entries), {"strong_components"})
        spec = known_run.build_spec(cand=cand)
        self.assertEqual(sum(1 for r in spec["rows"] if r["lane"] == "known"), len(rows) + mapped)
        self.assertEqual(sum(1 for r in spec["rows"] if r.get("canary")), len(known_run.CANARIES))
        self.assertEqual(spec["unplanted"], [])
        docs = {r["id"] for r in spec["rows"] if r.get("documented")}
        self.assertIn("candidate/known_single/density", docs)

    def test_the_candidate_rows_are_held_to_the_committed_shape(self):
        cand = candidate.load(EXAMPLE)
        self.assertEqual(known_run.shape_problems(cand, known_run.build_spec(tools=(), cand=cand)), [])
        cand.known_entries = {k: v for k, v in cand.known_entries.items() if k != "degree"}
        self.assertTrue(known_run.shape_problems(cand, known_run.build_spec(tools=(), cand=cand)))

    def test_documented_declarations_carry_the_value_they_hold(self):
        spec = known_run.build_spec(cand=candidate.load(EXAMPLE))
        held = {r["id"]: r["documented_value"] for r in spec["rows"] if r.get("documented")}
        self.assertEqual(held, {"networkx/known_single/density": [0.0], "candidate/known_single/density": [0.0]})

    def test_candidate_rows_follow_its_entry_map(self):
        cand = candidate.load(EXAMPLE)
        cand.known_entries = {"degree": {}}
        spec = known_run.build_spec(tools=(), cand=cand)
        self.assertTrue(spec["rows"])
        self.assertEqual({r["entry"] for r in spec["rows"]}, {"degree"})
        self.assertTrue(all(r["settings"]["call"] == {} for r in spec["rows"]))


FROM_FILE = """import csv

NAME = "from-file"


def hello():
    return {"tool": NAME, "version": "1", "build": "b1"}


def prepare(graph):
    with open(graph["path"], newline="") as f:
        return graph["n"], [(int(r["from"]), int(r["to"]), 1.0) for r in csv.DictReader(f)]


def describe(h):
    return {"n": h[0], "edges": h[1]}


def measure(entry, settings, h):
    n, edges = h
    if entry == "degree":
        return [sum((u == x) + (v == x) for u, v, _w in edges) for x in range(n)]
    out = [{v for u, v, _w in edges if u == x} for x in range(n)]
    reach = [{x} for x in range(n)]
    for _ in range(n):
        reach = [r.union(*(out[v] for v in r)) for r in reach]
    return sorted((len(g) for g in {frozenset(v for v in reach[u] if u in reach[v]) for u in range(n)}), reverse=True)
"""


class EdgeFile(unittest.TestCase):
    def test_a_candidate_reads_the_known_graphs_from_the_file_it_is_handed(self):
        """As in the verify lane: path, n, directed. Directed graphs are read as they point."""
        d = tempfile.mkdtemp()
        for name, text in (("adapter.py", FROM_FILE),
                           ("candidate.toml", 'name = "from-file"\nprotocol = 1\nbuild = "b1"\ncmd = ["{python}", "-P", "-m", '
                            '"runner.adapters.host", "--tool", "t", "--file", "{dir}/adapter.py", "--offline"]\n'),
                           ("entries.toml", "[known]\ndegree = {}\nstrong_components = {}\n")):
            with open(os.path.join(d, name), "w") as f:
                f.write(text)
        v, _recs, counts, _ = known_run.run_known(
            tools=(), graphs={"known_path_n8", "known_complete_n7", "known_single", "known_stale_link_k3"}, cache=False,
            quiet=True, cand=candidate.load(d))
        self.assertEqual(counts, {"candidate": {"match": 4}}, v.summary_lines())


DECLINES = FROM_FILE.replace("def measure(", """from runner.adapters.host import Unsupported


def measure(entry, settings, h):
    if h[0] != 4 or len(h[1]) != 6:
        raise Unsupported("not offered here")
    return answer(entry, settings, h)


def answer(""")
WRONG = FROM_FILE.replace('    if entry == "degree":', """    if entry == "pagerank":
        return [0.0] * n
    if entry == "degree":""")


class Gate(unittest.TestCase):
    """What a pass of this lane may not lean on (known_run.not_a_pass), whatever the candidate's own files allow."""

    def gate(self, adapter, entries, expect=lambda rows: ""):
        d = tempfile.mkdtemp()
        for name, text in (("adapter.py", adapter), ("entries.toml", "[known]\n" + "".join(f"{e} = {{}}\n" for e in entries)),
                           ("candidate.toml", 'name = "from-file"\nprotocol = 1\nbuild = "b1"\ncmd = ["{python}", "-P", "-m", '
                            '"runner.adapters.host", "--tool", "t", "--file", "{dir}/adapter.py", "--offline"]\n')):
            with open(os.path.join(d, name), "w") as f:
                f.write(text)
        os.makedirs(os.path.join(d, "expect"))
        rows = [r for r in known_run.build_spec(tools=(), cand=candidate.load(d))["rows"] if not r.get("canary")]
        with open(os.path.join(d, "expect", "known.toml"), "w") as f:
            f.write(expect(rows))
        with open(os.path.join(d, "expect", "budget.toml"), "w") as f:
            f.write("[known]\nunsupported = 1000\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            known_run.main(["--candidate", d, "--write-expect"])
            rc = known_run.main(["--candidate", d, "--tools", "", "--no-cache", "--out", os.path.join(d, "out")])
        return rc, out.getvalue()

    def test_a_candidate_that_declines_every_row_but_one_does_not_pass(self):
        """The plant: it answers K4 alone, declares the rest unsupported and gives itself a budget of 1000."""
        def declined(rows):
            return "".join('[[documented]]\ngraph = "{}"\nmeasure = "{}"\n'.format(*r["id"].split("/")[1:3])
                           + 'kind = "unsupported"\nreason = "not offered"\n'
                           for r in rows if "/known_complete_n4/" not in r["id"])
        rc, text = self.gate(DECLINES, ["degree"], declined)
        self.assertEqual(rc, 1, text)
        self.assertRegex(text, r"FAIL the candidate declares \d+ of its \d+ rows unsupported, more than 50%")
        self.assertRegex(text, r"gate fails: 1 problem beside the rows, the first: the candidate declares \d+ of its \d+ rows unsupported, .*; 1 of the candidate's \d+ rows agree with a known answer, \d+ are not checked")

    def test_the_same_library_answering_every_row_passes(self):
        rc, text = self.gate(FROM_FILE, ["degree"])
        self.assertEqual(rc, 0, text)
        self.assertRegex(text, r"gate passes: (\d+) of the candidate's \1 rows agree with a known answer, 0 are not checked")

    def test_a_canary_that_only_rows_declared_away_could_carry_stops_the_pass(self):
        """PageRank alone has a tolerance, so P1 and P1H ride on it: declaring every such row away is no way round them."""
        def declined(rows):
            return "".join('[[documented]]\ngraph = "{}"\nmeasure = "{}"\n'.format(*r["id"].split("/")[1:3])
                           + 'kind = "unsupported"\nreason = "not offered"\n'
                           for r in rows if r["entry"] == "pagerank")
        text = FROM_FILE.replace('    if entry == "degree":', """    if entry == "pagerank":
        from runner.adapters.host import Unsupported
        raise Unsupported("not offered here")
    if entry == "degree":""")
        rc, text = self.gate(text, ["degree", "pagerank"], declined)
        self.assertEqual(rc, 1, text)
        self.assertIn("FAIL canaries P1, P1H not planted: only rows that the candidate declares away could carry them", text)

    def test_a_candidates_own_error_is_not_a_hole_of_the_harness(self):
        rc, text = self.gate(WRONG, ["degree", "pagerank"])
        self.assertEqual(rc, 1, text)
        self.assertNotIn("harness_hole", text)
        self.assertRegex(text, r"canaries at their planted outcome \d of 7, \d on a row whose own answer is wrong")


@unittest.skipUnless(have_networkx(), "networkx not installed")
class KnownRunNetworkx(unittest.TestCase):
    def test_networkx_matches_every_known_answer(self):
        v, recs, counts, _ = known_run.run_known(tools=("networkx",), graphs=GRAPHS, cache=False, quiet=True)
        self.assertEqual(list(counts), ["networkx"])
        self.assertEqual(counts["networkx"].pop("documented"), 1)
        self.assertEqual(counts["networkx"].pop("blocked:unsupported"), 1)
        self.assertEqual(set(counts["networkx"]), {"match"}, v.summary_lines())
        self.assertEqual(v.required, v.judged)
        self.assertTrue(v.passed)


@unittest.skipUnless(have_networkx(), "networkx not installed")
class KnownRunBoth(unittest.TestCase):
    def test_both_tools_and_canaries(self):
        v, recs, counts, _ = known_run.run_known(graphs=GRAPHS, cache=False, quiet=True,
                                                 cand=candidate.load(EXAMPLE))
        self.assertEqual(counts["networkx"].pop("documented"), 1)
        self.assertEqual(counts["networkx"].pop("blocked:unsupported"), 1)
        self.assertEqual(set(counts["networkx"]), {"match"})
        self.assertEqual(counts["candidate"].pop("documented"), 1)
        self.assertEqual(counts["candidate"].pop("blocked:unsupported"), 1)
        self.assertEqual(set(counts["candidate"]), {"match"})
        self.assertEqual((v.required, v.judged), (len(recs), len(recs)))
        canaries = {r.id.split("/")[0]: r.outcome for r in v.rows if r.canary}
        self.assertEqual(canaries, {"canary-P1": "mismatch.value", "canary-P1H": "match",
                                    "canary-P0": "mismatch.value", "canary-P3": "mismatch.shape",
                                    "canary-P5": "blocked:wrong_input", "canary-P5M": "blocked:wrong_input",
                                    "canary-P5D": "blocked:wrong_input"})
        self.assertTrue(v.passed, v.summary_lines())


if __name__ == "__main__":
    unittest.main()
