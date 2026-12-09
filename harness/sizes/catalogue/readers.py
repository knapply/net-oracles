"""Readers: the verified bytes of a network's source files -> a catalogue Graph (graph.py).

Each reader is `fn(files, params) -> Graph`, where `files` maps the entry's file names
(source.files[].name) to their bytes and `params` is the entry's derivation.params. A reader is
deterministic: the same bytes and parameters give the same Graph on every platform (standard
library only; numbers are parsed with int() and float(), never computed with transcendental
functions). READERS maps a converter name to (function, version); the version is recorded in
an entry and bumped whenever the reader's output for some input changes, which makes the
entry's fixture_sha256 change too (so a new variant is due).

The three readers of the first real networks (census_adjacency, openflights_routes,
clickstream) number nodes in sorted label order, as the fixtures already judged were built;
the newer readers keep the source's own node order.
"""
from __future__ import annotations

import csv
import gzip
import io
import re
import tarfile
import xml.etree.ElementTree as ET
import zipfile

from .graph import Graph, nfc


class Builder:
    """Collects nodes (by published id, in first-appearance order) and edge rows."""

    def __init__(self):
        self.ids: list[str] = []
        self.pos: dict[str, int] = {}
        self.edges: list[tuple[int, int]] = []

    def node(self, x) -> int:
        x = nfc(str(x).strip())
        i = self.pos.get(x)
        if i is None:
            i = self.pos[x] = len(self.ids)
            self.ids.append(x)
        return i

    def edge(self, a, b) -> int:
        self.edges.append((self.node(a), self.node(b)))
        return len(self.edges) - 1


def _text(data: bytes) -> str:
    t = data.decode("utf-8-sig")
    return t.replace("\r\n", "\n").replace("\r", "\n")


def _clean(s):
    """A string value with tabs and line breaks turned into spaces, NFC; None stays None."""
    if s is None:
        return None
    return nfc(re.sub(r"[\t\r\n]+", " ", str(s)).strip())


# ----------------------------------------------------------- the first three (sorted labels)

def _sorted_graph(pairs, directed, weights=None, weight_name=None) -> Graph:
    labels = sorted({x for p in pairs for x in p})
    pos = {x: i for i, x in enumerate(labels)}
    return Graph(ids=[nfc(x) for x in labels], edges=[(pos[a], pos[b]) for a, b in pairs],
                 directed=directed, weights=weights, weight_name=weight_name)


def read_census_adjacency(files, params) -> Graph:
    """US Census county adjacency (tab separated; a county's neighbours on following lines)."""
    (data,) = files.values()
    pairs, current = set(), None
    for row in csv.reader(io.StringIO(data.decode("utf-8", "replace")), delimiter="\t"):
        if len(row) < 4:
            continue
        if row[1].strip():
            current = row[1].strip()
        nbr = row[3].strip()
        if current and nbr and nbr != current:
            pairs.add((min(current, nbr), max(current, nbr)))
    return _sorted_graph(sorted(pairs), False)


def read_openflights_routes(files, params) -> Graph:
    (data,) = files.values()
    pairs = []
    for row in csv.reader(io.StringIO(data.decode("utf-8", "replace"))):
        if len(row) >= 6 and row[2] and row[4] and row[2] != "\\N" and row[4] != "\\N":
            pairs.append((row[2], row[4]))
    return _sorted_graph(pairs, True)


def read_clickstream(files, params) -> Graph:
    (data,) = files.values()
    pairs, weights = [], []
    floor = int(params.get("min_clicks", 1))
    with gzip.open(io.BytesIO(data), "rt", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            parts = line.rstrip("\n").split("\t")
            if len(parts) == 4 and parts[2] == "link" and int(parts[3]) >= floor:
                pairs.append((parts[0], parts[1]))
                weights.append(float(parts[3]))
    return _sorted_graph(pairs, True, weights, "clicks")


# ------------------------------------------------------------------ Wikidata

def read_wikidata_borders(files, params) -> Graph:
    """SPARQL CSV result with columns c, cLabel, native, borders (space-separated entity URIs):
    one node per row (Q-id), one directed edge c -> n per listed neighbour."""
    (data,) = files.values()
    rows = list(csv.DictReader(io.StringIO(_text(data))))
    b = Builder()
    qid = lambda u: u.rsplit("/", 1)[-1]  # noqa: E731
    label, native = [], []
    for r in rows:
        b.node(qid(r["c"]))
        label.append(_clean(r["cLabel"]))
        native.append(_clean(r.get("native")) or None)
    known = set(b.ids)
    for r in rows:
        for nb in (r.get("borders") or "").split():
            if qid(nb) in known:
                b.edge(qid(r["c"]), qid(nb))
    g = Graph(b.ids, b.edges, True, node_columns={"label": label, "native_label": native})
    return g


# ------------------------------------------------------------------ Census xlsx tables

def _num(v):
    """A table cell as a number, or None for blanks and suppression marks."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return v
    s = str(v).strip().replace(",", "")
    if re.fullmatch(r"-?[0-9]+", s):
        return int(s)
    try:
        return float(s)
    except ValueError:
        return None


def read_census_state_migration(files, params) -> Graph:
    """Census State-to-State Migration Flows table (xlsx): one sheet; destinations as rows (current
    residence), origins as column groups (estimate, MOE) named on a header row."""
    from . import xlsx
    (data,) = files.values()
    sheet = params.get("sheet") or xlsx.sheets(data)[0]
    rows = xlsx.read(data, sheet)
    states = params["states"]
    # the header row naming the origin states
    hdr_i = next(i for i, r in enumerate(rows) if sum(1 for v in r if isinstance(v, str) and _clean(v) in states) >= min(40, len(states)))
    hdr = rows[hdr_i]
    origin_col = {}
    for j, v in enumerate(hdr):
        s = _clean(v) if isinstance(v, str) else None
        if s in states and s not in origin_col:
            origin_col[s] = j
    b = Builder()
    for s in states:
        b.node(s)
    weights, moe = [], []
    loop_col = params.get("same_state_column")
    for r in rows[hdr_i + 1:]:
        dest = _clean(r[0]) if isinstance(r[0], str) else None
        if dest not in states:
            continue
        for s in states:
            j = origin_col.get(s)
            if j is None:
                continue
            if s == dest:
                continue
            est = _num(r[j])
            if est is None:
                continue
            b.edge(s, dest)
            weights.append(est)
            moe.append(_num(r[j + 1]) if j + 1 < len(r) else None)
        if loop_col is not None:
            est = _num(r[loop_col])
            if est is not None:
                b.edge(dest, dest)
                weights.append(est)
                moe.append(_num(r[loop_col + 1]))
    return Graph(b.ids, b.edges, True, weights, "movers", edge_columns={"moe": moe})


def read_census_commuting(files, params) -> Graph:
    """Census county-to-county commuting flows (table1.xlsx): one row per (residence county,
    workplace county) with state and county FIPS codes, workers and margin of error."""
    from . import xlsx
    (data,) = files.values()
    sheet = params.get("sheet") or xlsx.sheets(data)[0]
    rows = xlsx.read(data, sheet)
    c = params["columns"]          # 0-based column numbers
    b = Builder()
    weights, moe = [], []
    for r in rows[params["first_row"]:]:
        if len(r) <= max(c.values()):
            continue
        rs, rc, ws, wc = (r[c["res_state"]], r[c["res_county"]], r[c["work_state"]], r[c["work_county"]])
        if not all(isinstance(x, str) and x.strip().isdigit() for x in (rs, rc, ws, wc)):
            continue
        ws_ = ws.strip()
        if len(ws_) == 3:              # workplace state given as 3 digits ('006'); foreign: not a state
            if not ws_.startswith("0"):
                continue
            ws_ = ws_[1:]
        w = _num(r[c["workers"]])
        if w is None:
            continue
        b.edge(rs.strip().zfill(2) + rc.strip().zfill(3), ws_.zfill(2) + wc.strip().zfill(3))
        weights.append(w)
        moe.append(_num(r[c["moe"]]))
    return Graph(b.ids, b.edges, True, weights, "workers", edge_columns={"moe": moe})


# ------------------------------------------------------------------ BEA use table

def read_bea_use_table(files, params) -> Graph:
    """BEA input-output use table (an xlsx inside the AllTablesIO archive): commodities as rows,
    industries as columns; edge commodity -> industry for every row whose code is an industry."""
    from . import xlsx
    (data,) = files.values()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        book = z.read(params["member"])
    rows = xlsx.read(book, params["sheet"])
    hi = next(i for i, r in enumerate(rows) if r and r[0] == "IOCode")
    codes = rows[hi - 1]               # the row above the names holds the industry codes
    first = next(j for j, v in enumerate(codes) if isinstance(v, str) and j >= 2)
    ind = []
    for j in range(first, len(codes)):
        v = codes[j]
        if not isinstance(v, str) or not v.strip():
            break
        if rows[hi][j] is None:
            break
        ind.append((j, v.strip()))
    # the industries end at the first total column ('T001')
    cut = next((k for k, (_, v) in enumerate(ind) if v.startswith("T0")), len(ind))
    ind = ind[:cut]
    industries = {v for _, v in ind}
    b = Builder()
    names = []
    for _, v in ind:
        b.node(v)
        names.append(_clean(rows[hi][_]))
    weights = []
    for r in rows[hi + 1:]:
        code = r[0].strip() if isinstance(r[0], str) else None
        if code not in industries:
            continue
        for j, v in ind:
            x = r[j]
            if x is None or (isinstance(x, str) and x.strip() in ("...", "")):
                continue
            x = _num(x)
            if x is None:
                continue
            b.edge(code, v)
            weights.append(x)
    return Graph(b.ids, b.edges, True, weights, "value", node_columns={"name": names})


# ------------------------------------------------------------------ ecology (Dryad)

def _matrix_rows(data: bytes):
    out = []
    for line in _text(data).split("\n"):
        parts = line.split()
        if parts:
            out.append(parts)
    return out


def read_chilean_multiplex(files, params) -> Graph:
    """Kéfi et al. Chilean web: three square matrices (rows act on columns), whitespace
    separated; the first row and column hold species ids when they are not numbers."""
    layers = params.get("layers", [["chilean_TI.txt", "TI", 1], ["chilean_NTIpos.txt", "NTIpos", 1],
                                    ["chilean_NTIneg.txt", "NTIneg", -1]])
    b = Builder()
    weights, layer = [], []
    mats = {}
    for fname, lname, sign in layers:
        rows = _matrix_rows(files[fname])
        mats[fname] = rows
    first = mats[layers[0][0]]
    labelled = not re.fullmatch(r"-?[0-9.]+", first[0][0])
    if labelled:
        names = [_clean(x).strip('"') for x in first[0][1:]]
    else:
        names = [str(i + 1) for i in range(len(first))]
    for x in names:
        b.node(x)
    for fname, lname, sign in layers:
        rows = mats[fname]
        body = rows[1:] if labelled else rows
        for i, r in enumerate(body):
            vals = r[1:] if labelled else r
            if len(vals) != len(names):
                raise ValueError(f"{fname}: row {i} has {len(vals)} values for {len(names)} species")
            for j, v in enumerate(vals):
                x = float(v)
                if x != 0:
                    b.edge(names[i], names[j])
                    weights.append(sign * (int(x) if x.is_integer() else x))
                    layer.append(lname)
    return Graph(b.ids, b.edges, True, weights, "sign", edge_columns={"layer": layer})


def read_dryad_bipartite_seasons(files, params) -> Graph:
    """Plant by visitor count matrices, one CSV per season (first column: plant; header: visitors).
    Edge plant -> visitor per nonzero cell, layer = season, time = season index."""
    seasons = params.get("seasons") or [n.rsplit(".", 1)[0] for n in files]
    b = Builder()
    plants, visitors = [], []
    tables = []
    for k, (fname, data) in enumerate(files.items()):
        rows = list(csv.reader(io.StringIO(_text(data))))
        rows = [r for r in rows if any(c.strip() for c in r)]
        tables.append((k, rows))
        for r in rows[1:]:
            p = "P:" + _clean(r[0])
            if p not in plants:
                plants.append(p)
        for v in rows[0][1:]:
            v = "V:" + _clean(v)
            if v not in visitors:
                visitors.append(v)
    for x in plants + visitors:
        b.node(x)
    weights, layer, time = [], [], []
    for k, rows in tables:
        head = ["V:" + _clean(v) for v in rows[0][1:]]
        for r in rows[1:]:
            p = "P:" + _clean(r[0])
            for j, v in enumerate(r[1:]):
                x = _num(v)
                if x:
                    b.edge(p, head[j])
                    weights.append(x)
                    layer.append(seasons[k])
                    time.append(k)
    types = [0] * len(plants) + [1] * len(visitors)
    return Graph(b.ids, b.edges, False, weights, "visits", edge_columns={"layer": layer, "time": time},
                 types=types)


# ------------------------------------------------------------------ Glottolog

def read_glottolog_tree(files, params) -> Graph:
    """Glottolog CLDF: languages.csv (nodes) and the `classification` values of values.csv
    (ancestry, '/'-separated glottocodes): edge child -> parent. params.family: a family's
    glottocode (the family and its languoids), or None for every languoid."""
    fam = params.get("family")
    langs = list(csv.DictReader(io.StringIO(_text(files["languages.csv"]))))
    keep = [r for r in langs if fam is None or r["ID"] == fam or r["Family_ID"] == fam]
    ids = {r["ID"] for r in keep}
    parent = {}
    for r in csv.DictReader(io.StringIO(_text(files["values.csv"]))):
        if r["Parameter_ID"] == "classification" and r["Language_ID"] in ids and r["Value"]:
            parent[r["Language_ID"]] = r["Value"].split("/")[-1]
    b = Builder()
    for r in keep:
        b.node(r["ID"])
    for r in keep:
        p = parent.get(r["ID"])
        if p is not None:
            if p not in ids:
                raise ValueError(f"{r['ID']}: parent {p} is not in the selection")
            b.edge(r["ID"], p)
    cols = {"name": [_clean(r["Name"]) for r in keep], "level": [r["Level"] or None for r in keep],
            "latitude": [float(r["Latitude"]) if r["Latitude"] else None for r in keep],
            "longitude": [float(r["Longitude"]) if r["Longitude"] else None for r in keep]}
    return Graph(b.ids, b.edges, True, node_columns=cols)


# ------------------------------------------------------------------ NCBI taxonomy

def _dmp(text: str):
    for line in text.split("\n"):
        if line:
            yield [f.strip() for f in line.rstrip("|").rstrip("\t").split("\t|\t")]


def read_ncbi_taxdump(files, params) -> Graph:
    """NCBI taxdump archive (nodes.dmp, names.dmp): edge taxon -> parent. params.clade: a taxid
    (the clade and its ancestors to the root), or None for every taxon. The root (1) is its own
    parent in the file; that self-reference gives no edge, so the result is a tree."""
    (data,) = files.values()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        nodes = z.read("nodes.dmp").decode("utf-8")
        names = z.read("names.dmp").decode("utf-8")
    order, parent, rank = [], {}, {}
    for f in _dmp(nodes):
        order.append(f[0])
        parent[f[0]] = f[1]
        rank[f[0]] = f[2]
    clade = params.get("clade")
    if clade is None:
        keep = set(order)
    else:
        children: dict[str, list[str]] = {}
        for t in order:
            if parent[t] != t:
                children.setdefault(parent[t], []).append(t)
        keep, stack = set(), [clade]
        while stack:
            t = stack.pop()
            keep.add(t)
            stack.extend(children.get(t, []))
        t = clade
        while parent[t] != t:
            t = parent[t]
            keep.add(t)
        keep.add(t)
    sci = {}
    for f in _dmp(names):
        if f[3] == "scientific name" and f[0] in keep:
            sci[f[0]] = _clean(f[1])
    b = Builder()
    sel = [t for t in order if t in keep]
    for t in sel:
        b.node(t)
    for t in sel:
        if parent[t] != t:
            b.edge(t, parent[t])
    return Graph(b.ids, b.edges, True,
                 node_columns={"name": [sci.get(t) for t in sel], "rank": [rank[t] for t in sel]})


# ------------------------------------------------------------------ OBO ontology

def read_obo(files, params) -> Graph:
    """OBO flat file: [Term] stanzas; edge term -> parent for is_a and for the listed
    relationship types, layer = relation. Obsolete terms are dropped."""
    (data,) = files.values()
    rels = list(params.get("relations") or ["is_a"])
    terms, cur = [], None
    for line in _text(data).split("\n"):
        line = line.strip()
        if line.startswith("["):
            cur = {"stanza": line, "id": None, "is_a": [], "rel": [], "obsolete": False, "ns": None}
            terms.append(cur)
            continue
        if cur is None or not line or line.startswith("!"):
            continue
        k, _, v = line.partition(":")
        v = v.split("!")[0].strip()
        if k == "id":
            cur["id"] = v
        elif k == "is_a":
            cur["is_a"].append(v.split()[0])
        elif k == "relationship":
            r, t = v.split()[:2]
            cur["rel"].append((r, t))
        elif k == "is_obsolete" and v == "true":
            cur["obsolete"] = True
        elif k == "namespace":
            cur["ns"] = v
    terms = [t for t in terms if t["stanza"] == "[Term]" and t["id"] and not t["obsolete"]]
    known = {t["id"] for t in terms}
    b = Builder()
    for t in terms:
        b.node(t["id"])
    layer = []
    for t in terms:
        if "is_a" in rels:
            for p in t["is_a"]:
                if p in known:
                    b.edge(t["id"], p)
                    layer.append("is_a")
        for r, p in t["rel"]:
            if r in rels and p in known:
                b.edge(t["id"], p)
                layer.append(r)
    return Graph(b.ids, b.edges, True, edge_columns={"layer": layer},
                 node_columns={"namespace": [t["ns"] for t in terms]})


# ------------------------------------------------------------------ roll-call votes

VOTE_SIGN = {"Yea": 1, "Aye": 1, "Guilty": 1, "Nay": -1, "No": -1, "Not Guilty": -1,
             "Present": 0, "Not Voting": 0, "Present, Giving Live Pair": 0}
SKIP_QUESTIONS = {"Election of the Speaker"}


def read_senate_votes(files, params) -> Graph:
    """senate.gov roll-call vote XML files: senator -> vote, +1 / -1 / 0."""
    members, votes, rows = {}, [], []
    for fname in sorted(files):
        root = ET.fromstring(files[fname])
        v = "vote:" + root.findtext("congress") + "-" + root.findtext("session") + "-" + \
            str(int(root.findtext("vote_number")))
        votes.append((v, _clean(root.findtext("question") or root.findtext("vote_question_text"))))
        for m in root.iter("member"):
            mid = m.findtext("lis_member_id")
            members.setdefault(mid, (m.findtext("party"), m.findtext("state")))
            cast = (m.findtext("vote_cast") or "").strip()
            if cast not in VOTE_SIGN:
                raise ValueError(f"{fname}: vote_cast {cast!r}")
            rows.append((mid, v, VOTE_SIGN[cast]))
    b = Builder()
    for mid in members:
        b.node(mid)
    for v, _ in votes:
        b.node(v)
    weights = []
    for mid, v, w in rows:
        b.edge(mid, v)
        weights.append(w)
    nm = len(members)
    types = [0] * nm + [1] * len(votes)
    cols = {"party": [p for p, _ in members.values()] + [None] * len(votes),
            "state": [s for _, s in members.values()] + [None] * len(votes),
            "question": [None] * nm + [q for _, q in votes]}
    return Graph(b.ids, b.edges, False, weights, "vote", node_columns=cols, types=types, hyperedge_mode=1)


def read_house_votes(files, params) -> Graph:
    """clerk.house.gov roll-call XML files: member -> roll call, +1 / -1 / 0."""
    members, votes, rows = {}, [], []
    for fname in sorted(files):
        root = ET.fromstring(files[fname])
        md = root.find("vote-metadata")
        if _clean(md.findtext("vote-question")) in SKIP_QUESTIONS:
            continue               # votes for a person (Speaker elections), not yes / no
        v = f"roll:{md.findtext('congress')}-{md.findtext('session')}-{int(md.findtext('rollcall-num'))}"
        votes.append((v, _clean(md.findtext("vote-question"))))
        for rv in root.iter("recorded-vote"):
            leg = rv.find("legislator")
            mid = leg.get("name-id")
            members.setdefault(mid, (leg.get("party"), leg.get("state")))
            cast = (rv.findtext("vote") or "").strip()
            if cast not in VOTE_SIGN:
                raise ValueError(f"{fname}: vote {cast!r}")
            rows.append((mid, v, VOTE_SIGN[cast]))
    b = Builder()
    for mid in members:
        b.node(mid)
    for v, _ in votes:
        b.node(v)
    weights = []
    for mid, v, w in rows:
        b.edge(mid, v)
        weights.append(w)
    nm = len(members)
    types = [0] * nm + [1] * len(votes)
    cols = {"party": [p for p, _ in members.values()] + [None] * len(votes),
            "state": [s for _, s in members.values()] + [None] * len(votes),
            "question": [None] * nm + [q for _, q in votes]}
    return Graph(b.ids, b.edges, False, weights, "vote", node_columns=cols, types=types, hyperedge_mode=1)


# ------------------------------------------------------------------ MATPOWER

def _mat_block(text: str, name: str) -> list[list[str]]:
    m = re.search(r"mpc\." + name + r"\s*=\s*\[(.*?)\];", text, re.S)
    if not m:
        raise ValueError(f"no mpc.{name}")
    out = []
    for line in m.group(1).split("\n"):
        line = line.split("%")[0].strip().rstrip(";").strip()
        if line:
            out.append(line.split())
    return out


def read_matpower_case(files, params) -> Graph:
    """MATPOWER case file (version 2): buses (bus number, type, ..., area, ..., baseKV) and
    branches (from, to, r, x, b, ...). One undirected edge per branch row, weight = column
    params.weight (r, x or b) parsed as written."""
    (data,) = files.values()
    text = _text(data)
    bus = _mat_block(text, "bus")
    br = _mat_block(text, "branch")
    col = {"r": 2, "x": 3, "b": 4}[params.get("weight", "x")]
    b = Builder()
    for r in bus:
        b.node(r[0])
    known = set(b.ids)
    weights, status = [], []
    for r in br:
        if r[0] not in known or r[1] not in known:
            raise ValueError(f"branch {r[0]}-{r[1]}: unknown bus")
        b.edge(r[0], r[1])
        weights.append(float(r[col]))
        status.append(int(float(r[10])))
    cols = {"type": [int(r[1]) for r in bus], "area": [int(r[6]) for r in bus], "base_kv": [float(r[9]) for r in bus]}
    return Graph(b.ids, b.edges, False, weights, params.get("weight", "x"),
                 edge_columns={"status": status}, node_columns=cols)


# ------------------------------------------------------------------ OpenStreetMap

def read_osm_streets(files, params) -> Graph:
    """OSM XML (an Overpass response): ways tagged highway (of the classes params.highway, when
    given) and their nodes. Graph nodes: end
    points of ways and OSM nodes used by two or more ways (or twice by one way), in first
    appearance. One edge per stretch of a way between consecutive graph nodes, in both
    directions unless oneway; weight = number of OSM segments in the stretch; edge column
    `name` = the street name."""
    (data,) = files.values()
    root = ET.fromstring(data)
    classes = set(params["highway"]) if params.get("highway") else None
    ways = []
    for w in root.iter("way"):
        tags = {t.get("k"): t.get("v") for t in w.findall("tag")}
        if "highway" not in tags or (classes is not None and tags["highway"] not in classes):
            continue
        refs = [nd.get("ref") for nd in w.findall("nd")]
        if len(refs) >= 2:
            ways.append((refs, tags))
    use: dict[str, int] = {}
    for refs, _ in ways:
        for r in refs:
            use[r] = use.get(r, 0) + 1
    b = Builder()
    weights, names = [], []
    for refs, tags in ways:
        cut = [0] + [i for i in range(1, len(refs) - 1) if use[refs[i]] >= 2] + [len(refs) - 1]
        ow = tags.get("oneway")
        if ow is None and tags.get("junction") == "roundabout":
            ow = "yes"
        name = _clean(tags.get("name"))
        for a, c in zip(cut, cut[1:]):
            u, v = refs[a], refs[c]
            seg = c - a
            if ow == "-1":
                u, v = v, u
            b.edge(u, v)
            weights.append(seg)
            names.append(name)
            if ow not in ("yes", "true", "1", "-1"):
                b.edge(v, u)
                weights.append(seg)
                names.append(name)
    return Graph(b.ids, b.edges, True, weights, "segments", edge_columns={"name": names})


# ------------------------------------------------------------------ STRING, BioGRID

STRING_CHANNELS = ("neighborhood", "fusion", "cooccurence", "coexpression", "experimental", "database",
                   "textmining")


def read_string_links(files, params) -> Graph:
    """STRING protein.links.detailed (gzip, space separated, header): pairs listed in both orders;
    the row with protein1 < protein2 is kept when combined_score >= params.min_score."""
    (data,) = files.values()
    floor = int(params.get("min_score", 0))
    b = Builder()
    weights = []
    ch = {c: [] for c in STRING_CHANNELS}
    with gzip.open(io.BytesIO(data), "rt", encoding="utf-8") as fh:
        head = fh.readline().split()
        idx = {c: head.index(c) for c in STRING_CHANNELS + ("combined_score",)}
        for line in fh:
            p = line.split()
            if not p or p[0] >= p[1]:
                continue
            s = int(p[idx["combined_score"]])
            if s < floor:
                continue
            b.edge(p[0], p[1])
            weights.append(s)
            for c in STRING_CHANNELS:
                ch[c].append(int(p[idx[c]]))
    return Graph(b.ids, b.edges, False, weights, "combined_score", edge_columns=ch)


def read_biogrid_tab2(files, params) -> Graph:
    """BioGRID tab2 (one member of the organism archive, or the only file): one undirected edge
    per interaction row between Entrez Gene ids; layer = Experimental System Type."""
    (data,) = files.values()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        text = z.read(params["member"]).decode("utf-8")
    lines = text.split("\n")
    head = lines[0].lstrip("#").split("\t")
    ia, ib = head.index("Entrez Gene Interactor A"), head.index("Entrez Gene Interactor B")
    it = head.index("Experimental System Type")
    b = Builder()
    layer = []
    for line in lines[1:]:
        if not line.strip():
            continue
        p = line.rstrip("\r").split("\t")
        b.edge(p[ia], p[ib])
        layer.append(p[it])
    return Graph(b.ids, b.edges, False, edge_columns={"layer": layer})


# ------------------------------------------------------------------ GML (CLICS)

_GML_TOKEN = re.compile(r'\s*(?:(\[)|(\])|("(?:[^"]*)")|([^\s\[\]"]+))', re.S)


def _gml(text: str):
    """GML as nested lists of (key, value); strings unquoted, numbers kept as text."""
    stack = [[]]
    key = None
    pos = 0
    n = len(text)
    while pos < n:
        m = _GML_TOKEN.match(text, pos)
        if not m or m.end() == pos:
            break
        pos = m.end()
        op, cl, qs, word = m.groups()
        if op:
            new = []
            stack[-1].append((key, new))
            stack.append(new)
            key = None
        elif cl:
            stack.pop()
        elif key is None:
            key = word if word is not None else qs[1:-1]
        else:
            stack[-1].append((key, qs[1:-1] if qs is not None else word))
            key = None
    return stack[0]


def read_clics_gml(files, params) -> Graph:
    (data,) = files.values()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        name = next(n for n in z.namelist() if n.endswith(".gml"))
        text = z.read(name).decode("utf-8")
    top = _gml(text)
    graph = next(v for k, v in top if k == "graph")
    nodes = [dict(v) for k, v in graph if k == "node"]
    edges = [dict(v) for k, v in graph if k == "edge"]
    gid = {nd["id"]: nd["ID"] for nd in nodes}
    b = Builder()
    for nd in nodes:
        b.node(nd["ID"])
    wname = params.get("weight", "FamilyWeight")
    others = [c for c in ("FamilyWeight", "LanguageWeight", "WordWeight") if c != wname]
    weights, cols = [], {c: [] for c in others}
    for e in edges:
        b.edge(gid[e["source"]], gid[e["target"]])
        weights.append(int(e[wname]))
        for c in others:
            cols[c].append(int(e[c]))
    ncols = {c: [_clean(nd.get(c)) for nd in nodes] for c in ("Gloss", "Semanticfield", "Category")}
    return Graph(b.ids, b.edges, False, weights, wname, edge_columns=cols, node_columns=ncols)


# ------------------------------------------------------------------ Matrix Market

def read_matrix_market(files, params) -> Graph:
    """Matrix Market coordinate file (in a .tar.gz, member params.member): nodes 1..n; one edge
    per stored entry (row, column) -> undirected for a symmetric matrix (the stored lower
    triangle, the diagonal giving self-loops), directed otherwise. Weight: the value, for a
    real or integer matrix."""
    (data,) = files.values()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        text = t.extractfile(params["member"]).read().decode("ascii")
    lines = text.split("\n")
    banner = lines[0].split()
    if banner[:3] != ["%%MatrixMarket", "matrix", "coordinate"]:
        raise ValueError(f"not a coordinate Matrix Market file: {lines[0]}")
    field, sym = banner[3], banner[4]
    k = 1
    while lines[k].startswith("%"):
        k += 1
    nr, nc, nnz = (int(x) for x in lines[k].split())
    if nr != nc:
        raise ValueError("not square")
    b = Builder()
    for i in range(1, nr + 1):
        b.node(str(i))
    weights = [] if field in ("real", "integer") else None
    for line in lines[k + 1:]:
        p = line.split()
        if not p:
            continue
        b.edges.append((int(p[0]) - 1, int(p[1]) - 1))
        if weights is not None:
            weights.append(int(p[2]) if field == "integer" else float(p[2]))
    if len(b.edges) != nnz:
        raise ValueError(f"{len(b.edges)} entries, the header says {nnz}")
    return Graph(b.ids, b.edges, sym == "general", weights, "value" if weights is not None else None)


# ------------------------------------------------------------------ hemibrain

def read_hemibrain_roi(files, params) -> Graph:
    """hemibrain exported-traced-adjacencies (tar.gz): traced-roi-connections.csv rows whose roi
    is params.roi (or traced-total-connections.csv when roi is None): edge pre -> post weighted by
    synapse count; node attributes type and instance from traced-neurons.csv for the nodes kept."""
    (data,) = files.values()
    roi = params.get("roi")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
        base = next(m.name for m in t.getmembers() if m.isdir())
        neurons = t.extractfile(f"{base}/traced-neurons.csv").read().decode("utf-8")
        conn = t.extractfile(f"{base}/traced-{'roi' if roi else 'total'}-connections.csv").read().decode("utf-8")
    b = Builder()
    weights = []
    rd = csv.reader(io.StringIO(conn))
    head = next(rd)
    ip, iq, iw = head.index("bodyId_pre"), head.index("bodyId_post"), head.index("weight")
    ir = head.index("roi") if roi else None
    for r in rd:
        if roi and r[ir] != roi:
            continue
        b.edge(r[ip], r[iq])
        weights.append(int(r[iw]))
    info = {}
    for r in csv.DictReader(io.StringIO(neurons)):
        info[r["bodyId"]] = (_clean(r["type"]) or None, _clean(r["instance"]) or None)
    cols = {"type": [info.get(x, (None, None))[0] for x in b.ids],
            "instance": [info.get(x, (None, None))[1] for x in b.ids]}
    return Graph(b.ids, b.edges, True, weights, "synapses", node_columns=cols)


# ------------------------------------------------------------------ Copenhagen

def read_copenhagen(files, params) -> Graph:
    """Copenhagen Networks Study CSVs: calls (timestamp, caller, callee, duration), sms
    (timestamp, sender, recipient), fb_friends (user_a, user_b), genders (user, female)."""
    b = Builder()

    def rows(name):
        r = list(csv.reader(io.StringIO(_text(files[name]))))
        return [x for x in r[1:] if x]

    weights, layer, time = [], [], []
    for t, a, c, d in rows("calls.csv"):
        b.edge(a, c)
        weights.append(int(d))
        layer.append("calls")
        time.append(int(t))
    for t, a, c in rows("sms.csv"):
        b.edge(a, c)
        weights.append(1)
        layer.append("sms")
        time.append(int(t))
    for a, c in rows("fb_friends.csv"):
        b.edge(a, c)
        weights.append(1)
        layer.append("fb")
        time.append(None)
    gender = {}
    for u, f in rows("genders.csv"):
        b.node(u)
        gender[b.pos[nfc(u.strip())]] = f
    return Graph(b.ids, b.edges, True, weights, "weight", edge_columns={"layer": layer, "time": time},
                 node_columns={"female": [gender.get(i) for i in range(len(b.ids))]})


READERS = {
    "census_adjacency": (read_census_adjacency, 1),
    "openflights_routes": (read_openflights_routes, 1),
    "clickstream": (read_clickstream, 1),
    "wikidata_borders": (read_wikidata_borders, 1),
    "census_state_migration": (read_census_state_migration, 1),
    "census_commuting": (read_census_commuting, 1),
    "bea_use_table": (read_bea_use_table, 1),
    "chilean_multiplex": (read_chilean_multiplex, 1),
    "dryad_bipartite_seasons": (read_dryad_bipartite_seasons, 1),
    "glottolog_tree": (read_glottolog_tree, 1),
    "ncbi_taxdump": (read_ncbi_taxdump, 1),
    "obo": (read_obo, 1),
    "senate_votes": (read_senate_votes, 1),
    "house_votes": (read_house_votes, 1),
    "matpower_case": (read_matpower_case, 1),
    "osm_streets": (read_osm_streets, 1),
    "string_links": (read_string_links, 1),
    "biogrid_tab2": (read_biogrid_tab2, 1),
    "clics_gml": (read_clics_gml, 1),
    "matrix_market": (read_matrix_market, 1),
    "hemibrain_roi": (read_hemibrain_roi, 1),
    "copenhagen": (read_copenhagen, 1),
}

# converters named by entries of later tiers whose reader is written when that tier is judged
PLANNED = {"clickstream_external", "wordnet_xml", "dblp_xml", "none"}


def read(converter: str, files: dict[str, bytes], params: dict) -> Graph:
    fn, _version = READERS[converter]
    g = fn(files, params or {})
    g.check()
    return g
