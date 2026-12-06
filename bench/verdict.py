#!/usr/bin/env python3
"""Verdicts from the cell records of bench/rounds.py: timing-truth checks, equal work, ratios with
bootstrap intervals, the A/A control, and the published page.

    python3 bench/verdict.py report cells/*.jsonl --page bench/results/hosted.md --csv bench/results/hosted-ratios.csv
    python3 bench/verdict.py export --tools-only cells/*.jsonl -o tools.jsonl
    python3 bench/verdict.py rows cells/*.jsonl -o rows.csv          # rows in the results.csv schema

Checks per cell (flags; a flagged cell gets no ratio):
- clock: the subject's own time of a call may not exceed the runner's wall time of the request
  (`clock-fast`), and may not leave out most of it (`time-outside-clock`: more than a quarter and more
  than 20 ms outside the subject's clock), unless the subject declares what its clock leaves out.
- threads: CPU time of the subject's process group over the call, divided by the wall time, may not
  exceed the threads the subject says it used by more than half a core (`threads-exceed`; calls of
  at least 50 ms only, the CPU clock ticks every 10 ms).
- equal work: subjects are compared only within one declared work class (measures.yaml `work`);
  within a class, digest keys under `check` must agree; a subject outside the majority is flagged
  `unequal-work` (two that disagree with no majority: `digest-disagrees`, both).
- samples: fewer than 7 timed samples: `few-samples`.

Ratio = median time of the subject / median time of the class reference, from the same job (same
machine, interleaved rounds), with a 95% bootstrap interval that resamples rounds (paired). The A/A
pair (the control tool run as two subjects) gives the job's own noise. The band of a job is the larger
of 10% and the median A/A half-width. A ratio is `faster` or `slower` when its whole interval clears
the band (marked "wide interval" when the interval is wider than the band on a log scale), `within
band` when its whole interval lies inside the band, and `unresolved` otherwise.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import os
import random
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

MIN_SAMPLES = 7
BAND = 0.10
REFERENCE_PREFERENCE = ["pyigraph", "igraph", "networkx", "networkit", "graphtool", "network", "ergm"]


def read(paths):
    jobs, cells = {}, []
    for p in paths:
        with open(p) as f:
            for ln in f:
                if not ln.strip():
                    continue
                d = json.loads(ln)
                if d.get("kind") == "job":
                    jobs[d["job"]] = d
                elif d.get("kind") == "cell":
                    cells.append(d)
    return jobs, cells


def declared_class(meas, cell):
    """The work class: the subject's own declaration, else measures.yaml for its adapter, else the default."""
    if cell.get("work"):
        return cell["work"]
    w = (meas["measures"].get(cell["entry"], {}) or {}).get("work") or {}
    return (w.get("tools") or {}).get(cell["subject"]["adapter"], w.get("default", ""))


def timing_flags(cell):
    if cell["entry"] == "load":
        return []  # one load per session start: its wall time includes reading the file, by design
    flags = []
    s, o, c = cell.get("samples") or [], cell.get("outer") or [], cell.get("cpu") or []
    if cell["entry"] != "load" and len(s) < MIN_SAMPLES:
        flags.append("few-samples")
    pairs = list(zip(s, o))
    if pairs:
        if any(i > x * 1.02 + 0.002 for i, x in pairs):
            flags.append("clock-fast")
        frac = statistics.median([(x - i) / x for i, x in pairs if x > 0] or [0])
        gap = statistics.median([x - i for i, x in pairs])
        if frac > 0.25 and gap > 0.02 and not cell["subject"].get("outside_clock"):
            flags.append("time-outside-clock")
    th = cell.get("threads") or 1
    ratios = [cp / x for cp, x in zip(c, o) if x >= 0.05]
    if ratios and statistics.median(ratios) > th + 0.5:
        flags.append("threads-exceed")
    return flags


def close(x, y, rtol):
    try:
        return abs(float(x) - float(y)) <= rtol * max(abs(float(x)), abs(float(y)), 1e-300)
    except (TypeError, ValueError):
        return x == y


def work_flags(cells, meas):
    """{id(cell): [flags]} for cells of one (job, graph, entry), by class and check keys."""
    out = collections.defaultdict(list)
    chk = ((meas["measures"].get(cells[0]["entry"], {}) or {}).get("work") or {}).get("check") or {}
    by_class = collections.defaultdict(list)
    for c in cells:
        if c["status"] == "ok":
            by_class[declared_class(meas, c)].append(c)
    for cls, cs in by_class.items():
        for key, rtol in chk.items():
            have = [c for c in cs if key in (c.get("digest") or {})]
            if len(have) < 2:
                continue
            groups = []
            for c in have:
                for g in groups:
                    if close(g[0]["digest"][key], c["digest"][key], float(rtol)):
                        g.append(c)
                        break
                else:
                    groups.append([c])
            groups.sort(key=len, reverse=True)
            if len(groups) == 1:
                continue
            if len(groups[0]) > len(have) / 2:
                for g in groups[1:]:
                    for c in g:
                        out[id(c)].append(f"unequal-work ({key} {c['digest'][key]} vs {groups[0][0]['digest'][key]})")
            else:
                for c in have:
                    out[id(c)].append(f"digest-disagrees ({key})")
    return out


def median(xs):
    return statistics.median(xs) if xs else float("nan")


def ratio_interval(a, b, n=2000, seed=1):
    """median(a) / median(b) and its 95% bootstrap interval, resampling rounds (pairs a[i], b[i])."""
    k = min(len(a), len(b))
    a, b = a[:k], b[:k]
    r = median(a) / median(b)
    rng = random.Random(seed)
    boot = []
    for _ in range(n):
        idx = [rng.randrange(k) for _ in range(k)]
        mb = median([b[i] for i in idx])
        if mb > 0:
            boot.append(median([a[i] for i in idx]) / mb)
    boot.sort()
    return r, boot[int(0.025 * len(boot))], boot[min(int(0.975 * len(boot)), len(boot) - 1)]


def halfwidth(r, lo, hi):
    return (hi - lo) / 2 / r if r > 0 else float("inf")


def analyse(jobs, cells, meas):
    """Returns (aa rows, ratio rows, cells with flags)."""
    for c in cells:
        c["flags"] = timing_flags(c) if c["status"] == "ok" else []
    by_cell = collections.defaultdict(list)
    for c in cells:
        by_cell[(c["job"], c["graph"]["name"], c["entry"])].append(c)
    for cs in by_cell.values():
        wf = work_flags(cs, meas)
        for c in cs:
            c["flags"] += wf.get(id(c), [])
    aa = []
    for (job, g, e), cs in by_cell.items():
        ctl = [c for c in cs if c["subject"]["role"] == "control" and c["status"] == "ok" and len(c["samples"]) >= MIN_SAMPLES]
        for t in ctl:
            base = next((c for c in cs if c["subject"]["name"] == t["subject"]["adapter"] and c["status"] == "ok"
                         and len(c["samples"]) >= MIN_SAMPLES), None)
            if base:
                r, lo, hi = ratio_interval(t["samples"], base["samples"])
                aa.append({"job": job, "graph": g, "entry": e, "tool": base["subject"]["name"], "ratio": r, "lo": lo, "hi": hi,
                           "halfwidth": halfwidth(r, lo, hi), "median_seconds": median(base["samples"]), "batched": base.get("batched", False)})
    band = {}
    for job in {c["job"] for c in cells}:
        ws = [x["halfwidth"] for x in aa if x["job"] == job]
        band[job] = max(BAND, median(ws)) if ws else BAND
    rows = []
    for (job, g, e), cs in by_cell.items():
        if e == "load":
            continue
        classes = collections.defaultdict(list)
        for c in cs:
            if c["subject"]["role"] != "control":
                classes[declared_class(meas, c)].append(c)
        for cls, members in classes.items():
            usable = [c for c in members if c["status"] == "ok" and not c["flags"]]
            pref = {t: i for i, t in enumerate(REFERENCE_PREFERENCE)}
            usable_tools = sorted([c for c in usable if c["subject"]["role"] == "tool"],
                                  key=lambda c: (pref.get(c["subject"]["name"], 99), c["subject"]["name"]))
            ref = usable_tools[0] if usable_tools else None
            for c in members:
                row = {"job": job, "group": job.split("/")[0], "graph": g, "entry": e, "label": c["label"], "class": cls,
                       "subject": c["subject"]["name"], "role": c["subject"]["role"], "version": c["subject"].get("version", ""),
                       "status": c["status"], "flags": "; ".join(c["flags"]), "median_seconds": median(c.get("samples") or []) if c["status"] == "ok" else None,
                       "samples": len(c.get("samples") or []), "batched": c.get("batched", False), "threads": c.get("threads"),
                       "reference": ref["subject"]["name"] if ref else "", "ratio": None, "lo": None, "hi": None, "verdict": "",
                       "band": band[job], "note": c.get("note", "")}
                if c["status"] != "ok":
                    row["verdict"] = c["status"]
                elif c["flags"]:
                    row["verdict"] = "flagged"
                elif ref is None:
                    row["verdict"] = "no reference"
                elif c is ref:
                    row.update(ratio=1.0, lo=1.0, hi=1.0, verdict="reference")
                else:
                    r, lo, hi = ratio_interval(c["samples"], ref["samples"])
                    row.update(ratio=r, lo=lo, hi=hi, verdict=classify(r, lo, hi, band[job]))
                rows.append(row)
    return aa, rows, band


def classify(r, lo, hi, band):
    """faster / slower when the whole interval clears the band (with "wide interval" when the interval,
    on a log scale, is wider than the band); within band when the whole interval lies inside it;
    otherwise unresolved."""
    wide = math.log(hi / lo) / 2 > math.log(1 + band) if lo > 0 else True
    if hi < 1 / (1 + band):
        return "faster" + (" (wide interval)" if wide else "")
    if lo > 1 + band:
        return "slower" + (" (wide interval)" if wide else "")
    if lo >= 1 / (1 + band) and hi <= 1 + band:
        return "within band"
    return "unresolved"


# ---- outputs ---------------------------------------------------------------------------------------

def fnum(x, p=3):
    return "" if x is None else f"{x:.{p}g}"


def page(jobs, aa, rows, band, runs):
    """Markdown page: hosted-runner ratios with intervals, never combined with the headline tables."""
    L = ["---", "title: Hosted comparisons", "layout: default", "parent: Benchmarks", "nav_order: 1", "---", "",
         "{% raw %}", "", "# Hosted comparisons (GitHub-hosted runners)", "",
         "Generated by `bench/verdict.py` from the `bench` workflow" + (f" (runs {', '.join(runs)})" if runs else "") + ". "
         "These are **hosted-runner timings with intervals, not a defended scoreboard**: the machines are shared and vary "
         "between jobs. Within one job every tool ran on the same machine, interleaved in rotated rounds, so ratios between "
         "tools are meaningful there; absolute seconds are not comparable with the headline tables of the Benchmarks page, "
         "and the two are never combined in one table. Method: `data/benchmarks/method.md`; protocol: `bench/PROTOCOL.md`.", ""]
    L += ["## A/A control", "", "The control tool runs as two separate subjects in every job; their ratio should be 1. "
          "Its half-width is the job's own noise, and the band of a job is the larger of 10% and the median A/A half-width.", ""]
    L += ["| Job | Runner CPU | Cores | A/A cells | Median A/A half-width | Widest | Band |", "|---|---|---|---|---|---|---|"]
    for job in sorted(band):
        xs = [x for x in aa if x["job"] == job]
        env = (jobs.get(job) or {}).get("environment", {})
        ws = [x["halfwidth"] for x in xs]
        L.append(f"| {job} | {env.get('cpu', '')} | {env.get('cores_offered', '')} | {len(xs)} | "
                 f"{fnum(100 * median(ws), 2) + '%' if ws else ''} | {fnum(100 * max(ws), 2) + '%' if ws else ''} | {100 * band[job]:.0f}% |")
    L += ["", "## Ratios to the class reference", "",
          "Per graph group and measure: median seconds, and the ratio of each tool's median time to the reference of its "
          "work class (above 1: slower), with the 95% bootstrap interval. With several replicate jobs (separate machines) the "
          "ratio is the median of the replicates and the interval spans all of theirs. Only tools declaring the same work "
          "are compared; flagged cells (clock, threads, unequal work) get no ratio.", ""]
    grp = collections.defaultdict(list)
    for r in rows:
        if r["role"] == "candidate":
            continue
        grp[(r["group"], r["graph"], r["entry"], r["class"], r["subject"])].append(r)
    by = collections.defaultdict(list)
    for (gp, g, e, cls, s), rs in grp.items():
        by[(gp, e)].append((g, cls, s, rs))
    for (gp, e) in sorted(by):
        label = by[(gp, e)][0][3][0]["label"]
        L += [f"### {gp}: {label}", "", "| Graph | Work class | Tool | Median s | Ratio | 95% interval | Replicates | Verdict |",
              "|---|---|---|---|---|---|---|---|"]
        for g, cls, s, rs in sorted(by[(gp, e)], key=lambda x: (x[0], x[1], x[3][0]["verdict"] != "reference", x[2])):
            ok = [r for r in rs if r["ratio"] is not None]
            med = [r["median_seconds"] for r in rs if r["median_seconds"] is not None]
            if ok:
                ratio = median([r["ratio"] for r in ok])
                lo, hi = min(r["lo"] for r in ok), max(r["hi"] for r in ok)
                b = max(r["band"] for r in ok)
                v = "reference" if all(r["verdict"] == "reference" for r in ok) else classify(ratio, lo, hi, b)
                iv = "" if v == "reference" else f"[{lo:.3g}, {hi:.3g}]"
                rt = "1" if v == "reference" else f"{ratio:.3g}"
            else:
                rt, iv = "", ""
                v = "; ".join(sorted({(r["verdict"] + (f" ({r['flags']})" if r["flags"] else "")) for r in rs}))
            batched = " (batched)" if any(r["batched"] for r in rs) else ""
            L.append(f"| {g} | {cls} | {s} | {fnum(median(med)) if med else ''}{batched} | {rt} | {iv} | {len(rs)} | {v} |")
        L.append("")
    L += ["(batched): calls under 1 ms, repeated within one call to about 10 ms; kept out of totals.", "", "{% endraw %}", ""]
    return "\n".join(L)


def write_csv(path, rows, cols):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.6g}" if isinstance(v, float) else v) for k, v in r.items()})


RATIO_COLS = ["job", "group", "graph", "entry", "class", "subject", "role", "version", "status", "samples", "batched", "threads",
              "median_seconds", "reference", "ratio", "lo", "hi", "band", "verdict", "flags"]
AA_COLS = ["job", "graph", "entry", "tool", "median_seconds", "ratio", "lo", "hi", "halfwidth", "batched"]
LEGACY = ["suite", "graph", "nodes", "edges", "measure", "tool", "tool_version", "seconds", "peak_megabytes", "threads", "status"]
TOOL_ID = {"nx_parallel": "nx-parallel"}


def legacy_rows(cells):
    """Rows in the results.csv schema (suite `hosted`): tools only, median seconds of the samples."""
    out = []
    st = {"ok": "ok", "over-budget": "over-budget"}
    for c in cells:
        if c["subject"]["role"] != "tool" or c["status"] in ("unsupported", "not-installed"):
            continue
        s = c.get("samples") or []
        out.append({"suite": "hosted", "graph": c["graph"]["name"], "nodes": c["graph"]["n"], "edges": c["graph"]["m"],
                    "measure": c["label"], "tool": TOOL_ID.get(c["subject"]["adapter"], c["subject"]["adapter"]),
                    "tool_version": c["subject"].get("version", ""),
                    "seconds": f"{statistics.median(s):.6g}" if s and c["status"] == "ok" else "",
                    "peak_megabytes": f"{c['memory_mb']:.6g}" if c.get("memory_mb") is not None and c["status"] == "ok" else "",
                    "threads": c.get("threads") if c.get("threads") is not None else "", "status": st.get(c["status"], "error")})
    return out


def main():
    import yaml
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["report", "export", "rows"])
    ap.add_argument("cells", nargs="+")
    ap.add_argument("--page")
    ap.add_argument("--csv", help="ratio rows")
    ap.add_argument("--aa-csv")
    ap.add_argument("--json", help="everything, one JSON document")
    ap.add_argument("--tools-only", action="store_true", help="export: drop candidate records")
    ap.add_argument("-o", "--output")
    ap.add_argument("--runs", default="", help="comma-separated run ids for the page")
    a = ap.parse_args()
    jobs, cells = read(a.cells)
    if a.action == "export":
        if not a.tools_only:
            sys.exit("export needs --tools-only")
        with open(a.output, "w") as f:
            for j in jobs.values():
                f.write(json.dumps(j | {"subjects": [s for s in j.get("subjects", []) if s in {c["subject"]["name"] for c in cells if c["subject"]["role"] != "candidate"}]}) + "\n")
            for c in cells:
                if c["subject"]["role"] != "candidate":
                    f.write(json.dumps(c) + "\n")
        return 0
    if a.action == "rows":
        write_csv(a.output, legacy_rows(cells), LEGACY)
        return 0
    with open(os.path.join(HERE, "measures.yaml")) as f:
        meas = yaml.safe_load(f)
    aa, rows, band = analyse(jobs, cells, meas)
    if a.csv:
        write_csv(a.csv, sorted(rows, key=lambda r: (r["job"], r["graph"], r["entry"], r["class"], r["subject"])), RATIO_COLS)
    if a.aa_csv:
        write_csv(a.aa_csv, sorted(aa, key=lambda r: (r["job"], r["graph"], r["entry"])), AA_COLS)
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"band": band, "aa": aa, "ratios": rows}, f, indent=1)
    if a.page:
        os.makedirs(os.path.dirname(os.path.abspath(a.page)), exist_ok=True)
        with open(a.page, "w") as f:
            f.write(page(jobs, aa, rows, band, [r for r in a.runs.split(",") if r]))
    ws = [x["halfwidth"] for x in aa]
    flagged = [r for r in rows if r["flags"]]
    print(f"{len(cells)} cells, {len(rows)} ratio rows, {len(flagged)} flagged; A/A half-width median "
          f"{100 * median(ws):.2f}% max {100 * max(ws):.2f}% over {len(ws)} cells" if ws else f"{len(cells)} cells, no A/A pairs")
    for r in flagged:
        print(f"FLAG {r['job']} {r['graph']} {r['entry']} {r['subject']}: {r['flags']}")
    for c in cells:
        if c["status"] not in ("ok", "unsupported"):
            print(f"STATUS {c['job']} {c['graph']['name']} {c['entry']} {c['subject']['name']}: {c['status']} {c.get('note', '')[-160:]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
