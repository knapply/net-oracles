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
  named in the row (`job`): the replicate whose median time is the median of the replicates (the lower
  middle one of an even number), so a row is a measurement of one machine, not a mixture;
- data/benchmarks/hosted-environments.json: the machine of every job a tool has rows in.

`check` derives all five again and fails on any difference, so a number on a published page that the
records do not give cannot be committed unnoticed (the `checks` workflow runs it). `write --merge`
replaces the records of every graph group the new files hold (a group is the part of the job label
before the slash) and keeps those of the other groups.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verdict as V  # noqa: E402

ROOT = os.path.dirname(HERE)
RECORDS = os.path.join(HERE, "results", "hosted-cells.jsonl.gz")
MODE_ORDER = V.MODE_ORDER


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


def hosted_rows(cells):
    """The rows of data/benchmarks/hosted.csv (see the module text)."""
    by = collections.defaultdict(list)
    for r in V.legacy_rows(cells):
        by[(r["tool"], r["graph"], r["measure"], r["thread_mode"])].append(r)
    out = []
    for key in sorted(by, key=lambda k: (k[0], k[1], k[2], MODE_ORDER.get(k[3], 9), k[3])):
        rs = sorted(by[key], key=lambda r: r["job"])
        timed = sorted([r for r in rs if r["status"] == "ok" and r["seconds"]], key=lambda r: (float(r["seconds"]), r["job"]))
        out.append(timed[(len(timed) - 1) // 2] if timed else rs[0])
    return out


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


def derive_data(records=RECORDS):
    """{path: text} of the two files under data/ (no verdicts are needed for them: quick)."""
    jobs, cells, _ = V.read_all([records])
    return {"data/benchmarks/hosted.csv": V.csv_text(hosted_rows(cells), V.LEGACY),
            "data/benchmarks/hosted-environments.json": json.dumps(environments(jobs, cells), indent=1) + "\n"}


def derive(records=RECORDS, data_only=False):
    """{path relative to the repository: text} of every published file the records give."""
    if data_only:
        return derive_data(records)
    out = V.outputs([records])
    return {"bench/results/hosted.md": out["page"], "bench/results/hosted-ratios.csv": out["ratios"],
            "bench/results/hosted-aa.csv": out["aa"]} | derive_data(records)


def check(records=RECORDS, root=ROOT, data_only=False):
    """The published files that differ from what the records give (their paths), [] when none does.
    `data_only`: the files under data/ alone (scripts/build.py --check does that on every build)."""
    bad = []
    for rel, text in derive(records, data_only).items():
        try:
            with open(os.path.join(root, rel), newline="") as f:
                same = f.read() == text
        except OSError:
            same = False
        if not same:
            bad.append(rel)
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["check", "write"])
    ap.add_argument("--merge", nargs="+", default=[], help="record files of a run (plain or .gz) to take in before writing")
    ap.add_argument("--event", default="", help="with --merge: the workflow event, written to job records that name none")
    ap.add_argument("--records", default=RECORDS)
    ap.add_argument("--root", default=ROOT)
    a = ap.parse_args()
    if a.action == "check":
        bad = check(a.records, a.root)
        for rel in bad:
            print(f"PUBLISHED FILE DIFFERS from what {os.path.relpath(a.records, a.root)} gives: {rel}")
        print("published:", "ok" if not bad else f"{len(bad)} files differ (python3 bench/published.py write)")
        return 1 if bad else 0
    if a.merge:
        new = tools_only([r for p in a.merge for r in load(p)])
        if not [r for r in new if r.get("kind") == "cell"]:
            sys.exit("no cell records in " + ", ".join(a.merge))
        for r in new:
            if r.get("kind") == "job" and not r.get("event"):
                r["event"] = a.event
        old = load(a.records) if os.path.exists(a.records) else []
        dump(merge(old, new), a.records)
    for rel, text in derive(a.records).items():
        os.makedirs(os.path.dirname(os.path.join(a.root, rel)), exist_ok=True)
        with open(os.path.join(a.root, rel), "w", newline="") as f:
            f.write(text)
        print("wrote", rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
