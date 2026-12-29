#!/usr/bin/env python3
"""The published hosted results, every file derived from one committed file of records.

    python3 bench/published.py check                             # every published file is what the records give
    python3 bench/published.py write                             # write them again from the records
    python3 bench/published.py write --merge tools.jsonl --event schedule   # take in the records of a run first

The records are bench/results/hosted-cells.jsonl.gz: the job, cell and refused records of
bench/rounds.py for every tool (never a candidate's), as the `bench` workflow's jobs wrote them. From
them come, and from nothing else:

- bench/results/hosted.md, hosted-ratios.csv, hosted-aa.csv (bench/verdict.py);
- data/benchmarks/hosted.csv: one row per tool, graph, measure and thread mode, from one replicate job
  named in the row (`job`): the replicate whose median time is the median of the clean replicates (the lower
  middle one of an even number; of all that finished where none is clean), so a row is a measurement of one
  machine, not a mixture. `replicates` counts those that finished, `flag` is the worst thing wrong with any
  of those planned, with its count: a row with a flag is not a clean result. `no speed claim` in it: a check of the instrument (d8) or mostly call overhead;
- data/benchmarks/hosted-environments.json: the machine of every job a tool has rows in;
- bench/results/hosted-changes.json: the changes of rule that altered published verdicts without a new
  measurement (CHANGES), each with the cells of the records it bears on.

`check` derives all six again and fails on any difference, so a number on a published page that the
records do not give cannot be committed unnoticed (the `checks` workflow runs it). `write --merge`
replaces the records of every graph group the new files hold (a group is the part of the job label
before the slash) and keeps those of the other groups.

Records of two protocols (`schema`) are never published together: a run under a new one is taken in only when it holds every
group, and one of an older protocol than this code's not at all.

The records must also hold the evidence the protocol promises (`protocol_problems`); `check` and `write`
refuse records that do not, so numbers measured without it cannot be published:

- both modes: every job has its record and its cells in mode `one` and in mode `all`, with one thread
  offered (held to one CPU) in the first and every core in the second;
- load: every timed cell has the load before its graph, and the CPU time everything else used during
  each of its timed requests;
- memory: every timed cell has the memory of its call;
- alone (bench-cell/2): every timed cell says that the other subjects were stopped and what was found awake, and has the pages its
  requests waited for and the memory the machine had left; and what held mode `one` to its CPU is the kernel's filter (hold.py), not a mask that a subject can lift;
- cores: every faster, slower or within-band verdict is between two tools that were both held to one CPU
  (mode `one`) or both used more than one core (mode `all`), as measured; and no cell held to one CPU shows
  more than the rounding of the CPU clock can make of one core (verdict.py cores_limit), or it was not held;
- references: none that a cell is held to differs from what the definition gives (bench/definitions.py).
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verdict as V  # noqa: E402

ROOT = os.path.dirname(HERE)
RECORDS = os.path.join(HERE, "results", "hosted-cells.jsonl.gz")
MODE_ORDER = V.MODE_ORDER
# Changes of rule that altered published verdicts without a new measurement: date, the flag that
# carries the change, and what it did. A change stays listed; its cells are counted in the records.
CHANGES = [
    {"date": "2026-12-24", "flag": "work-unproven",
     "change": "A cell whose digest does not prove the work gets no ratio. Its times stay. Until this date a digest had to agree with "
               "the other tools' on a count or on a sum rounded to six digits, or on nothing. Now every value a tool returns is held "
               "to numbers computed from the graph (bench/reference.py): for a value per node its sum, its sum weighted by node id "
               "and the values at the shared sources. The records made before that hold less, so of their cells only the triad "
               "census (16 exact counts) and the number of components (where the tool returns nothing else) can be proved."},
    {"date": "2026-12-24", "flag": "conversion-in-call",
     "change": "The graphblas times hold a conversion of the graph in every call, because the adapter switched off NetworkX's cache of "
               "converted graphs, which is on by default. The method page said that the backend left no choice: that was false. The "
               "times stay, as times of the conversion and the call, and have no ratio to tools that convert once."},
    {"date": "2026-12-24", "flag": "one-core-used",
     "change": "In mode all, these cells used one core (CPU time over wall time not above 1.10, the limit bench/verdict.py derives), whatever "
               "number of threads they declare. Until this date such cells were published as having used every core, and compared with tools that had. "
               "They have no ratio in mode all now; their ratios are in mode one."},
    {"date": "2026-12-24", "flag": "replicate-not-clean",
     "change": "These cells are clean themselves, but another replicate of the same tool, graph and measure is not: it did not finish, or its "
               "answer or clock cannot be trusted. Until this date the page gave a ratio from the replicates that had one, counted every "
               "replicate, and did not say so. Such a tool has no ratio now, and the page and hosted.csv show the worst flag with its count."},
    {"date": "2026-12-24", "flag": "memory-of-imports",
     "change": "These memory figures are withdrawn. The memory before the graph was read was taken before the adapters imported what "
               "they need: numpy for the Python tools and GAP (about 12 to 20 MB of every figure), a compiled library for graphblas "
               "(150 MB on a graph of 256 nodes), SciPy on the first PageRank of NetworkX (13 MB), and what graph-tool (8 MB), "
               "igraph for R (25 MB) and nx-parallel (7 MB) load on a first call. In 491 of 810 GAP cells no sample saw the kernel's "
               "process at all, only the wrapper's. What is left (networkit, sna) has nothing equal to stand beside. New records take "
               "the figure after every call has been made on a small graph, and hold none when the kernel was not seen."},
    {"date": "2026-12-25", "flag": "no-speed-claim",
     "change": "These cells keep their ratios on the page and are called neither faster nor slower: the group d8 is a check of the instrument "
               "(two replicates of it, on two processor models, gave ratios up to 2.4 times apart), and where the reference's call takes "
               "under 0.1 ms the ratio is mostly the cost of the call. They are in no summary, and hosted.csv says so in their flag. From the "
               "same date faster and slower are said only where the interval of every replicate and the joint one agree."},
]
CHANGES += [
    {"date": "2026-12-26", "flag": "kept-answer",
     "change": "These times are not those of the work. igraph for Python remembers with a graph that it is connected: its first components call on a connected "
               "graph searches it, every later one does not (65,536 nodes: 19 to 36 ms, then 1.5 to 2.9 ms), and the timed calls were later ones. The times stay in the "
               "records and carry this flag; no ratio was ever taken from them, as their digests prove nothing either. Its times on "
               "graphs of several parts, and those of igraph for R 1.6.0, are searches. New records time components on the graph with a node more that has no "
               "edge, which every tool has to search in every call."},
]
# Published files that no page builds on any more, and why.
WITHDRAWN = [
    {"date": "2026-12-24", "file": "data/benchmarks/results.csv",
     "change": "The headline table is withdrawn. The same tool, version and thread count timed twice (thread modes all and default) "
               "differ by more than 10 times in 56 of 114 GAP rows and by up to 1,440 times; tools that run one thread, said to have "
               "one value in every mode, differ by up to 149 times. There are no raw records to tell which value is right. The file "
               "stays as it was; no table, median or claim uses it. A new run under the present protocol will replace it."},
]


def group_of(rec):
    return rec["job"].split("/")[0]


def load(path):
    with (gzip.open(path, "rt") if path.endswith(".gz") else open(path)) as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def tools_only(recs):
    """Job, refused and cell records without any candidate's (verdict.py export --tools-only)."""
    cells = [r for r in recs if r.get("kind") == "cell" and r["subject"]["role"] != "candidate"]
    keep = {c["subject"]["name"] for c in cells}
    out = []
    for r in recs:
        if r.get("kind") == "job":
            out.append(r | {"subjects": [s for s in r.get("subjects", []) if s in keep]})
        elif r.get("kind") == "refused":
            out.append(r)
    return out + cells


def merge(old, new):
    """`new` replaces every record of the groups it holds; the other groups' records stay."""
    groups = {group_of(r) for r in new}
    return [r for r in old if group_of(r) not in groups] + new


def dump(recs, path):
    """One JSON line per record, gzip with no name or time in the header: the same records give the same bytes."""
    order = {"job": 0, "refused": 1, "cell": 2}
    recs = sorted(recs, key=lambda r: (group_of(r), r["job"], MODE_ORDER.get(V.mode_of(r), 9), order.get(r.get("kind"), 3)))
    raw = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=9) as f:
        for r in recs:
            f.write((json.dumps(r, separators=(",", ":")) + "\n").encode())
    with open(path, "wb") as f:
        f.write(raw.getvalue())


def joined_in(ratios, jobs, cells, refused):
    """V.join_replicates as the ratio table says it (one source for the page, the table and hosted.csv); the loads,
    which are not in that table, have no flags and are joined here."""
    for c in cells:
        c.setdefault("flags", [])
    out = V.join_replicates(jobs, [c for c in cells if c["entry"] == "load"], refused)
    for r in csv.DictReader(io.StringIO(ratios)):
        key = r["group"], r["mode"], r["graph"], r["entry"], r["subject"]
        j = out.setdefault(key, {"finished": int(r["finished"]), "clean": [], "flag": r["replicate_flag"]})
        j["no_claim"] = r["no_claim"]
        if r["status"] == "ok" and not r["flags"]:
            j["clean"].append(r["job"])
    return out


def hosted_rows(jobs, cells, refused, ratios):
    """The rows of data/benchmarks/hosted.csv (see the module text)."""
    joined = joined_in(ratios, jobs, cells, refused)
    by = collections.defaultdict(list)
    for c in cells:
        for r in V.legacy_rows([c]):
            key = V.group_of(c["job"]), V.mode_of(c), c["graph"]["name"], c["entry"], c["subject"]["name"]
            by[(r["tool"], r["graph"], r["measure"], r["thread_mode"])].append((r, joined[key]))
    out = []
    for key in sorted(by, key=lambda k: (k[0], k[1], k[2], MODE_ORDER.get(k[3], 9), k[3])):
        rs, j = sorted((r for r, _ in by[key]), key=lambda r: r["job"]), by[key][0][1]
        why = j.get("no_claim") or V.INSTRUMENT.get(V.group_of(rs[0]["job"]), "")  # the loads are not in the ratio table
        timed = [r for r in rs if r["status"] == "ok" and r["seconds"]]
        timed = sorted([r for r in timed if r["job"] in j["clean"]] or timed, key=lambda r: (float(r["seconds"]), r["job"]))
        out.append((timed[(len(timed) - 1) // 2] if timed else rs[0]) | {
            "replicates": j["finished"], "flag": "; ".join(x for x in (j["flag"], why and f"no speed claim ({why})") if x)})
    return out


def measures():
    import yaml
    with open(os.path.join(HERE, "measures.yaml")) as f:
        return yaml.safe_load(f)


def environments(jobs, cells):
    """One record per tool and job (suite `group-replicate`): the machine the tool's rows of that job came from."""
    tools = collections.defaultdict(dict)
    for c in cells:
        if c["subject"]["role"] == "tool":
            t = V.TOOL_ID.get(c["subject"]["adapter"], c["subject"]["adapter"])
            tools[c["job"]][t] = c["subject"].get("version") or tools[c["job"]].get(t, "")
    out = {}
    for (job, mode), j in sorted(jobs.items(), key=lambda kv: (kv[0][0], MODE_ORDER.get(kv[0][1], 9))):
        env = j.get("environment", {})
        for t, version in tools.get(job, {}).items():
            out.setdefault((t, job), {
                "tool": t, "suite": job.replace("/", "-"), "date": env.get("date", ""), "run_id": str(j.get("run", "")),
                "event": j.get("event", ""), "cpu": env.get("cpu", ""), "cores_offered": int(env.get("cores_offered") or 0),
                "cores_logical": int(env.get("cores_logical") or 0), "memory": env.get("memory", ""),
                "platform": env.get("platform", ""), "runner_image": env.get("runner_image", "").strip(),
                "github_runner": env.get("github_runner", ""), "cgroup_cpu_quota": env.get("cgroup_cpu_quota", ""),
                "python": env.get("python", ""), "tool_version": version})
    return [out[k] for k in sorted(out, key=lambda k: (k[0], k[1].replace("/", "-")))]


def changes(cells):
    """CHANGES, each with the tools' cells that carry its flag: {tool: {measure: cells}}."""
    out = []
    for ch in CHANGES:
        n = {}
        for c in cells:
            if c["subject"]["role"] == "tool" and carries(c, ch["flag"]):
                by = n.setdefault(c["subject"]["name"], {})
                by[c["entry"]] = by.get(c["entry"], 0) + 1
        out.append(ch | {"cells": {t: dict(sorted(by.items())) for t, by in sorted(n.items())}})
    return out + WITHDRAWN


def carries(cell, flag):
    if flag == "memory-of-imports":  # a figure of a record that does not say whether the tool was primed; later ones that have none say why
        m = cell.get("memory") or {}
        return cell["status"] == "ok" and m.get("above_preload_mb") is not None and "primed" not in m
    if flag == "one-core-used":  # not a flag of the cell: it is compared, with its like
        return cell["status"] == "ok" and cell["entry"] != "load" and V.mode_of(cell) == "all" \
            and V.ran_on(cell) == "one"
    if flag == "no-speed-claim":
        return bool(cell.get("no_claim"))
    if flag == "replicate-not-clean":
        return bool(cell.get("withheld"))
    return any(f.split(" ")[0] == flag for f in cell.get("flags", []))


def derive_data(records, ratios):
    """{path: text} of the two files under data/, from the records and the text of the ratio table."""
    jobs, cells, refused = V.read_all([records])
    return {"data/benchmarks/hosted.csv": V.csv_text(hosted_rows(jobs, cells, refused, ratios), V.LEGACY),
            "data/benchmarks/hosted-environments.json": json.dumps(environments(jobs, cells), indent=1) + "\n"}


def derive(records=RECORDS):
    """{path relative to the repository: text} of every published file the records give."""
    out = V.outputs([records])
    return {"bench/results/hosted.md": out["page"], "bench/results/hosted-ratios.csv": out["ratios"],
            "bench/results/hosted-aa.csv": out["aa"],
            "bench/results/hosted-changes.json": json.dumps(changes(out["_"][1]), indent=1) + "\n"} | derive_data(records, out["ratios"])


def protocol_problems(recs, rows=None):
    """Why the records may not be published (see the module text), [] when they may. `rows`: the ratio
    rows of bench/verdict.py for them (derived here when not given)."""
    made = sorted({str(r.get("schema")) for r in recs})
    if len(made) > 1:
        return [f"records of different protocols together ({', '.join(made)}): a run under a new protocol has to hold every graph group"]
    if rows is None:
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "records.jsonl")
            with open(path, "w") as f:
                f.writelines(json.dumps(r) + "\n" for r in recs)
            rows = V.outputs([path])["_"][4]
    out = []
    now = made == [V.PROTOCOL]
    jobs = {(r["job"], r.get("mode")): r for r in recs if r.get("kind") == "job"}
    cells = [r for r in recs if r.get("kind") == "cell"]
    timed = [c for c in cells if c["status"] == "ok" and c["entry"] != "load"]
    have = collections.Counter((c["job"], c.get("mode")) for c in timed)
    refused = {(r["job"], r.get("mode")) for r in recs if r.get("kind") == "refused"}
    for job in sorted({r["job"] for r in recs}):
        for mode in MODE_ORDER:
            j = jobs.get((job, mode))
            if j is None:
                out.append(f"{job}: no job record in mode {mode}")
                continue
            if not have[(job, mode)] and (job, mode) not in refused:
                out.append(f"{job}: no timed cell in mode {mode}")
            cores = (j.get("environment") or {}).get("cores_offered")
            want = 1 if mode == "one" else cores
            if not want or j.get("threads_offered") != want:
                out.append(f"{job}: mode {mode} offered {j.get('threads_offered')} threads, not {want}")
            if mode == "one" and len(j.get("pinned_cpus") or []) != 1:
                out.append(f"{job}: mode one was not held to one CPU")
            if mode == "one" and now and j.get("hold") != "filter":
                out.append(f"{job}: mode one was held by {j.get('hold') or 'nothing'}, not by the kernel's filter")

    def many(what, bad):
        if bad:
            c = bad[0]
            out.append(f"{len(bad)} timed cells {what} (the first: {c['job']} mode {c.get('mode')} "
                       f"{c['graph']['name']} {c['entry']} {c['subject']['name']})")
    many("name no thread mode", [c for c in timed if c.get("mode") not in MODE_ORDER])
    many("have no load before their graph", [c for c in timed if (c.get("load") or {}).get("before_cores") is None])
    many("have no load during their timed requests",
         [c for c in timed if not c.get("foreign") or len(c["foreign"]) != len(c.get("samples") or [])
          or any(x is None for x in c["foreign"])])
    many("have no memory of their call", [c for c in timed if not c.get("memory")])
    if now:
        many("do not say that the other subjects were stopped", [c for c in timed if (c.get("alone") or {}).get("awake") is None])
        many("do not say how many pages their timed requests waited for", [c for c in timed if len(c.get("faults") or []) != len(c.get("samples") or [])])
        many("do not say how much memory the machine had left", [c for c in timed if not (c.get("machine_mb") or [None])[0]])
    many("were held to one CPU and used more than the limit for one core",
         [c for c in timed if V.mode_of(c) == "one" and c.get("cpus_allowed") == 1 and (V.cpu_cores(c) or 0) > V.cores_limit(c, 1)])
    for g, e, form, says, _ in V.reference_sources(cells, measures()) if rows else []:
        if says == "differs":
            out.append(f"the reference of {e} ({form}) on {g} is not what the definition gives")
    verdicts = [r for r in rows if r["verdict"].startswith(("faster", "slower", "within band"))]
    odd = [r for r in verdicts if r.get("ran_on") is None or r["ran_on"] != r.get("reference_ran_on")
           or r["ran_on"] != ("one" if r["mode"] == "one" else "several") or (r["mode"] == "one" and r["threads"] != 1)]
    if odd:
        r = odd[0]
        out.append(f"{len(odd)} verdicts not between equal kinds of cores (the first: {r['job']} mode {r['mode']} {r['graph']} "
                   f"{r['entry']}: {r['subject']} on {r.get('ran_on')} against {r['reference']} on {r.get('reference_ran_on')})")
    return out


def check(records=RECORDS, root=ROOT, data_only=False):
    """The published files that differ from what the records give (their paths), [] when none does.
    `data_only`: the files under data/ alone, their flags taken from the committed ratio table: quick, and with
    the standard library only (scripts/build.py --check does that on every build)."""
    bad = []
    if data_only:
        with open(os.path.join(root, "bench/results/hosted-ratios.csv"), newline="") as f:
            texts = derive_data(records, f.read())
    else:
        texts = derive(records)
    for rel, text in texts.items():
        try:
            with open(os.path.join(root, rel), newline="") as f:
                same = f.read() == text
        except OSError:
            same = False
        if not same:
            bad.append(rel)
    return bad


def refuse(recs):
    why = protocol_problems(recs)
    if why:
        sys.exit("records refused, nothing written: " + "; ".join(why))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["check", "write"])
    ap.add_argument("--merge", nargs="+", default=[], help="record files of a run (plain or .gz) to take in before writing")
    ap.add_argument("--event", default="", help="with --merge: the workflow event, written to job records that name none")
    ap.add_argument("--records", default=RECORDS)
    ap.add_argument("--root", default=ROOT)
    a = ap.parse_args()
    if a.action == "check":
        why = protocol_problems(load(a.records))
        try:
            bad = check(a.records, a.root)
        except ValueError:  # records of two protocols give nothing at all; `why` says so
            bad = ["every published file"]
        for rel in bad:
            print(f"PUBLISHED FILE DIFFERS from what {os.path.relpath(a.records, a.root)} gives: {rel}")
        for w in why:
            print("RECORDS REFUSED:", w)
        print("published:", "ok" if not bad else f"{len(bad)} files differ (python3 bench/published.py write)")
        return 1 if bad or why else 0
    if a.merge:
        new = tools_only([r for p in a.merge for r in load(p)])
        if not [r for r in new if r.get("kind") == "cell"]:
            sys.exit("no cell records in " + ", ".join(a.merge))
        old_way = sorted({str(r.get("schema")) for r in new} - {V.PROTOCOL})
        if old_way:
            sys.exit(f"records refused, nothing written: they were made under {', '.join(old_way)}, and the protocol is {V.PROTOCOL}")
        for r in new:
            if r.get("kind") == "job" and not r.get("event"):
                r["event"] = a.event
        old = load(a.records) if os.path.exists(a.records) else []
        new = merge(old, new)
        refuse(new)
        dump(new, a.records)
    else:
        refuse(load(a.records))
    for rel, text in derive(a.records).items():
        os.makedirs(os.path.dirname(os.path.join(a.root, rel)), exist_ok=True)
        with open(os.path.join(a.root, rel), "w", newline="") as f:
            f.write(text)
        print("wrote", rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
