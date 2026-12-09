"""Every reader on a small input written here, against the graph worked out by hand; every
reader is deterministic (two reads give the same canonical form)."""
import gzip
import io
import sys
import tarfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from catalogue import bundle, readers  # noqa: E402
from catalogue.graph import fixture_sha256  # noqa: E402


def zipped(members: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for k, v in members.items():
            z.writestr(k, v)
    return buf.getvalue()


def targz(members: dict) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for k, v in members.items():
            info = tarfile.TarInfo(k)
            if v is None:
                info.type = tarfile.DIRTYPE
                t.addfile(info)
            else:
                info.size = len(v)
                t.addfile(info, io.BytesIO(v))
    return buf.getvalue()


def xlsx(rows: list[list]) -> bytes:
    """A one-sheet workbook ('S') with inline strings and numbers."""
    def col(j):
        s = ""
        j += 1
        while j:
            j, r = divmod(j - 1, 26)
            s = chr(65 + r) + s
        return s
    xml = ['<?xml version="1.0"?><worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>']
    for i, r in enumerate(rows):
        xml.append(f'<row r="{i + 1}">')
        for j, v in enumerate(r):
            ref = f"{col(j)}{i + 1}"
            if v is None:
                continue
            if isinstance(v, str):
                xml.append(f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>')
            else:
                xml.append(f'<c r="{ref}"><v>{v}</v></c>')
        xml.append("</row>")
    xml.append("</sheetData></worksheet>")
    wb = ('<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
          'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          '<sheet name="S" sheetId="1" r:id="rId1"/></sheets></workbook>')
    rels = ('<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="x"/></Relationships>')
    return zipped({"xl/workbook.xml": wb, "xl/_rels/workbook.xml.rels": rels,
                   "xl/worksheets/sheet1.xml": "".join(xml)})


def edges(g):
    return [(g.ids[a], g.ids[b]) for a, b in g.edges]


class Readers(unittest.TestCase):
    def read(self, conv, files, params=None):
        g = readers.read(conv, files, params or {})
        g2 = readers.read(conv, files, params or {})
        self.assertEqual(fixture_sha256(g), fixture_sha256(g2))
        return g

    def test_registry_complete(self):
        for conv, (fn, ver) in readers.READERS.items():
            self.assertTrue(callable(fn) and isinstance(ver, int) and ver >= 1, conv)
            self.assertTrue(hasattr(self, f"test_{conv}"), f"no test for reader {conv}")

    def test_census_adjacency(self):
        data = b'"A County, X"\t01001\t"A County, X"\t01001\n\t\t"B County, X"\t01003\n"B County, X"\t01003\t"A County, X"\t01001\n'
        g = self.read("census_adjacency", {"f": data})
        self.assertEqual((g.ids, edges(g), g.directed), (["01001", "01003"], [("01001", "01003")], False))

    def test_openflights_routes(self):
        data = b"2B,410,AER,2965,KZN,2990,,0,CR2\n2B,410,ASF,2966,KZN,2990,,0,CR2\nXX,1,\\N,1,KZN,2,,0,X\n2C,411,AER,2965,KZN,2990,,0,CR2\n"
        g = self.read("openflights_routes", {"f": data})
        self.assertEqual(edges(g), [("AER", "KZN"), ("ASF", "KZN"), ("AER", "KZN")])
        self.assertEqual(g.ids, ["AER", "ASF", "KZN"])

    def test_clickstream(self):
        data = gzip.compress("a\tb\tlink\t12\nother-search\tb\texternal\t50\nb\tć\tlink\t10\nb\ta\tother\t30\n".encode())
        g = self.read("clickstream", {"f": data})
        self.assertEqual(edges(g), [("a", "b"), ("b", "ć")])
        self.assertEqual(g.weights, [12.0, 10.0])
        self.assertEqual(len(self.read("clickstream", {"f": data}, {"min_clicks": 11}).edges), 1)

    def test_wikidata_borders(self):
        u = "http://www.wikidata.org/entity/"
        data = (f"c,cLabel,native,borders\n{u}Q1,Aland,Åland,{u}Q2 {u}Q9\n{u}Q2,Bland,,{u}Q1\n{u}Q3,Isle,,\n").encode()
        g = self.read("wikidata_borders", {"f": data})
        self.assertEqual(g.ids, ["Q1", "Q2", "Q3"])
        self.assertEqual(edges(g), [("Q1", "Q2"), ("Q2", "Q1")])
        self.assertEqual(g.node_columns["native_label"], ["Åland", None, None])

    def test_census_state_migration(self):
        st = ["Alabama", "Alaska", "Arizona"]
        rows = [["Table"], ["Current residence", None, None] + sum([[s, None] for s in st], []),
                [None] * 9, ["Alabama", 100, 5, None, None, 7, 2, 3, 1],
                ["Alaska", 50, 4, 11, 3, None, None, "N/A", None], ["Total", 1, 1, 1, 1, 1, 1, 1, 1]]
        # origin columns start at 3 (estimate, moe); same-state movers in column 1
        rows[1] = ["Current residence", "Same state", None] + sum([[s, None] for s in st], [])
        g = self.read("census_state_migration", {"f": xlsx(rows)}, {"states": st, "same_state_column": 1})
        self.assertEqual(g.ids, st)
        self.assertEqual(sorted(zip(edges(g), g.weights)), sorted([
            (("Alaska", "Alabama"), 7), (("Arizona", "Alabama"), 3), (("Alabama", "Alabama"), 100),
            (("Alabama", "Alaska"), 11), (("Alaska", "Alaska"), 50)]))

    def test_census_commuting(self):
        rows = [["head"], ["01", "001", "A", "B", "001", "001", "A", "B", 100, 10],
                ["01", "001", "A", "B", "006", "037", "C", "D", 5, 2],
                ["01", "001", "A", "B", "500", "000", "Abroad", "", 7, 1]]
        cols = {"res_state": 0, "res_county": 1, "work_state": 4, "work_county": 5, "workers": 8, "moe": 9}
        g = self.read("census_commuting", {"f": xlsx(rows)}, {"columns": cols, "first_row": 1})
        self.assertEqual(edges(g), [("01001", "01001"), ("01001", "06037")])
        self.assertEqual(g.weights, [100, 5])
        self.assertEqual(g.edge_columns["moe"], [10, 2])

    def test_bea_use_table(self):
        rows = [["title"], [None, "Commodities/Industries", "111CA", "211", "T001", "F010"],
                ["IOCode", "Name", "Farms", "Oil", "Total", "PCE"],
                ["111CA", "Farms", 10, "...", 99, 5], ["211", "Oil", 0, 7, 99, 1], ["Used", "Scrap", -1, 2, 1, 1]]
        book = xlsx(rows)
        g = self.read("bea_use_table", {"z": zipped({"use.xlsx": book})}, {"member": "use.xlsx", "sheet": "S"})
        self.assertEqual(g.ids, ["111CA", "211"])
        self.assertEqual(list(zip(edges(g), g.weights)), [(("111CA", "111CA"), 10), (("211", "111CA"), 0), (("211", "211"), 7)])

    def test_chilean_multiplex(self):
        m = lambda s: s.encode()  # noqa: E731
        files = {"TI.txt": m("0 1 0\n0 0 1\n1 0 0\n"), "P.txt": m("0 0 0\n1 0 0\n0 0 0\n"), "N.txt": m("0 0 1\n0 0 0\n0 0 0\n")}
        g = self.read("chilean_multiplex", files, {"layers": [["TI.txt", "TI", 1], ["P.txt", "NTIpos", 1], ["N.txt", "NTIneg", -1]]})
        self.assertEqual(edges(g), [("1", "2"), ("2", "3"), ("3", "1"), ("2", "1"), ("1", "3")])
        self.assertEqual(g.weights, [1, 1, 1, 1, -1])
        self.assertEqual(g.edge_columns["layer"], ["TI", "TI", "TI", "NTIpos", "NTIneg"])

    def test_dryad_bipartite_seasons(self):
        files = {"Early.csv": b"plant,bee,fly\nRosa,2,0\nLilium,0,1\n", "Late.csv": b"plant,bee\nRosa,3\n"}
        g = self.read("dryad_bipartite_seasons", files, {"seasons": ["early", "late"]})
        self.assertEqual(g.ids, ["P:Rosa", "P:Lilium", "V:bee", "V:fly"])
        self.assertEqual(g.types, [0, 0, 1, 1])
        self.assertEqual(list(zip(edges(g), g.weights, g.edge_columns["layer"])),
                         [(("P:Rosa", "V:bee"), 2, "early"), (("P:Lilium", "V:fly"), 1, "early"), (("P:Rosa", "V:bee"), 3, "late")])

    def test_glottolog_tree(self):
        langs = ("ID,Name,Macroarea,Latitude,Longitude,Glottocode,ISO639P3code,Level,Countries,Family_ID,Language_ID\n"
                 "fam1,Fam,,,,fam1,,family,,,\nsub1,Sub,,,,sub1,,family,,fam1,\nlan1,Võro,,57.8,27.0,lan1,,language,,fam1,\n"
                 "iso1,Isolate,,,,iso1,,language,,,\n")
        vals = ("ID,Language_ID,Parameter_ID,Value,Code_ID,Comment,Source,codeReference\n"
                "sub1-classification,sub1,classification,fam1,,,,\nlan1-classification,lan1,classification,fam1/sub1,,,,\n")
        files = {"languages.csv": langs.encode(), "values.csv": vals.encode()}
        g = self.read("glottolog_tree", files, {"family": "fam1"})
        self.assertEqual((g.ids, edges(g)), (["fam1", "sub1", "lan1"], [("sub1", "fam1"), ("lan1", "sub1")]))
        self.assertEqual(g.node_columns["latitude"], [None, None, 57.8])
        self.assertEqual(self.read("glottolog_tree", files, {"family": None}).n, 4)

    def test_ncbi_taxdump(self):
        nodes = "1\t|\t1\t|\tno rank\t|\n2\t|\t1\t|\tsuperkingdom\t|\n5\t|\t2\t|\tgenus\t|\n7\t|\t5\t|\tspecies\t|\n9\t|\t1\t|\tgenus\t|\n"
        names = "1\t|\troot\t|\t\t|\tscientific name\t|\n5\t|\tHomo\t|\t\t|\tscientific name\t|\n5\t|\tman\t|\t\t|\tcommon name\t|\n"
        z = zipped({"nodes.dmp": nodes, "names.dmp": names})
        g = self.read("ncbi_taxdump", {"t": z}, {"clade": "5"})
        self.assertEqual(g.ids, ["1", "2", "5", "7"])
        self.assertEqual(edges(g), [("2", "1"), ("5", "2"), ("7", "5")])
        self.assertEqual(g.node_columns["name"], ["root", None, "Homo", None])
        self.assertEqual(self.read("ncbi_taxdump", {"t": z}, {"clade": None}).n, 5)

    def test_obo(self):
        obo = ("format-version: 1.2\n\n[Term]\nid: GO:1\nnamespace: bp\n\n[Term]\nid: GO:2\nnamespace: bp\nis_a: GO:1 ! one\n"
               "relationship: part_of GO:1\n\n[Term]\nid: GO:3\nis_obsolete: true\nis_a: GO:1\n\n[Typedef]\nid: part_of\n")
        g = self.read("obo", {"o": obo.encode()}, {"relations": ["is_a", "part_of"]})
        self.assertEqual(g.ids, ["GO:1", "GO:2"])
        self.assertEqual(list(zip(edges(g), g.edge_columns["layer"])), [(("GO:2", "GO:1"), "is_a"), (("GO:2", "GO:1"), "part_of")])

    def test_senate_votes(self):
        def vote(k, casts):
            ms = "".join(f"<member><lis_member_id>{m}</lis_member_id><party>{p}</party><state>XX</state>"
                         f"<vote_cast>{c}</vote_cast></member>" for m, p, c in casts)
            return (f"<roll_call_vote><congress>119</congress><session>1</session><vote_number>{k}</vote_number>"
                    f"<question>On Passage</question><members>{ms}</members></roll_call_vote>").encode()
        files = {"v1.xml": vote(1, [("S1", "D", "Yea"), ("S2", "R", "Nay")]),
                 "v2.xml": vote(2, [("S1", "D", "Not Voting"), ("S2", "R", "Yea")])}
        g = self.read("senate_votes", files)
        self.assertEqual(g.ids, ["S1", "S2", "vote:119-1-1", "vote:119-1-2"])
        self.assertEqual(g.weights, [1, -1, 0, 1])
        self.assertEqual(g.types, [0, 0, 1, 1])

    def test_house_votes(self):
        def roll(k, casts):
            rv = "".join(f'<recorded-vote><legislator name-id="{m}" party="{p}" state="XX">N</legislator><vote>{c}</vote></recorded-vote>'
                         for m, p, c in casts)
            return (f"<rollcall-vote><vote-metadata><congress>118</congress><session>1st</session>"
                    f"<rollcall-num>{k}</rollcall-num><vote-question>Q</vote-question></vote-metadata>"
                    f"<vote-data>{rv}</vote-data></rollcall-vote>").encode()
        files = {"roll001.xml": roll(1, [("A1", "R", "Aye"), ("B2", "D", "No")]), "roll002.xml": roll(2, [("A1", "R", "Present")]),
                 "roll003.xml": roll(3, [("A1", "R", "Jeffries")]).replace(b"<vote-question>Q<", b"<vote-question>Election of the Speaker<")}
        g = self.read("house_votes", files)
        self.assertEqual(g.ids, ["A1", "B2", "roll:118-1st-1", "roll:118-1st-2"])
        self.assertEqual(g.weights, [1, -1, 0])

    def test_matpower_case(self):
        m = ("function mpc = c\nmpc.bus = [\n\t1\t3\t0\t0\t0\t0\t1\t1\t0\t230\t1\t1.1\t0.9;\n\t7\t1\t0\t0\t0\t0\t2\t1\t0\t115\t1\t1.1\t0.9;\n];\n"
             "%% branch\nmpc.branch = [\n\t1\t7\t0.01\t-0.05\t0\t0\t0\t0\t0\t0\t1\t-360\t360;\n\t7\t1\t0.02\t0.1\t0\t0\t0\t0\t0\t0\t1\t-360\t360;\n];\n")
        g = self.read("matpower_case", {"c.m": m.encode()}, {"weight": "x"})
        self.assertEqual((g.ids, edges(g), g.weights), (["1", "7"], [("1", "7"), ("7", "1")], [-0.05, 0.1]))
        self.assertEqual(g.node_columns["area"], [1, 2])

    def test_osm_streets(self):
        osm = ('<osm><node id="1" lat="0" lon="0"/><node id="2" lat="0" lon="0"/><node id="3" lat="0" lon="0"/>'
               '<node id="4" lat="0" lon="0"/><way id="10"><nd ref="1"/><nd ref="2"/><nd ref="3"/><tag k="highway" v="residential"/>'
               '<tag k="name" v="Ránargata"/></way><way id="11"><nd ref="2"/><nd ref="4"/><tag k="highway" v="primary"/>'
               '<tag k="oneway" v="yes"/></way><way id="12"><nd ref="3"/><nd ref="4"/><tag k="highway" v="footway"/></way></osm>')
        g = self.read("osm_streets", {"o": osm.encode()}, {"highway": ["residential", "primary"]})
        self.assertEqual(edges(g), [("1", "2"), ("2", "1"), ("2", "3"), ("3", "2"), ("2", "4")])
        self.assertEqual(g.weights, [1, 1, 1, 1, 1])
        self.assertEqual(g.edge_columns["name"][0], "Ránargata")

    def test_string_links(self):
        head = "protein1 protein2 neighborhood fusion cooccurence coexpression experimental database textmining combined_score\n"
        rows = "a b 0 0 0 50 0 0 400 420\nb a 0 0 0 50 0 0 400 420\na c 0 0 0 0 0 0 150 150\nc b 1 0 0 0 0 900 0 900\n"
        g = self.read("string_links", {"s": gzip.compress((head + rows).encode())}, {"min_score": 400})
        self.assertEqual(edges(g), [("a", "b")])
        self.assertEqual(g.weights, [420])
        self.assertEqual(g.edge_columns["textmining"], [400])

    def test_biogrid_tab2(self):
        head = "#BioGRID Interaction ID\tEntrez Gene Interactor A\tEntrez Gene Interactor B\tExperimental System\tExperimental System Type\n"
        rows = "1\t10\t20\tTwo-hybrid\tphysical\n2\t10\t20\tAffinity\tphysical\n3\t30\t30\tSynthetic Lethality\tgenetic\n"
        z = zipped({"org.tab2.txt": head + rows})
        g = self.read("biogrid_tab2", {"z": z}, {"member": "org.tab2.txt"})
        self.assertEqual(edges(g), [("10", "20"), ("10", "20"), ("30", "30")])
        self.assertEqual(g.edge_columns["layer"], ["physical", "physical", "genetic"])

    def test_clics_gml(self):
        gml = ('graph [\n  node [\n    id 0\n    ID "12"\n    Gloss "EARTH (SOIL)"\n    Semanticfield "World"\n    Category "Thing"\n  ]\n'
               '  node [\n    id 1\n    ID "7"\n    Gloss "DUST"\n    Semanticfield "World"\n    Category "Thing"\n  ]\n'
               '  edge [\n    source 1\n    target 0\n    words "a;b"\n    WordWeight 9\n    FamilyWeight 3\n    LanguageWeight 8\n  ]\n]\n')
        g = self.read("clics_gml", {"c": zipped({"graphs/n.gml": gml})}, {"weight": "FamilyWeight"})
        self.assertEqual((g.ids, edges(g), g.weights), (["12", "7"], [("7", "12")], [3]))
        self.assertEqual(g.edge_columns["WordWeight"], [9])

    def test_matrix_market(self):
        mm = b"%%MatrixMarket matrix coordinate real symmetric\n% c\n3 3 4\n1 1 2.5\n2 1 -1\n3 2 -1\n3 3 4\n"
        g = self.read("matrix_market", {"t": targz({"x/x.mtx": mm})}, {"member": "x/x.mtx"})
        self.assertFalse(g.directed)
        self.assertEqual((edges(g), g.weights), ([("1", "1"), ("2", "1"), ("3", "2"), ("3", "3")], [2.5, -1.0, -1.0, 4.0]))
        pat = b"%%MatrixMarket matrix coordinate pattern general\n2 2 1\n1 2\n"
        g = self.read("matrix_market", {"t": targz({"p.mtx": pat})}, {"member": "p.mtx"})
        self.assertTrue(g.directed)
        self.assertIsNone(g.weights)

    def test_hemibrain_roi(self):
        t = targz({"d": None, "d/traced-neurons.csv": b"bodyId,type,instance\n1,KC,KC_R\n2,PN,PN_R\n",
                   "d/traced-roi-connections.csv": b"bodyId_pre,bodyId_post,roi,weight\n1,2,CA(R),5\n2,1,LH(R),3\n2,2,CA(R),1\n",
                   "d/traced-total-connections.csv": b"bodyId_pre,bodyId_post,weight\n1,2,9\n"})
        g = self.read("hemibrain_roi", {"h": t}, {"roi": "CA(R)"})
        self.assertEqual((edges(g), g.weights), ([("1", "2"), ("2", "2")], [5, 1]))
        self.assertEqual(g.node_columns["type"], ["KC", "PN"])

    def test_copenhagen(self):
        files = {"calls.csv": b"timestamp,caller,callee,duration\n10,1,2,30\n20,2,1,-1\n",
                 "sms.csv": b"timestamp,sender,recipient\n5,3,1\n", "fb_friends.csv": b"# user_a,user_b\n1,3\n",
                 "genders.csv": b"user,female\n1,0\n4,1\n"}
        g = self.read("copenhagen", files)
        self.assertEqual(g.ids, ["1", "2", "3", "4"])
        self.assertEqual(g.edge_columns["layer"], ["calls", "calls", "sms", "fb"])
        self.assertEqual(g.weights, [30, -1, 1, 1])
        self.assertEqual(g.node_columns["female"], ["0", None, None, "1"])


class Bundles(unittest.TestCase):
    def test_reader_input_from_bundle(self):
        files = [("a.csv", b"x"), ("b.csv", b"y")]
        self.assertEqual(bundle.members(bundle.make(files)), dict(files))


if __name__ == "__main__":
    unittest.main()
