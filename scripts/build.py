#!/usr/bin/env python3
"""Generate every page of the site from data/ and validate data/ against data/schema/.

    python3 scripts/build.py          write pages
    python3 scripts/build.py --check  fail if validation fails or any generated file is stale

Standard library only.
"""
import argparse, csv, io, json, os, re, sys, statistics, collections, glob, html, hashlib, tomllib

from pathlib import Path
import defects
import excuse_kinds
import left_out_rows
import bib as bibtex
import citations
import page_text
import reasons as reason_text
import reproductions
import start_here
import sweeps
import value_trail
import word_rules

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
HARNESS = os.path.join(ROOT, "harness")  # optional; links are emitted only when it exists


# The outcomes of scripts/agreement.py under which a fixture of an entry was not compared, columns of agreement/states.csv.
UNCOMPARED = ("alone", "not_judged", "unconfirmed", "constant", "vacuous", "bound", "undefined", "notrun", "outside", "known_bug", "excluded",
              "untested", "agree_no_value", "no_value")
# The columns that the pages count or name, by file of data/. One that is not there is a page that would say 0.
NEEDED = {"agreement/states.csv": ("measure", "tool", "state", "agree", *UNCOMPARED),
          "agreement/outside.csv": ("measure", "tool", "networks"),
          "agreement/unjudged.csv": ("entry", "side", "judged_on", "unjudged_on", "networks")}


# ---------------------------------------------------------------- validation
def absent(data=None):
    """What the pages need of data/ and do not find: a file of NEEDED or a column of it. Nothing missing is read as 0."""
    errs = []
    for f, cols in NEEDED.items():
        fp = os.path.join(data or DATA, f)
        if not os.path.exists(fp):
            errs.append("data/%s is not there: a page needs it (python3 scripts/agreement.py judge writes it)" % f)
            continue
        with open(fp, newline="", encoding="utf-8") as h: head = next(csv.reader(h), [])
        lost = [c for c in cols if c not in head]
        if lost: errs.append("data/%s has no column %s: a page counts it (python3 scripts/agreement.py judge writes it)" % (f, ", ".join(lost)))
    return errs


def not_there(page, data=None):
    """The files that the page of data files names in its first column and that are not in data/."""
    errs = []
    for cell in re.findall(r"<tr><td><code>data/([^<]+)</code>", page):
        names = cell.split(", ")
        at = os.path.dirname(names[0])
        for n in [names[0]] + [os.path.join(at, x) for x in names[1:]]:
            if not glob.glob(os.path.join(data or DATA, re.sub(r"<[^>]*>|&lt;.*?&gt;", "*", n))): errs.append("data.md names data/%s, which is not there" % n)
    return errs


class Invalid(Exception):
    pass


def _type_ok(v, t):
    if t == "string": return isinstance(v, str)
    if t == "integer": return isinstance(v, int) and not isinstance(v, bool)
    if t == "number": return isinstance(v, (int, float)) and not isinstance(v, bool)
    if t == "boolean": return isinstance(v, bool)
    if t == "array": return isinstance(v, list)
    if t == "object": return isinstance(v, dict)
    if t == "null": return v is None
    raise Invalid("unknown type " + t)


def validate(v, s, path="$"):
    errs = []
    if "enum" in s and v not in s["enum"]:
        errs.append("%s: %r not in %s" % (path, v, s["enum"]))
        return errs
    if "type" in s:
        ts = s["type"] if isinstance(s["type"], list) else [s["type"]]
        if not any(_type_ok(v, t) for t in ts):
            errs.append("%s: expected %s, got %s" % (path, ts, type(v).__name__))
            return errs
    if isinstance(v, str):
        if "pattern" in s and not re.search(s["pattern"], v): errs.append("%s: %r does not match %s" % (path, v, s["pattern"]))
        if "minLength" in s and len(v) < s["minLength"]: errs.append("%s: shorter than %d" % (path, s["minLength"]))
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        if "minimum" in s and v < s["minimum"]: errs.append("%s: below %s" % (path, s["minimum"]))
    if isinstance(v, list) and "items" in s:
        for i, x in enumerate(v): errs += validate(x, s["items"], "%s[%d]" % (path, i))
    if isinstance(v, dict):
        for k in s.get("required", []):
            if k not in v: errs.append("%s: missing %s" % (path, k))
        props = s.get("properties", {})
        for k, x in v.items():
            if k in props: errs += validate(x, props[k], path + "." + k)
            elif s.get("additionalProperties") is False: errs.append("%s: unexpected field %s" % (path, k))
    return errs


def load_json(p):
    with open(os.path.join(DATA, p), encoding="utf-8") as f: return json.load(f)


def load_csv(p):
    with open(os.path.join(DATA, p), newline="", encoding="utf-8") as f: return list(csv.DictReader(f))


def load_all():
    d = {
        "tools": load_json("tools.json"), "measures": load_json("measures.json"), "concepts": load_json("concepts.json"),
        "conventions": load_json("conventions.json"), "findings": load_json("findings.json"), "withdrawn": load_json("findings_withdrawn.json"), "history": load_json("findings_history.json"),
        "capabilities": load_csv("capabilities.csv"), "results": load_csv("benchmarks/results.csv"),
        "hosted": load_csv("benchmarks/hosted.csv") if os.path.exists(os.path.join(DATA, "benchmarks", "hosted.csv")) else [],
        "hosted_env": load_json("benchmarks/hosted-environments.json") if os.path.exists(os.path.join(DATA, "benchmarks", "hosted-environments.json")) else [],
        "standing": {x["measure"]: x for x in load_json("corroboration/measures.json")},
        "open": load_json("corroboration/open.json"), "corroboration": load_csv("corroboration/entries.csv"),
        "not_computed": load_json("corroboration/not_computed.json"),
        "entries": load_csv("entries.csv"), "keys": load_csv("keys.csv"), "examples": load_json("examples.json"),
        "reasons": load_json("reasons.json"), "fixtures": load_json("fixtures.json"),
        "imported": load_json("imported.json") if os.path.exists(os.path.join(DATA, "imported.json")) else None,
        "harness_export": json.load(open(os.path.join(HARNESS, "EXPORT.json"), encoding="utf-8")) if os.path.exists(os.path.join(HARNESS, "EXPORT.json")) else None,
        "bib": bibtex.parse(open(os.path.join(DATA, "references.bib"), encoding="utf-8").read()),
        "bib_faults": bibtex.faults(open(os.path.join(DATA, "references.bib"), encoding="utf-8").read()),
    }
    d["readings"] = citations.table(citations.LIST), citations.unread()[1]
    d["vocabulary"] = load_json("definitions/_vocabulary.json")["cases"]
    d["definitions"] = {}
    for fp in sorted(glob.glob(os.path.join(DATA, "definitions", "*.json"))):
        fn = os.path.basename(fp)
        if fn.startswith("_"): continue
        d["definitions"][fn] = load_json("definitions/" + fn)
    return d


def check_data(d):
    errs = []
    sch = lambda n: load_json("schema/" + n)
    for name, f in [("tools", "tools"), ("measures", "measures"), ("concepts", "concepts"), ("conventions", "conventions"), ("findings", "findings"), ("withdrawn", "findings_withdrawn"), ("history", "findings_history"), ("reasons", "reasons"), ("fixtures", "fixtures")]:
        errs += validate(d[name], sch(f + ".schema.json"), name)
    for name, f in [("capabilities", "capabilities"), ("results", "benchmarks-results"), ("hosted", "benchmarks-hosted")]:
        s = sch(f + ".schema.json")
        for i, r in enumerate(d[name]):
            r2 = dict(r)
            for k, p in s["properties"].items():
                if p.get("type") == "integer":
                    try: r2[k] = int(r[k])
                    except ValueError: pass
            errs += validate(r2, s, "%s[%d]" % (name, i))
    entries_schema, keys_schema = sch("entries.schema.json"), sch("keys.schema.json")
    tools = {t["id"] for t in d["tools"]}; meas = {m["id"] for m in d["measures"]}; bib = set(d["bib"])
    if len(tools) != len(d["tools"]): errs.append("duplicate tool ids")
    if len(meas) != len(d["measures"]): errs.append("duplicate measure ids")
    slugs = [slug(m["id"]) for m in d["measures"]]
    if len(set(slugs)) != len(slugs): errs.append("measure anchors collide")
    cids = [c["id"] for c in d["concepts"]]
    if len(set(cids)) != len(cids): errs.append("duplicate concept ids")
    cset = set(cids)
    members = collections.Counter()
    labels = collections.Counter()
    for m in d["measures"]:
        if m["concept"] not in cset: errs.append("measure %s: unknown concept %s" % (m["id"], m["concept"]))
        members[m["concept"]] += 1
        labels[(m["concept"], m["variant"])] += 1
    for c in d["concepts"]:
        if not members[c["id"]]: errs.append("concept %s has no measures" % c["id"])
        for k in c["references"]:
            if k not in d["bib"]: errs.append("concept %s: missing bib key %s" % (c["id"], k))
    for (c, v), n in labels.items():
        if n > 1: errs.append("concept %s: variant label %r used %d times" % (c, v, n))
    seen = set()
    for r in d["capabilities"]:
        if r["measure"] not in meas: errs.append("capabilities: unknown measure " + r["measure"])
        if r["tool"] not in tools: errs.append("capabilities: unknown tool " + r["tool"])
        if (r["measure"], r["tool"]) in seen: errs.append("capabilities: duplicate %s/%s" % (r["measure"], r["tool"]))
        seen.add((r["measure"], r["tool"]))
    role = {t["id"]: t["role"] for t in d["tools"]}
    for r in d["capabilities"]:
        if role.get(r["tool"]) == "documented-only" and r["state"] != "reported-in-docs":
            errs.append("documented-only tool with checked state: %s/%s" % (r["measure"], r["tool"]))
    for m in d["measures"]:
        for k in m["references"]:
            if k not in bib: errs.append("measure %s: missing bib key %s" % (m["id"], k))
    for t in d["tools"]:
        if t["citation_key"] and t["citation_key"] not in bib: errs.append("tool %s: missing bib key" % t["id"])
    for c in d["conventions"]:
        if c["measure"] not in meas: errs.append("conventions: unknown measure " + c["measure"])
        if c["tool"] not in tools: errs.append("conventions: unknown tool " + c["tool"])
        if "reference" in c and c["reference"] not in bib: errs.append("conventions: missing bib key " + c["reference"])
    for f in d["findings"]:
        if f["tool"] not in tools: errs.append("findings: unknown tool " + f["tool"])
        if f["measure"] is not None and f["measure"] not in meas: errs.append("findings: unknown measure " + f["measure"])
        for k in f["references"]:
            if k not in bib: errs.append("findings: missing bib key " + k)
    for i in {f["id"] for f in d["findings"]} & {w["id"] for w in d["withdrawn"]}: errs.append("findings: %s is withdrawn" % i)
    ids_ = {f["id"] for f in d["findings"]} | {w["id"] for w in d["withdrawn"]}
    for h in d["history"]:
        if h["id"] not in ids_: errs.append("findings_history: unknown finding %s" % h["id"])
    errs += ["findings: " + e for e in sweeps.check(Path(ROOT))]             # a count over many graphs that no sweep prints is refused
    errs += ["findings: " + e for e in reproductions.check(d["findings"])]    # a defect without a runnable reproduction or without affected_if is refused
    for r in d["results"]:
        if r["tool"] not in tools: errs.append("benchmarks: unknown tool " + r["tool"])
    for r in d["hosted"]:
        if r["tool"] not in tools: errs.append("hosted benchmarks: unknown tool " + r["tool"])
    errs += validate(d["hosted_env"], load_json("schema/benchmarks-hosted-environments.schema.json"), "hosted_env")
    errs += hosted_from_records()
    for fx in d["fixtures"]:
        for k in fx["references"]:
            if k not in bib: errs.append("fixtures: missing bib key " + k)
    if len({fx["name"] for fx in d["fixtures"]}) != len(d["fixtures"]): errs.append("duplicate fixture names")
    errs += check_standing(d)
    for i, r in enumerate(d["entries"]):
        errs += validate(dict(r), entries_schema, "entries[%d]" % i)
        if r["measure"] not in meas: errs.append("entries: unknown measure " + r["measure"])
        if bool(r["step"]) != bool(r["tool_returns"]): errs.append("entries: %s/%s has a step or what the tool returns, not both" % (r["entry"], r["tool"]))
    for i, r in enumerate(d["keys"]):
        errs += validate(dict(r), keys_schema, "keys[%d]" % i)
        if r["measure"] and r["measure"] not in meas: errs.append("keys: unknown measure " + r["measure"])
    errs += check_reasons(d)
    errs += reason_text.problems(d["reasons"], {t["id"]: t for t in d["tools"]})
    if not errs:
        errs += ["data/%s: the states do not follow from the findings and the entries that are run (run: python3 scripts/defects.py write)" % p for p in defects.stale(Path(DATA))]
    errs += check_definitions(d)
    errs += check_imports(d)
    return errs


# Versions of the import records this build understands (data/schema/imported.schema.json,
# harness/EXPORT.json). A record of another version fails the build until it is handled here.
IMPORT_SCHEMAS = {1}
HARNESS_EXPORT_SCHEMAS = {1}


def checked_hash(rows):
    """Number and sha256 of the checked rows of capabilities.csv: one line
    measure,tool,state,agreeing,differing per row, sorted by (measure, tool)."""
    lines = sorted((r["measure"], r["tool"], r["state"], str(r["comparisons_agreeing"]), str(r["comparisons_differing"]))
                   for r in rows if r["state"].startswith("checked-"))
    text = "".join(",".join(x) + "\n" for x in lines)
    return len(lines), hashlib.sha256(text.encode("utf-8")).hexdigest()


def tree_digest(base, skip="EXPORT.json"):
    """sha256 over the sorted relative paths of every file under base (but skip) and the sha256 of its bytes."""
    h = hashlib.sha256()
    paths = []
    for dp, _dn, fns in os.walk(base):
        for fn in fns:
            rel = os.path.relpath(os.path.join(dp, fn), base).replace(os.sep, "/")
            if rel != skip: paths.append(rel)
    for rel in sorted(paths):
        h.update(rel.encode() + b"\0")
        with open(os.path.join(base, rel), "rb") as f: h.update(hashlib.sha256(f.read()).digest())
    return h.hexdigest()


def check_imports(d):
    """Generic checks of imported data: the import record's version is known and its hash
    is that of the checked rows; each tool belongs to one library and each library is
    counted once; each checked measure is linked to exactly one concept."""
    errs = []
    rec = d["imported"]
    if rec is None:
        errs.append("imported.json missing: every import writes its record")
    else:
        errs += validate(rec, load_json("schema/imported.schema.json"), "imported")
        if rec.get("schema") not in IMPORT_SCHEMAS:
            errs.append("imported.json: schema %r is not a known version %s" % (rec.get("schema"), sorted(IMPORT_SCHEMAS)))
        else:
            n, h = checked_hash(d["capabilities"])
            if rec["checked_rows"] != n or rec["content_hash"] != h:
                errs.append("imported.json: %d checked rows with hash %s.., capabilities.csv has %d with %s.. "
                            "(a checked row was edited by hand, or an import was partial)" % (rec["checked_rows"], rec["content_hash"][:12], n, h[:12]))
    hx_ = d.get("harness_export")
    if hx_ is not None:
        if hx_.get("schema") not in HARNESS_EXPORT_SCHEMAS:
            errs.append("harness/EXPORT.json: schema %r is not a known version" % hx_.get("schema"))
        elif hx_.get("tree_digest") != tree_digest(HARNESS):
            errs.append("harness/EXPORT.json: tree digest does not match harness/ (a file changed after the export)")
    lib = {t["id"]: t["library"] for t in d["tools"]}
    for t, l in sorted(lib.items()):
        if l not in lib: errs.append("tool %s: library %s is not a tool id" % (t, l))
        elif lib[l] != l: errs.append("tool %s: library %s belongs to library %s (a library is its own)" % (t, l, lib[l]))
    concept_of = collections.defaultdict(set)
    for m in d["measures"]: concept_of[m["id"]].add(m["concept"])
    for r in d["capabilities"]:
        if r["state"].startswith("checked-") and len(concept_of.get(r["measure"], ())) != 1:
            errs.append("capabilities: checked measure %s is linked to %d concepts" % (r["measure"], len(concept_of.get(r["measure"], ()))))
    return errs


def balanced(latex):
    """Braces of a LaTeX string balance (escaped braces are skipped) and no brace closes before it opens."""
    depth = 0; i = 0
    while i < len(latex):
        c = latex[i]
        if c == "\\": i += 2; continue
        if c == "{": depth += 1
        elif c == "}":
            depth -= 1
            if depth < 0: return False
        i += 1
    return depth == 0


# What a finding must speak of to stand beside an edge case (`finding` of data/definitions): words of its texts.
# A finding cited because its tool and measure are those of the row says nothing of the case.
CASE_WORDS = {
    "empty_graph": r"no nodes|null graph|empty graph", "edgeless": r"without (?:edges|arcs|ties)|edgeless|no (?:edges|arcs|ties)",
    "single_node": r"(?:one|single) node|single_node|every node|all[- ]singleton", "two_nodes": r"two[- ]nodes?|3 nodes|two groups|singleton",
    "small_n": r"nodes", "isolates": r"isolate|without (?:edges|in-links|out-links|links|neighbours)", "self_loops": r"loop",
    "multi_edges": r"parallel|multi[- ]?(?:graph|edge)|doubled|twice|each neighbour once|each tie once",
    "disconnected": r"disconnect|not connected|component|reach|isolate", "directed_unreachable": r"reach|unreachable|strongly",
    "direction": r"direct(?:ed|ion)|digraph|symmetric", "weights": r"weight|strength|length", "zero_weights": r"weigh(?:t|s)?.{0,20}\b0\b|zero",
    "negative_weights": r"negative", "ties": r"\bties?\b|equal|repeat|float", "complete_graph": r"complete|symmetric", "star": r"\bstar",
    "bipartite": r"bipartite|two-mode", "parameter_domain": r"alpha|damping|decay|beta|converge|parameter", "group_input": r"group|target|\bset\b"}


def finding_beside_case(f, case, tool, concept, concept_of):
    """Why finding `f` does not belong beside edge case `case` of `concept` and `tool`; '' when it does."""
    if f["tool"] != tool: return "is about " + f["tool"]
    if f.get("measure") and concept_of.get(f["measure"]) != concept and f["id"] not in ANY_MEASURE:
        return "is about the measure %s" % f["measure"]
    text = " ".join(str(f.get(k) or "") for k in ("title", "affected_if", "observed", "expected", "evidence"))
    if not re.search(CASE_WORDS[case], text, re.I): return "does not speak of the case"
    return ""


ANY_MEASURE = ("F042", "F059")   # what a matrix can hold, for every measure of sna and of the Brain Connectivity Toolbox


def check_definitions(d):
    """definitions/<family-slug>.json: structure, vocabulary, tool ids, measure ids, bibliography keys, LaTeX braces."""
    errs = []
    fam_slug = lambda f: re.sub(r"[^a-z0-9]+", "-", f.lower()).strip("-")
    schema = load_json("schema/definitions.schema.json")
    vocab = d["vocabulary"]
    for k, v in vocab.items():
        if not re.fullmatch(r"[a-z][a-z0-9_]*", k): errs.append("vocabulary: bad id " + k)
        if not v.get("label") or len(v.get("description", "")) < 20: errs.append("vocabulary: %s needs a label and a description" % k)
    tools = {t["id"] for t in d["tools"]}; bib = set(d["bib"]); findings = {f["id"]: f for f in d["findings"]}
    errs += ["vocabulary: no words for case %s in CASE_WORDS" % k for k in vocab if k not in CASE_WORDS]
    meas_of = collections.defaultdict(set); fam_of = {}
    for m in d["measures"]: meas_of[m["concept"]].add(m["id"])
    for c in d["concepts"]: fam_of[c["id"]] = c["family"]
    rsn = {(r["measure"], r["tool"]) for r in d["reasons"]}
    tools_of = collections.defaultdict(set)
    mconcept = {m["id"]: m["concept"] for m in d["measures"]}
    ran = collections.defaultdict(set)
    for r in d["capabilities"]:
        if r["measure"] not in mconcept: continue
        tools_of[mconcept[r["measure"]]].add(r["tool"])
        if r["state"] != "reported-in-docs": ran[mconcept[r["measure"]]].add((r["measure"], r["tool"]))
    written = {cid: c for df in d["definitions"].values() for cid, c in df.get("concepts", {}).items()}
    documented = [x["name"] for x in d["tools"] if x["role"] == "documented-only"]
    errs += ["examples.json: %s is no concept" % k for k in d["examples"] if k not in fam_of]
    errs += d["bib_faults"] + page_text.uncited(d["concepts"], written, d["bib"])
    for cid in sorted(fam_of): errs += ["definitions: " + e for e in page_text.untrue_notes(cid, written.get(cid), ran[cid], meas_of[cid], documented)]
    for fn, df in d["definitions"].items():
        w = "definitions/" + fn
        errs += validate(df, schema, w)
        if not isinstance(df, dict) or "family" not in df: continue
        if fn != fam_slug(df["family"]) + ".json": errs.append("%s: file name must be %s.json for family %r" % (w, fam_slug(df["family"]), df["family"]))
        if df["family"] not in set(fam_of.values()): errs.append("%s: unknown family %r" % (w, df["family"]))
        for cid, c in df["concepts"].items():
            w2 = "%s %s" % (w, cid)
            if cid not in fam_of: errs.append(w2 + ": unknown concept"); continue
            if fam_of[cid] != df["family"]: errs.append(w2 + ": concept belongs to family %r" % fam_of[cid])
            st = c["status"]
            if st != "complete" and not c.get("note", "").strip(): errs.append(w2 + ": a note is required for status " + st)
            if st == "name_only" and (c.get("formulas") or c.get("edge_cases")): errs.append(w2 + ": name_only concepts carry no formulas or edge cases")
            if st == "complete":
                if not c.get("notation"): errs.append(w2 + ": complete needs a notation")
                if not c.get("formulas"): errs.append(w2 + ": complete needs formulas")
                if not c.get("edge_cases"): errs.append(w2 + ": complete needs edge cases")
                missing = meas_of[cid] - set(c.get("variants", {}))
                if missing: errs.append("%s: no variants entry for %s" % (w2, ", ".join(sorted(missing))))
            for k in c.get("variants", {}):
                if k not in meas_of[cid]: errs.append("%s: variants key %s is not a measure of the concept" % (w2, k))
            for i, f in enumerate(c.get("formulas", [])):
                if not f["latex"].strip(): errs.append("%s formulas[%d]: empty latex" % (w2, i))
                elif not balanced(f["latex"]): errs.append("%s formulas[%d] (%s): unbalanced braces" % (w2, i, f["name"]))
            for i, n in enumerate(c.get("notation", [])):
                if not n["symbol"].strip() or not balanced(n["symbol"]): errs.append("%s notation[%d]: empty or unbalanced symbol" % (w2, i))
            texts = [n["meaning"] for n in c.get("notation", [])] + [f["where"] for f in c.get("formulas", [])] + list(c.get("variants", {}).values()) + [e["definition_gives"] for e in c.get("edge_cases", [])]
            for t in texts:
                if t.count("\\(") != t.count("\\)"): errs.append("%s: unbalanced inline math in %r" % (w2, t[:50]))
            seen = set()
            for e in c.get("edge_cases", []):
                if e["case"] not in vocab: errs.append("%s: unknown edge case %r" % (w2, e["case"]))
                if e["case"] in seen: errs.append("%s: edge case %s listed twice" % (w2, e["case"]))
                seen.add(e["case"])
                for t, x in e.get("tools", {}).items():
                    w3 = "%s %s/%s" % (w2, e["case"], t)
                    if t not in tools: errs.append(w3 + ": unknown tool"); continue
                    if t not in tools_of[cid]: errs.append(w3 + ": tool has no entry for this concept")
                    for f in ("status", "behaviour", "source"):
                        if f not in x or not str(x[f]).strip(): errs.append("%s: missing %s" % (w3, f))
                    if x.get("status") not in ("agrees", "differs", "no_value", "documented", "not_recorded"): errs.append(w3 + ": bad status")
                    if "measure" in x and (x["measure"], t) not in rsn: errs.append("%s: no reason entry for %s/%s" % (w3, x["measure"], t))
                    if "measure" in x and mconcept.get(x["measure"]) != cid: errs.append("%s: measure %s is not in the concept" % (w3, x["measure"]))
                    if "finding" in x:
                        if x["finding"] not in findings: errs.append("%s: unknown finding %s" % (w3, x["finding"]))
                        elif e["case"] in CASE_WORDS:
                            why = finding_beside_case(findings[x["finding"]], e["case"], t, cid, mconcept)
                            if why: errs.append("%s: finding %s %s" % (w3, x["finding"], why))
                    for i in re.findall(r"\bF\d{3}\b", str(x.get("behaviour", ""))):
                        if i not in findings: errs.append("%s: the text cites %s, which is no finding or a retired one" % (w3, i))
            for k in c.get("references", []):
                if k not in bib: errs.append("%s: missing bib key %s" % (w2, k))
    return errs


NEEDS_REASON = ("reported-in-docs", "checked-convention", "checked-defect", "checked-no-value", "not-judged")


NOT_ESTABLISHED = {
    "limit_established": "Not established: limit established.",
    "covered_elsewhere": "Not established: established by another entry.",
    "no_one_value": "Not established: no one value answers it.",
    "one_source": "Not established: one source.",
    "no_reference": "Not established: no reference value.",
    "no_work": "Not established: compared only where the answer takes no work.",
    "nothing_checked": "Not established: the comparison checks nothing.",
}


def standing(x):
    """The first lines of a measure's section (data/corroboration/measures.json, written by
    scripts/corroboration.py): that its value is not established, and why; "" where nothing is open."""
    names = lambda es: ", ".join(code(e) for e in es)
    up = lambda s: s[0].upper() + s[1:]
    out = []
    for u in x["unsettled"]:
        out.append("**Not established for %s networks.** %s. What would settle it: %s." % (u["on"], esc(up(u["why"])), esc(u["settled_by"])))
    if x["state"] in NOT_ESTABLISHED:
        out.append("**%s** " % NOT_ESTABLISHED[x["state"]] + " ".join("%s (%s)." % (esc(up(o["why"])), names(o["entries"])) for o in x["open"]))
    elif x["open"]:
        out.append("**Not established for every form.** " + " ".join("%s: %s." % (names(o["entries"]), esc(o["why"])) for o in x["open"]))
    if x["partial"]:
        out.append("**One source on some networks:** " + ", ".join("%s on %d of %d" % (code(p["entry"]), p["one_source"], p["of"]) for p in x["partial"]) + ".")
    return "\n\n".join(out)


def first_line(ms_, standings):
    """The first line of a concept page: its measures whose value is not established, by what is missing."""
    by = collections.OrderedDict()
    for m in ms_:
        x = standings.get(m["id"])
        if x and x["state"] in NOT_ESTABLISHED: by.setdefault(NOT_ESTABLISHED[x["state"]], []).append(m)
        elif x and x["unsettled"]: by.setdefault("Not established for %s networks." % x["unsettled"][0]["on"], []).append(m)
    link = lambda m: "[%s](#%s)" % (esc(m["variant"]), slug(m["id"]))
    return "".join("\n**%s** %s: see the first lines there.\n" % (k, ", ".join(link(m) for m in v)) for k, v in by.items())


OPEN_TEXT = {
    "limit_established": "The reference is a limit, and two independent sources give the same one on every network where both have one. That shows the limit to be right, not an answer that keeps to it. None of these entries is counted as established.",
    "covered_elsewhere": "The reference is what one tool's own search ended at. The quantity behind it has an entry of its own, named here with the number of networks on which two sources agree.",
    "no_one_value": "Several answers are right, or the answer is one tool's own random draw, or the reference is a level chosen here. No source could confirm a value. The detail names what is checked instead.",
    "one_source": "One source, or several that are not independent of each other. An equality between them is not counted as agreement.",
    "no_reference": "No value to hold a tool to: only a limit, a property or the absence of a value is recorded.",
    "no_work": "Independent sources agree on these entries, but only on networks where the answer takes no work: no value, 0 or one number at every node, the components, one group of all nodes, or a network of one or two nodes. A program that knows nothing of the measure gives the same answers there. None of these entries is counted as established. The status of an entry in `data/corroboration/entries.csv` is %(trivial)s, %(n_trivial)d of them, or, where the reference is the same on every network besides, %(constant)s, %(n_constant)d of them; `answers/lanes.md` counts the first alone.",
    "nothing_checked": "These entries check nothing. The reference is the same on every network, so a match says nothing about the tool that gives it, and no match on them is counted as evidence.",
}


def outcome_text(row):
    """The outcome of a convention record; one held to a limit says that it is no more than that."""
    return row["outcome"] + (" (a limit: %s the reference value, the other side is not judged)" % row["bound"] if row.get("bound") else "")


def open_page(d, mpath):
    """not-established.md: the entries of the harness whose value is not established (data/corroboration/open.json)."""
    body = "# Not established {#not-established}\n\nThe entries of the harness whose value no second independent source confirms, whether or not a measure page shows them. An entry is one form of a measure, with its parameters, as `harness/manifest/` names it. Entries that only some networks lack a second source for are marked on their measure's page.\n\n" + how_to_read("One row is one entry: its key, the measure it belongs to, why its value is not established, and what the sources are. To narrow the page, type in the box, for instance the name of a measure or of a tool.", "a measure or a tool, for instance modularity") + "\n"
    for k, title in NOT_ESTABLISHED.items():
        rows = [o for o in d["open"] if o["state"] == k]
        said = OPEN_TEXT[k]
        if k == "no_work":
            status = {r["entry"]: r["status"] for r in d["corroboration"]}
            of = collections.Counter(status[o["entry"]] for o in rows)
            assert set(of) <= {"trivial", "constant"}, of
            said %= {"trivial": code("trivial"), "constant": code("constant"), "n_trivial": of["trivial"], "n_constant": of["constant"]}
        body += "\n## %s {#%s}\n\n%s Entries: **%d**.\n\n" % (title[len("Not established: "):-1].capitalize(), k.replace("_", "-"), said, len(rows))
        body += table(["Entry", "Measure", "Why", "Detail"], [[
            code(o["entry"]), "; ".join("[%s](%s#%s)" % (esc(m), mpath(m)[0], mpath(m)[1]) for m in o["measures"]) or "none",
            esc(o["why"]), esc(o["detail"])] for o in rows]) + "\n"
    # the tools whose value no comparison settles, by cause (reasons.json, scripts/agreement.py)
    tool = {t["id"]: t["name"] for t in d["tools"]}
    by = collections.defaultdict(list)
    for r in d["reasons"]:
        if r["state"] == "not-judged":
            by[r["short"]].append(r)
    body += "\n## Tools not judged {#tools-not-judged}\n\nA measure can have an established value while the comparison of one tool settles nothing. These are all the measures and tools of the state [not judged](method.html#state-not-judged), by cause. Entries: **%d**.\n" % sum(map(len, by.values()))
    for short, rows in sorted(by.items(), key=lambda x: (-len(x[1]), x[0])):
        body += "\n### %s\n\nEntries: **%d**.\n\n" % (esc(short.removeprefix("Not judged: ").split(". ")[0].rstrip(".")).capitalize(), len(rows))
        body += table(["Measure", "Tool", "Cause"], [["[%s](%s#%s)" % (esc(r["measure"]), *mpath(r["measure"])[:2]), esc(tool[r["tool"]]), esc(r["why"])]
                                                    for r in sorted(rows, key=lambda r: (r["measure"], r["tool"]))]) + "\n"
    rows = d["not_computed"]
    body += "\n## Not computed {#not-computed}\n\nA value that exists and that our script does not work out on the networks named, for the time or the memory it takes. On these networks a comparison with that side is missing; where the definition is the side, a tool that answers there may stand alone. Entries and sides: **%d**.\n\n" % len(rows)
    body += table(["Entry", "Side", "Networks", "Why"], [[code(r["entry"]), esc(tool.get(r["tool"], r["tool"])),
                                                         ", ".join(n.removeprefix("real_small_") for n in r["networks"]), esc(r["why"])] for r in rows]) + "\n"
    return body


def check_open(d, files):
    """Every entry the corroboration count does not call corroborated is on not-established.md, unless its
    constant is a real check (harness/constant_references.tsv, outcomes b and input_independent)."""
    with open(os.path.join(HARNESS, "constant_references.tsv"), encoding="utf-8") as f:
        real = {x[0] for x in (ln.split("\t") for ln in f if not ln.startswith("#")) if len(x) > 2 and x[2] in ("b", "input_independent")}
    want = {r["entry"] for r in d["corroboration"] if r["status"] not in ("corroborated", "partial", "reading") and r["entry"] not in real}
    got = {o["entry"] for o in d["open"] if md_inline(code(o["entry"])) in files["not-established.md"]}
    return ["page not-established.md: %s is not established and not listed" % e for e in sorted(want - got)] + \
           ["page not-established.md: %s is listed and is established" % e for e in sorted(got - want)] + \
           not_judged_listed(d, files["not-established.md"])


def not_judged_listed(d, text):
    """Every measure and tool without a judged comparison is on the page once, with its cause."""
    tool = {t["id"]: t["name"] for t in d["tools"]}
    why = {(r["measure"], r["tool"]): r["why"] for r in d["reasons"] if r["state"] == "not-judged"}
    want = {(r["measure"], r["tool"]) for r in d["capabilities"] if r["state"] == "not-judged"}
    rows = re.findall(r"<tr><td>(.*?)</td><td>(.*?)</td><td>(.*?)</td></tr>", text.split("{#tools-not-judged}")[-1].split("{#not-computed}")[0])
    got = {(re.sub("<[^>]*>", "", m), t, w) for m, t, w in rows}
    out = ["page not-established.md: %s/%s is not judged and not listed with its cause" % k for k in sorted(want)
           if k not in why or tuple(re.sub("<[^>]*>", "", md_inline(esc(x))) if n == 0 else md_inline(esc(x)) for n, x in enumerate((k[0], tool[k[1]], why[k]))) not in got]
    if len(rows) != len(want):
        out.append("page not-established.md: %d tools are listed as not judged, %d are" % (len(rows), len(want)))
    return out


def check_standing(d):
    """Every measure of measures.json there is a public one, and no tool is said to agree on a measure whose
    value has one source or whose comparison checks nothing."""
    meas = {m["id"] for m in d["measures"]}
    errs = ["corroboration/measures.json: unknown measure " + m for m in d["standing"] if m not in meas]
    errs += ["corroboration/measures.json: %s has the unknown state %r" % (m, x["state"]) for m, x in d["standing"].items()
             if x["state"] not in NOT_ESTABLISHED and x["state"] != "established"]
    for r in d["capabilities"]:
        x = d["standing"].get(r["measure"])
        # a measure that waits for a value of the next run is compared on the released pack's values until then
        if r["state"] == "checked-agrees" and x and x["state"] in NOT_ESTABLISHED and not x["waits"]:
            errs.append("capabilities: %s/%s is checked-agrees, but the measure is not established (%s)" % (r["measure"], r["tool"], x["state"]))
    return errs


CITED_IN = ("*.md", "measures/**/*.md", "tools/*.md", "data/*.json", "data/definitions/*", "agreement/*.toml", "fuzz/known/*.toml",
            "fuzz/cases/*/case.json", "harness/manifest/*.yaml", "harness/*.md", "harness/*.tsv", "harness/platforms/*.tsv")


def check_citations(known, root=ROOT):
    """No page and no hand-written text cites a finding that is neither in findings.json nor in
    findings_withdrawn.json. The files are read as they stand on disk, so a page left over from an
    earlier state of the data is caught whether or not it is generated."""
    errs = []
    for pattern in CITED_IN:
        for fp in sorted(glob.glob(os.path.join(root, pattern), recursive=True)):
            if not os.path.isfile(fp): continue
            with open(fp, encoding="utf-8") as f: text = f.read()
            seen = {m.group(0) for m in re.finditer(r"(?<![\w.\-])F\d{3}(?!\w)", text)} | {"F" + x for x in re.findall(r"#f(\d{3})\b", text)}
            seen |= set(re.findall(r"(?<![\w-])F-[A-Z]+-\d+\b", text))      # working names such as F-SIZES-1 were never ids
            for i in sorted(seen - known): errs.append("%s cites %s, which is not a finding" % (os.path.relpath(fp, root), i))
    return errs


def check_reasons(d):
    """Every capabilities row whose state is not checked-agrees has exactly one record in reasons.json, with the content its state requires."""
    errs = []
    caps = {(r["measure"], r["tool"]): r["state"] for r in d["capabilities"]}
    fids = {f["id"] for f in d["findings"]}
    seen = collections.Counter((r["measure"], r["tool"]) for r in d["reasons"])
    for k, n in seen.items():
        if n > 1: errs.append("reasons: %s/%s appears %d times" % (k[0], k[1], n))
        if k not in caps: errs.append("reasons: %s/%s is not a capabilities row" % k)
        elif caps[k] == "checked-agrees": errs.append("reasons: %s/%s is checked-agrees and needs no reason" % k)
    for k, st in caps.items():
        if st in NEEDS_REASON and k not in seen: errs.append("capabilities: %s/%s is %s and has no reason in reasons.json" % (k[0], k[1], st))
    for r in d["reasons"]:
        k = (r["measure"], r["tool"]); w = "reasons %s/%s" % k
        if k in caps and caps[k] != r["state"]: errs.append("%s: state %s differs from capabilities.csv (%s)" % (w, r["state"], caps[k]))
        if not r["reason"].strip(): errs.append(w + ": empty reason")
        if r["reason_incomplete"] and not r.get("missing", "").strip(): errs.append(w + ": reason_incomplete without a statement of what is missing")
        if not r["reason_incomplete"] and r.get("missing"): errs.append(w + ": 'missing' given but reason_incomplete is false")
        for f in r.get("findings", []):
            if f not in fids: errs.append("%s: unknown finding %s" % (w, f))
        need = {"checked-convention": ["tool_version", "convention", "variants", "inputs", "comparisons"],
                "checked-defect": ["tool_version", "observed", "expected", "findings", "comparisons"],
                "checked-no-value": ["tool_version", "inputs", "comparisons"],
                "reported-in-docs": ["why_not_run", "documentation"],
                "not-judged": ["comparisons"]}.get(r["state"], [])
        for f in need:
            if f in r and r[f] not in ("", [], None): continue
            if f == "convention" and r["reason_incomplete"]: continue
            if f == "variants" and r["state"] == "checked-no-value": continue
            errs.append("%s: %s required for %s" % (w, f, r["state"]))
        if r["state"] == "checked-convention":
            if not any(v["outcome"] == "differs" for v in r.get("variants", [])): errs.append(w + ": no variant with outcome differs")
            if not r.get("inputs", {}).get("differs", {}).get("tags") and not r.get("inputs", {}).get("differs", {}).get("named"):
                errs.append(w + ": no inputs on which the values differ")
    return errs


# ---------------------------------------------------------------- bibtex
def cite_text(e):
    au = e.get("author", e.get("editor", ""))
    names = [bibtex.tex(a).strip() for a in re.split(r"\s+and\s+", au)] if au else []
    others = "others" in names
    names = [n for n in names if n != "others"]
    a = "; ".join(bibtex.short(n) for n in names[:6]) + (" et al." if len(names) > 6 or others else "")
    parts = [a, "(%s)" % e.get("year", "n.d."), bibtex.tex(e.get("title", ""))]
    venue = e.get("journal") or e.get("booktitle") or ""
    s = " ".join(p for p in parts if p) + "."
    if venue:
        s += " *%s*" % bibtex.tex(venue)
        if e.get("volume"): s += ", %s" % bibtex.tex(e["volume"])
        if e.get("number"): s += "(%s)" % bibtex.tex(e["number"])
        if e.get("pages"): s += ", %s" % bibtex.tex(e["pages"])
        s += "."
    if e.get("doi"): s += " doi:%s" % e["doi"]
    elif e.get("howpublished") or e.get("url"): s += " %s" % bibtex.tex(e.get("howpublished") or e.get("url"))
    return s


# ---------------------------------------------------------------- helpers
def slug(i): return re.sub(r"[^A-Za-z0-9_.-]", "-", i)


def keys_page(d, mpath):
    """keys.md: data/keys.csv (scripts/keys.py) as a table."""
    rs = d["keys"]
    n = len({r["measure"] for r in rs if r["measure"]})
    link = lambda r: "[%s](%s#%s)" % (esc(r["name"]), *mpath(r["measure"])) if r["measure"] else esc(r["name"]) or "(no measure of the list)"
    rows = [[link(r) + ("<br>" + esc(r["names"].replace("; ", ", ")) if r["names"] else ""),
             code(r["key"]) + "<br>" + esc(r["area"]), esc(r["params"]), r["applies_to"] + (", with weights" if r["weights"] else ""),
             esc(r["returns"]) + ("<br>%s: %s" % (esc(r["network"]), code(r["example"])) if r["example"] else ""),
             (str(len(r["sources"].split("; "))) if r["sources"] else "0"), esc(r["established"])] for r in rs]
    body = """# Names and manifest keys {#keys}

A library that is judged ([Judge your own library](https://github.com/knapply/net-oracles/blob/main/runner/JUDGE_YOUR_LIBRARY.md)) names each measure by its key in `harness/manifest/`. This table leads from the names people use to the %d keys, which belong to %d of the listed measures. Search the page for a name, for instance "k-core" or "minimum spanning tree"; or, in a checkout, `grep -i "k-core" data/keys.csv`. One measure has several keys where it is asked with several parameters.

- **Measure**: its name on these pages, and under it the names of the functions that tools have for it.
- **Key**: and under it the area. What the key computes and what it returns is written out in words, enough to write the measure from, under `[KEY]` in [`harness/statements/AREA.toml`](https://github.com/knapply/net-oracles/tree/main/harness/statements).
- **Parameters**: `fn` and the options, as the manifest gives them. What they mean stands on the measure's page.
- **Return**: the form of the answer, read off the references of the small networks, and one of these references as `measure` of an adapter would return it (decimals cut to four digits, long lists cut short with `...`). The network is `harness/fixtures/NAME/edges.csv`. `None` is "no value". An *object* is a tour, an embedding or the like, which the runner tests; its lines are the inner lists.
- **Sources**: how many independent sources gave a value: tools that share no origin, published tables, and the evaluation of the definition. `sources` in `data/keys.csv` names them.
- **Established**: whether two independent sources agree on it. *On X of Y networks*: a library is still judged on the others, by the one source they have, and its rows are counted apart ([Not established](not-established.html)).

%d more entries of the manifest restate how one tool reads a measure; no library is asked for them, and they are left out.

""" % (len(rs), n, len(d["corroboration"]) - len(rs)) + how_to_read("One row is one key. To narrow the table, type in the box a name that a tool or a paper uses, for instance *k-core* or *pagerank*.", "a name, for instance k-core") + "\n\n" + table(["Measure", "Key", "Parameters", "Applies to", "Return", "Sources", "Established"], rows)
    return page({"title": "Names and manifest keys", "layout": "default", "nav_order": 3.2}, body)


def esc(s):
    s = re.sub(r"\s+", " ", str(s)).strip()
    if s.count("`") % 2: s = s.replace("`", "")
    parts = s.split("`")
    for i in range(0, len(parts), 2):
        parts[i] = (parts[i].replace("\\", "\\\\").replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")
                    .replace("*", "\\*").replace("[", "\\[").replace("]", "\\]").replace("_", "\\_"))
    for i in range(1, len(parts), 2): parts[i] = parts[i].replace("|", "\\|")
    return "`".join(parts)


def code(s):
    s = re.sub(r"\s+", " ", str(s)).strip().replace("`", "'").replace("|", "\\|")
    return "`%s`" % s if s else ""


def md_inline(s):
    """Cell text written as inline markdown (links, code spans, emphasis, backslash escapes from esc()) to HTML; HTML already in the text passes through."""
    codes = []
    def keep(m):
        codes.append("<code>%s</code>" % re.sub(r"&(?!(?:lt|gt|amp|quot|#\d+);)", "&amp;", m.group(1).replace("\\|", "|")).replace("<", "&lt;").replace(">", "&gt;"))
        return "\x00%d\x00" % (len(codes) - 1)
    s = re.sub(r"`([^`]*)`", keep, str(s))
    s = re.sub(r"&(?!(?:lt|gt|amp|quot|#\d+);)", "&amp;", s)
    s = re.sub(r"(?<!\\)\[((?:[^\]\\]|\\.)*)\]\(([^)\s]*)\)", lambda m: '<a href="%s">%s</a>' % (m.group(2), m.group(1)), s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\\*])\*([^*\s][^*]*)\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"\\([\\*\[\]_|`])", r"\1", s)
    return re.sub("\x00(\\d+)\x00", lambda m: codes[int(m.group(1))], s)


def pipe_tables_to_html(text):
    """Markdown pipe tables inside hand-written text (data/method.md, benchmarks/method.md) to the HTML tables of table()."""
    lines = text.split("\n"); out = []; i = 0
    cells = lambda l: [c.strip() for c in re.split(r"(?<!\\)\|", l.strip().strip("|"))]
    while i < len(lines):
        if lines[i].startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|$", lines[i + 1]):
            head = cells(lines[i]); i += 2; rows = []
            while i < len(lines) and lines[i].startswith("|"): rows.append(cells(lines[i])); i += 1
            out.append(table(head, rows))
        else: out.append(lines[i]); i += 1
    return "\n".join(out)


def table(head, rows):
    """An HTML table in the theme's table wrapper (cells are inline markdown), so that the site search shows text and not pipe syntax."""
    out = ["<tr>" + "".join("<th>%s</th>" % md_inline(h) for h in head) + "</tr>"]
    body = ["<tr>" + "".join("<td>%s</td>" % md_inline(c) for c in r) + "</tr>" for r in rows]
    return '<div class="table-wrapper"><table><thead>%s</thead><tbody>%s</tbody></table></div>' % (out[0], "".join(body))


def how_to_read(text, hint):
    """The sentence over a long table that says how a row is read. assets/js/site.js puts a box under it that filters the rows of the page."""
    return '<p class="howto" data-filter-rows="%s">%s</p>' % (hq(hint), md_inline("**How to read a row.** " + text))


def page(front, body):
    fm = "---\n" + "\n".join("%s: %s" % (k, v) for k, v in front.items()) + "\n---\n\n"
    return fm + "{% raw %}\n\n" + body.strip() + "\n{% endraw %}\n"


def yq(s): return json.dumps(s, ensure_ascii=False)


STATE_SYM = {"checked-agrees": "✓", "checked-convention": "≠", "checked-defect": "✗", "checked-no-value": "∅", "not-judged": "○", "reported-in-docs": "·"}
STATE_TXT = {"checked-agrees": "checked, agrees", "checked-convention": "checked, differs by convention", "checked-defect": "checked, defect",
             "checked-no-value": "checked, no value on some inputs", "not-judged": "not judged", "reported-in-docs": "reported in docs"}
LEGEND = "✓ checked, agrees; ≠ checked, differs by a documented convention; ✗ checked, defect found; ∅ checked, no value on the compared inputs; ○ run, but no comparison settles whether it is right; · reported in the tool's documentation (not run); blank: not known to implement it."


STATE_CLS = {"checked-agrees": "ok", "checked-convention": "conv", "checked-defect": "defect", "checked-no-value": "nov", "not-judged": "nj", "reported-in-docs": "docs"}


METHOD = "method.html"
STATE_DEF = {
    "checked-agrees": "The tool was run and its value equals the reference value within the stated tolerance on every fixture where it was compared: at least two comparisons agree and none differs. Fixtures where nothing independent had a value are not compared. Where our script takes a [step](method.html#steps) first (halving, a sign), the entry reads 'agrees after a step' and gives it; no other convention is mapped.",
    "checked-convention": "The tool was run and on some fixtures its value differs from the reference value because it follows a different, documented convention. The entry names the convention and says what the tool and the reference value each do.",
    "checked-defect": "The tool was run and on some inputs its value is wrong under the published definition. The entry states what is wrong, on which inputs, observed against expected, the tool version and the finding.",
    "checked-no-value": "The tool was run but gave no value on the compared inputs, so no comparison could be made. The entry states on which inputs and why.",
    "not-judged": "The tool was run, but no comparison settles whether its value is right: no other source has a value, the only equal value is not an independent one (one source), a documented difference cannot be confirmed, a difference has not been explained yet, or the comparison has not been made yet. The entry states which.",
    "reported-in-docs": "The tool lists the capability in its documentation or public API, but it was not run for this measure. The entry states why and the documentation source.",
}


def state_badge(k, rel="", title=None, mark=""):
    """A glyph badge that links to the definition of the state on the method page."""
    t = title if title is not None else STATE_TXT[k]
    return '<a class="st st-g st-%s" href="%s%s#state-%s" title="%s" aria-label="%s">%s</a>' % (STATE_CLS[k], rel, METHOD, k, esc_attr(t), esc_attr(page_text.AGREES_AFTER if mark else STATE_TXT[k]), STATE_SYM[k] + mark)


def state_tag(k, rel="", text=None):
    """A badge with the state in words, linking to its definition."""
    return '<a class="st st-t st-%s" href="%s%s#state-%s"><span class="g" aria-hidden="true">%s</span>%s</a>' % (STATE_CLS[k], rel, METHOD, k, STATE_SYM[k], text or STATE_TXT[k])


def esc_attr(s): return re.sub(r"\s+", " ", str(s)).strip().replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "&#124;")


def legend_html(rel=""):
    items = "".join("<span>%s %s</span>" % (state_badge(k, rel), STATE_TXT[k]) for k in STATE_SYM)
    items += "<span>%s %s</span>" % (state_badge("checked-agrees", rel, page_text.AGREES_AFTER, "*"), page_text.AGREES_AFTER)
    return ('<div class="legend" role="group" aria-label="State legend">' + items + '<span class="blank">blank: not known to implement it</span>'
            + '<span><a href="%s%s">How entries are labelled</a></span></div>' % (rel, METHOD))


def value_links(conv_rows, trail, tid):
    """The script that writes the values of each variant and tool, and a file of them (scripts/value_trail.py)."""
    base = "https://github.com/knapply/net-oracles/blob/main/"
    rows = []
    for x in conv_rows:
        scripts, f = trail.of(x["tool"], x["variant"], os.path.basename(x.get("manifest", ""))[:-5])
        if f: rows.append([code(x["variant"]), esc(tid[x["tool"]]["name"]), " or ".join("[%s](%s%s)" % (os.path.basename(s), base, s) for s in scripts),
                           "[%s](%s%s)" % (f.split("/")[3], base, f)])
    if not rows: return ""
    tree = base.replace("/blob/", "/tree/") + "harness/provenance"
    return ("\n**Where the values come from.** The script that computes each tool's reference values, and the file of one network "
            "(the others lie beside it). [harness/provenance](%s) lists every file with its sha256 and the hosted run that wrote it; "
            "a run's record has its commit, runner image and processor.\n\n" % tree) + table(["Variant", "Tool", "Script", "Values"], rows) + "\n"


def harness_links(conv_rows, tool_ids, rel="../"):
    """Links into harness/; empty while the directory is absent."""
    if not os.path.isdir(HARNESS): return []
    # harness/ is not part of the website (it is excluded from the site
    # build), so link to the files in the repository instead.
    base = "https://github.com/knapply/net-oracles/tree/main/harness/"
    out = []
    for f in sorted({c["manifest"].replace("manifest.d/", "manifest/")
                     for c in conv_rows if c.get("manifest")}):
        if os.path.exists(os.path.join(HARNESS, f)):
            out.append("[harness/%s](%s%s)" % (f, base, f))
    for t in sorted(tool_ids):
        if os.path.isdir(os.path.join(HARNESS, "golden", t)):
            out.append("[harness/golden/%s/](%sgolden/%s/)" % (t, base, t))
    return out


# ---------------------------------------------------------------- definitions (rendering)
def hx(s): return html.escape(str(s), quote=False)
def hq(s): return html.escape(re.sub(r"\s+", " ", str(s)).strip(), quote=True)


EDGE_STATUS = {"agrees": ("ok", "agrees"), "differs": ("conv", "differs"), "no_value": ("nov", "no value"), "documented": ("docs", "documented")}


def render_definition(c, entry, ms_, tid, tool_order, caps_by_m, vocab, fam_findings=None):
    """HTML/markdown sections of one concept page from its definitions entry (None: not written)."""
    out = {"notation": "", "formulas": "", "variants": None, "edge": ""}
    if entry is None or entry["status"] == "name_only":
        out["formulas"] = "\n*Definition not yet written.*" + (" " + esc(entry["note"]) if entry else "") + "\n"
        return out
    if entry["status"] == "partial":
        out["formulas"] += "\n*Definition partly written:* " + esc(entry["note"]) + "\n"
    elif entry.get("note"):
        out["formulas"] += "\n*Note:* " + esc(entry["note"]) + "\n"
    if entry.get("notation"):
        rows = "".join("<tr><td>\\(%s\\)</td><td>%s</td></tr>" % (hx(n["symbol"]), hx(n["meaning"])) for n in entry["notation"])
        out["notation"] = '\n<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody>%s</tbody></table></div>\n' % rows
    for f in entry.get("formulas", []):
        out["formulas"] += ('\n<div class="formula-block"><p class="formula-name"><strong>%s</strong> <span class="applies">applies to: %s</span></p>'
                            '<div class="formula">\\[%s\\]</div><p class="formula-where">%s</p></div>\n') % (hx(f["name"]), hx(", ".join(f["applies_to"])), hx(f["latex"]), hx(f["where"]))
    if entry.get("variants") is not None and entry["variants"]:
        rows = ""
        for m in ms_:
            if m["id"] not in entry["variants"]: continue
            ntools = len({tid[r["tool"]]["library"] for r in caps_by_m[m["id"]]})
            rows += '<tr><td><a href="#%s">%s</a></td><td><code>%s</code></td><td>%d</td><td>%s</td></tr>' % (slug(m["id"]), hx(m["variant"]), hx(m["id"]), ntools, hx(entry["variants"][m["id"]]))
        out["variants"] = '\n<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody>%s</tbody></table></div>\n' % rows
    cases = entry.get("edge_cases", [])
    if cases:
        ctools = [t for t in tool_order if any(r["tool"] == t for m in ms_ for r in caps_by_m[m["id"]])]
        head = "<tr><th>Case</th><th>The published definition gives</th>" + "".join('<th><a href="../../tools/%s.html">%s</a></th>' % (t, hx(tid[t]["name"])) for t in ctools) + "</tr>"
        body = ""; det = ""
        for e in cases:
            v = vocab[e["case"]]
            row = '<tr><td title="%s"><strong>%s</strong></td><td class="def">%s</td>' % (hq(v["description"]), hx(v["label"]), hx(e["definition_gives"]))
            lis = ""
            for t in ctools:
                x = e.get("tools", {}).get(t)
                if not x or x["status"] == "not_recorded":
                    row += '<td><span class="nr" title="%s">not recorded</span></td>' % hq(x["behaviour"] if x else "The sources do not record this tool's behaviour on this input.")
                    if x: lis += "<li><strong>%s</strong>: not recorded. %s <em>(%s)</em></li>" % (hx(tid[t]["name"]), hx(x["behaviour"]), hx(x["source"]))
                    continue
                cls, word = EDGE_STATUS[x["status"]]
                href = ""
                if x.get("finding"): href = "../../findings.html#" + x["finding"].lower()
                elif x.get("measure"): href = "#why-%s-%s" % (slug(x["measure"]), t)
                badge = '<span class="st st-w st-%s">%s</span>' % (cls, word)
                if href: badge = '<a class="st st-w st-%s" href="%s" title="%s">%s</a>' % (cls, href, hq(x["behaviour"]), word)
                else: badge = '<span class="st st-w st-%s" title="%s">%s</span>' % (cls, hq(x["behaviour"]), word)
                row += "<td>%s</td>" % badge
                lis += "<li><strong>%s</strong>: %s. %s <em>(%s)</em></li>" % (hx(tid[t]["name"]), word, hx(x["behaviour"]), hx(x["source"]))
            body += row + "</tr>"
            det += "<details><summary>%s</summary><ul>%s</ul></details>" % (hx(v["label"]), lis or "<li>No tool entries.</li>")
        out["edge"] = ('\n<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead>%s</thead><tbody>%s</tbody></table></div>\n'
                       '\n**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.\n\n<div class="edge-details">%s</div>\n') % (head, body, det)
    return out


# ---------------------------------------------------------------- pages
UNCHECKED = os.path.join(ROOT, "harness", "declared_unchecked.tsv")


def words_table():
    """The section of the method page on the differences stated in words alone: what a rule makes of each, and on how many
    networks the last judgement took the side at its word."""
    listed = [tuple(ln.split("\t")[:2]) for ln in open(UNCHECKED, encoding="utf-8").read().splitlines()
              if ln and not ln.startswith("#")][1:]
    s, away = (load_json("agreement/summary.json")[k] for k in ("in_words", "by_rounding"))
    sized = list(load_json("agreement/sized-summary.json")["tiers"].values())
    by = {kind: [k for k in listed if word_rules.kind(*k) == kind] for kind in ("worked out", "refused", "")}
    said = {"worked out": "a rule works the answer out", "refused": "a rule refuses what no answer can be, and finds none right",
            "": "no rule"}
    rows = [[code(e), esc(o), said[kind], str(s["networks"].get(f"{e}/{o}", 0)), esc(word_rules.WHY_NONE.get((e, o), ""))]
            for kind in ("", "refused", "worked out") for e, o in by[kind]]
    return (
        "%d sides state their difference in words alone (`harness/declared_unchecked.tsv`): no form that a reader could "
        "write down holds their value. For %d of them a rule works out what the words leave of the answer (`runner/words.py`), and "
        "a value that it refuses counts as a difference that nothing explains. For %d a rule refuses only what no answer "
        "can be, by range, shape or a sum: **a wrong value inside these passes**. For %d there is no rule: **any value passes**, and the "
        "reason is in the table. A rule that works the answer out does not always reach it (a network too large, too many "
        "ties). A pair that nothing judges for that reason has the outcome `not_judged` in the tables, never `documented`. In the last judgement %s pairs and %s sides without another to compare them with stood at their word, on the numbers of networks "
        "in the table.\n\nOn the networks of a thousand nodes and more, where most answers are kept as summaries, %s pairs stand at their word: %s because no rule "
        "reads the words there, %s because the reading that the block names was not computed on those networks, though the same form is tested on the small "
        "ones, %s whose reading is tested nowhere, and %s because a summary shows too little of the answer (a pair with two such sides counts under both).\n\n"
        "The same outcome stands where rounding decides: on some networks the law of a seeded search changes when its resolution moves by one "
        "unit in the last place (`runner/catalog/last_place.tsv`), so that another processor has another law. %d pairs of small networks are "
        "not judged for it, and in %d more one of the statistics is left out.\n\n" % (
            len(listed), len(by["worked out"]), len(by["refused"]), len(by[""]), f"{s['pairs']:,}", f"{s['alone']:,}",
            *(f"{sum(t['at_their_word'][k] for t in sized):,}" for k in ("pairs", "words_alone", "reading_missing_tested_on_the_small",
                                                                        "reading_missing_tested_nowhere", "summary_shows_too_little")),
            away["pairs"], away["in_part"])
        + table(["Entry", "Tool", "What judges the answer", "Networks at its word", "Why there is no rule"], rows))


def windows_table():
    """The section of the method page on the values of which no more is known than that they lie within a declared distance."""
    s = load_json("agreement/summary.json")["in_windows"]
    ask = {"worked out": "a rule tells whether some run of the method ends there, where the runs can be followed",
           "refused": "a rule refuses what no answer can be, and finds none right", "": "no rule"}
    rows = [[code(k.split("/")[0]), esc(k.split("/")[1]), ask[word_rules.kind(*k.split("/"), window=True)], str(x["networks"]),
             "" if x["widest_percent"] is None else f"{x['widest_percent']:g}%" + f" ({x['around_zero']} more around 0)" * bool(x["around_zero"])]
            for k, x in s["sides"].items()]
    return (
        "Where a value hangs on the order of ties or on a random start, its side states how far from the other side's it can lie (`within`). "
        "A distance of more than %g%% of the value is no test of it but a window: a wrong value inside passes as a right one does. "
        "Such a value is asked by a rule where there is one (`runner/words.py` WITHIN): whether greedy mergers can end there at all, whether any "
        "division into groups has that modularity or energy. What is left, %s pairs in the last judgement, lies inside the window, "
        "and that is all that is known of it.\n\n" % (100 * word_rules.WIDE, f"{s['pairs']:,}")
        + table(["Entry", "Side", "What else judges the value", "Networks where only the window holds it", "Widest window, of the value"], rows))


def excuses_table():
    """The section of the method page on what is held to a value and what is excused, from the counts of
    scripts/excuses.py and the last corroboration count."""
    c = load_json("agreement/excuses.json")
    co = sum(load_json("corroboration/summary.json")["rows"].values())
    m, rd = c["measures"], c["readings"]
    cells = c["applies"]["measures"] + c["applies"]["readings"]
    rows = [[n[0].upper() + n[1:], esc(t) + ".", f"{m['cells'][k]:,}", f"{m['sides'][k]:,}", f"{rd['cells'][k]:,}"]
            for k, n, t in excuse_kinds.KINDS]
    rows.append(["All", "", *(f"{sum(x.values()):,}" for x in (m["cells"], m["sides"], rd["cells"]))])
    un = [ln.split("\t") for ln in open(excuse_kinds.UNSHOWN, encoding="utf-8").read().splitlines()
          if ln and not ln.startswith("#")][1:]
    names = lambda w: ", ".join(code("%s (%s)" % (e, o)) for e, o, x, _w in un if x == w) or "none"  # noqa: E731
    wit = sum(1 for _e, _o, x, w in un if x == "agrees" and w == "yes")
    gap = cells - co
    return (
        "A cell is one entry of the manifest on one of the %d small networks it applies to: %s cells, %s of them of the "
        "%s entries that state a measure and %s of the %s that evaluate one tool's rule, so that the tool's difference can "
        "be tested (`harness/declared.md`). A side is one tool's part in a cell, or the definition's. A cell counts under "
        "the strongest statement one of its sides makes, in the order of the table.\n\n" % (
            c["networks"], f"{cells:,}", f"{c['applies']['measures']:,}", f"{c['entries']['measures']:,}",
            f"{c['applies']['readings']:,}", f"{c['entries']['readings']:,}")
        + table(["Kind", "Meaning", "Cells", "Sides", "Cells of a tool's rule"], rows)
        + "\nThe corroboration count (`data/corroboration/summary.json`) goes over the same cells, but is made by a "
        "separate run: the last one has %s, %s\n\n" % (
            f"{co:,}", "as many as this table." if gap == 0 else
            f"{abs(gap):,} {'fewer' if gap > 0 else 'more'} than this table, which are cells of entries added, removed or "
            "changed in scope since.")
        + "%d stated differences are shown by no network here (`harness/declared_unshown.tsv`). In %d of them the tool "
        "gives the established value wherever there is one, and %d of these name an input outside the corpus on which it "
        "does not: %s. The other %d can be compared nowhere, for no other source has a value there: %s.\n" % (
            len(un), sum(x == "agrees" for _e, _o, x, _w in un), wit, names("agrees"),
            sum(x == "nowhere" for _e, _o, x, _w in un), names("nowhere")))


def build(d):
    files = {}
    tools = d["tools"]; tid = {t["id"]: t for t in tools}
    concepts = sorted(d["concepts"], key=lambda c: (c["family"], c["subfamily"].lower(), c["name"].lower(), c["id"])); cid_ = {c["id"]: c for c in concepts}
    mem = collections.defaultdict(list)
    for m in d["measures"]: mem[m["concept"]].append(m)
    for k in mem: mem[k].sort(key=lambda m: (m["id"] != k, m["variant"].lower(), m["id"]))
    meas = [m for c in concepts for m in mem[c["id"]]]; mid = {m["id"]: m for m in meas}
    fam_slug = lambda f: re.sub(r"[^a-z0-9]+", "-", f.lower()).strip("-")
    def curl(c, rel): return "%smeasures/%s/%s.html" % (rel, fam_slug(c["family"]), c["id"])
    def mlink(mid_, rel, text=None):
        m = mid[mid_]; c = cid_[m["concept"]]
        return "[%s](%s#%s)" % (text if text is not None else esc(m["name"]), curl(c, rel), slug(mid_))
    def mpath(mid_):
        m = mid[mid_]; c = cid_[m["concept"]]
        return ("measures/%s/%s.html" % (fam_slug(c["family"]), c["id"]), slug(mid_))
    mkey = lambda mid_: (cid_[mid[mid_]["concept"]]["family"], cid_[mid[mid_]["concept"]]["subfamily"].lower(), cid_[mid[mid_]["concept"]]["name"].lower(), mid[mid_]["concept"], mid[mid_]["variant"].lower())
    caps_by_m = collections.defaultdict(list); caps_by_t = collections.defaultdict(list)
    for r in d["capabilities"]: caps_by_m[r["measure"]].append(r); caps_by_t[r["tool"]].append(r)
    conv_by_m = collections.defaultdict(list)
    trail = value_trail.Trail(Path(HARNESS).parent) if os.path.isdir(HARNESS) else None
    for c in d["conventions"]: conv_by_m[c["measure"]].append(c)
    fnd_by_m = collections.defaultdict(list); fnd_by_t = collections.defaultdict(list)
    for f in d["findings"]:
        fnd_by_t[f["tool"]].append(f)
        if f["measure"]: fnd_by_m[f["measure"]].append(f)
    rsn = {(r["measure"], r["tool"]): r for r in d["reasons"]}
    why_id = lambda m_, t_: "why-%s-%s" % (slug(m_), t_)
    ent = page_text.Entries(d["entries"], {t["id"]: t["name"] for t in tools})
    tag_of = lambda k, m_, t_, rel="": state_tag(k, rel, ent.state(k, m_, t_, STATE_TXT[k]))

    outside = collections.defaultdict(set)
    for r in load_csv("agreement/outside.csv"): outside[(r["measure"], r["tool"])] |= set(r["networks"].split(";"))

    def why_cell(m_, t_, rel):
        """Why an entry is not checked, agrees; and, beside any state, the documented differences no state rests on."""
        r, left = rsn.get((m_, t_)), sorted(outside.get((m_, t_), ()))
        note = "Documented to differ on %s, outside the networks a [state](%smethod.html#state-checked-agrees) rests on." % (
            ", ".join(map(esc, left)), "../../" if rel is None else rel) if left else ""
        step = esc(ent.sentence(m_, t_))
        note = " ".join(filter(None, [step, note]))
        if not r: return note
        href = ("" if rel is None else curl(cid_[mid[m_]["concept"]], rel)) + "#" + why_id(m_, t_)
        return "%s%s [details](%s)" % (esc(r["short"]), " *(reason incomplete)*" if r["reason_incomplete"] else "", href) + (" " + note if note else "")
    families = sorted({c["family"] for c in concepts})
    defs_of = {}
    for df in d["definitions"].values(): defs_of.update(df["concepts"])
    tool_order = [t["id"] for t in tools]
    n_checked = sum(1 for r in d["capabilities"] if r["state"].startswith("checked"))
    cited_as = lambda k: esc(cite_text(d["bib"][k])).replace("\\*", "*")
    cite = lambda k, rel: "[%s](%sreferences.html#%s)" % (k, rel, k)

    # index
    ncheck_t = sum(1 for t in tools if t["role"] == "checked")
    # a tool is compared when at least one of its entries has a checked state (the agreement lane judged it)
    ncomp_t = len({r["tool"] for r in d["capabilities"] if r["state"].startswith("checked")})
    ntools = len(tools) - 1
    hero = ('<section class="hero" aria-labelledby="hero-title">'
            '<canvas id="hero-graph" class="hero-graph" aria-hidden="true"></canvas>'
            '<div class="hero-body"><h1 id="hero-title">net-oracles</h1>'
            '<p class="hero-lead">Two tools give two numbers for the same network measure. Which is right, and why do they differ?</p>'
            '</div></section>')
    ways = [("start.html", "Start here", "One example from beginning to end, a map of the parts and ten words.", " first"),
            ("start.html#path-disagree", "Why do my two tools disagree?", "From the name of a measure to each tool's answer and the reason.", ""),
            ("start.html#path-library", "Is my library right?", "Have a library of your own judged, in any language.", ""),
            ("start.html#path-believe", "Why should I believe this?", "Where each number comes from, and what is not claimed.", "")]
    ways_html = '<nav class="ways" aria-label="Ways in">' + "".join('<a class="way%s" href="%s"><strong>%s</strong><span>%s</span></a>' % (c, h_, t_, x) for h_, t_, x, c in ways) + "</nav>"
    cards = [("start.html", "Start here", "One example carried through, the map of the parts, three paths and ten words."),
             ("measures/", "Families", "%d families, %d concepts and %d measures." % (len(families), len(concepts), len(meas))),
             ("tools/", "Tools", "%d tools, %d run, %d with a compared entry." % (ntools, ncheck_t, ncomp_t)),
             ("matrix.html", "Capability matrix", "Measure by tool, with the state of each entry and the reason for it."),
             ("method.html", "How entries are labelled", "What was compared, how, on which inputs, and what each state means."),
             ("keys.html", "Names and manifest keys", "From the name of a measure to the key a library of yours is judged by."),
             ("https://github.com/knapply/net-oracles/blob/main/runner/JUDGE_YOUR_LIBRARY.md", "Judge your own library", "Three small files and one command, in any language."),
             ("findings.html", "Findings", "%d bugs, disagreements and limitations." % len(d["findings"])),
             ("benchmarks.html", "Benchmarks", "Method and first timings, most of them flagged." if 2 * sum(bool(r["flag"]) for r in d["hosted"]) > len(d["hosted"]) else "Method and timings."),
             ("references.html", "References", "Every cited package and paper."),
             ("data.html", "Data and schemas", "File formats, joins and the state vocabulary."),
             ("platforms.html", "Platforms", "How each tool's outputs differ on Linux, macOS and Windows."),
             ("llms.txt", "llms.txt", "Every data file, its schema and how the files join, as plain text.")]
    cards_html = '<nav class="cards" aria-label="Sections">' + "".join('<a class="card" href="%s"><strong>%s</strong><span>%s</span></a>' % c for c in cards) + "</nav>"
    cov = page_text.coverage(meas, concepts, d["definitions"], d["capabilities"])
    share = lambda k: "%d (%d%%)" % (cov[k], round(100 * cov[k] / cov["measures"]))
    asked = len({r["measure"] for r in d["entries"]})
    cov_rows = [["Measures listed", str(cov["measures"]), "One for each function of a tool or published quantity, in %d concepts." % len(concepts)],
                ["With a definition written out", share("defined"), "The formula or rule stands on its page. The others are known by a name only."],
                ["Asked by the harness", "%d (%d%%)" % (asked, round(100 * asked / len(meas))), "`harness/manifest/` has at least one entry for it, a measure with its parameters. It has %d entries, because one measure can have several." % len(d["corroboration"])],
                ["With a tool run and checked", share("checked"), "At least one tool's values were compared and judged (%d of the %d tool-by-measure entries)." % (n_checked, len(d["capabilities"]))],
                ["Run, but not judged", share("not_judged"), "A tool was run, and nothing settles whether its value is right."],
                ["Listed only", share("listed"), "Taken from the documentation of tools; nothing was run."],
                ["With a paper cited", share("cited"), "The page names the publication the measure comes from."]]
    if cov["unknown"]: cov_rows.append(["Of unknown meaning", share("unknown"), "Names that a tool lists without saying what they compute, or that are no measure."])
    body = f"""{hero}

The same network measures are run here in {ncheck_t} tools, such as igraph and NetworkX, on the same networks. Each answer is compared with a reference value, where possible the published definition worked out directly, and each difference is explained: a choice the definition leaves open, a bug, or a value that nothing settles yet. A library of your own can be judged by the same rules.

It helps a researcher whose tools disagree, the author of a library, and anyone who wants to see where a number comes from.

{ways_html}

## How far it is {{#coverage}}

It is unfinished: most measures are listed and not yet checked. **{len(tools) - 1} tools** ({ncheck_t} run, {ncomp_t} of them with at least one entry compared), **{len(meas)} measures** grouped into {len(concepts)} concepts in {len(families)} families, **{len(d['capabilities'])} tool-by-measure entries** ({n_checked} checked by running the tool), **{len(d['findings'])} findings** about the behaviour of the surveyed tools.

{table(["Of the measures", "Number", "What it means"], cov_rows)}

A comparison says something about the networks and the version of the tool that were compared, not about every network.

Speed is only begun: {page_text.benchmarks(d['hosted'])}

Every table on these pages is generated from the machine-readable files in [`data/`](https://github.com/knapply/net-oracles/tree/main/data).

## Where to go

{cards_html}

The best known measures have a worked example with numbers on their pages, for instance [betweenness](measures/centrality/betweenness.html#concept-example). The words used on these pages are explained in [ten sentences](start.html#words) and [in full](method.html#words).

## How entries are labelled

Each tool-by-measure entry has one state. Every state other than `checked-agrees` carries a reason, shown wherever the entry is shown. The full definitions, the comparison rules and the fixture list are on [How entries are labelled](method.html).

{table(['State', 'Meaning'], [[state_tag(k) + ' ' + code(k), STATE_DEF[k]] for k in STATE_SYM])}

A tool marked *documented-only* was never run: its entries come from its documentation and are always `reported-in-docs`. {page_text.REFERENCE} ([More](method.html#reference-value).)
"""
    files["index.md"] = page({"title": "Home", "layout": "default", "nav_order": 1, "permalink": "/"}, body)

    # data page
    listed = [
        ("tools.json", "Tools: id, name, language, version tested, license, homepage, citation key, role, how it was run. One record more than there are tools: `definition` (role `reference`) is our own evaluation of the definitions."),
        ("measures.json", "Measures: id, name, original family, concept, variant label, definition, citation keys."),
        ("concepts.json", "Concepts: id, name, family, subfamily, definition, citation keys. A concept groups measures that are the same quantity, alternative algorithms, options or one tool's function for it."),
        ("aliases.csv", "Old measure id to concept page and anchor (generated). Join key: `measure`."),
        ("capabilities.csv", "Measure by tool: state, API names, comparison counts. Join keys: `measure`, `tool`."),
        ("agreement/excuses.json", "How many cells are held to a value, only bounded, excused by a tested or an untested statement, undefined or not computed (`scripts/excuses.py`; [table](method.html#excuses))."),
        ("agreement/states.csv, summary.json, outside.csv, unjudged.csv, followups.csv, platforms.csv", "The cross-tool agreement lane (`scripts/agreement.py`): per measure and tool, the state and the number of its judged units of each outcome (`states.csv`; every checked state of `capabilities.csv` is generated from it); the pinned pack, counts, canaries and the sha256 of the full tables, one judged pair and one unit per line, which the `agreement` workflow publishes as an artifact (`summary.json`); the networks outside those of the pack's small tier on which a tool is documented to differ (`outside.csv`); the entries and sides whose value some network leaves to that side alone, since what another side declares does not read it and no third source gives it (`unjudged.csv`); the `differs_when` tags under which a tool agrees (`followups.csv`); and, per platform, tool and manifest entry, the values a platform does not compute because the tool's script cannot run there, with the reason recorded in `harness/platforms/` (`platforms.csv`)."),
        ("corroboration/entries.csv, measures.json, open.json, not_computed.json", "The second sources (`scripts/corroboration.py`): per entry of the harness how many independent sources agree (`entries.csv`), per measure whether its value is established and what is open (`measures.json`, the first lines of its page), and every entry that is not established (`open.json`, the page [Not established](not-established.html)); and which values were not worked out for the time or the memory they take (`not_computed.json`, on the same page)."),
        ("entries.csv", "Per manifest entry and tool: whether its values are compared with the definition or with other tools only (`against`), the step our script takes between the tool's answer and the value compared (`step`), what the tool itself returns there (`tool_returns`), and the rules fitted to the tool's own output that its value is held to (`fitted`: no agreement and no second source). Generated from `harness/manifest/` and `harness/tool_arithmetic.tsv` by `scripts/entries.py`."),
        ("keys.csv", "From the name of a measure to the manifest key a library is judged by: the names tools use, the parameters, where it applies, the form of the answer with the reference of one small network, the independent sources, and whether the value is established (the page [Names and manifest keys](keys.html)). Generated from `harness/manifest/`, the references and `data/` by `scripts/keys.py`."),
        ("reasons.json", "Per measure and tool, for every entry whose state is not `checked-agrees`: the reason in plain words, a short form, and the fields they are written from (`why`, convention, inputs, findings, variants). The versions and the numbers of comparisons in the texts come from `tools.json` and `capabilities.csv` (`scripts/reasons.py`); `--check` fails when a text is out of date."),
        ("fixtures.json", "The input graphs used for the comparisons: name, tier, nodes, edges, directed, weights, tags, description (with the source) and references."),
        ("conventions.json", "Per measure, variant and tool: scope, call, outcome, differing conditions, normalization/direction/weights/self-loops/ties/defaults dimensions, note, tolerance."),
        ("findings.json", "Bugs, disagreements and limitations of the surveyed tools."),
        ("sweeps/", "Per finding that counts over many graphs, the program that counts (`F030.py`, `.R` or `.java`) and what it prints (`F030.txt`); `no_sweep.tsv` lists the sentences that only look like such a count (`scripts/sweeps.py`)."),
        ("findings_withdrawn.json", "Findings no longer on the list, with the reason: false, merged into another, no disagreement, or held back."),
        ("findings_history.json", "Earlier wordings of findings, superseded."),
        ("benchmarks/results.csv", "Withdrawn: timing rows that contradict their own repeats (`benchmarks.md` says how). Kept as they were; nothing is built from them."),
        ("benchmarks/hosted.csv", "The same measures run on GitHub-hosted runners (suite `hosted`), per thread mode, each row from one named job; hardware in `benchmarks/hosted-environments.json`. Derived from the timing records `bench/results/hosted-cells.jsonl.gz`."),
        ("definitions/<family-slug>.json", "Precise definitions per concept of a family: notation, LaTeX formulas, variants per measure, edge cases (what the published definition gives and what each tool does). Cases are defined in `definitions/_vocabulary.json`; procedure in `data/definitions/README.md`."),
        ("examples.json", "One worked example for each of the best known concepts: a small network (`ab` is an undirected edge, `a>b` a directed one) and its values, computed from the definition by `scripts/examples.py`."),
        ("references.bib", "BibTeX for every cited key.")]
    there = {os.path.join(os.path.dirname(n.split(", ")[0]), os.path.basename(f)) for n, _s in listed for f in n.split(", ")}
    schema_rows = [[code("data/" + n), s] for n, s in listed + [x for x in OTHER_FILES if x[0] not in there]]
    body = "# Data and schemas\n\n" + table(["File", "Content"], schema_rows) + """

Each JSON or CSV file has a JSON Schema in `data/schema/` (draft 2020-12). `python3 scripts/build.py --check` validates all of them with a stdlib-only validator and checks the joins below, that every measure appears in exactly one concept page, and that every alias resolves to an anchor on its page. How measures were grouped into concepts and concepts into subfamilies is written down in [`data/README.md`](https://github.com/knapply/net-oracles/blob/main/data/README.md).

## Joins

- `measures.json[].concept` is `concepts.json[].id`; `aliases.csv.measure` is `measures.json[].id` and `aliases.csv.concept` is `concepts.json[].id`. The page of a measure is `aliases.csv.page` plus `#` plus `aliases.csv.anchor`.
- `capabilities.csv.measure` is `measures.json[].id`; `capabilities.csv.tool` is `tools.json[].id`.
- `reasons.json[].measure`, `.tool` use the same ids; every row of `capabilities.csv` whose state is not `checked-agrees` has exactly one record there, and no other row has one.
- `fixtures.json[].name` are the fixture names used in `conventions.json` (`differs_on_inputs`, `no_value_on_inputs`) and in `reasons.json[].inputs`.
- `conventions.json[].measure`, `.tool` use the same ids. `.variant` names one parameterization of the measure (for example normalized or weighted).
- `findings.json[].tool`, `.measure` (nullable) use the same ids.
- `benchmarks/results.csv.tool` is `tools.json[].id`.
- Citation keys in `tools.json[].citation_key`, `measures.json[].references`, `concepts.json[].references`, `findings.json[].references` and `conventions.json[].reference` are keys of `references.bib`.

## Reasons

Every entry that is not `checked-agrees` has a reason in `reasons.json`. `build.py --check` fails if one is missing or lacks what its state requires. `reason_incomplete: true` marks the entries for which the sources do not state everything; `missing` says what is not known. The states, the comparison rules and the fixtures are defined on [How entries are labelled](method.html).

## Conventions record fields

`outcome` is `agrees` (values agreed on every compared input), `differs` (they differ under `differs_when`), `no-value-on-some-inputs` (the tool returns no value or an error under `undefined_when`), or `documented` (taken from documentation). Outcome, conditions, inputs and tolerance are generated from the side's block in the manifest (`scripts/conventions.py`); every side that differs has a row, and one that agrees or only has no value somewhere may lack one; a side that differs somewhere and has no value elsewhere is `differs`. `bound` stands where the tool's value is held to a limit, `at least` or `at most` the reference value: nothing is judged on the other side. `dimensions` lists which conventions are involved. `tolerance` is the absolute and relative tolerance used when comparing: integer outputs are compared exactly, floating-point outputs within the stated bound. The structural conditions are: `loops`, `multi_edges`, `directed`, `undirected`, `disconnected`, `not_strongly_connected`, `null_graph`, `one_node`, `two_nodes`, `three_nodes`, `edgeless`, `isolates`, `symmetric_nodes`, `negative_weights`, `zero_weights`, `integer_weights`, `fractional_weights`, `weighted`, `bipartite`, `onemode`, `unsorted_edges`, `no_two_paths`, `edge_case`.
"""
    files["data.md"] = page({"title": "Data and schemas", "layout": "default", "nav_order": 8}, body)

    # tools index + pages
    rows = []
    for t in tools:
        if t["role"] == "reference": continue
        cs = caps_by_t.get(t["id"], [])
        rows.append(["[%s](%s.html)" % (esc(t["name"]), t["id"]), esc(t["language"] or ""), esc(t["version_tested"] or t.get("version_documented", "")), esc(t["license"] or ""), t["role"], len(cs), sum(1 for c in cs if c["state"].startswith("checked")), len(fnd_by_t.get(t["id"], []))])
    body = "# Tools\n\n" + table(["Tool", "Language", "Version tested", "License", "Role", "Measures", "Checked", "Findings"], rows)
    files["tools/index.md"] = page({"title": "Tools", "layout": "default", "nav_order": 4, "has_children": "true", "permalink": "/tools/"}, body)
    for t in tools:
        if t["role"] == "reference": continue
        cs = sorted(caps_by_t.get(t["id"], []), key=lambda r: mkey(r["measure"]))
        cnt = collections.Counter(c["state"] for c in cs)
        info = [["Identifier", code(t["id"])], ["Language", esc(t["language"] or "")], ["Version tested", esc(t["version_tested"] or "not run" if t["role"] == "documented-only" else t["version_tested"] or "not recorded")],
                *([["Version documented", esc(t["version_documented"])]] if t.get("version_documented") else []),
                *([["Version in the pinned reference pack", esc(t["pack_version"])]] if t.get("pack_version") else []),
                ["License", esc(t["license"] or "not recorded")], ["Homepage", ("<%s>" % t["homepage"]) if t["homepage"] else "none recorded"],
                ["Role", t["role"]], ["Citation", cite(t["citation_key"], "../") if t["citation_key"] else ""]]
        body = "# %s\n\n" % esc(t["name"]) + table(["Field", "Value"], info) + "\n\n## How it was run\n\n" + esc(t["how_run"]) + "\n"
        if t["api_listing"] and t["api_listing"]["method"]:
            body += "\nCapabilities listed by %s of %s.\n" % (esc(t["api_listing"]["method"]), esc(t["api_listing"]["source"] or "its documentation"))
        if cs:
            body += "\n## Coverage\n\n" + table(["State", "Measures"], [[state_tag(k, "../"), cnt[k]] for k in STATE_SYM if cnt[k]]) + "\n"
            nst = sum(1 for c in cs if c["state"] == "checked-agrees" and ent.changed(c["measure"], t["id"]))
            if nst: body += "\n%d of the entries that agree do so after a step of our script (halving, subtracting the node itself, fixing a sign); the last column gives the step and what the tool itself returns.\n" % nst
            body += "\nEvery state other than checked, agrees has a reason, shown in the last column and in full on the measure's page. The states are defined on [How entries are labelled](../method.html).\n"
            body += "\n## Measures\n\n" + table(["Family", "Subfamily", "Concept", "Measure (variant)", "State", "API names", "Why, if not agrees, and any step before the comparison"], [
                [esc(cid_[mid[c["measure"]]["concept"]]["family"]), esc(cid_[mid[c["measure"]]["concept"]]["subfamily"]), "[%s](%s)" % (esc(cid_[mid[c["measure"]]["concept"]]["name"]), curl(cid_[mid[c["measure"]]["concept"]], "../")), mlink(c["measure"], "../", esc(mid[c["measure"]]["variant"])), tag_of(c["state"], c["measure"], t["id"], "../"), code(c["api_names"]) if c["api_names"] else "",
                 why_cell(c["measure"], t["id"], "../") ] for c in cs]) + "\n"
        fs = fnd_by_t.get(t["id"], [])
        if fs:
            body += "\n## Findings\n\n" + table(["Id", "Kind", "Title"], [["[%s](../findings.html#%s)" % (f["id"], f["id"].lower()), f["kind"], esc(f["title"])] for f in fs]) + "\n"
        body += left_out_rows.on_tool(left_out_rows.rows(Path(ROOT)), t["id"], code, esc)
        files["tools/%s.md" % t["id"]] = page({"title": yq(t["name"]), "layout": "default", "parent": "Tools"}, body)

    # measures index, family pages, concept pages
    fam_concepts = collections.OrderedDict((f, [c for c in concepts if c["family"] == f]) for f in families)
    body = "# Measures\n\nMeasures are grouped into concepts (the same quantity, an alternative algorithm, a normalization, direction or weighting option, or one tool's function for it), concepts into subfamilies, and subfamilies into families. Each concept has one page with a section per measure (variant). The [capability matrix](../matrix.html) shows the same measures against all tools; `data/aliases.csv` maps every measure id to its concept page and anchor.\n\n"
    body += table(["Family", "Subfamilies", "Concepts", "Measures"], [[
        "[%s](%s/)" % (esc(f), fam_slug(f)), len({c["subfamily"] for c in cs}), len(cs), sum(len(mem[c["id"]]) for c in cs)] for f, cs in fam_concepts.items()]) + "\n"
    for f, cs in fam_concepts.items():
        body += "\n## %s\n\n" % esc(f)
        subs = collections.OrderedDict()
        for c in cs: subs.setdefault(c["subfamily"], []).append(c)
        body += " · ".join("%s (%d)" % (esc(sf), len(sc)) for sf, sc in subs.items()) + "\n"
    files["measures/index.md"] = page({"title": "Measures", "layout": "default", "nav_order": 5, "has_children": "true", "permalink": "/measures/"}, body)
    for fi, (f, cs) in enumerate(fam_concepts.items()):
        subs = collections.OrderedDict()
        short_def = lambda s: s if len(s) <= 160 else s[:157].rsplit(" ", 1)[0] + "..."
        for c in cs: subs.setdefault(c["subfamily"], []).append(c)
        nm = sum(len(mem[c["id"]]) for c in cs)
        body = "# %s\n\n%d measures in %d concepts and %d subfamilies. Each concept page has a section per measure (variant); the anchor of a section is the measure id (characters other than letters, digits, underscore, dot and hyphen become hyphens).\n" % (esc(f), nm, len(cs), len(subs))
        for sf, sc in subs.items():
            body += "\n## %s\n\n" % esc(sf)
            body += table(["Concept", "Measures", "Tools", "Formulas", "In words"], [[
                "[%s](%s.html)" % (esc(c["name"]), c["id"]), len(mem[c["id"]]), len({tid[r["tool"]]["library"] for m in mem[c["id"]] for r in caps_by_m[m["id"]]}), {"complete": "written", "partial": "partly written", "name_only": "not yet written"}[defs_of[c["id"]]["status"]] if c["id"] in defs_of else "not yet written", esc(short_def(page_text.opening(c)))] for c in sc]) + "\n"
        files["measures/%s/index.md" % fam_slug(f)] = page({"title": yq(f), "layout": "default", "parent": "Measures", "has_children": "true", "nav_order": fi + 1, "permalink": "/measures/%s/" % fam_slug(f)}, body)
    for c in concepts:
        ms_ = mem[c["id"]]
        dent = defs_of.get(c["id"])
        dr = render_definition(c, dent, ms_, tid, tool_order, caps_by_m, d["vocabulary"])
        body = "# %s {#concept-top}\n" % esc(c["name"]) + first_line(ms_, d["standing"])
        body += "\nFamily: [%s](index.html). Subfamily: %s. Concept id: %s. %d measure%s.\n" % (
            esc(c["family"]), esc(c["subfamily"]), code(c["id"]), len(ms_), "" if len(ms_) == 1 else "s")
        if dr["notation"]: body += "\n## Notation {#concept-notation}\n" + dr["notation"]
        body += "\n## Definition {#concept-definition}\n\n%s\n" % esc(page_text.opening(c)) + dr["formulas"]
        if c["id"] in d["examples"]: body += page_text.example(d["examples"][c["id"]], esc)
        if dr["variants"]: body += "\n## Variants {#concept-variants}\n" + dr["variants"]
        elif len(ms_) > 1:
            body += "\n## Variants {#concept-variants}\n\n" + table(["Variant", "Measure id", "Tools"], [
                ["[%s](#%s)" % (esc(m["variant"]), slug(m["id"])), code(m["id"]), len({tid[r["tool"]]["library"] for r in caps_by_m[m["id"]]})] for m in ms_]) + "\n"
        if dr["edge"]: body += "\n## Edge cases {#concept-edge-cases}\n" + dr["edge"]
        if c["references"]:
            body += "\n## References {#concept-references}\n\n" + "\n".join("- %s %s" % (cite(k, "../../"), cited_as(k)) for k in c["references"]) + "\n"
        for m in ms_:
            cs_ = sorted(caps_by_m[m["id"]], key=lambda r: tool_order.index(r["tool"]))
            body += "\n## %s {#%s}\n" % (esc(m["variant"]), slug(m["id"]))
            said = standing(d["standing"][m["id"]]) if m["id"] in d["standing"] else ""
            if said: body += "\n%s\n" % said
            body += "\nMeasure id: %s. Original family: %s.\n" % (code(m["id"]), esc(m["family"]))
            if m["name"] != m["variant"]: body += "\nName: %s.\n" % esc(m["name"])
            said = page_text.in_words(m, dent)
            if not page_text.name_only(m): body += "\n**Definition.** %s\n" % esc(m["definition"])
            if said: body += '\n<p><strong>%s</strong> %s</p>\n' % ("What is computed." if not page_text.name_only(m) else "Definition.", hx(said))
            if not page_text.defined(m, dent): body += "\n**Not written out:** this measure is known only by its name in the documentation of the tools below.\n"
            body += "\n**Implementations**\n\n" + table(["Tool", "State", "Compared with", "Why, if not agrees, and any step before the comparison", "API names", "Source"], [
                ["[%s](../../tools/%s.html)" % (esc(tid[r["tool"]]["name"]), r["tool"]), tag_of(r["state"], m["id"], r["tool"], "../../"), ent.against(m["id"], r["tool"]) if r["state"] != "reported-in-docs" else "", why_cell(m["id"], r["tool"], None), code(r["api_names"]) if r["api_names"] else "", esc(r["source"])] for r in cs_]) + "\n"
            body += ent.listed(m["id"])
            ws = [r for r in cs_ if (m["id"], r["tool"]) in rsn]
            if ws:
                body += "\n**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).\n\n"
                for r in ws:
                    z = rsn[(m["id"], r["tool"])]
                    body += '- <a id="%s"></a>**[%s](../../tools/%s.html)** %s %s' % (why_id(m["id"], r["tool"]), esc(tid[r["tool"]]["name"]), r["tool"], state_tag(r["state"], "../../"), esc(z["reason"]))
                    if z.get("findings"): body += " Findings: " + ", ".join("[%s](../../findings.html#%s)" % (f, f.lower()) for f in z["findings"]) + "."
                    if z.get("beside"): body += " **State by the comparisons alone** (%s): %s" % (STATE_TXT[z["beside"]["state"]], esc(z["beside"]["reason"]))
                    if (z.get("beside") or z)["reason_incomplete"]: body += " **Reason incomplete:** " + esc((z.get("beside") or z)["missing"])
                    body += "\n"
            cv = [x for x in conv_by_m.get(m["id"], []) if x["tool"] in tid]
            if cv:
                body += "\n**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).\n\n"
                cv = sorted(cv, key=lambda x: (x["variant"], tool_order.index(x["tool"])))
                body += table(["Variant", "Tool", "Scope", "Outcome", "Differs when", "Conventions", "Tolerance", "Call", "Note"], [[
                    code(x["variant"]), esc(tid[x["tool"]]["name"]), x["scope"], outcome_text(x) + (", after a step: " + esc(ent.entry[(x["variant"], x["tool"])]) if (x["variant"], x["tool"]) in ent.entry else ""), esc(", ".join(x["differs_when"] + ["(no value) " + u for u in x["undefined_when"]])),
                    esc(", ".join(x["dimensions"])), "abs %g, rel %g" % (x["tolerance"]["abs"], x["tolerance"]["rel"]), code(x["call"]) if x["call"] else "", esc(x["note"])] for x in cv]) + "\n"
                hl = harness_links(cv, {x["tool"] for x in cv}, "../../")
                if hl: body += "\n**Harness files:** " + "; ".join(hl) + "\n"
                if trail: body += value_links(cv, trail, tid)
            fs = fnd_by_m.get(m["id"], [])
            if fs:
                body += "\n**Findings**\n\n" + table(["Id", "Tool", "Kind", "Title"], [["[%s](../../findings.html#%s)" % (x["id"], x["id"].lower()), esc(tid[x["tool"]]["name"]), x["kind"], esc(x["title"])] for x in fs]) + "\n"
            body += page_text.fitted(ent, m["id"])
            body += left_out_rows.on_measure(left_out_rows.rows(Path(ROOT)), m["id"], lambda x: tid[x]["name"], code, esc)
            if m["references"]:
                body += "\n**References:** " + ", ".join(cite(k, "../../") for k in m["references"]) + "\n"
            tk = sorted({tid[r["tool"]]["citation_key"] for r in cs_ if tid[r["tool"]]["citation_key"]})
            if tk: body += "\n**Tools cited:** " + ", ".join(cite(k, "../../") for k in tk) + "\n"
        files["measures/%s/%s.md" % (fam_slug(c["family"]), c["id"])] = page({"title": yq(c["name"]), "layout": "default", "parent": yq(c["family"]), "grand_parent": "Measures", "nav_exclude": "true"}, body)

    # matrix
    body = "# Capability matrix\n\n" + legend_html() + "\n\n" + how_to_read("A row is one measure in one form, and a column is one tool. The symbol where they meet says what is known of that tool for that measure: it was run and agrees, it differs by a documented convention, it is wrong on some inputs, and so on, as the legend above says. A blank cell means that the tool is not known to have the measure. Point at a symbol for the reason, or follow it. To narrow the page, type part of a name in the box, for instance *betweenness* or *modularity*. For one tool, open its page under [Tools](tools/). New here? [Start here](start.html) follows one row from beginning to end.", "a measure or a family, for instance betweenness") + "\n\nColumns are tool identifiers (see [Tools](tools/)). Rows are measures, grouped by family, subfamily and concept; the concept name links to its page and each variant links to its section. Every symbol is a link: hover for the reason, or follow it to the full reason on the measure's page (for a state other than checked, agrees) or to the definition of the state on [How entries are labelled](method.html) (for checked, agrees). Entries marked with a reason the sources only partly give say so in the detail.\n"
    cap = {(r["measure"], r["tool"]): r["state"] for r in d["capabilities"]}

    def cell_html(m_, t_, cap_):
        k = cap_.get((m_, t_))
        if not k: return ""
        z = rsn.get((m_, t_))
        step = ent.sentence(m_, t_).replace("`", "")
        if z is None: return state_badge(k, "", ent.state(k, m_, t_, STATE_TXT[k]) + (": " + step if step else ": agrees with the reference value on every compared input"), "*" if step else "")
        tip = z["short"] + (" (reason incomplete)" if z["reason_incomplete"] else "") + (" " + step if step else "")
        return '<a class="st st-g st-%s" href="%s#%s" title="%s" aria-label="%s: %s">%s</a>' % (STATE_CLS[k], curl(cid_[mid[m_]["concept"]], ""), why_id(m_, t_), esc_attr(tip), esc_attr(STATE_TXT[k]), esc_attr(z["short"]), STATE_SYM[k])
    for f, cs in fam_concepts.items():
        body += "\n## %s\n\n%d measures in %d concepts.\n" % (esc(f), sum(len(mem[c["id"]]) for c in cs), len(cs))
        subs = collections.OrderedDict()
        for c in cs: subs.setdefault(c["subfamily"], []).append(c)
        for sf, sc in subs.items():
            ms_ = [m for c in sc for m in mem[c["id"]]]
            ts = [t for t in tool_order if any((m["id"], t) in cap for m in ms_)]
            rows = []
            for c in sc:
                for i, m in enumerate(mem[c["id"]]):
                    rows.append(["[%s](%s)" % (esc(c["name"]), curl(c, "")) if i == 0 else "", mlink(m["id"], "", esc(m["variant"]))] + [cell_html(m["id"], t, cap) for t in ts])
            body += "\n### %s\n\n%d measures in %d concepts.\n\n" % (esc(sf), len(ms_), len(sc))
            body += table(["Concept", "Variant"] + [t for t in ts], rows) + "\n"
    files["matrix.md"] = page({"title": "Capability matrix", "layout": "default", "nav_order": 2}, body)


    # method: how entries are labelled
    mtxt = pipe_tables_to_html(open(os.path.join(DATA, "method.md"), encoding="utf-8").read().strip())
    mtxt = re.sub(r"^# .*\n", "", mtxt)
    ncap = collections.Counter(r["state"] for r in d["capabilities"])
    nwhy = collections.Counter(r["why_not_run"] for r in d["reasons"] if r["state"] == "reported-in-docs")
    ninc = sum(1 for r in d["reasons"] if r["reason_incomplete"])
    sec = []
    def state_sec(k, text):
        sec.append("### %s {#state-%s}\n\n%s %s\n\n%s\n\nEntries with this state: **%d**.\n" % (STATE_TXT[k][0].upper() + STATE_TXT[k][1:], k, state_tag(k), code(k), text, ncap[k]))
    st_rows = load_csv("agreement/states.csv")
    ag = [r for r in st_rows if r["state"] == "checked-agrees"]
    counted = [c for c in UNCOMPARED if not st_rows or c in st_rows[0]]       # all of them: main refuses to go on without (absent)
    n_unc = sum(1 for r in ag if any(int(r[c]) for c in counted))
    n_alone = sum(1 for r in ag if int(r["alone"]))
    n_few = sum(1 for r in ag if int(r["agree"]) < sum(int(r[c]) for c in counted))
    state_sec("checked-agrees", "The tool was run, and on **every** fixture where its value was compared it equals the reference value within the tolerance recorded for the measure: exactly for integers, sets and discrete labels (partitions up to relabelling), within the absolute and relative tolerances for floating-point values, by seed or by distribution for random and approximate algorithms. The state needs at least two agreeing comparisons and none that differs. A fixture is compared where an independent value exists on it (the direct evaluation of the definition, or another tool of another library); the fixtures of an entry that were not compared are counted by cause in `data/agreement/states.csv` (`alone`: the tool answered and nothing else did; `unconfirmed`: it differs only from a side that is itself documented to differ; `constant`, `vacuous`, `bound`: nothing that tells a value apart; `agree_no_value`, `no_value`: both sides say that there is no value; `untested`: what would test its documented difference is missing; `undefined`, `notrun`: no value on one side; `outside`: a larger network, on which no state rests). A tool that is documented to differ on such a larger network keeps this state, and the network is named beside the entry. Of the %d entries with this state, %d have at least one fixture that was not compared, %d of them one where the tool answered alone, and in %d the fixtures not compared outnumber the agreeing ones. The tool's default behaviour is compared as it is, apart from the fixed [steps](#steps) that stand beside the entry (*checked, agrees after a step*, `step` in `data/entries.csv`): **no other convention is mapped for this state**, no input is left out because the tool disagrees, and no tolerance is widened to make the entry agree. Inputs the tool does not accept are not comparisons (see [the inputs](#inputs)). `comparisons_agreeing` counts the agreeing comparisons (variant by fixture) and `comparisons_differing` is 0. Agreement is a statement about the compared fixtures and the tool version tested, not a proof for all graphs." % (len(ag), n_unc, n_alone, n_few))
    state_sec("checked-convention", "The tool was run and its value differs from the reference value, beyond the tolerance, on at least one fixture it accepts, and the difference is a documented convention: the tool follows a different, defensible reading of the quantity (for example normalization, direction, self-loops, parallel edges, which of several valid answers is returned, or what is returned where the quantity is undefined). Conventions are mapped before comparing **only for this state**: where the manifest states the difference in a form that can be tested (`expect`: a factor, another source's output, a set of constants, a direction; `harness/declared.md`), the tool's value is held to that form on exactly the inputs where the difference occurs, and a value that fits neither the reference nor the form fails. A declaration without such a form is listed in `harness/declared_unchecked.tsv`: its difference is recorded with its reason and is not tested. The reason names the convention, says what the tool and the reference value each do, and gives the exact relation between the two where it is known (for example a constant factor), the version that was run and the networks. The tolerances are in the table of each measure. `comparisons_differing` counts the differing comparisons.")
    state_sec("checked-defect", "The tool gives a wrong result on some input: one that contradicts the published definition or the tool's own documentation, rather than reading the measure differently. The state follows from the [findings](findings.html) by one rule (`scripts/defects.py`): an entry is a defect exactly when a finding of kind *defect* names its measure and tool. Each such finding has a complete program that shows the wrong result on the version tested, so the entry is marked even when no reference network meets the defect, and when the tool agrees everywhere else. The reason gives what is observed and expected, how many comparisons with the reference value agree and differ, and the state the comparisons alone would give; a difference a defect causes on a reference network is counted there as a documented one.")
    state_sec("checked-no-value", "The tool was run for the measure but gave no value on the compared inputs, so no comparison could be made: it raised an error, returned an undefined marker, does not support the type of input, did not finish within the time limit, or its run was declined. The reason states on which inputs and why, with the error text where the sources record it. A tool that gives no value on *some* inputs but values on others is not in this state: its entry is `checked-agrees` or `checked-convention` according to the comparisons made, and the inputs without value are listed in `data/reasons.json` (`inputs.no_value`) and in `data/conventions.json` (`no_value_on_inputs`).")
    state_sec("not-judged", "The tool was run, but no comparison settles whether its value is right. Five cases occur: no other tool and no independent evaluation of the definition has a value to compare it with; the only equal value is not an independent one (a reference that restates the tool's own procedure, or our own formula on the tool's output: one source, `one_source` in `data/agreement/states.csv`); the tool is documented to differ on some of the compared networks and no other source can confirm what it gives there; it differs from the others and nobody has explained why yet; or its values are computed and the comparison has not been made since the entry was added. The reason says which, with the names of the networks. `comparisons_agreeing` still counts the comparisons that agree. (The states are worked out from the comparisons by `scripts/agreement.py`; see [how](#agreement-lane).)")
    state_sec("reported-in-docs", "The tool lists the capability in its documentation or public API, but it was **not run** for this measure, so nothing is stated about agreement. Whether a tool was run follows from the entries of the manifest (`data/entries.csv`) and is written by nobody: with an entry the state is another one. The reason says why it was not run and gives the documentation source. Three reasons occur: *not compared yet* (%d entries: the tool was run in this survey on other measures, but no comparison against the reference value has been set up for this one), *documented-only tool* (%d entries: the tool is documented-only in this survey, so none of its measures was run), and *commercial, closed-source software* (%d entries: UCINET is proprietary Windows software that was never run here; it is never described as checked)." % (nwhy["not-yet-wired"], nwhy["documented-only-tool"], nwhy["commercial-closed-source"]))
    sec.append("### Blank\n\nA blank cell in the matrix, or an absent row in `data/capabilities.csv`, means the tool is not known to implement the measure. It says nothing about whether it does.\n")
    stepped = [r["state"] for r in d["capabilities"] if ent.changed(r["measure"], r["tool"]) and r["state"] != "reported-in-docs"]
    n_step = stepped.count("checked-agrees")
    for k, v in (("{{STEPS_N}}", n_step), ("{{STEPS_ALL}}", ncap["checked-agrees"]), ("{{STEPS_OTHER}}", len(stepped) - n_step)): mtxt = mtxt.replace(k, str(v))
    mtxt = mtxt.replace("{{REFERENCE}}", page_text.REFERENCE)
    mtxt = mtxt.replace("{{STATE_SECTIONS}}", "\n".join(sec).strip())
    mtxt = mtxt.replace("only when the sources used for this survey do not say", "only when the sources used for this survey do not say")
    mtxt += "\n\n%d of the %d reasons are marked `reason_incomplete`.\n" % (ninc, len(d["reasons"]))
    fr = [[code(fx["name"]), fx["tier"], fx["nodes"] if fx["nodes"] is not None else "", fx["edges"] if fx["edges"] is not None else "", "directed" if fx["directed"] else "undirected", fx["weights"],
           esc(", ".join(fx["tags"])), esc(fx["description"]) + (" " + ", ".join(cite(k, "") for k in fx["references"]) if fx["references"] else "")] for fx in d["fixtures"]]
    ftxt = ("%d fixtures: %d in the small tier (the networks most comparisons rest on; a tool is run on those that a measure and its input format admit), %d mid-size and %d large (run only for the pairs of tool and measure that can follow them). The tags are structural conditions computed from the graph; they are the conditions named in `differs_when`, `undefined_when` and the reasons, and are listed in [data.html](data.html). Node and edge counts are given where fixed by the generator; the edge count of the small tier counts rows of the edge list, including repeated edges and loops. Fixtures named `real_<tier>_...` are published data sets of real systems (the three `activsg` power grids are synthetic grids built to resemble real ones), each described by its catalogue entry (`harness/sizes/catalogue/entries/<name>.yaml`: source, licence with the page it was confirmed on, and the steps that turn the source file into the graph). The larger ones are built from a source file pinned by SHA-256 (`harness/sizes/sources.lock.json`), the reference values record the file they were computed on, and a copy of the pinned file is published with the sized release asset together with its licence and attribution notice; a value computed on any other file is not accepted. The small ones are committed edge lists whose `meta.json` records the SHA-256 of their pinned source file.\n\n"
            % (len(d["fixtures"]), sum(1 for x in d["fixtures"] if x["tier"] == "small"), sum(1 for x in d["fixtures"] if x["tier"] == "mid"), sum(1 for x in d["fixtures"] if x["tier"] == "large"))
            + table(["Fixture", "Tier", "Nodes", "Edges", "Direction", "Weights", "Tags", "Description"], fr))
    mtxt = mtxt.replace("{{FIXTURES}}", ftxt)
    def tclass(t):
        m_ = max(t["abs"], t["rel"])
        if m_ == 0: return 0
        return 1 if m_ <= 1e-12 else 2 if m_ <= 1e-9 else 3 if m_ <= 1e-6 else 4
    tnames = ["exact (abs 0, rel 0)", "floating point, both bounds at most 1e-12", "floating point, larger bound above 1e-12 up to 1e-9", "larger bound above 1e-9 up to 1e-6", "larger bound above 1e-6 (simulations, and iterative or rounded results)"]
    tc = collections.defaultdict(list)
    for c in d["conventions"]: tc[tclass(c["tolerance"])].append(c)
    trows = [[tnames[k], len(tc[k]), len({c["measure"] for c in tc[k]}), ("abs %g to %g, rel %g to %g" % (min(c["tolerance"]["abs"] for c in tc[k]), max(c["tolerance"]["abs"] for c in tc[k]), min(c["tolerance"]["rel"] for c in tc[k]), max(c["tolerance"]["rel"] for c in tc[k]))) if tc[k] else ""] for k in range(5)]
    mtxt = mtxt.replace("{{TOLERANCES}}", "Tolerances of the %d convention records, by size of the larger bound.\n\n" % len(d["conventions"]) + table(["Class", "Records", "Measures", "Range used"], trows))
    sized = [t["pairs"] for t in load_json("agreement/sized-summary.json")["tiers"].values()]
    unasked = sum(p.get("not_judged", 0) for p in sized)
    mtxt = mtxt.replace("{{SIZED_NOT_JUDGED}}", f"Of the {unasked + sum(p.get('documented', 0) for p in sized):,} pairs that differ on these networks beside a declaration, {unasked:,}")
    sides = [t["sides"] for t in load_json("agreement/sized-summary.json")["tiers"].values()]
    mtxt = mtxt.replace("{{SIZED_ALONE}}", "%s of the %s values" % tuple(format(sum(sum(s.get(k, 0) for k in ks) for s in sides), ",") for ks in (("alone",), ("alone", "compared"))))
    mtxt = mtxt.replace("{{MEASURES}}", "%d, and %d of them have an entry" % (len(meas), len({r["measure"] for r in d["entries"]}))).replace("{{ENTRIES}}", str(len(d["corroboration"])))
    mtxt = mtxt.replace("{{EXCUSES}}", excuses_table()).replace("{{WORDS}}", words_table()).replace("{{WINDOWS}}", windows_table())
    mtxt += ("\n## Values without a measure {#without-a-measure}\n\nEvery value computed here is on the page of its measure. These belong to none: the list of measures lacks "
             "the one they are evidence for, or they are a bound, a helper, a check of a file format or a record without a value.\n\n"
             + page_text.without_measure(placed(), {t["id"]: t["name"] for t in d["tools"]}, table) + "\n")
    files["method.md"] = page({"title": yq("How entries are labelled"), "layout": "default", "nav_order": 3, "permalink": "/method.html"}, "# How entries are labelled\n\n" + mtxt)
    # start here: one example carried through, the map of the parts, three paths and ten words (scripts/start_here.py)
    files["start.md"] = page({"title": "Start here", "layout": "default", "nav_order": 1.5, "permalink": "/start.html"}, start_here.page(d, {
        "table": table, "esc": esc, "code": code, "state_tag": state_tag, "cite": lambda k: cite(k, ""), "coverage": cov,
        "n_run": ncheck_t, "n_small": sum(1 for x in d["fixtures"] if x["tier"] == "small")}, mtxt))

    # findings
    nk = collections.Counter(f["kind"] for f in d["findings"])
    with open(os.path.join(DATA, "findings_rule.md"), encoding="utf-8") as fh: rule = fh.read()
    body = "# Findings\n\nWhat was found in the surveyed tools: %d defects, %d conventions and %d limitations, told apart by [one rule](#rule). Every defect says who is affected and carries a complete program that shows it, with what it prints; the `reproductions` workflow runs the programs with the tool versions of the locks (`python3 scripts/reproductions.py run --env ENV`). A finding that says how often something happens over many graphs has a *sweep*, a seeded or exhaustive program in `data/sweeps` that counts it again, held by the same workflow (`python3 scripts/sweeps.py run --env ENV`); where no program here counts it, the text gives no number. `status` is *reproduced* (such a program is recorded), *observed* (seen on a shared set of test graphs) or *reported* (public discussion, not re-measured). The version is the one the finding was observed in, which for a defect is the version of the lock, or an older one where the lock has a version without it; *last tested* is the newest version it was looked for in, with the day, and *fixed in* the version that no longer shows it. The matrix marks every entry with a defect as one. Earlier wordings are kept in `data/findings_history.json`.\n\n" % (nk["defect"], nk["convention"], nk["limitation"])
    body += rule.strip() + "\n\n## All findings {#all}\n\n" + how_to_read("One row is one finding: the tool, the version it was seen in, the measure, the kind and a title. A *defect* is a wrong result, a *convention* a choice that the tool makes differently, a *limitation* an input that is not covered. The id leads to the full text, which for a defect has a program that shows it. To narrow the table, type in the box, for instance the name of a tool, *defect*, or a measure.", "a tool, a kind or a measure, for instance igraph defect") + "\n\n"
    body += table(["Id", "Tool", "Version", "Last tested", "Measure", "Kind", "Status", "Title"], [[
        "[%s](#%s)" % (f["id"], f["id"].lower()), esc(tid[f["tool"]]["name"]), esc(f["version"]), ("fixed in " if f.get("fixed_in") else "") + esc(f["last_tested"]["version"]), mlink(f["measure"], "", esc(mid[f["measure"]]["name"])) if f["measure"] else "", f["kind"], f["status"], esc(f["title"])] for f in d["findings"]]) + "\n"
    for f in d["findings"]:
        body += "\n## %s %s {#%s}\n\nTool: [%s](tools/%s.html) %s. Kind: %s. Status: %s.\n" % (f["id"], esc(f["title"]), f["id"].lower(), esc(tid[f["tool"]]["name"]), f["tool"], esc(f["version"]), f["kind"], f["status"])
        if f.get("affected_if"): body += "\n**You are affected if** %s.\n" % esc(f["affected_if"])
        lt = f["last_tested"]
        body += "\nLast tested: %s, %s.%s\n" % (esc(lt["version"]), lt["date"] or "day not recorded", " **Fixed in %s:** %s." % (esc(f["fixed_in"]["version"]), esc(f["fixed_in"]["evidence"])) if f.get("fixed_in") else "")
        z = rsn.get((f["measure"], f["tool"])) if f["measure"] else None
        if f["measure"] and (f["measure"], f["tool"]) in cap:
            k = cap[(f["measure"], f["tool"])]
            why = (esc(z["short"]) + " [Full reason](%s#%s)." % (curl(cid_[mid[f["measure"]]["concept"]], ""), why_id(f["measure"], f["tool"]))) if z else ("" if ent.changed(f["measure"], f["tool"]) else "Agrees with the reference value on every compared input.")
            why = (why + " " + esc(ent.sentence(f["measure"], f["tool"]))).strip()
            body += "\n**Entry:** %s %s %s\n" % (mlink(f["measure"], "", esc(mid[f["measure"]]["name"])), tag_of(k, f["measure"], f["tool"]), why)
        else:
            body += "\n**Entry:** none. %s\n" % ("The matrix has no entry for this measure and tool." if f["measure"] else "The finding belongs to no measure of the matrix.")
        if f["observed"]: body += "\n**Observed:** %s\n" % esc(f["observed"])
        if f["expected"]: body += "\n**Expected:** %s\n" % esc(f["expected"])
        if f["reproduction"]:
            body += "\n**Reproduction:**\n\n```\n%s\n```\n" % f["reproduction"].replace("```", "'''")
            if f.get("reproduction_output"): body += "\nPrints (environment `%s`):\n\n```\n%s\n```\n" % (f["reproduction_env"], f["reproduction_output"])
            if (f.get("fixed_in") or {}).get("output"): body += "\nPrints with %s:\n\n```\n%s\n```\n" % (esc(f["fixed_in"]["version"]), f["fixed_in"]["output"])
        if f.get("no_program"): body += "\n**No program shows it:** %s\n" % esc(f["no_program"])
        if f["evidence"]: body += "\n**Notes:** %s\n" % esc(f["evidence"])
        for path in [p for i, p in sweeps.programs(Path(ROOT)).items() if i == f["id"]]:
            body += "\n**Sweep:** the counts over many graphs come from [`%s`](%s) (environment `%s`), which prints:\n\n```\n%s\n```\n" % (path.name, path.relative_to(ROOT).as_posix(), sweeps.env_of(path), path.with_suffix(".txt").read_text().rstrip())
        if f["references"]: body += "\nReferences: " + ", ".join(cite(k, "") for k in f["references"]) + "\n"
    body += "\n## No longer on the list {#withdrawn}\n\nFalse, part of another finding, no disagreement, or held back until a program shows it. Their numbers are not used again.\n\n" + "".join('- <a id="%s"></a>%s: %s\n' % (w["id"].lower(), w["id"], w["why"]) for w in d["withdrawn"])
    files["findings.md"] = page({"title": "Findings", "layout": "default", "nav_order": 6}, body)

    # benchmarks
    TMODE_LABEL = {"one": "one", "all": "all cores", "default": "tool default"}
    method = pipe_tables_to_html(open(os.path.join(DATA, "benchmarks", "method.md"), encoding="utf-8").read().strip())
    method = re.sub(r"^# .*\n", "", method)
    changes = load_json("../bench/results/hosted-changes.json") if os.path.exists(os.path.join(ROOT, "bench", "results", "hosted-changes.json")) else []
    gone = next((c for c in changes if c.get("file") == "data/benchmarks/results.csv"), None)
    body = "# Benchmarks\n\n"
    if gone:
        body += "**Withdrawn: `data/benchmarks/results.csv` (%s).** %s\n\n" % (gone["date"], esc(gone["change"]))
    body += "Timings and memory of other tools only, from GitHub-hosted runners. Method:\n\n" + method.replace("\n#", "\n##") + "\n"
    # results.csv is withdrawn (bench/published.py WITHDRAWN): no table, median or count is made from it.
    H = d["hosted"]
    if H:
        body += "\n## Hosted-runner results\n\nMeasured by the `bench` workflow on GitHub-hosted runners with the shared runner in `bench/`. Hardware is shared and varies between runs, so compare tools within one run. Raw rows: `data/benchmarks/hosted.csv`; hardware per run: `data/benchmarks/hosted-environments.json`; both are derived from the timing records in `bench/results/hosted-cells.jsonl.gz` (`bench/published.py`), and every build checks that they still are.\n\n"
        body += table(["Tool", "Suite", "Date", "Runner CPU", "Cores offered", "Memory", "Tool version"], [[
            esc(tid[e["tool"]]["name"] if e["tool"] in tid else e["tool"]), esc(e["suite"]), esc(e["date"][:10]), esc(e["cpu"]), e["cores_offered"], esc(e["memory"]), esc(e.get("tool_version", ""))]
            for e in sorted(d["hosted_env"], key=lambda e: (e["tool"], e["suite"]))]) + "\n"
        body += "\n" + hosted_medians(load_ratios(), table, TMODE_LABEL)
    files["benchmarks.md"] = page({"title": "Benchmarks", "layout": "default", "nav_order": 7}, body)

    # references
    cited = collections.defaultdict(list)
    for t in tools:
        if t["citation_key"]: cited[t["citation_key"]].append("the tool %s" % esc(t["name"]))
    for c in concepts:
        for k in c["references"]: cited[k].append("[%s](%s)" % (esc(c["name"]), curl(c, "")))
    body = "# References\n\nThe papers and packages in `data/references.bib`, by key, with the pages that cite each. A paper without such a page is cited for a finding, a convention or a network, or is kept for a measure whose page does not use it yet.\n\n" + readings(*d["readings"]) + "\n\n"
    for k in sorted(d["bib"]):
        body += '- <a id="%s"></a>`%s` %s%s\n' % (k, k, cited_as(k), " Used for: " + ", ".join(cited[k]) + "." if cited[k] else "")
    files["references.md"] = page({"title": "References", "layout": "default", "nav_order": 9}, body)

    # every entry whose value is not established
    body = open_page(d, mpath)
    files["keys.md"] = keys_page(d, mpath)
    files["not-established.md"] = page({"title": "Not established", "layout": "default", "nav_order": 3.5}, body)

    # aliases: old measure id -> concept page and anchor
    arows = [[m["id"], m["concept"], cid_[m["concept"]]["family"], cid_[m["concept"]]["subfamily"], mpath(m["id"])[0], mpath(m["id"])[1]] for m in sorted(d["measures"], key=lambda m: m["id"])]
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n"); w.writerow(["measure", "concept", "family", "subfamily", "page", "anchor"]); w.writerows(arows)
    files["data/aliases.csv"] = buf.getvalue()

    # llms.txt
    files["llms.txt"] = llms(d, families)
    return files


# The files of data/ that hold no schema: the counts and lists that scripts write, and the registers that checks read. On data.md and in llms.txt.
OTHER_FILES = [
    ("sweeps/no_sweep.tsv", "the sentences of findings.json that only look like a count over many graphs. Columns: finding, words (of the sentence), why."),
    ("agreement/states.csv", "generated by scripts/agreement.py: per measure and tool the state and the number of judged units of each outcome; every checked state of capabilities.csv comes from it."),
    ("agreement/summary.json", "the pinned reference pack that was judged, counts, plants, and the sha256 of the full tables."),
    ("agreement/outside.csv", "networks outside the small tier on which a tool is documented to differ."),
    ("agreement/unjudged.csv", "entries and sides whose value some network leaves to that side alone."),
    ("agreement/followups.csv", "the differs_when tags under which a tool agrees."),
    ("agreement/platforms.csv", "per platform, tool and entry, the values that a platform does not compute, with the reason."),
    ("agreement/excuses.json", "how many cells are held to a value, only bounded, excused, undefined or not computed (scripts/excuses.py)."),
    ("agreement/sized.csv", "networks of thousands of nodes: per tier, entry and pair of tools the count of each outcome (scripts/sized_agreement.py)."),
    ("agreement/sized-summary.json", "the assets, the counts per tier, the plants and the sha256 of the full table behind sized.csv."),
    ("corroboration/entries.csv", "generated by scripts/corroboration.py: per entry of the harness its status and how many independent sources agree, by kind of source."),
    ("corroboration/lanes.csv", "the entries without a second source on every row, with a suggested one."),
    ("corroboration/measures.json", "per measure whether its value is established, and what is open."),
    ("corroboration/open.json", "every entry that is not established, with why (the page not-established.md)."),
    ("corroboration/not_computed.json", "values that were not worked out for the time or the memory they take."),
    ("corroboration/summary.json", "the counts of the second sources, and the pinned ones."),
    ("citations.tsv", "what was opened of each work that a source file names by author and year. Columns: file, citation, opened (paper, abstract, record, second or none), where, holds (what of the file's words stands there)."),
    ("citations_unread.tsv", "the works named before citations.tsv was kept, whose reading nobody recorded, with the files that name them; its number may only fall (scripts/citations.py)."),
    ("file_facts.toml", "sentences of the manifest and of the data that state a fact about our own reference outputs, each with the test that holds it to them (scripts/file_facts.py)."),
    ("prose_numbers.toml", "where every number of README.md, bench/README.md, runner/JUDGE_YOUR_LIBRARY.md and data/method.md comes from (scripts/prose_numbers.py)."),
    ("imported.json", "the hash of the checked rows of capabilities.csv, so that a row edited by hand is refused (schema data/schema/imported.schema.json)."),
    ("method.md", "the hand-written part of method.md: how entries are compared and labelled."),
    ("start_here/verdict.txt", "what the runner prints for the library of runner/JUDGE_YOUR_LIBRARY.md on one small network, quoted on the page start.md (scripts/start_here.py)."),
]


def unlisted(files, held=None):
    """README.md says that llms.txt lists every file: each file of data/ stands there by its path, and data.md names it. The
    schemas, the files of data/definitions/ and the sweeps stand there by their pattern."""
    if held is None:
        held = sorted(p.relative_to(DATA).as_posix() for p in Path(DATA).rglob("*") if p.is_file() and not p.name.startswith("."))
    held = [f for f in held if not f.startswith(("schema/", "definitions/", "sweeps/F"))]
    out = ["llms.txt: data/%s is not listed: say in scripts/build.py what it holds" % f for f in held if not re.search(r"\bdata/%s(?![\w/-]|\.\w)" % re.escape(f), files["llms.txt"])]
    return out + ["scripts/build.py: OTHER_FILES names %s, which is no file of data/" % f for f, _t in OTHER_FILES if f not in held]


def readings(rows, old):
    """What the references page says of the reading behind the names: rows of data/citations.tsv, (file, work) pairs of citations_unread.tsv."""
    read = {r["citation"] for r in rows if r["opened"] != "none"}
    none, open_ = {r["citation"] for r in rows} - read, {w for _f, w in old}
    works = read | none | open_
    kinds = collections.Counter(min((r["opened"] for r in rows if r["citation"] == w), key=citations.OPENED.index) for w in read)
    words = {"paper": "the text", "abstract": "the abstract", "record": "the record of the publisher or a library alone", "second": "another source that says what stands in it"}
    return ("**A citation here is not a statement that somebody read the work.** The files of the project name %d works by author and year. For %d of them "
            "it is recorded what was opened, for at least one file that names them (at best: %s); for the other **%d** no reading is recorded: they were named before the "
            "record was kept, or it says that nothing was opened. `data/citations.tsv` says what was opened and what of the file's words stands there, `data/citations_unread.tsv` "
            "lists the names without such a line, and `scripts/citations.py` refuses a new name without one."
            % (len(works), len(read), ", ".join("%s for %d" % (words[k], kinds[k]) for k in citations.OPENED if kinds[k]), len(works - read)))


def llms(d, families):
    n_checked = sum(1 for r in d["capabilities"] if r["state"].startswith("checked"))
    return f"""# net-oracles

A survey of network-analysis software. It records which tool implements which measure, how conventions differ between tools (normalization, direction, weights, self-loops, ties, defaults, tolerances), defects, conventions and limitations found in them, how tools were benchmarked, and the papers the measures come from.

Counts: {len(d['tools']) - 1} tools (tools.json has {len(d['tools'])} records: the one more, `definition`, is our own evaluation of the definitions), {len(d['measures'])} measures grouped into {len(d['concepts'])} concepts in {len(families)} families, {len(d['corroboration'])} entries of the manifest (a measure with its parameters; one measure can have several, most have none), {len(d['capabilities'])} measure-by-tool entries ({n_checked} checked by running the tool), {len(d['conventions'])} convention records, {len(d['findings'])} findings, {len(d['hosted'])} benchmark rows.

Source of truth is data/. Pages are generated from it by scripts/build.py (python3, standard library only). Raw base: https://raw.githubusercontent.com/knapply/net-oracles/main/ ; site: https://knapply.github.io/net-oracles/

## Data files and schemas

- data/tools.json (schema data/schema/tools.schema.json): array of tools. Fields: id, name, language, version_tested (the version its lock installs; empty for a tool that was not run), version_documented (the version whose documentation was read, for a tool that was not run), pack_version (only where the pinned reference pack was built from another version), license, homepage, citation_key, role (checked | run-not-compared | documented-only | benchmarked-only | reference), how_run, api_listing.
- data/measures.json (data/schema/measures.schema.json): array of measures (one per tool function or published quantity; the unit all other files refer to). Fields: id, name, family (the original catalogue family; browsing families come from concepts.json), concept (id in concepts.json), variant (short label of this measure within its concept), definition, references (BibTeX keys).
- data/concepts.json (data/schema/concepts.schema.json): array of concepts. A concept groups measures that are the same quantity, an alternative algorithm for it, a normalization, direction or weighting option of it, or one tool's function for it; measures that compute different quantities are never merged. Fields: id (snake_case), name, family, subfamily, definition, references (BibTeX keys, union of its measures' keys). The grouping rules are in data/README.md.
- data/aliases.csv (data/schema/aliases.schema.json, generated by scripts/build.py): one row per measure id. Columns: measure, concept, family, subfamily, page (site-relative path of the concept page), anchor (section of that page for this measure). Use it to map an old measure id, or any measure id found in capabilities.csv, conventions.json, findings.json or benchmarks, to its concept page.
- data/capabilities.csv (data/schema/capabilities.schema.json): one row per measure and tool. Columns: measure, tool, state, api_names (semicolon separated), comparisons_agreeing, comparisons_differing, source.
  State vocabulary: reported-in-docs (listed in the tool's documentation or public API, not run); checked-agrees (run, agrees with the reference value within tolerance); checked-convention (run, differs on some inputs by a documented convention); checked-defect (gives a wrong result on some input: a finding of kind defect with a runnable program names the measure and tool); checked-no-value (run, returns no value or an error on the compared inputs). Tools with role documented-only only have reported-in-docs. Precise definitions, the comparison rules (tolerances, exact for integers and sets, partitions up to relabelling, ties, sign of eigenvectors, seeds or distributions for random algorithms) and the fixture list are at method.html (How entries are labelled). checked-agrees means the tool equals the reference value on every fixture that applies and that the tool accepts, after the fixed step data/entries.csv gives for it, if any (NetworKit's undirected betweenness is twice the reference value and agrees after halving), and with no other convention mapped; conventions are mapped only for checked-convention. A blank (absent row) means not known to implement it.
- data/keys.csv (data/schema/keys.schema.json, generated by scripts/keys.py; the page is keys.html): from the names of a measure to the manifest key a library is judged by. Columns: key, area, measure (measures.json[].id or empty), name, names (functions of tools), params, applies_to, weights, asked_by, returns (the form of the answer), network and example (one reference as nested lists, cut short), sources, established.
- data/entries.csv (data/schema/entries.schema.json, generated by scripts/entries.py): one row per manifest entry and tool. Columns: measure, tool, entry, against (definition: the entry has a direct evaluation of the definition; tools: only tools of different libraries are compared; nothing: neither, and no state rests on it), step (what our script does to the tool's answer before the comparison: halved, 1 subtracted; empty when nothing), tool_returns (what the tool itself returns there). fitted (the entries whose rule was fitted to this tool's own output and that its value is held to: equality with one is no agreement and no second source). An entry that agrees and has a step must be quoted with it.
- data/reasons.json (data/schema/reasons.schema.json): one record per capabilities.csv row whose state is not checked-agrees (join: measure, tool). Fields: measure, tool, state, reason (plain words, generated), short (one sentence), why (the hand-written part of reason), convention, relation, inputs, tolerance, findings, observed and expected (checked-defect), beside (checked-defect: the record the comparisons alone give), source, why_not_run (reported-in-docs only), reason_incomplete, missing.
- data/fixtures.json (data/schema/fixtures.schema.json): the input graphs of the comparisons. Fields: name, tier, nodes, edges, directed, weights, tags, description (with the source), references.
- data/conventions.json (data/schema/conventions.schema.json): array of records per measure, variant and tool. Fields: measure, variant, manifest, tool, scope (any | directed | undirected), weights_required, call (how the tool was invoked), outcome (agrees | differs | no-value-on-some-inputs | documented), differs_when and undefined_when (structural conditions such as loops, multi_edges, directed, disconnected, ties), only_on, dimensions (normalization, direction, weights, self_loops, multi_edges, ties, defaults), note, tolerance {{abs, rel}} (0 means exact), optional differs_on_inputs, no_value_on_inputs, bound (at least | at most: held to a limit on that side of the reference value only), reference.
- data/sweeps/FNNN.py, .R or .java and FNNN.txt: per finding whose text counts over many graphs, the program that counts, and what it prints with the locked versions (scripts/sweeps.py). The first line of the program names its environment.
- data/findings.json (data/schema/findings.schema.json): array of findings. Fields: id, tool, version, measure (nullable), kind (defect | convention | limitation), status (reproduced | observed | reported), title, affected_if (defects only: who meets it, completes 'You are affected if'), reproduction (a complete program; every defect has one), reproduction_env, reproduction_output (what it prints), no_program (without a program: why), observed, expected, evidence, last_tested (version, date), fixed_in (version, date, evidence; only when a later version no longer shows it), references. What makes a finding a defect, a limitation or a convention: data/findings_rule.md. Ids no longer on the list, with the reason: data/findings_withdrawn.json. Superseded wordings: data/findings_history.json.
- data/benchmarks/results.csv (data/schema/benchmarks-results.schema.json): withdrawn: the rows contradict their own repeats (bench/results/hosted-changes.json); do not use them. Columns: suite, graph, nodes, edges, measure, tool, tool_version, seconds (empty when over budget), peak_megabytes, threads (what the tool ran with), thread_mode (one, all or default: one thread, every core offered, the tool's own choice), status. Method: data/benchmarks/method.md.
- data/benchmarks/hosted.csv (data/schema/benchmarks-hosted.schema.json): the same columns, `first_call_seconds` (wall time of the first call on the graph with nothing kept from earlier calls, a conversion included), `cores_used` (CPU time over wall time of the timed calls, measured) `job` (the workflow job the row was measured in, group/replicate), `replicates` (how many of the planned replicates finished) and `flag` (the worst thing wrong with any planned replicate, with its count; empty when all are clean), suite always `hosted`, measured on GitHub-hosted runners; never combined with results.csv. thread_mode is one (one thread, the tool held to one CPU) or all (every core of the runner offered). peak_megabytes is the peak resident memory of the tool's processes during one call above what they held before the graph was read, empty where it was not taken per call; baseline_megabytes is what they held then, and a figure under 1 is below what the method resolves. Derived from the timing records bench/results/hosted-cells.jsonl.gz by bench/published.py. data/benchmarks/hosted-environments.json (data/schema/benchmarks-hosted-environments.schema.json): one record per tool and suite with the runner hardware, date and run id.
- data/definitions/<family-slug>.json (data/schema/definitions.schema.json): one file per family with the precise definitions of its concepts, keyed by concept id. Per concept: status (complete | partial | name_only), note, notation (symbol, meaning), formulas (name, latex, applies_to, where), variants (measure id -> what changes in the formula), edge_cases (case, definition_gives, tools: tool id -> status agrees | differs | no_value | documented | not_recorded, behaviour, source, optional measure and finding), references (BibTeX keys). The edge-case ids and their meaning are in data/definitions/_vocabulary.json. Procedure: data/definitions/README.md.
- data/examples.json: object keyed by concept id. Per concept: network (edges as `ab`, undirected, or `a>b`, directed) and text (the values worked out from the definition, and what a tool with another convention gives).
- data/references.bib: BibTeX for every key used above.
{chr(10).join("- data/%s: %s" % x for x in OTHER_FILES)}

## Joins

reasons.measure/tool -> capabilities.measure/tool; measures.concept -> concepts.id; aliases.measure -> measures.id; aliases.concept -> concepts.id; capabilities.measure -> measures.id; capabilities.tool -> tools.id; conventions.measure/tool -> measures.id/tools.id; findings.tool -> tools.id; findings.measure -> measures.id (nullable); benchmarks.tool -> tools.id; every citation key -> references.bib; definitions concept key -> concepts.id, variants key -> measures.id, edge_cases[].case -> definitions/_vocabulary.json, edge_cases[].tools key -> tools.id. Page for a concept: measures/<family-slug>/<concept id>.html, where family-slug is the family name in lower case with runs of other characters replaced by a hyphen (see aliases.csv, column page). Each measure is a section of its concept page with anchor = the measure id (characters other than letters, digits, underscore, dot and hyphen become hyphens), so the page of a measure is aliases.page + "#" + aliases.anchor. Family overview: measures/<family-slug>/. Page for a tool: tools/<id>.html. To join a measure-level table to concepts: join on measure id with measures.json (concept, variant) and then with concepts.json (family, subfamily).

## Conventions of the data

Edge ends are called source and target. {page_text.REFERENCE} Every state other than checked-agrees has a reason in data/reasons.json. UCINET is documented-only: it was never run. Tool versions are those tested; findings may not hold in later versions.

## Oracle harness (harness/)

Reproduces every reference value. harness/manifest/<area>.yaml: one entry per measure variant, keyed by variant id, with params (the parameters every oracle computes with), applies_to, requires_weights and oracles (tool id -> oracle options, tolerance, documented differences). harness/fixtures/, fixtures-extra/ and derived/: the test graphs (edge lists with source and target columns). harness/golden/<tool>/: the values each tool returned per fixture and variant, with a VERSION file recording the tool version; golden-sized/ holds the larger graphs. harness/oracles/: one script per tool and area (Python *_oracle.py, R *.R), each tool used as a black box; harness/run_oracles.py reruns a script only when its inputs change (hashes in harness/golden/.hashes/). The manifest variant id is the measure id used in data/ where the measure was checked.

## Regenerate and validate

python3 scripts/build.py          # write pages
python3 scripts/build.py --check  # validate data against schemas, check that every measure appears in exactly one concept page and every alias resolves, and fail if pages are stale
"""


# ---------------------------------------------------------------- main
GENERATED_DIRS = ["tools", "measures"]
GENERATED_TOP = ["index.md", "start.md", "method.md", "data.md", "matrix.md", "findings.md", "benchmarks.md", "references.md", "not-established.md", "keys.md", "llms.txt", "data/aliases.csv"]


def existing_generated():
    out = set(p for p in GENERATED_TOP if os.path.exists(os.path.join(ROOT, p)))
    for dname in GENERATED_DIRS:
        base = os.path.join(ROOT, dname)
        for dp, _, fns in os.walk(base):
            for fn in fns: out.add(os.path.relpath(os.path.join(dp, fn), ROOT).replace(os.sep, "/"))
    return out


def check_pages(d, files):
    """Every measure is in exactly one concept page, and every alias resolves to an anchor on its page."""
    errs = []
    rows = list(csv.DictReader(io.StringIO(files["data/aliases.csv"])))
    for r in rows:
        if r["anchor"].startswith("concept-"): errs.append("anchor %s clashes with the reserved concept- prefix" % r["anchor"])
    asch = load_json("schema/aliases.schema.json")
    for i, r in enumerate(rows): errs += validate(dict(r), asch, "aliases[%d]" % i)
    seen = collections.Counter(r["measure"] for r in rows)
    for m in d["measures"]:
        if seen[m["id"]] != 1: errs.append("measure %s has %d aliases" % (m["id"], seen[m["id"]]))
    cmem = {c["id"]: {m["id"] for m in d["measures"] if m["concept"] == c["id"]} for c in d["concepts"]}
    anchors = collections.defaultdict(list)
    for r in rows:
        p = r["page"][:-5] + ".md"
        if p not in files: errs.append("alias %s: no page %s" % (r["measure"], r["page"])); continue
        if ("{#%s}" % r["anchor"]) not in files[p]: errs.append("alias %s: no anchor %s in %s" % (r["measure"], r["anchor"], r["page"]))
        anchors[(r["page"], r["anchor"])].append(r["measure"])
    for k, v in anchors.items():
        if len(v) > 1: errs.append("anchor %s used by %s" % (k, v))
    pages = {p for p in files if p.startswith("measures/") and p.count("/") == 2 and not p.endswith("/index.md")}
    if len(pages) != len(d["concepts"]): errs.append("concept pages %d != concepts %d" % (len(pages), len(d["concepts"])))
    for p in pages:
        body = files[p]
        found = {a for a in re.findall(r"^## .*\{#([^}]+)\}\s*$", body, re.M) if not a.startswith("concept-")}
        want = {slug(i) for c in d["concepts"] if p.endswith("/%s.md" % c["id"]) for i in cmem[c["id"]]}
        for a in found:
            x = next((s for m, s in d["standing"].items() if slug(m) == a), None)
            first = body.split("{#%s}\n" % a, 1)[1].strip().split("\n", 1)[0]
            need = bool(x and (x["state"] in NOT_ESTABLISHED or x["unsettled"]))
            if need != bool(re.match(r"\*\*Not established(:| for directed)", first)): errs.append("page %s: the first line of %s does not say whether its value is established" % (p, a))
            if need and not body.split("{#concept-top}\n", 1)[1].strip().startswith("**Not established"): errs.append("page %s: its first line does not say that %s is not established" % (p, a))
        if found != want: errs.append("page %s: sections do not match its measures" % p)
    return errs


def placed():
    """agreement/map.toml: the links of entries to measures, and the entries without one (scripts/entries.py)."""
    with open(os.path.join(ROOT, "agreement", "map.toml"), "rb") as f: return tomllib.load(f)


def check_steps(d, files):
    """No page shows the state of an entry whose value our script changed first without the step, and every
    value that is computed stands on a page."""
    al = {r["measure"]: r for r in csv.DictReader(io.StringIO(files["data/aliases.csv"]))}
    ent, page_of = page_text.Entries(d["entries"], {t["id"]: t["name"] for t in d["tools"]}), lambda m: (al[m]["page"][:-5] + ".md", al[m]["anchor"])
    return (page_text.unsaid(files, ent, {(r["measure"], r["tool"]): r["state"] for r in d["capabilities"]}, page_of)
            + page_text.unshown(files, ent, placed(), page_of) + page_text.unfitted(files, ent, page_of))


def load_ratios():
    """The ratio rows of the hosted comparisons (bench/results/hosted-ratios.csv, derived by bench/published.py)."""
    p = os.path.join(ROOT, "bench", "results", "hosted-ratios.csv")
    if not os.path.exists(p): return []
    with open(p, encoding="utf-8", newline="") as f: return list(csv.DictReader(f))


def hosted_medians(rows, table, mode_label):
    """Median seconds side by side, only for what may stand side by side: one measure, thread mode, work class
    and kind of cores, cells that have a ratio, are clean in every replicate and take more than a call's overhead, and the
    graphs that every tool of the table finished."""
    labels = {r["entry"]: r["label"] for r in rows}
    at = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(list)))
    for r in rows:
        if r["ratio"] and not r["replicate_flag"] and r["call_overhead"] != "True" and not r.get("no_claim"): at[(r["entry"], r["mode"], r["class"], r["ran_on"])][(r["subject"], r["version"])][r["graph"]].append(r)
    text = ("### Median time per measure (hosted)\n\nOnly tools that did the same proved work on the same kind of cores stand in one table, and only "
            "over the graphs that every tool of the table finished: medians over different graphs can put the slower tool first. The number of those "
            "graphs is in the heading; graphs on which any replicate is flagged, or the reference's call takes under 0.1 ms, are left out, and so is the group d8, a check of the instrument on very small graphs; a tool that finished more is compared graph by graph in `bench/results/hosted.md`. These medians carry no error and are over three machines: whether one tool is faster than another is said, graph by graph, only there. Measures not listed have no "
            "two tools with proved equal work in these records.\n\n")
    num = lambda xs: "%.4g" % statistics.median(xs) if xs else ""
    for (entry, mode, cls, on), tools in sorted(at.items(), key=lambda kv: (kv[0][0], kv[0][1] != "one", kv[0][2:])):
        common = sorted(set.intersection(*(set(g) for g in tools.values())))
        if len(tools) < 2 or not common: continue
        out = []
        for (t, v), g in sorted(tools.items()):
            per = lambda col: [statistics.median(x) for x in ([float(r[col]) for r in g[n] if r[col]] for n in common) if x]
            out.append([esc(t), esc(v), len(g), num(per("median_seconds")), num(per("first_seconds")), num(per("baseline_mb")), num(per("peak_mb"))])
        text += "#### %s, %s, %s: %d graph%s\n\n%s: %s.\n\n" % (esc(labels[entry]), "one thread" if mode == "one" else mode_label.get(mode, mode), "one core used" if on == "one" else "several cores used",
                                                          len(common), "" if len(common) == 1 else "s", esc(cls), ", ".join(common))
        text += table(["Tool", "Version", "Graphs it finished", "Median seconds", "Median first call, seconds", "Median baseline MB", "Median peak MB above it"], out) + "\n\n"
    return text


def hosted_from_records():
    """The hosted timing rows and their machines must be what the committed timing records give
    (bench/published.py): a number in data/benchmarks/hosted.csv that no record holds is an error, and so
    are records without the protocol's evidence (load, both thread modes, memory)."""
    sys.path.insert(0, os.path.join(os.path.dirname(DATA), "bench"))
    import published
    if not os.path.exists(published.RECORDS):
        return ["hosted benchmarks: the records bench/results/hosted-cells.jsonl.gz are missing"]
    return ["hosted benchmarks: %s differs from what bench/results/hosted-cells.jsonl.gz gives (python3 bench/published.py write)" % rel
            for rel in published.check(data_only=True)] + \
           ["hosted benchmarks: the records may not be published: " + why
            for why in published.protocol_problems(published.load(published.RECORDS), rows=[])]


def main(argv):
    ap = argparse.ArgumentParser(description="Write the pages from data/, or check that they are current.", allow_abbrev=False)
    ap.add_argument("--check", action="store_true", help="write nothing; fail when the data is not valid or a page is not current")
    check = ap.parse_args(argv).check
    errs = absent()
    if errs:
        print("data/ lacks what the pages need:")
        for e in errs: print("  " + e)
        return 1
    d = load_all()
    errs = check_data(d)
    if errs:
        print("data validation failed:")
        for e in errs[:50]: print("  " + e)
        if len(errs) > 50: print("  ... %d more" % (len(errs) - 50))
        return 1
    files = build(d)
    perrs = check_pages(d, files) + check_open(d, files) + check_steps(d, files) + not_there(files["data.md"]) + unlisted(files)
    perrs += start_here.broken_links(("start.md", "index.md"), files)
    perrs += left_out_rows.unprinted(left_out_rows.rows(Path(ROOT)), files, code, esc)
    if perrs:
        print("page validation failed:")
        for e in perrs[:50]: print("  " + e)
        return 1
    if check:
        stale = []
        for p, content in files.items():
            fp = os.path.join(ROOT, p)
            if not os.path.exists(fp) or open(fp, encoding="utf-8").read() != content: stale.append(p)
        extra = sorted(existing_generated() - set(files))
        if stale or extra:
            print("stale generated files: %d, unexpected files: %d" % (len(stale), len(extra)))
            for p in stale[:20]: print("  stale: " + p)
            for p in extra[:20]: print("  unexpected: " + p)
            print("run: python3 scripts/build.py")
        cites = check_citations({f["id"] for f in d["findings"]} | {f["id"] for f in d["withdrawn"]})
        for e in cites[:50]: print("  " + e)
        if stale or extra or cites: return 1
        print("ok: data valid, %d generated files current" % len(files))
        return 0
    for p in sorted(existing_generated() - set(files)): os.remove(os.path.join(ROOT, p))
    for p, content in files.items():
        fp = os.path.join(ROOT, p)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "w", encoding="utf-8") as f: f.write(content)
    print("wrote %d files" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
