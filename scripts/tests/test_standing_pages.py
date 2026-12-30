"""The first lines of the measure pages (scripts/build.py standing, check_standing, check_pages): a page
says that a value is not established, and a page that does not say it fails the build."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import build as b  # noqa: E402


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = b.load_all()
        cls.files = b.build(cls.d)

    def test_the_built_pages_pass(self):
        self.assertEqual(b.check_standing(self.d), [])
        self.assertEqual(b.check_pages(self.d, self.files), [])
        self.assertEqual(b.check_open(self.d, self.files), [])

    def test_plant_an_open_entry_off_the_list(self):
        e = next(o["entry"] for o in self.d["open"] if o["state"] == "nothing_checked")
        d = dict(self.d, open=[o for o in self.d["open"] if o["entry"] != e])
        self.assertTrue(any(e in x for x in b.check_open(d, self.files)))
        d = dict(self.d, corroboration=[dict(r, status="corroborated") if r["entry"] == e else r for r in self.d["corroboration"]])
        self.assertTrue(any("is listed and is established" in x for x in b.check_open(d, self.files)))

    def test_plant_a_tool_without_a_state_off_the_list(self):
        r = next(r for r in self.d["reasons"] if r["state"] == "not-judged")
        page = self.files["not-established.md"]
        why = "<td>%s</td></tr>" % b.md_inline(b.esc(r["why"]))
        self.assertIn(why, page)
        for wrong in (page.replace(why, "<td></td></tr>"), page.split("<tr><td>")[0]):
            self.assertTrue(any("%s/" % r["measure"] in x for x in b.check_open(self.d, dict(self.files, **{"not-established.md": wrong}))))
        dropped = [dict(x, state="checked-agrees") if (x["measure"], x["tool"]) == (r["measure"], r["tool"]) else x for x in self.d["capabilities"]]
        self.assertTrue(any("are listed as not judged" in x for x in b.check_open(dict(self.d, capabilities=dropped), self.files)))

    def page_of(self, m):
        c = next(x["concept"] for x in self.d["measures"] if x["id"] == m)
        return next(p for p in self.files if p.startswith("measures/") and p.endswith(f"/{c}.md"))

    def test_plant_a_page_without_the_line(self):
        there = {x["state"] for x in self.d["standing"].values()}
        # these stand on no measure today: each of their entries has a neighbour that carries the measure
        self.assertLessEqual(set(b.NOT_ESTABLISHED) - there, {"covered_elsewhere", "limit_established", "no_work", "nothing_checked"})
        for state in there & set(b.NOT_ESTABLISHED):
            m = next(m for m, x in self.d["standing"].items() if x["state"] == state)
            p = self.page_of(m)
            for gone in (f"**{b.NOT_ESTABLISHED[state]}** ", ):
                wrong = dict(self.files, **{p: self.files[p].replace(gone, "")})
                self.assertTrue(any(p in e for e in b.check_pages(self.d, wrong)), (state, m))

    def test_plant_the_line_on_an_established_measure(self):
        m = next(m for m, x in self.d["standing"].items() if x["state"] == "established" and not x["unsettled"])
        p, a = self.page_of(m), "{#%s}\n" % b.slug(m)
        wrong = dict(self.files, **{p: self.files[p].replace(a, a + "\n**Not established: one source.** x\n")})
        self.assertTrue(any(p in e for e in b.check_pages(self.d, wrong)))

    def test_plant_an_agreement_on_one_source(self):
        m = next(m for m, x in self.d["standing"].items() if x["state"] == "one_source" and not x["waits"])
        d = dict(self.d, capabilities=[{"measure": m, "tool": "networkx", "state": "checked-agrees"}])
        self.assertEqual(len(b.check_standing(d)), 1)

    def test_an_unconfirmed_reading_is_said(self):
        text = self.files[self.page_of("pn_centrality")]
        self.assertIn("**Not established for directed networks.**", text)
        self.assertIn("Everett and Borgatti (2014)", text)


if __name__ == "__main__":
    unittest.main()
