#!/usr/bin/env python3
"""Platform differences of the oracle outputs: each oracle script rerun on Linux, macOS and Windows
(the `platforms` workflow) and every output compared with the committed reference outputs (written
on Linux) by the oracle workflow's own rules (scripts/oracle_jobs.py: classify; a rerun is held to
1e-9 and an integer to equality, twice the tolerance only for an oracle side the manifest marks
`sampled`, the declared band of a side with `rerun` (rerun_tolerance); compare modes, documented
inputs). No tolerance is added for a platform: what another
platform answers beyond that is recorded here as data, with its size and its reason.

    python3 scripts/platforms.py groups SET                    # the oracle groups of a set (JSON list)
    python3 scripts/platforms.py collect --os OS --set SET --dir OUT
    python3 scripts/platforms.py fetch RUN_ID --dir DIR (--head-sha SHA | --require-main)
                                                                # a run's artifacts (scripts/artifact.py)
    python3 scripts/platforms.py merge DIR [--data DATA] [--partial]   # regenerate the recorded data
    python3 scripts/platforms.py check DIR [--data DATA] [--summary FILE]
    python3 scripts/platforms.py retry RUN_ID [--dry-run]    # rerun a run's jobs that had no machine

`retry` (the platforms-retry workflow, when a platforms run ends) reruns the failed and cancelled
jobs of a failed run, and the jobs that need them, when one of its jobs never had a machine (GitHub's
message in the job's annotations: macOS arm64 runners are short at times, and a job that waits
too long is cancelled before its first step), at most up to attempt MAX_ATTEMPTS. A run that
failed on its own is left as it is.

Sets (one CI job each per platform): base-a and base-b (the first and second half of base-1..4: the
main interpreter; one job ran 5 h 45 min on Windows in run 50511720460 and was stopped at the job
limit of 345 min, so the groups are split across two jobs), envs (the isolated
Python environments but graph-tool), graph-tool, system (native tools) and r. Only the pinned small
inputs (harness/fixtures) are run: the sized tier is not.

`collect` runs in the job after `oracle_jobs.py run GROUP --all --report OUT/report-GROUP.json
--written OUT/written-GROUP.txt` for each group of the set, with OUT/install.tsv (component,
status, log file) written by the install steps. It writes OUT/platform-OS-SET.json: every script
with its status, every changed output classified and measured (largest absolute and relative
difference over the numbers compared), and per oracle the count of outputs written byte for byte
identical.

Each output of kind differs or new (up to 1 MB) is also copied to OUT/outputs/ under its
repository path, so the artifact holds the platform's values beside their measured sizes.

`merge` writes the data (DATA, default harness/platforms/) from the collected files of one run:
- differences.tsv: one row per output of a strict kind (below) on a platform, and per script that
  could not run there: platform, tool, measure, input, kind, max_abs, max_rel, detail.
- reasons.tsv is not written by merge: it is the reviewer's record of why (below).
- summary.tsv: per platform and tool, the count of outputs of each kind.
Both are tab-separated with a header line, sorted, and hold no time or run id. Outputs within the
tolerance are counted, not listed: which of them differ in the last bits, and by how much, changes
from run to run (iterative and threaded solvers), so listing them would not be reproducible. The
strict rows are: a rerun that finds the same differences writes the same rows (detail texts aside,
which `check` ignores); the counts of summary.tsv can move by a few between runs for the same reason.

Kinds (the outcome of classify, plus three of the run): identical; equal_values (within the
tolerance with every number equal: only the bytes differ, such as line endings or number
formatting); within_tolerance (every number
within the tolerance, every other cell equal); bound (a one-sided heuristic entry, not reproduced); documented_input
(a fixture the manifest names as one where the oracle's answer is not unique); differs; new;
removed; version (the tool reports another version); unavailable (the script was skipped: its tool
is not installed on that platform; detail says why); fails (the script ran and failed).

reasons.tsv (platform, tool, measure, reason) says why a measure of a tool answers differently on
a platform: every row of kind differs or removed in differences.tsv needs the reason of its
(platform, tool, measure), written by whoever records it after understanding it, and so does every
script that could not run there (unavailable or fails: tool `script:NAME`, measure `*`), since its
outputs are missing on that platform (data/agreement/platforms.csv lists them per tool and entry
with that reason, scripts/agreement.py); `merge` names the rows that have none.

`check` compares a run's collected files with the recorded data and fails (exit 1) when a row of
kind differs, new, removed, version, unavailable or fails appears that the data does not record,
when a recorded differs row comes back larger than recorded (its max_abs above the recorded one
beyond the rounding of its three significant digits: a recorded difference holds its measured
size, it is not a licence for any value), when a recorded differs, removed, unavailable or fails
row has no reason,
or when a platform and set of the run left no collected file. Recorded rows the run no longer
shows are listed as notes. A script that did not run on Linux in the same run
(the control) is not compared on the other platforms: its rows are listed as uncontrolled. Rows
match on (platform, tool, measure, input, kind); the detail is not compared.
"""
from __future__ import annotations

import csv
import io
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import oracle_jobs as oj  # noqa: E402  (the oracle workflow's comparison rules)

DATA = ROOT / "harness" / "platforms"
PLATFORMS = ("linux", "macos", "windows")
SETS = ("base-a", "base-b", "envs", "graph-tool", "system", "r")
KINDS = ("identical", "equal_values", "within_tolerance", "bound", "documented_input", "differs", "new", "removed",
         "version", "unavailable", "fails")
STRICT = {"differs", "new", "removed", "version", "unavailable", "fails"}
COLUMNS = ("platform", "tool", "measure", "input", "kind", "max_abs", "max_rel", "detail")
REASON_COLUMNS = ("platform", "tool", "measure", "reason")
NEEDS_REASON = {"differs", "removed", "unavailable", "fails"}
KEPT = {"differs", "new"}          # kinds whose output collect keeps in the artifact (OUT/outputs/)
KEPT_MAX_BYTES = 1 << 20
# a recorded size is written to three significant digits (_fmt), so a rerun of the same size can
# read up to half a unit of the third digit above it: 0.5 % of the recorded value
SIZE_SLACK = 0.005
ROWS_SHOWN = 200        # rows that `check` lists in its text
ANNOTATED = 50          # rows it prints as annotations, after one that gives the number of all


def set_groups(name: str) -> list[str]:
    small = [g for g in oj.groups() if not g.startswith("sized-")]
    if name in ("base-a", "base-b"):
        base = [g for g in small if g.startswith("base-")]
        half = (len(base) + 1) // 2
        return base[:half] if name == "base-a" else base[half:]
    if name == "envs":
        return [g for g in small if g.startswith("env-") and g != "env-graph-tool"]
    if name == "graph-tool":
        return ["env-graph-tool"]
    if name in ("system", "r"):
        return [name]
    raise SystemExit(f"unknown set {name!r}; sets: {', '.join(SETS)}")


# ------------------------------------------------------------------ measuring one output

def _num(c: str) -> float | None:
    try:
        return float(c)
    except ValueError:
        return None


def _cells(a: list[list[str]], b: list[list[str]]):
    for ra, rb in zip(a, b):
        for x, y in zip(ra, rb):
            if " " in x.strip() or " " in y.strip():
                xa, xb = x.split(), y.split()
                if len(xa) != len(xb):
                    yield x, y, "length"
                    continue
                for u, v in zip(xa, xb):
                    yield u, v, None
            else:
                yield x, y, None


def measure(path: str, old: bytes, new: bytes) -> tuple[float | None, float | None, str]:
    """(max_abs, max_rel, detail) between the committed and the new bytes of one output, over the
    cells classify compares (same order rules); None where no numbers line up."""
    _, mode, _, _ = oj.entry_rules(path)
    a, b = oj._rows(old, path), oj._rows(new, path)
    if a is None or b is None:
        return None, None, "not readable as a table"
    if a[:1] != b[:1]:
        return None, None, "header differs"
    a, b = a[1:], b[1:]
    if mode in ("sets", "edges", "cycles", "sorted"):
        a, b = sorted(a, key=oj._num_key), sorted(b, key=oj._num_key)
    elif mode == "partition":
        a, b = oj._canonical_partition(a), oj._canonical_partition(b)
    notes = []
    if len(a) != len(b):
        notes.append(f"rows {len(a)} -> {len(b)}")
        # what the added or dropped rows say (an error log, such as gephi's ERRORS.tsv, is read here)
        seen_a, seen_b = {tuple(r) for r in a}, {tuple(r) for r in b}
        for word, rows, other in (("added", b, seen_a), ("dropped", a, seen_b)):
            odd = [" ".join(r) for r in rows if tuple(r) not in other][:3]
            if odd:
                notes.append(f"{word}: " + " | ".join(x[:160] for x in odd))
    if any(len(ra) != len(rb) for ra, rb in zip(a, b)):
        notes.append("row lengths differ")
    mabs = mrel = 0.0
    numeric = text = 0
    for x, y, bad in _cells(a, b):
        if bad:
            text += 1
            continue
        if x == y:
            u = _num(x)
            numeric += u is not None
            continue
        u, v = _num(x), _num(y)
        if u is None or v is None:
            text += 1
            continue
        numeric += 1
        if math.isnan(u) and math.isnan(v):
            continue
        if math.isnan(u) or math.isnan(v) or math.isinf(u) or math.isinf(v):
            mabs = mrel = math.inf
            continue
        d = abs(u - v)
        mabs = max(mabs, d)
        scale = max(abs(u), abs(v))
        mrel = max(mrel, d / scale if scale else 0.0)
    if text:
        notes.append(f"{text} non-numeric cells differ")
    if not numeric:
        return None, None, "; ".join(notes)
    return mabs, mrel, "; ".join(notes)


def _fmt(x: float | None) -> str:
    if x is None:
        return ""
    if math.isinf(x):
        return "inf"
    return f"{x:.3g}"


# An absolute path of the machine that ran the job (POSIX or Windows): the data names no host or
# directory, only fixtures, tools and entries, so a path is cut to its last component.
ABS_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|/(?:Users|home|tmp|private|var|opt|usr|github|__w|runner)\b)[^\s'\",;:)]*")


def _scrub(text: str) -> str:
    return ABS_PATH.sub(lambda m: "…/" + re.split(r"[\\/]", m.group(0).rstrip("\\/"))[-1], text)


def _one_line(text: str, limit: int = 240) -> str:
    text = _scrub(re.sub(r"\(\d+(\.\d+)?s\)", "", text or ""))      # durations, host paths
    text = " ".join(text.replace("\t", " ").split())
    return text[:limit]


# ------------------------------------------------------------------ collect (in each job)

def _show_head(path: str) -> bytes | None:
    r = subprocess.run(["git", "show", f"HEAD:{path}"], cwd=ROOT, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def _script_oracles(script: str) -> list[str]:
    raw = _show_head(f"harness/golden/.hashes/{script}.json")
    try:
        return sorted(json.loads(raw).get("oracles", [])) if raw else []
    except ValueError:
        return []


def _installs(out: Path) -> dict[str, dict]:
    res = {}
    f = out / "install.tsv"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                res[parts[0]] = {"status": parts[1], "log": parts[2] if len(parts) > 2 else ""}
    return res


def _log_tail(out: Path, name: str, n: int = 6) -> str:
    p = out / name if name else None
    if not p or not p.exists():
        return ""
    lines = [ln for ln in p.read_text(encoding="utf-8", errors="replace").splitlines() if ln.strip()]
    return " | ".join(lines[-n:])


def _component(group: str) -> str:
    """The install step a group depends on (install.tsv): main for base-N, else the group."""
    return "main" if group.startswith("base-") else group


def collect(os_name: str, set_name: str, out: Path) -> dict:
    installs = _installs(out)
    scripts = []
    for g in set_groups(set_name):
        rep = out / f"report-{g}.json"
        if not rep.exists():
            for s in oj.groups().get(g, []):
                scripts.append({"script": s.name, "group": g, "status": "not run",
                                "reason": "the group's run left no report", "oracles": _script_oracles(s.name)})
            continue
        data = json.loads(rep.read_text(encoding="utf-8"))
        comp = installs.get(_component(g), {})
        for r in data["results"]:
            status = r["status"].split()[0]
            reason = ""
            if status in ("skipped", "FAILED"):
                # the end of the script's output: the error of a traceback, or why it skipped
                tail = [ln for ln in r.get("output", "").splitlines() if ln.strip()][-3:]
                reason = _one_line(" | ".join(x.strip() for x in tail))
                if comp and comp.get("status") != "ok":
                    reason = _one_line(f"{reason}; install of {_component(g)} {comp.get('status')}: "
                                       f"{_log_tail(out, comp.get('log', ''), 2)}", 400)
            scripts.append({"script": r["script"], "group": g, "status": status, "reason": reason,
                            "oracles": _script_oracles(r["script"])})
    written: set[str] = set()
    for g in set_groups(set_name):
        w = out / f"written-{g}.txt"
        if w.exists():
            written |= {x for x in w.read_text(encoding="utf-8").splitlines() if x}
    files = []
    for path in oj.changed_outputs():
        if path.endswith("/VERSION"):
            old = (_show_head(path) or b"").decode("utf-8", "replace").strip()
            p = ROOT / path
            new = p.read_text(encoding="utf-8", errors="replace").strip() if p.exists() else ""
            if old.replace("\r", "") != new.replace("\r", ""):
                files.append({"path": path, "kind": "version", "max_abs": None, "max_rel": None,
                              "detail": _one_line(f"{old} -> {new}")})
            continue
        kind = oj.classify(path).replace(" ", "_")
        mabs = mrel = None
        detail = ""
        old, p = _show_head(path), ROOT / path
        if kind in ("within_tolerance", "differs", "documented_input", "bound") and old is not None and p.exists():
            mabs, mrel, detail = measure(path, old, p.read_bytes())
        files.append({"path": path, "kind": kind, "max_abs": mabs, "max_rel": mrel, "detail": detail})
        if kind in KEPT and p.is_file() and p.stat().st_size <= KEPT_MAX_BYTES:
            # the platform's own output, so the reason of a difference can be checked against its values
            dest = out / "outputs" / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dest)
    changed = {f["path"] for f in files}
    identical: dict[str, int] = {}
    for path in written - changed:
        where = oj.parse_path(path)
        if where and not path.endswith("/VERSION"):
            identical[where[0]] = identical.get(where[0], 0) + 1
    res = {"os": os_name, "set": set_name, "groups": set_groups(set_name), "installs": installs,
           "scripts": sorted(scripts, key=lambda s: s["script"]), "files": sorted(files, key=lambda f: f["path"]),
           "identical": dict(sorted(identical.items()))}
    dest = out / f"platform-{os_name}-{set_name}.json"
    dest.write_text(json.dumps(res, indent=1, sort_keys=True, default=_json_num) + "\n", encoding="utf-8")
    counts: dict[str, int] = {}
    for f in files:
        counts[f["kind"]] = counts.get(f["kind"], 0) + 1
    st: dict[str, int] = {}
    for s in scripts:
        st[s["status"]] = st.get(s["status"], 0) + 1
    print(f"{os_name} {set_name}: scripts " + ", ".join(f"{v} {k}" for k, v in sorted(st.items()))
          + f"; outputs identical {sum(identical.values())}, "
          + (", ".join(f"{v} {k}" for k, v in sorted(counts.items())) or "nothing else"))
    return res


def _json_num(x):
    raise TypeError(repr(x))


# ------------------------------------------------------------------ rows of a run

def load_run(d: Path) -> dict[tuple[str, str], dict]:
    runs = {}
    for f in sorted(d.rglob("platform-*-*.json")):
        r = json.loads(f.read_text(encoding="utf-8"))
        runs[(r["os"], r["set"])] = r
    return runs


def _num_in(x) -> float | None:
    if x is None:
        return None
    return float(x)


def rows_of(runs: dict) -> tuple[list[dict], dict, list[str]]:
    """(rows, counts {(platform, tool): {kind: n}}, notes). Rows of scripts that did not run on
    Linux in the same run are dropped (uncontrolled) and named in the notes."""
    notes = []
    control_bad = set()
    for (os_name, _), r in runs.items():
        if os_name == "linux":
            control_bad |= {s["script"] for s in r["scripts"] if s["status"] not in ("ran", "unchanged")}
    rows, counts = [], {}

    def count(platform, tool, kind, n=1):
        c = counts.setdefault((platform, tool), {})
        c[kind] = c.get(kind, 0) + n

    seen_paths: set[tuple[str, str]] = set()
    for (os_name, set_name), r in sorted(runs.items()):
        bad_oracles = set()
        for s in r["scripts"]:
            if s["script"] in control_bad and os_name != "linux":
                notes.append(f"{os_name}: {s['script']} not compared: it did not run on linux in this run")
                bad_oracles |= set(s["oracles"])
                continue
            if s["status"] in ("skipped", "FAILED", "not run"):
                kind = "unavailable" if s["status"] in ("skipped", "not run") else "fails"
                rows.append({"platform": os_name, "tool": "script:" + s["script"], "measure": "*", "input": "*",
                             "kind": kind, "max_abs": None, "max_rel": None,
                             "detail": _one_line(f"{s['reason']} (oracles {', '.join(s['oracles']) or '?'})", 480)})
                count(os_name, "script:" + s["script"], kind)
        for f in r["files"]:
            # an oracle's VERSION or ERRORS.tsv can be written by the scripts of two sets of one
            # platform (base-a and base-b): one row for it
            if (os_name, f["path"]) in seen_paths:
                continue
            seen_paths.add((os_name, f["path"]))
            where = oj.parse_path(f["path"])
            if where:
                tool, fixture, entry = where
            else:
                parts = f["path"].split("/")
                # VERSION or ERRORS.tsv of an oracle: the file name without its suffix
                tool, fixture, entry = (parts[2] if len(parts) > 2 else "?"), "*", parts[-1].split(".")[0]
            if os_name != "linux" and tool in bad_oracles:
                continue
            mabs = _num_in(f["max_abs"])
            if f["kind"] == "within_tolerance" and mabs == 0 and not f["detail"]:
                count(os_name, tool, "equal_values")
                continue
            rows.append({"platform": os_name, "tool": tool, "measure": entry, "input": fixture, "kind": f["kind"],
                         "max_abs": mabs, "max_rel": _num_in(f["max_rel"]),
                         "detail": _one_line(f["detail"])})
            count(os_name, tool, f["kind"])
        for tool, n in r["identical"].items():
            count(os_name, tool, "identical", n)
    rows.sort(key=lambda x: (x["platform"], x["tool"], x["measure"], x["input"], x["kind"]))
    return rows, counts, notes


def _tsv(rows: list[list[str]]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter="\t", lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    for r in rows:
        w.writerow(r)
    return buf.getvalue()


def write_data(rows: list[dict], counts: dict, data: Path) -> None:
    data.mkdir(parents=True, exist_ok=True)
    out = [list(COLUMNS)]
    for x in rows:
        if x["kind"] not in STRICT:       # counted in summary.tsv only
            continue
        out.append([x["platform"], x["tool"], x["measure"], x["input"], x["kind"], _fmt(x["max_abs"]),
                    _fmt(x["max_rel"]), x["detail"]])
    (data / "differences.tsv").write_text(_tsv(out), encoding="utf-8", newline="")
    summ = [["platform", "tool", *KINDS]]
    for (platform, tool), c in sorted(counts.items()):
        summ.append([platform, tool, *[str(c.get(k, 0)) for k in KINDS]])
    (data / "summary.tsv").write_text(_tsv(summ), encoding="utf-8", newline="")


def read_data(data: Path) -> list[dict]:
    f = data / "differences.tsv"
    if not f.exists():
        return []
    rows = list(csv.DictReader(io.StringIO(f.read_text(encoding="utf-8")), delimiter="\t"))
    return rows


def key(x: dict) -> tuple:
    return (x["platform"], x["tool"], x["measure"], x["input"], x["kind"])


def read_reasons(data: Path) -> dict[tuple[str, str, str], str]:
    """(platform, tool, measure) -> why that measure of that tool differs on that platform."""
    f = data / "reasons.tsv"
    if not f.exists():
        return {}
    rows = csv.DictReader(io.StringIO(f.read_text(encoding="utf-8")), delimiter="\t")
    return {(r["platform"], r["tool"], r["measure"]): (r.get("reason") or "").strip() for r in rows}


def without_reason(recorded: list[dict], reasons: dict) -> list[tuple]:
    """Keys of the recorded rows of a kind that needs a reason (NEEDS_REASON) and has none."""
    return [key(x) for x in recorded
            if x["kind"] in NEEDS_REASON and not reasons.get((x["platform"], x["tool"], x["measure"]))]


def grew(run_abs: float | None, recorded_abs: str) -> bool:
    """True when a run's largest absolute difference exceeds the recorded one (a recorded difference
    holds its measured size). No recorded number, or an infinite one, holds nothing to compare."""
    if run_abs is None or not (recorded_abs or "").strip():
        return False
    rec = float(recorded_abs)
    if math.isinf(rec) or math.isnan(rec):
        return False
    if math.isnan(run_abs):
        return True
    return run_abs > rec * (1 + SIZE_SLACK)


def missing_jobs(runs: dict) -> list[str]:
    return [f"{p} {s}" for p in PLATFORMS for s in SETS if (p, s) not in runs]


def check(d: Path, data: Path, summary: Path | None) -> int:
    runs = load_run(d)
    rows, counts, notes = rows_of(runs)
    data_rows = read_data(data)
    by_key = {key(x): x for x in data_rows}
    recorded = set(by_key)
    seen = {key(x) for x in rows}
    errors = [f"no collected results for {m} (the job failed before collect, or its artifact is missing)"
              for m in missing_jobs(runs)]
    new_strict = [x for x in rows if x["kind"] in STRICT and key(x) not in recorded]
    gone = sorted(recorded - seen)
    gone = [g for g in gone if any(p == g[0] for p, _ in runs)]
    for x in new_strict:
        errors.append("unrecorded " + " ".join(key(x)) + (f": {x['detail']}" if x["detail"] else ""))
    for x in rows:
        if x["kind"] == "differs" and key(x) in recorded and grew(x["max_abs"], by_key[key(x)]["max_abs"]):
            errors.append("larger than recorded " + " ".join(key(x))
                          + f": max_abs {_fmt(x['max_abs'])}, recorded {by_key[key(x)]['max_abs']}")
    for k in without_reason(data_rows, read_reasons(data)):
        errors.append("no reason recorded " + " ".join(k) + " (harness/platforms/reasons.tsv)")
    lines = ["## Platform differences", "",
             "| Platform | Tool outputs | identical | within tolerance | differs | unavailable or failing scripts |",
             "|---|---|---|---|---|---|"]
    for p in PLATFORMS:
        c = {}
        for (pp, _), kc in counts.items():
            if pp == p:
                for k, n in kc.items():
                    c[k] = c.get(k, 0) + n
        tot = sum(v for k, v in c.items() if k not in ("unavailable", "fails"))
        lines.append(f"| {p} | {tot} | {c.get('identical', 0)} | {c.get('within_tolerance', 0)} | "
                     f"{c.get('differs', 0)} | {c.get('unavailable', 0) + c.get('fails', 0)} |")
    lines.append("")
    if errors:
        lines += [f"**{len(errors)} unrecorded, larger than recorded or without a reason** (record them: `python3 scripts/platforms.py fetch RUN_ID --dir DIR --head-sha SHA` with DIR outside the "
                  "repository, `python3 scripts/platforms.py merge DIR`, then review and commit harness/platforms/):", ""]
        lines += [f"- {e}" for e in errors[:ROWS_SHOWN]]
        if len(errors) > ROWS_SHOWN:
            lines.append(f"- and {len(errors) - ROWS_SHOWN} more")
        lines.append("")
    if gone:
        lines += [f"Recorded rows this run no longer shows ({len(gone)}, first 30):", ""]
        lines += ["- " + " ".join(g) for g in gone[:30]]
        lines.append("")
    if notes:
        lines += [f"Not compared ({len(notes)}):", ""] + [f"- {n}" for n in notes[:50]] + [""]
    text = "\n".join(lines) + "\n"
    print(text)
    if errors:      # the count first: read alone, a cut list passes for the whole
        cut = f", the first {ANNOTATED} of them named here and more in the summary" if len(errors) > ANNOTATED else ""
        print(f"::error title=platforms::{len(errors)} unrecorded, larger than recorded or without a reason{cut}")
    for e in errors[:ANNOTATED]:
        print(f"::error title=platforms::{e}")
    if summary:
        with summary.open("a", encoding="utf-8") as f:
            f.write(text)
    return 1 if errors else 0


def merge(d: Path, data: Path, partial: bool = False) -> int:
    runs = load_run(d)
    if not runs:
        print(f"no platform-*.json under {d}", file=sys.stderr)
        return 2
    miss = missing_jobs(runs)
    if miss and not partial:
        print("missing: " + ", ".join(miss) + " (the data would lose their rows; not written)", file=sys.stderr)
        return 1
    rows, counts, notes = rows_of(runs)
    write_data(rows, counts, data)
    for n in notes:
        print(n)
    lacking = sorted({k[:3] for k in without_reason(read_data(data), read_reasons(data))})
    for platform, tool, measure in lacking:
        print(f"no reason in reasons.tsv for {platform} {tool} {measure}: understand it, then write it")
    k = {}
    for x in rows:
        k[(x["platform"], x["kind"])] = k.get((x["platform"], x["kind"]), 0) + 1
    print(f"wrote {data / 'differences.tsv'} and summary.tsv: "
          + ", ".join(f"{p} {kind} {n}" for (p, kind), n in sorted(k.items())))
    return 0


def fetch(run_id: str, d: Path, origin: list[str]) -> int:
    """Each platforms-OS-SET artifact of a run, through scripts/artifact.py (the one sanctioned
    download: the run's origin and the uploading job's digest are checked), into d/NAME. d must lie
    outside any git repository. `origin` binds the run to the reviewed commit: `--head-sha SHA` and/or
    `--require-main`, passed on to artifact.py, which refuses a fetch that names neither."""
    d.mkdir(parents=True, exist_ok=True)
    got = 0
    for p in PLATFORMS:
        for s in SETS:
            name = f"platforms-{p}-{s}"
            r = subprocess.run([sys.executable, str(ROOT / "scripts" / "artifact.py"), "fetch", run_id, name,
                                "--out", str(d / name), "--allow-failed", *origin])
            if r.returncode == 0:
                got += 1
            else:
                print(f"{name}: not fetched (exit {r.returncode})", file=sys.stderr)
    print(f"{got} of {len(PLATFORMS) * len(SETS)} artifacts of run {run_id} under {d}")
    return 0 if got == len(PLATFORMS) * len(SETS) else 1


# A hosted job that never ran: GitHub could not give it a machine (macOS arm64 capacity: "The job
# was not acquired by Runner of type hosted even after multiple attempts", with the job cancelled
# before its first step), or lost the machine under it. Nothing of the job's own failed, so
# rerunning it is the only way to collect its platform and set.
INFRA_MESSAGES = (
    "was not acquired by Runner",
    "The runner has received a shutdown signal",
    "lost communication with the server",
)
# Three attempts were too few: run 51301722316 (main, 23 December 2026) had five macOS jobs without
# a machine in attempt 1, two in attempt 2 and the same two (base-a, graph-tool) in attempt 3, so
# its differences job failed on "no collected results" with nothing of the repository's at fault.
# A rerun repeats only the jobs that had no machine; the others keep their artifacts.
MAX_ATTEMPTS = 6


def infra_jobs(jobs: list[dict], annotations: dict[int, list[dict]]) -> list[str]:
    """The names of the jobs that ended (cancelled or failed) for want of a machine: a check-run
    annotation of theirs says so (annotations: job id -> its annotations)."""
    out = []
    for job in jobs:
        if job.get("conclusion") not in ("cancelled", "failure"):
            continue
        texts = [str(a.get("message", "")) for a in annotations.get(job["id"], [])]
        if any(m in t for t in texts for m in INFRA_MESSAGES):
            out.append(str(job.get("name", job["id"])))
    return out


def retry_decision(run: dict, jobs: list[dict], annotations: dict[int, list[dict]]) -> tuple[bool, str]:
    """Whether a failed platforms run is rerun (its failed and cancelled jobs, then the jobs that
    need them): only when a job of it never had a machine, and at most MAX_ATTEMPTS attempts in
    all. A run that failed on its own (an unrecorded difference, a script error) is not rerun."""
    if run.get("status") != "completed" or run.get("conclusion") != "failure":
        return False, f"run {run.get('id')}: {run.get('status')} {run.get('conclusion')}, nothing to rerun"
    names = infra_jobs(jobs, annotations)
    if not names:
        return False, f"run {run.get('id')}: no job lacked a machine; not rerun"
    attempt = int(run.get("run_attempt") or 1)
    if attempt >= MAX_ATTEMPTS:
        return False, (f"run {run.get('id')}: attempt {attempt} of {MAX_ATTEMPTS}; "
                       f"{', '.join(names)} lacked a machine again, not rerun")
    return True, (f"run {run.get('id')} attempt {attempt}: {', '.join(names)} lacked a machine; "
                  f"rerunning its failed jobs (attempt {attempt + 1})")


def _gh(path: str, method: str = "GET"):
    r = subprocess.run(["gh", "api", "-X", method, path], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh api {method} {path}: {r.stderr.strip()[:300]}")
    return json.loads(r.stdout) if r.stdout.strip() else None


def retry(run_id: str, repo: str, dry_run: bool) -> int:
    run = _gh(f"repos/{repo}/actions/runs/{run_id}")
    if not str(run.get("path", "")).startswith(".github/workflows/platforms.yml"):
        print(f"run {run_id} is not a platforms run ({run.get('path')})", file=sys.stderr)
        return 2
    jobs, page = [], 1
    while True:
        batch = _gh(f"repos/{repo}/actions/runs/{run_id}/jobs?filter=latest&per_page=100&page={page}")["jobs"]
        jobs += batch
        if len(batch) < 100:
            break
        page += 1
    annotations = {j["id"]: _gh(f"repos/{repo}/check-runs/{j['id']}/annotations") or []
                   for j in jobs if j.get("conclusion") in ("cancelled", "failure")}
    rerun, why = retry_decision(run, jobs, annotations)
    print(why)
    if rerun and not dry_run:
        _gh(f"repos/{repo}/actions/runs/{run_id}/rerun-failed-jobs", "POST")
    return 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    cmd, rest = argv[0], argv[1:]

    def opt(name, default=None):
        return rest[rest.index(name) + 1] if name in rest else default

    data = Path(opt("--data", str(DATA)))
    if cmd == "groups":
        print(json.dumps(set_groups(rest[0])))
        return 0
    if cmd == "collect":
        collect(opt("--os"), opt("--set"), Path(opt("--dir", "out")))
        return 0
    if cmd == "fetch":
        origin = (["--head-sha", opt("--head-sha")] if "--head-sha" in rest else []) \
            + (["--require-main"] if "--require-main" in rest else [])
        if not origin:
            print("fetch: name the reviewed commit (--head-sha SHA) or --require-main", file=sys.stderr)
            return 2
        return fetch(rest[0], Path(opt("--dir", "platform-artifacts")), origin)
    if cmd == "merge":
        return merge(Path(rest[0]), data, "--partial" in rest)
    if cmd == "check":
        s = opt("--summary")
        return check(Path(rest[0]), data, Path(s) if s else None)
    if cmd == "retry":
        return retry(rest[0], opt("--repo", "knapply/net-oracles"), "--dry-run" in rest)
    print(f"unknown command {cmd!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
