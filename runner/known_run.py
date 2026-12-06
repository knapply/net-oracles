"""`python3 -m runner known`: every row of catalog/known.toml as a `known` lane cell for the
NetworkX adapter and, with --candidate DIR, for the candidate (the rows whose entry its
entries.toml [known] table maps), through the real executor and judge, plus three canaries
(P1, P3, P5) planted around real candidate cells."""
import importlib.metadata
import os
import sys
import tempfile
import tomllib

from runner import candidate as candmod, config, judge as judgemod, known, plan as planmod, run as runmod, \
    store as storemod

CAT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog")
REFERENCE_TOOLS = ("networkx",)
SUBJECT = "candidate"
CANARIES = (("P1", "known_cycle_n8", "closeness"), ("P3", "known_path_n8", "degree"),
            ("P5", "known_complete_n7", "degree"))
CANARY_EXPECT = {"P1": "mismatch.value", "P3": "mismatch.shape", "P5": "blocked:wrong_input"}


def _documented(cand=None):
    """Declarations against the known answers: the reference tools' (catalog/documented.toml) and
    the candidate's own (expect/known.toml, rows without `tool`)."""
    with open(os.path.join(CAT, "documented.toml"), "rb") as f:
        rows = tomllib.load(f).get("documented", [])
    out = {(r["tool"], r["graph"], r["measure"]): (r.get("kind", "documented"), r["reason"]) for r in rows}
    if cand is not None and os.path.exists(cand.expect_path("known.toml")):
        with open(cand.expect_path("known.toml"), "rb") as f:
            for r in tomllib.load(f).get("documented", []):
                out[(SUBJECT, r["graph"], r["measure"])] = (r.get("kind", "documented"), r["reason"])
    return out


def _decl(doc, tool, row, kind):
    k, reason = doc.get((tool, row["graph"], row["measure"]), (None, None))
    return reason if k == kind else None


def build_spec(tools=REFERENCE_TOOLS, graphs=None, canaries=True, cand=None):
    """Rows for each reference tool in `tools` and, given `cand`, for the candidate."""
    with open(os.path.join(CAT, "graphs.toml"), "rb") as f:
        cat = tomllib.load(f)
    with open(os.path.join(CAT, "known.toml"), "rb") as f:
        rows = tomllib.load(f)["known"]
    gsel = {gid: g for gid, g in cat.items() if "known" in g.get("role", [])
            and (graphs is None or gid in graphs)}
    spec_tools = {
        "networkx": {"kind": "tool", "module": "runner.adapters.networkx", "env_lock": "none", "image": "none",
                     "version": importlib.metadata.version("networkx")},
    }
    spec_tools = {t: v for t, v in spec_tools.items() if t in tools}
    tools = list(spec_tools)
    if cand is not None:
        spec_tools[SUBJECT] = cand.tool()
        tools.append(SUBJECT)
        for pid, _g, _m in CANARIES:
            spec_tools["canary_" + pid] = cand.fault_tool({"fault": pid})
    doc = _documented(cand)
    out = []
    lim = {"wall_s": 120.0}
    for r in rows:
        if r["graph"] not in gsel:
            continue
        ref = {"value": [float(x) for x in known.flat(r["value"])], "id": r["formula"], "independence": "formula"}
        for t in tools:
            settings = r["settings"]
            if t == SUBJECT:
                if r["entry"] not in cand.known_entries:
                    continue
                settings = dict(settings, call=cand.known_entries[r["entry"]])
            out.append({"id": f"{t}/{r['graph']}/{r['measure']}", "tool": t, "graph": r["graph"],
                        "entry": r["entry"], "settings": settings, "lane": "known", "judge": "known",
                        "ref": ref, "tol": {"unit_rel": float(r["tol"])}, "limits": lim,
                        "undefined": r["value"] == "nan",
                        "documented": _decl(doc, t, r, "documented"),
                        "allow_unsupported": _decl(doc, t, r, "unsupported") is not None})
    if canaries and cand is not None:
        for pid, gid, meas in CANARIES:
            r = next((x for x in rows if x["graph"] == gid and x["measure"] == meas), None)
            if r is None or gid not in gsel or r["entry"] not in cand.known_entries:
                continue
            out.append({"id": f"canary-{pid}/{gid}/{meas}", "tool": "canary_" + pid, "graph": gid,
                        "entry": r["entry"], "settings": dict(r["settings"], call=cand.known_entries[r["entry"]]),
                        "lane": "plant", "judge": "known",
                        "canary": True, "expect": CANARY_EXPECT[pid], "undefined": False, "ref": {"value": [float(x) for x in known.flat(r["value"])]},
                        "tol": {"unit_rel": float(r["tol"])}, "limits": lim})
    graphs_spec = {gid: {k: v for k, v in g.items() if k not in ("role", "licence")} for gid, g in gsel.items()}
    return {"tools": spec_tools, "graphs": graphs_spec, "rows": out}


def run_known(cfg=None, out_dir=None, tools=REFERENCE_TOOLS, graphs=None, cache=True, emit=print, quiet=False,
              cand=None):
    """Plan, run and judge. Returns (verdict, records, counts)."""
    cfg = cfg or config.load()
    tools = tuple(tools)
    spec = build_spec(tools, graphs, cand=cand)
    plan = planmod.expand(spec, planmod.host_context(cfg))
    out_dir = out_dir or tempfile.mkdtemp(prefix="runner-known-")
    st = storemod.Store(os.path.join(out_dir, "store") if cache else tempfile.mkdtemp(prefix="runner-nostore-"))
    try:
        ex = runmod.Executor(cfg, st, out_dir=out_dir, emit=(lambda s: None) if quiet else
                             (lambda s: print(s, file=sys.stderr, flush=True)))
        recs = ex.run(plan, audit_fraction=0.0)
        verdict = judgemod.judge(plan, recs, ex.blob_getter(), cfg, ex.audit_rows)
    finally:
        st.close()
    counts = {}
    for r in verdict.rows:
        if r.canary:
            continue
        tool = r.id.split("/")[0]
        counts.setdefault(tool, {}).setdefault(str(r.outcome), 0)
        counts[tool][str(r.outcome)] += 1
    return verdict, recs, counts, out_dir


def main(argv=None, out=None):
    import argparse
    ap = argparse.ArgumentParser(prog="python3 -m runner known")
    ap.add_argument("--out")
    ap.add_argument("--tools", default=",".join(REFERENCE_TOOLS),
                    help="reference tools (comma-separated; empty for none)")
    ap.add_argument("--candidate", help="a candidate directory: its rows and the canaries around it")
    ap.add_argument("--no-cache", action="store_true")
    args = ap.parse_args(argv)
    try:
        cand = candmod.load(args.candidate) if args.candidate else None
    except candmod.CandidateError as e:
        print(f"INFRA known: {e}")
        return 2
    verdict, recs, counts, out_dir = run_known(out_dir=args.out, tools=[t for t in args.tools.split(",") if t],
                                               cache=not args.no_cache, cand=cand)
    for tool, c in sorted(counts.items()):
        print(f"{tool}: " + ", ".join(f"{n} {o}" for o, n in sorted(c.items(), key=lambda x: -x[1])))
    for line in verdict.summary_lines():
        print(line)
    print(f"records: {os.path.join(out_dir, 'records.jsonl')}")
    return 0 if verdict.passed else 1
