"""A finding of kind defect marks its entry as a defect, and an entry of the manifest marks a tool as run; nothing
else does (scripts/defects.py)."""
import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import defects  # noqa: E402


def planted(edit):
    """The committed data with its findings edited; (data directory, rows by (measure, tool), reasons)."""
    d = Path(tempfile.mkdtemp())
    for p in ("tools.json", "findings.json", "capabilities.csv", "entries.csv", "reasons.json", "imported.json", "agreement/states.csv"):
        (d / p).parent.mkdir(exist_ok=True)
        shutil.copy(defects.DATA / p, d / p)
    fs = json.loads((d / "findings.json").read_text())
    edit(fs)
    (d / "findings.json").write_text(json.dumps(fs))
    return d


def written(d):
    for p, t in defects.files(d).items():
        p.write_bytes(t.encode())
    with (d / "capabilities.csv").open(newline="") as f:
        rows = {(r["measure"], r["tool"]): r for r in csv.DictReader(f)}
    return rows, {(r["measure"], r["tool"]): r for r in json.loads((d / "reasons.json").read_text())}


class OneRule(unittest.TestCase):
    def setUp(self):
        self.addCleanup(lambda: [shutil.rmtree(d, ignore_errors=True) for d in self.dirs])
        self.dirs = []
        with (defects.DATA / "capabilities.csv").open(newline="") as f:
            self.rows = list(csv.DictReader(f))

    def plant(self, edit):
        d = planted(edit)
        self.dirs.append(d)
        return d

    def test_the_committed_table_follows_the_findings(self):
        self.assertEqual(defects.stale(), [])
        bad = defects.defects_of(json.loads((defects.DATA / "findings.json").read_text()))
        self.assertEqual({(r["measure"], r["tool"]) for r in self.rows if r["state"] == defects.DEFECT},
                         {(r["measure"], r["tool"]) for r in self.rows} & set(bad))

    def test_a_planted_defect_marks_an_entry_of_every_state(self):
        for state in ("checked-agrees", "checked-convention", "reported-in-docs", "not-judged", "checked-no-value"):
            row = next((r for r in self.rows if r["state"] == state), None)
            if row is None:
                continue
            k = (row["measure"], row["tool"])

            def edit(fs):
                fs.append(dict(next(f for f in fs if f["kind"] == "defect"), id="F999", measure=k[0], tool=k[1]))
            with self.subTest(state=state, entry=k):
                d = self.plant(edit)
                self.assertTrue(defects.stale(d))                          # the check sees it
                rows, reasons = written(d)
                self.assertEqual(rows[k]["state"], "checked-defect")
                self.assertIn("F999", reasons[k]["findings"])
                self.assertEqual(reasons[k].get("beside", {}).get("state", "checked-agrees"), state)
                self.assertEqual(defects.stale(d), [])                     # applied twice it changes nothing
                fs = json.loads((d / "findings.json").read_text())         # the finding is withdrawn
                (d / "findings.json").write_text(json.dumps([f for f in fs if f["id"] != "F999"]))
                self.assertEqual(written(d)[0][k], row)

    def test_other_kinds_and_other_tools_mark_nothing(self):
        row = next(r for r in self.rows if r["state"] == "checked-agrees")

        def edit(fs):
            f = next(f for f in fs if f["kind"] == "defect")
            fs.append(dict(f, id="F998", kind="convention", measure=row["measure"], tool=row["tool"]))
            fs.append(dict(f, id="F999", measure=row["measure"], tool="no-such-tool"))
        self.assertEqual(defects.stale(self.plant(edit)), [])

    def entries(self, d, keep, more=()):
        with (d / "entries.csv").open(newline="") as f:
            rows = [r for r in csv.DictReader(f) if keep((r["measure"], r["tool"]))]
        (d / "entries.csv").write_text(defects.csv_text(rows + [dict(rows[0], measure=m, tool=t, entry="planted") for m, t in more], "\n"))

    def test_a_tool_with_an_entry_is_never_reported_in_docs(self):
        ran = defects.runs()
        self.assertEqual([k for k in ((r["measure"], r["tool"]) for r in self.rows if r["state"] == "reported-in-docs") if k in ran], [])
        rows = {(r["measure"], r["tool"]) for r in self.rows}
        self.assertEqual({k for k in ran if k[1] in {r["tool"] for r in self.rows}} - rows, set())
        docs = next((r["measure"], r["tool"]) for r in self.rows if r["state"] == "reported-in-docs" and r["tool"] == "networkx")
        absent = next((r["measure"], "networkx") for r in self.rows if (r["measure"], "networkx") not in rows)
        d = self.plant(lambda fs: None)
        self.entries(d, lambda k: True, [docs, absent, (absent[0], "scipy")])
        self.assertTrue(defects.stale(d))
        new, reasons = written(d)
        for k in (docs, absent):
            self.assertEqual(new[k]["state"], "not-judged")
            self.assertIn("still to be judged", reasons[k]["short"])
        self.assertNotIn((absent[0], "scipy"), new)                    # a second source is no surveyed tool
        self.assertEqual(defects.stale(d), [])

    def test_the_word_written_by_hand_is_refused(self):
        k = next((r["measure"], r["tool"]) for r in self.rows if r["state"] == "not-judged")
        d = self.plant(lambda fs: None)
        rows = [dict(r, state="reported-in-docs") if (r["measure"], r["tool"]) == k else r for r in self.rows]
        (d / "capabilities.csv").write_bytes(defects.csv_text(rows, "\r\n").encode())
        self.assertIn("capabilities.csv", defects.stale(d))
        self.assertEqual(written(d)[0][k]["state"], "not-judged")

    def test_a_tool_without_an_entry_was_not_run(self):
        judged = [r for r in self.rows if r["state"] == "checked-agrees"]
        listed = next((r["measure"], r["tool"]) for r in judged if r["api_names"])
        only = next((r["measure"], r["tool"]) for r in judged if not r["api_names"] and not r["source"])
        d = self.plant(lambda fs: None)
        self.entries(d, lambda k: k not in (listed, only))
        self.assertIn("capabilities.csv", defects.stale(d))
        rows, reasons = written(d)
        self.assertEqual((rows[listed]["state"], rows[listed]["comparisons_agreeing"]), ("reported-in-docs", "0"))
        self.assertTrue(reasons[listed]["documentation"])
        self.assertNotIn(only, rows)


if __name__ == "__main__":
    unittest.main()
