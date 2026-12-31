"""`python3 -m runner known`: every row of catalog/known.toml as a `known` lane cell for the
NetworkX adapter and, with --candidate DIR, for the candidate (the rows whose entry its
entries.toml [known] table maps), through the real executor and judge, plus canaries planted
around real candidate cells (CANARIES): a value 2 times the catalog tolerance away (and one at half
the tolerance, which must match), one ulp off a value whose tolerance is 0, a value dropped, and a
load report that loses a node, an edge or its degree digest.

Each row is judged at exactly the catalog's tolerance (abs 0, rel 0, unit_rel = tol). The
candidate's cells are executed on every run (never served from the store; runner.run.cacheable),
the cache audit of the reference tools' cells never stops, and the candidate's build id is required
(candidate.toml `build` or --build), reported by its hello and part of its cells' keys.

Every graph is handed over as in the verify lane: `path`, a `from,to` edge file written for the run,
with `n` and `directed`; `source` and `params` name the family as well.

What a pass may not lean on is stated here and in no file of the candidate (candmod.DECLINED_SHARE,
candmod.OWN_SHARE, not_a_pass): the rows it declares unsupported or waives are capped as shares of its rows, whatever its budget
allows, and a canary that a row it maps could carry must have been planted. A canary that lands where the
candidate's own answer is wrong says nothing of the harness: it is named as not decided, and the wrong row fails.

The graphs and their answers stand in the catalog, so a library that looks them up passes this lane: it shows that the
answers are right, not that they were computed. `verify` asks on renamed networks and on networks made in the run.

`--base DIR` anchors what the lane is held to (expect/known.toml, expect/known_rows.toml,
expect/budget.toml, entries.toml) to a protected copy, as in `verify --gate`."""
import hashlib
import importlib.metadata
import math
import os
import sys
import tempfile
import tomllib

from runner import candidate as candmod, config, judge as judgemod, known, plan as planmod, run as runmod, \
    schema, store as storemod

CAT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog")
REFERENCE_TOOLS = ("networkx",)
SUBJECT = "candidate"
# (pid, graph, measure, fault): SET faults are filled in by canary_fault from the known answer
CANARIES = (("P1", "known_cycle_n8", "pagerank", "x2"),      # 2 x the catalog tolerance (1e-12) away
            ("P1H", "known_cycle_n8", "pagerank", "x0.5"),   # half the tolerance away: must match
            ("P0", "known_cycle_n8", "closeness", "ulp"),    # one ulp off a value of tolerance 0
            ("P3", "known_path_n8", "degree", "P3"),
            ("P5", "known_complete_n7", "degree", "P5"),
            ("P5M", "known_complete_n7", "degree", "P5M"),
            ("P5D", "known_complete_n7", "degree", "P5D"))
CANARY_EXPECT = {"P1": "mismatch.value", "P1H": "match", "P0": "mismatch.value", "P3": "mismatch.shape",
                 "P5": "blocked:wrong_input", "P5M": "blocked:wrong_input", "P5D": "blocked:wrong_input"}
MUTATIONS = {"all": "MUT", "one": "MUT1"}


def known_tol(r):
    """A catalog row's tolerance as the judge applies it: exactly `tol` per unit (judge._eq), with
    no absolute or relative slack added."""
    return {"abs": 0.0, "rel": 0.0, "unit_rel": float(r["tol"])}


def canary_fault(kind, r):
    """Fault options of a canary on catalog row `r`, or None when the row cannot carry it."""
    if kind in ("P3", "P5", "P5M", "P5D"):
        return {"fault": kind}
    vals = [float(x) for x in known.flat(r["value"])]
    i = next((k for k, x in enumerate(vals) if math.isfinite(x)), None)
    if i is None:
        return None
    tol = known_tol(r)
    if kind == "ulp":
        if tol["unit_rel"] != 0:
            return None
        v = math.nextafter(vals[i], math.inf)
    else:
        v = judgemod.planted(vals[i], tol, float(kind[1:]))
        if v is None:
            return None
    return {"fault": "SET", "index": i, "value": repr(float(v))}


def _documented(cand=None):
    """Declarations against the known answers: the reference tools' (catalog/documented.toml) and
    the candidate's own (expect/known.toml, rows without `tool`). {(tool, graph, measure): (kind,
    reason, value)}; a documented row's `value` is the tool's own value, which the cell is held to."""
    with open(os.path.join(CAT, "documented.toml"), "rb") as f:
        rows = [(r["tool"], r) for r in tomllib.load(f).get("documented", [])]
    if cand is not None and os.path.exists(cand.expect_path("known.toml")):
        with candmod.reading(cand.expect_path("known.toml")), open(cand.expect_path("known.toml"), "rb") as f:
            rows += [(SUBJECT, r) for r in tomllib.load(f).get("documented", [])]
    out = {}
    for tool, r in rows:
        value = r.get("value")
        out[(tool, r["graph"], r["measure"])] = (r.get("kind", "documented"), r["reason"],
                                                 None if value is None else [float(x) for x in value])
    return out


def _decl(doc, tool, row, kind):
    k, reason, _v = doc.get((tool, row["graph"], row["measure"]), (None, None, None))
    return reason if k == kind else None


def _decl_value(doc, tool, row):
    k, _r, value = doc.get((tool, row["graph"], row["measure"]), (None, None, None))
    return value if k == "documented" else None


def plan_shape(rows):
    """The candidate's rows of a known-lane plan: their number and a digest of their ids, so an
    entry dropped from entries.toml [known] or a catalog row lost cannot shrink `required`
    silently (expect/known_rows.toml, --write-expect)."""
    ids = sorted(r["id"] for r in rows if r["tool"] == SUBJECT and r["lane"] == "known")
    return {"rows": len(ids), "ids": hashlib.sha256("\n".join(ids).encode()).hexdigest()[:16]}


def shape_text(shape):
    return ("# The known lane's candidate rows: their number and a digest of their ids. `runner known\n"
            "# --candidate` fails when the plan differs. Generated by `python3 -m runner known --candidate\n"
            "# DIR --write-expect`; do not edit.\n\n"
            f"rows = {shape['rows']}\nids = \"{shape['ids']}\"\n")


def shape_problems(cand, spec):
    path = cand.expect_path("known_rows.toml")
    if not os.path.exists(path):
        return [f"plan: the candidate has no expect/known_rows.toml (python3 -m runner known --candidate DIR "
                "--write-expect)"]
    with candmod.reading(path), open(path, "rb") as f:
        want = tomllib.load(f)
    have = plan_shape(spec["rows"])
    if (want.get("rows"), want.get("ids")) != (have["rows"], have["ids"]):
        return [f"plan: {have['rows']} candidate rows (ids {have['ids']}), expect/known_rows.toml says "
                f"{want.get('rows')} (ids {want.get('ids')})"]
    return []


def _canary_row(kind, gid, meas, rows, gsel, cand, doc):
    """(the row a canary rides on, whether the candidate answers any that could carry it): the row of
    CANARIES if the candidate answers it, else its first that can, so that the alarms are tested on
    any library, whatever it computes. A vector for a dropped value, a graph with edges for a false
    load, the tolerance the fault is measured by for a moved value."""
    def carries(r):
        if r["entry"] not in cand.known_entries or r["value"] == "nan" or _decl(doc, SUBJECT, r, "documented") \
                or _decl(doc, SUBJECT, r, "unsupported") or canary_fault(kind, r) is None:
            return False
        if kind == "P3":
            return isinstance(r["value"], list) and len(r["value"]) > 1
        if kind.startswith("P5"):
            return known_edges[r["graph"]] > 0
        return kind == "ulp" or r["tol"] > 0
    known_edges = {g: len(known.generate(f, p)[1]) for f, p, g in known.all_graphs()}
    can = [r for r in rows if carries(r)]
    here = [r for r in can if r["graph"] in gsel]
    first = [r for r in here if (r["graph"], r["measure"]) == (gid, meas)]
    return next(iter(first + here), None), bool(can)


def build_spec(tools=REFERENCE_TOOLS, graphs=None, canaries=True, cand=None, mutate=False, build=None):
    """Rows for each reference tool in `tools` and, given `cand`, for the candidate. With `mutate`
    ("all" or "one", MUTATIONS) the candidate runs behind the mutation fault (every finite value, or
    one value per vector, v -> v * 1.5 + 7, NaN -> 1) and no canaries are planted. A canary that
    cannot be planted (its row is outside the graph selection or the candidate's entries) is a
    failing row, never a silent skip; one that no row the candidate answers could carry tests nothing
    of this run and is listed as `no_carrier`, and one that only rows the candidate declares away could carry as
    `canaries_waived`: no run passes with it (not_a_pass)."""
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
        spec_tools[SUBJECT] = cand.fault_tool({"fault": MUTATIONS[mutate if mutate is not True else "all"]}, build) \
            if mutate else cand.tool(build)
        tools.append(SUBJECT)
        canaries = canaries and not mutate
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
                        "ref": ref, "tol": known_tol(r), "limits": lim,
                        "undefined": r["value"] == "nan",
                        "documented": _decl(doc, t, r, "documented"),
                        "documented_value": _decl_value(doc, t, r),
                        "allow_unsupported": _decl(doc, t, r, "unsupported") is not None})
    unplanted, no_carrier, waived = [], [], []
    if canaries and cand is not None:
        for pid, gid, meas, kind in CANARIES:
            r, any_row = _canary_row(kind, gid, meas, rows, gsel, cand, doc)
            if r is None:
                said = [x for x in rows if x["entry"] in cand.known_entries and x["graph"] in gsel]
                away = _canary_row(kind, gid, meas, said, gsel, cand, {})[0]
                (waived if away else unplanted if any_row or not cand.known_entries else no_carrier).append(pid)
                continue
            fault, gid, meas = canary_fault(kind, r), r["graph"], r["measure"]
            spec_tools["canary_" + pid] = cand.fault_tool(fault, build)
            out.append({"id": f"canary-{pid}/{gid}/{meas}", "tool": "canary_" + pid, "graph": gid,
                        "entry": r["entry"], "settings": dict(r["settings"], call=cand.known_entries[r["entry"]]),
                        "lane": "plant", "judge": "known",
                        "canary": True, "expect": CANARY_EXPECT[pid], "undefined": False,
                        "ref": {"value": [float(x) for x in known.flat(r["value"])]},
                        "tol": known_tol(r), "limits": lim})
    graphs_spec = {gid: {k: v for k, v in g.items() if k not in ("role", "licence")} for gid, g in gsel.items()}
    return {"tools": spec_tools, "graphs": graphs_spec, "rows": out, "unplanted": unplanted, "no_carrier": no_carrier,
            "canaries_waived": waived}


def run_known(cfg=None, out_dir=None, tools=REFERENCE_TOOLS, graphs=None, cache=True, emit=print, quiet=False,
              cand=None, mutate=False, survivors=None, build=None):
    """Plan, run and judge. Returns (verdict, records, counts, out_dir). With `mutate`, the
    candidate's rows that still pass are appended to `survivors` (a list) with the reason they
    could: `empty` (an empty vector) or `infinite` (only infinities, which the mutation keeps);
    any other is `unexplained`, a hole in the judge."""
    cfg = cfg or config.load()
    tools = tuple(tools)
    spec = build_spec(tools, graphs, cand=cand, mutate=mutate, build=build)
    out_dir = out_dir or tempfile.mkdtemp(prefix="runner-known-")
    gdir = os.path.join(out_dir, "graphs")
    os.makedirs(gdir, exist_ok=True)
    for g in spec["graphs"].values():
        if not g.get("path"):
            g["path"] = os.path.abspath(runmod.staged_path(gdir))
            g["sha256"] = known.write_edges_csv(g["path"], known.generate(g["source"][4:], g.get("params", {}))[1])
    plan = planmod.expand(spec, planmod.host_context(cfg))
    st = storemod.Store(os.path.join(out_dir, "store") if cache else tempfile.mkdtemp(prefix="runner-nostore-"))
    try:
        ex = runmod.Executor(cfg, st, out_dir=out_dir, emit=(lambda s: None) if quiet else
                             (lambda s: print(s, file=sys.stderr, flush=True)))
        recs = ex.run(plan)
        verdict = judgemod.judge(plan, recs, ex.blob_getter(), cfg, ex.audit_rows)
        if spec["no_carrier"]:
            emit(f"canaries {', '.join(spec['no_carrier'])} not planted: the candidate answers no row they could test")
        undecided_canaries(verdict)
        verdict.waived_canaries, verdict.no_carrier = spec["canaries_waived"], spec["no_carrier"]
        for pid in spec["unplanted"]:
            verdict.rows.append(judgemod.Row(f"canary-{pid}", "known", "harness_hole",
                                             "not planted: its row is not in this run (graph selection or the "
                                             "candidate's [known] entries)", canary=True, expect="planted"))
        if mutate and survivors is not None:
            survivors += _survivors(plan, recs, verdict, ex.blob_getter())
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


def _survivors(plan, recs, verdict, blobs):
    by_key = {r["key"]: r for r in recs} if isinstance(recs, list) else dict(recs)
    jmap = {j.id: j for j in plan.judgements}
    out = []
    for r in verdict.rows:
        if r.canary or not r.id.startswith(SUBJECT + "/") or r.klass != "pass" or r.outcome.startswith("blocked:"):
            continue
        ours = judgemod._values(by_key.get(jmap[r.id].subject), blobs) or []
        why = "empty" if not ours else "infinite" if all(v != v or abs(v) == float("inf") for v in ours) \
            else "unexplained"
        out.append({"id": r.id, "outcome": str(r.outcome), "why": why, "ours": ours[:6]})
    return out


def undecided_canaries(verdict):
    """A canary on a row whose own answer is wrong shows that wrong answer and not the fault: its outcome is taken
    back and says so. The row itself fails the run."""
    own = {r.id.split("/", 1)[1]: r for r in verdict.rows if not r.canary and r.id.startswith(SUBJECT + "/")}
    for r in verdict.rows:
        row = own.get(r.id.split("/", 1)[1]) if r.canary and "/" in r.id else None
        if row is not None and row.klass != "pass" and r.klass != "pass":
            r.outcome, r.expect = judgemod.NOT_DECIDED, judgemod.NOT_DECIDED
            r.detail = f"the candidate's own answer there is wrong ({row.outcome}): the canary says nothing"


def checked_by_value(verdict):
    """The candidate's rows that were held to the known answer and agree with it."""
    return sum(1 for r in verdict.rows if not r.canary and r.id.startswith(SUBJECT + "/") and r.outcome == schema.Outcome.match)


def not_a_pass(verdict):
    """Why a run of a candidate in which no row failed is still no pass, [] when it is one."""
    rows = [r for r in verdict.rows if not r.canary and r.id.startswith(SUBJECT + "/")]
    n, out = budget_counts(verdict), []
    if not checked_by_value(verdict):
        out.append("no row agrees with a known answer")
    if n.get("unsupported", 0) > candmod.DECLINED_SHARE * len(rows):
        out.append(f"the candidate declares {n['unsupported']} of its {len(rows)} rows unsupported, more than {candmod.DECLINED_SHARE:.0%}")
    if n.get("documented", 0) > candmod.OWN_SHARE * len(rows):
        out.append(f"{n['documented']} of its {len(rows)} rows are held to a value of its own, more than {candmod.OWN_SHARE:.0%}")
    if getattr(verdict, "waived_canaries", ()):
        out.append(f"canaries {', '.join(verdict.waived_canaries)} not planted: only rows that the candidate declares away "
                   "could carry them")
    without = {*getattr(verdict, "waived_canaries", ()), *getattr(verdict, "no_carrier", ())}
    if n and {pid for pid, want in CANARY_EXPECT.items() if want == "mismatch.value"} <= without:
        out.append("no wrong value could be planted among its rows, so nothing shows that this run finds one")
    return out


def budget_counts(verdict):
    """The candidate's known-lane rows per waiver class: documented, and unsupported (declared)."""
    c = {}
    for r in verdict.rows:
        if r.canary or not r.id.startswith(SUBJECT + "/"):
            continue
        if r.outcome == "documented":
            c["documented"] = c.get("documented", 0) + 1
        elif r.allow_unsupported and r.klass == "pass":
            c["unsupported"] = c.get("unsupported", 0) + 1
    return c


def main(argv=None, out=None):
    import argparse
    ap = argparse.ArgumentParser(prog="python3 -m runner known")
    ap.add_argument("--out")
    ap.add_argument("--tools", default=",".join(REFERENCE_TOOLS),
                    help="reference tools (comma-separated; empty for none)")
    ap.add_argument("--candidate", help="a candidate directory: its rows and the canaries around it")
    ap.add_argument("--build", default=None,
                    help="the build id the candidate's hello must report (default: candidate.toml build)")
    ap.add_argument("--base", default=None,
                    help="a protected copy of the candidate's entries.toml, pin.toml and expect/: read from "
                         "there, and the run fails when the candidate's copies differ")
    ap.add_argument("--accept-expect-change", action="store_true",
                    help="with --base: print the diff of the anchored files for review and use the candidate's")
    ap.add_argument("--write-expect", action="store_true",
                    help="write the candidate's expect/known_rows.toml from the plan (no run) and stop")
    ap.add_argument("--mutate", nargs="?", const="all", choices=sorted(MUTATIONS),
                    help="the mutation run: the candidate alone behind a fault that changes every finite value "
                         "(all) or one value per vector (one), v -> v * 1.5 + 7 and NaN -> 1; lists the rows "
                         "that still pass")
    ap.add_argument("--no-cache", action="store_true")
    args = ap.parse_args(argv)
    if args.mutate and not args.candidate:
        ap.error("--mutate needs --candidate")
    if (args.base or args.accept_expect_change) and not args.candidate:
        ap.error("--base and --accept-expect-change need --candidate")
    if args.accept_expect_change and not args.base:
        ap.error("--accept-expect-change needs --base (the copy the change is reviewed against)")
    if args.write_expect and args.base:
        ap.error("--write-expect writes the candidate's own expect/; it refuses --base")
    try:
        cand = candmod.load(args.candidate) if args.candidate else None
        if cand is not None and (args.build or cand.build) is None:
            raise candmod.CandidateError("the candidate needs a build id (--build, or build in candidate.toml) "
                                         "that its hello must report")
        anchor = candmod.apply_anchor(cand, args.base, args.accept_expect_change) if args.base else []
    except candmod.CandidateError as e:
        print(f"INFRA known: {e}")
        return 2
    if anchor:
        for p in anchor:
            print(f"FAIL {p}")
        print(f"gate fails: {len(anchor)} files the gate is held to differ from the protected copy")
        return 1
    if args.write_expect:
        if cand is None:
            ap.error("--write-expect needs --candidate")
        os.makedirs(cand.expect, exist_ok=True)
        shape = plan_shape(build_spec(tools=(), cand=cand)["rows"])
        with open(cand.expect_path("known_rows.toml"), "w") as f:
            f.write(shape_text(shape))
        print(f"wrote {cand.expect_path('known_rows.toml')} ({shape['rows']} rows)")
        return 0
    if args.mutate:
        surv = []
        verdict, recs, counts, out_dir = run_known(out_dir=args.out, tools=(), cache=False, cand=cand,
                                                   mutate=args.mutate, survivors=surv, build=args.build)
        why = {}
        for x in surv:
            why[x["why"]] = why.get(x["why"], 0) + 1
        n = sum(counts.get(SUBJECT, {}).values())
        blocked = sum(c for o, c in counts.get(SUBJECT, {}).items() if o.startswith("blocked:")
                      and o != "blocked:unsupported")
        print(f"candidate under mutation ({args.mutate}): " + ", ".join(
            f"{c} {o}" for o, c in sorted(counts.get(SUBJECT, {}).items(), key=lambda x: -x[1])))
        print(f"mutation: {n} candidate rows, {len(surv)} still pass: "
              + (", ".join(f"{c} {w}" for w, c in sorted(why.items())) or "none"))
        for x in surv:
            if x["why"] == "unexplained":
                print(f"UNEXPLAINED survivor {x['id']}: {x['outcome']} ours {x['ours']}")
        # the floor: a mutation run judges values, so every candidate row must have answered
        if n == 0 or blocked:
            print(f"FAIL mutation: {n} candidate rows, {blocked} blocked; a mutation run must judge every row's value")
        elif why.get("unexplained"):
            print(f"mutation run fails: {why['unexplained']} changed answers still pass, unexplained")
        return 1 if why.get("unexplained") or n == 0 or blocked else 0
    try:
        problems = shape_problems(cand, build_spec(tools=(), cand=cand)) if cand is not None else []
        budget = candmod.load_budget(cand) if cand is not None else None
    except candmod.CandidateError as e:
        print(f"INFRA known: {e}")
        return 2
    verdict, recs, counts, out_dir = run_known(out_dir=args.out, tools=[t for t in args.tools.split(",") if t],
                                               cache=not args.no_cache, cand=cand, build=args.build)
    if cand is not None:
        problems += candmod.budget_problems(budget, "known", budget_counts(verdict))
        problems += not_a_pass(verdict)
    for tool, c in sorted(counts.items()):
        print(f"{tool}: " + ", ".join(f"{n} {o}" for o, n in sorted(c.items(), key=lambda x: -x[1])))
    lines = verdict.summary_lines()
    for p in problems:
        print(f"FAIL {p}")
    if problems:
        lines[-1] = "gate fails: " + "; ".join(x for x in (verdict.why(), f"{len(problems)} problem{'' if len(problems) == 1 else 's'} beside the rows, the first: {problems[0]}") if x)
    if cand is not None and lines[-1].startswith("gate"):
        # the rows held to the known answer first; those the candidate declares away are in no comparison
        skipped, mine = budget_counts(verdict), counts.get(SUBJECT, {})
        word = "gate passes:" if verdict.passed and not problems else lines[-1] + ";"
        lines[-1] = (f"{word} {checked_by_value(verdict)} of the candidate's {sum(mine.values())} rows agree with a known answer, "
                     f"{sum(skipped.values())} are not checked by value"
                     + (" (" + ", ".join(f"{n} {c}" for c, n in sorted(skipped.items())) + ")" if skipped else ""))
    print(f"records: {os.path.join(out_dir, 'records.jsonl')}")
    for line in lines:
        print(line)
    never = candmod.not_started(r for r in verdict.rows if not r.canary and r.id.startswith(SUBJECT + "/")) if cand is not None else None
    if never:
        print("gate fails: " + candmod.NOT_STARTED + never)
        return 2
    return 0 if verdict.passed and not problems else 1
