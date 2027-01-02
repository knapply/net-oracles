#!/usr/bin/env python3
"""Compare the reference outputs of two reference packs cell by cell: a
published pack and one cut from outputs regenerated here.

    python3 scripts/reproduce.py --reference PACK [--reference-sha256 HEX]
        --candidate PACK [--written FILE ...] [--tol 1e-9]
        [--report FILE.json] [--summary FILE.md] [--label TEXT]

PACK is a refpack-TAG.tar.zst (scripts/refpack.py) or a directory laid out
like one (golden/, golden-sized/, manifest/, fixtures/). --written lists the
pack paths (golden/ORACLE/FIXTURE/ENTRY.csv) that the regeneration actually
wrote, one per line (the `oracles` workflow records them per group); a
reference file the regeneration did not write is counted as "not
regenerated", whatever its bytes, so carried-over files never count as
reproduced. Without --written every file is taken as regenerated.

Small corpus (golden/): each CSV file is read as rows of cells; a cell that
holds several space-separated numbers counts as that many cells. Rows are put
in canonical order first where the manifest entry says order carries no
meaning (`compare: sets`, `edges`, `cycles`, `sorted`) and group labels are renumbered by first
appearance for `partition`. Sized tier (golden-sized/): every value of a full
record, and every field of a summary record (sum, extremes, order statistics,
top values, sampled values; length, counts, sampled positions and hashes
exactly) is a cell.

A numeric cell is within the tolerance when |a - b| <= tol or
|a - b| <= tol * max(|a|, |b|) (NaN matches NaN, an infinity only itself); any
other cell must be equal as text. Every cell outside it is listed with its
file and the cause the manifest gives: a one-sided bound (`ge`, `le`) of a `sampled` side, a
documented input (the oracle's own `undefined_on` / `undefined_when`), within a sampled
side's tolerance (only an oracle side marked `sampled` in the manifest: twice its tolerance, the
bound two samples within it of the reference can be apart; a deterministic or seeded side has no
such excuse unless it declares a `rerun` band with its measured reason, oracle_jobs.rerun_tolerance),
an input that changed (a sized
real network whose two packs record different source files), or unexplained. A tool
version that moved explains nothing by itself: it is listed beside the cells, which stay
unexplained (a difference of any size would otherwise pass for as long as two VERSION
lines differ). Exit 1 when a cell is unexplained, a reference file is
missing from the candidate, a regenerated file has another shape, or a reference file was not
written on the run with no recorded reason.

A reference file the regeneration did not write, or a sized value it did not
compute, is listed with its reason: written by a script kept with candidate
implementations (KEPT_WITH_CANDIDATES: it evaluates a candidate's own
partitions, so no reference run can write it; expected), an orphan (no row of
the pack's rows.tsv reads it), a value the regeneration recorded as skipped
(its reason), or not written on this run. A committed sized value that the regeneration,
computed on the same input (the same source file of a real network), did not compute again fails
the comparison whatever its recorded reason (a time limit, a tool error, a job budget that ran
out), unless the value is expected to stay unrecomputed: kept with the candidates,
SLOW_ON_HOSTED, or a pair the current manifest or limits.yaml no longer asks for. A rerun that
loses a value has not reproduced it.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import oracle_jobs  # noqa: E402  (manifest rules: tolerances, modes, documented inputs)
import refpack  # noqa: E402  (pack reading)

# KEPT_WITH_CANDIDATES and SLOW_ON_HOSTED live in oracle_jobs: the update carries those values over.
KEPT_WITH_CANDIDATES = oracle_jobs.KEPT_WITH_CANDIDATES
SIZED_FIXTURES = ROOT / "harness" / "fixtures-sized"
SMALL_FIXTURES = ROOT / "harness" / "fixtures"

# Reference outputs the current scripts decline on purpose, each checked by
# hand against the script and its log (prefix of the path -> reason). Files the
# current manifest no longer asks for are found by manifest_drop() instead.
DECLINED = {
    "golden/definition/cycle7_dir/concor.csv":
        "stale in the old pack: positions_definition_oracle.py finds this CONCOR split "
        "numerically fragile (a 1e-12 perturbation changes it) and writes none",
    "golden/graphtool/empty/sbm_":
        "stale in the old pack: graphtool_oracle.py writes no SBM value for a graph without edges",
}
SLOW_ON_HOSTED = oracle_jobs.SLOW_ON_HOSTED
NOT_PLANNED = oracle_jobs.NOT_PLANNED


# ------------------------------------------------------------------ input

def load(path: Path, want_sha: str | None = None) -> dict[str, bytes]:
    """{pack path: bytes} of the golden/, golden-sized/ and manifest files."""
    keep = ("golden/", "golden-sized/", "manifest/", "fixtures/", "fixtures-extra/", "PACK.json", "rows.tsv")
    if path.is_dir():
        out = {}
        for p in sorted(path.rglob("*")):
            rel = p.relative_to(path).as_posix()
            if p.is_file() and rel.startswith(keep) and "__pycache__" not in rel:
                out[rel] = p.read_bytes()
        return out
    if want_sha:
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != want_sha:
            sys.exit(f"{path}: sha256 {got}, expected {want_sha}")
    return {k: v for k, v in refpack.read_tar_zst(path).items() if k.startswith(keep)}


def golden_rel(path: str) -> str:
    """golden/... -> harness/golden/... (the form oracle_jobs reads)."""
    return "harness/" + path


# ------------------------------------------------------------------ cells

class Tally:
    def __init__(self, tol: float):
        self.tol = tol
        self.cells = 0
        self.numeric = 0
        self.exact = 0
        self.max_abs = 0.0
        self.max_rel = 0.0
        self.max_abs_at = ""
        self.max_rel_at = ""

    def num(self, a: float, b: float, where: str) -> bool:
        """Count one numeric cell; True when within the tolerance."""
        self.cells += 1
        self.numeric += 1
        if math.isnan(a) or math.isnan(b):
            return math.isnan(a) and math.isnan(b)
        if math.isinf(a) or math.isinf(b):
            return a == b
        d = abs(a - b)
        scale = max(abs(a), abs(b))
        r = d / scale if scale > 0 else 0.0
        if d > self.max_abs:
            self.max_abs, self.max_abs_at = d, where
        if r > self.max_rel:
            self.max_rel, self.max_rel_at = r, where
        return d <= self.tol or d <= self.tol * scale

    def text(self, a, b) -> bool:
        self.cells += 1
        self.exact += 1
        return a == b


def as_float(x) -> float | None:
    if x is None:
        return math.nan
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return float(x)
    try:
        return float({"NA": "nan", "Inf": "inf", "-Inf": "-inf"}.get(x, x))
    except (TypeError, ValueError):
        return None


def cell(t: Tally, a, b, where: str) -> list[tuple[str, object, object]]:
    """Compare two cells (scalars, numbers as text, space-separated vectors,
    lists); the cells outside the tolerance as (where, a, b)."""
    if isinstance(a, list) or isinstance(b, list):
        a = a if isinstance(a, list) else [a]
        b = b if isinstance(b, list) else [b]
        if len(a) != len(b):
            t.text(len(a), len(b))
            return [(where + " (length)", len(a), len(b))]
        out = []
        for i, (x, y) in enumerate(zip(a, b)):
            out += cell(t, x, y, f"{where}[{i}]")
        return out
    if isinstance(a, str) and isinstance(b, str) and (" " in a.strip() or " " in b.strip()):
        return cell(t, a.split(), b.split(), where)
    x, y = as_float(a), as_float(b)
    if x is not None and y is not None:
        return [] if t.num(x, y, where) else [(where, a, b)]
    return [] if t.text(a, b) else [(where, a, b)]


# ------------------------------------------------------------- small corpus

def rows_of(data: bytes, name: str) -> list[list[str]] | None:
    return oracle_jobs._rows(data, name)


def compare_small(path: str, ref: bytes, new: bytes, t: Tally):
    """(shape problem or "", [(where, a, b)] outside the tolerance)."""
    a, b = rows_of(ref, path), rows_of(new, path)
    if a is None or b is None:
        return ("unreadable", []) if a is not b else ("", [])
    if a[:1] != b[:1]:
        return f"header {a[:1]} vs {b[:1]}", []
    _, mode, _, _ = oracle_jobs.entry_rules(golden_rel(path))
    a, b = a[1:], b[1:]
    if mode in ("sets", "edges", "cycles", "sorted"):
        a, b = sorted(a, key=oracle_jobs._num_key), sorted(b, key=oracle_jobs._num_key)
    elif mode == "partition":
        a, b = oracle_jobs._canonical_partition(a), oracle_jobs._canonical_partition(b)
    if len(a) != len(b):
        return f"{len(a)} rows vs {len(b)}", []
    out = []
    for i, (ra, rb) in enumerate(zip(a, b)):
        if len(ra) != len(rb):
            return f"row {i + 1}: {len(ra)} cells vs {len(rb)}", out
        for j, (x, y) in enumerate(zip(ra, rb)):
            out += cell(t, x, y, f"row {i + 1} col {j + 1}")
    return "", out


# --------------------------------------------------------------- sized tier

SUMMARY_EXACT = ("n", "kind", "nan", "pinf", "ninf", "members", "idx", "len", "sha", "nonfin", "lens", "na", "nas")
# What a summary of groups (kind "tuple") gained when it began to hold every row (sized.py: the hash
# of the group sizes, the counts of NaN and infinite members, the hash where a group holds an
# infinity, the projections of the members): a summary from before has none of them.
GROUP_BINDING = ("lens", "nan", "pinf", "ninf", "sha", "nonfin")


def compare_record(ra: dict, rb: dict, t: Tally, where: str):
    if ("full" in ra) != ("full" in rb):
        t.text("full" in ra, "full" in rb)
        return [(where + " (record kind)", "full" if "full" in ra else "summary",
                 "full" if "full" in rb else "summary")]
    if "full" in ra:
        out = cell(t, ra["full"], rb["full"], where)
        # the places of the cells that are no value, which JSON spells as it spells NaN (sized.py)
        if not t.text(ra.get("na"), rb.get("na")):
            out.append((f"{where} na", ra.get("na"), rb.get("na")))
        return out
    sa, sb = ra["summary"], rb["summary"]
    out = []
    for k in sorted(set(sa) | set(sb)):
        if k == "proj":
            # the seeded projections of a float vector (sized.py): a committed summary from before
            # they were recorded has none (the regeneration adds them); two that exist are compared
            # cell by cell like the rest
            if sa.get(k) and sb.get(k):
                out += cell(t, sa[k]["dot"], sb[k]["dot"], f"{where} proj")
            continue
        if k == "nonfin" and (k not in sa or k not in sb) and "proj" not in sa:
            continue
        if sa.get("kind") == "tuple" and "lens" not in sa and k in GROUP_BINDING and k not in sa:
            continue    # the regeneration adds it; nothing committed to compare it with
        if k in ("na", "nas") and "na" not in sa:
            continue    # a committed summary from before NA was told from NaN counts both in `nan`, which is compared
        if k in SUMMARY_EXACT:
            if not t.text(sa.get(k), sb.get(k)):
                out.append((f"{where} {k}", sa.get(k), sb.get(k)))
        else:
            out += cell(t, sa.get(k), sb.get(k), f"{where} {k}")
    return out


# ------------------------------------------------------------------ causes

def cause_small(path: str, outside: list) -> str:
    tol, mode, differs_when, undefined = oracle_jobs.entry_rules(golden_rel(path))
    if mode in ("ge", "le") and oracle_jobs.sampled(golden_rel(path)):
        return f"bound: compare {mode} (a sampled heuristic's value; one-sided)"
    if oracle_jobs.documented_input(golden_rel(path)):
        return "documented input (the oracle's own undefined_on / undefined_when)"
    within = True
    for _, a, b in outside:
        x, y = as_float(a), as_float(b)
        if x is None or y is None or not (x == y or abs(x - y) <= tol[0] + tol[1] * max(abs(x), abs(y)) < math.inf
                                          or (math.isnan(x) and math.isnan(y))):
            within = False
            break
    if within and max(tol) > 1e-9:
        return f"within the side's declared rerun band (abs {tol[0]:g}, rel {tol[1]:g}; sampled or rerun)"
    return "unexplained"


def republished() -> dict[str, str]:
    """Real networks of the sized tier whose source file was republished
    under the same address and repinned (sizes/sources.lock.json)."""
    lock = ROOT / "harness" / "sizes" / "sources.lock.json"
    if not lock.exists():
        return {}
    return {k: v.get("repinned", "?") for k, v in json.loads(lock.read_text()).items()
            if v.get("previous_sha256")}


def fixture_meta(tier: str, fixture: str) -> dict | None:
    d = SMALL_FIXTURES if tier == "small" else SIZED_FIXTURES
    f = d / fixture / "meta.json"
    return json.loads(f.read_text()) if f.exists() else None


def manifest_drop(tier: str, oracle: str, fixture: str, entry: str) -> str | None:
    """Why the current manifest no longer asks `oracle` for `entry` on
    `fixture` (so a reference file for it is stale), or None if it does."""
    spec = oracle_jobs.entries().get(entry)
    if spec is None:
        return "the entry is gone"
    o = (spec.get("oracles") or {}).get(oracle)
    if not isinstance(o, dict):
        return f"{oracle} is no longer one of its oracles"
    meta = fixture_meta(tier, fixture)
    if meta is None:
        return None
    tags = set(meta.get("tags", [])) | {"directed" if meta.get("directed") else "undirected"}
    if fixture in (o.get("undefined_on") or []):
        return "undefined_on lists the input"
    if tags & set(o.get("undefined_when") or []):
        return "undefined_when matches the input"
    if "only_on" in o and fixture not in o["only_on"]:
        return "only_on leaves the input out"
    kind = spec.get("applies_to", "any")
    if (kind == "directed" and not meta.get("directed")) or (kind == "undirected" and meta.get("directed")):
        return f"applies_to: {kind}"
    if spec.get("requires_weights") and not meta.get("weighted"):
        return "requires_weights"
    if tier == "sized":
        sys.path.insert(0, str(ROOT / "harness" / "sizes"))
        import sized  # noqa: E402  (the admission rule)
        if sized.no_one_answer(spec, meta):
            return sized.no_one_answer(spec, meta)
        if not sized.admitted(oracle, spec, o, meta["n"], meta["m"], meta["size"]):
            sl = o.get("size_limit")
            return f"not admitted at this size{f' (size_limit {sl})' if sl else ''}"
    return None


def sized_tags(fixture: str) -> set[str]:
    """Tags of a sized fixture from its meta.json (harness/fixtures-sized/,
    built by sizes/gen.py); empty when the fixture is not built here."""
    meta = SIZED_FIXTURES / fixture / "meta.json"
    if not meta.exists():
        return set()
    m = json.loads(meta.read_text())
    return set(m.get("tags", [])) | {"directed" if m.get("directed") else "undirected"}


def cause_sized(oracle: str, fixture: str, entry: str, outside: list,
                sources: tuple[str | None, str | None] = (None, None)) -> str:
    """`sources`: the source_sha256 the reference pack and the regenerated pack record. Only two
    packs computed on different files of a real network are excused as a changed input; the lock's
    record of a repin excuses nothing once both were computed on the same file."""
    if sources[0] != sources[1]:
        when = republished().get(fixture)
        return ("input changed: the two packs were computed on different source files of this network "
                f"({str(sources[0])[:16]} and {str(sources[1])[:16]}"
                + (f"; republished under the same address, repinned {when}" if when else "") + ")")
    e = oracle_jobs.entries().get(entry) or {}
    oe = (e.get("oracles") or {}).get(oracle) or {}
    oe = oe if isinstance(oe, dict) else {}
    mode = str(oe.get("compare") or e.get("compare") or "")
    if mode in ("ge", "le") and oracle_jobs.rerun_tolerance(e, oracle)[1]:
        return f"bound: compare {mode} (a sampled heuristic's value; one-sided)"
    tags = sized_tags(fixture)
    if fixture in (oe.get("undefined_on") or []) or tags & set(oe.get("undefined_when") or []):
        return "documented input (the oracle's own undefined_on / undefined_when: no unique answer)"
    tol = oracle_jobs.rerun_tolerance(e, oracle)[0]
    within = all(
        (x := as_float(a)) is not None and (y := as_float(b)) is not None
        and (x == y or abs(x - y) <= tol[0] + tol[1] * max(abs(x), abs(y)) < math.inf or (math.isnan(x) and math.isnan(y)))
        for _, a, b in outside)
    if within and max(tol) > 1e-9:
        n = len(outside)
        return f"within the side's declared rerun band (abs {tol[0]:g}, rel {tol[1]:g}; {n} summary cells)"
    return "unexplained"


# -------------------------------------------------------------------- main

def versions(files: dict[str, bytes]) -> dict[str, str]:
    out = {}
    for k, v in files.items():
        p = k.split("/")
        if len(p) == 3 and p[0] == "golden" and p[2] == "VERSION":
            out[p[1]] = v.decode(errors="replace").strip()
    return out


def sized_pack(data: bytes) -> dict:
    return json.loads(gzip.decompress(data).decode())


def area_of(entry: str) -> str:
    for f in sorted((ROOT / "harness" / "manifest").glob("*.yaml")):
        if f"\n{entry}:" in "\n" + f.read_text():
            return f.stem
    return "?"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--reference", required=True, type=Path)
    ap.add_argument("--reference-sha256")
    ap.add_argument("--candidate", required=True, type=Path)
    ap.add_argument("--written", nargs="*", type=Path, default=None)
    ap.add_argument("--tol", type=float, default=1e-9)
    ap.add_argument("--report", type=Path)
    ap.add_argument("--summary", type=Path)
    ap.add_argument("--label", default="")
    ap.add_argument("--tier", choices=("all", "small", "sized"), default="all")
    ap.add_argument("--present-only", action="store_true",
                    help="compare only the reference files the candidate has (one group's outputs)")
    a = ap.parse_args(argv)

    ref = load(a.reference, a.reference_sha256)
    new = load(a.candidate)
    written: set[str] | None = None
    if a.written is not None:
        written = set()
        for f in a.written:
            for line in f.read_text().splitlines():
                line = line.strip().removeprefix("harness/")
                if line:
                    written.add(line)

    vr, vn = versions(ref), versions(new)
    moved = {o for o in vr if o in vn and vr[o] != vn[o]}
    small, sized = Tally(a.tol), Tally(a.tol)
    files_compared = {"golden": 0, "golden-sized": 0}
    identical = {"golden": 0, "golden-sized": 0}
    outside_files: list[dict] = []
    shape: list[dict] = []
    missing: list[str] = []
    not_regen: dict[tuple[str, str, str], dict] = {}
    skipped_now: list[dict] = []
    lost: list[dict] = []          # committed sized values not recomputed on the same input
    new_values: dict[str, int] = {}

    read_by_rows = None
    if "rows.tsv" in ref:
        read_by_rows = {line.split("\t")[9] for line in ref["rows.tsv"].decode().splitlines()[1:]
                        if line.count("\t") >= 9}

    def why_not(tier: str, oracle: str, area: str, path: str = "") -> str:
        if (oracle, area) in KEPT_WITH_CANDIDATES:
            return "kept with the candidates (expected)"
        if tier == "small" and read_by_rows is not None and path not in read_by_rows:
            return "orphan: no row of rows.tsv reads it"
        for prefix, reason in DECLINED.items():
            if path.startswith(prefix):
                return reason
        if tier == "small":
            where = oracle_jobs.parse_path(golden_rel(path))
            drop = where and manifest_drop("small", *where)
            if drop:
                return f"stale in the old pack: the current manifest does not ask for it ({drop})"
        return "not written on this run"

    def nr(tier: str, oracle: str, area: str, cells: int, path: str = "") -> None:
        k = (tier, oracle, area, why_not(tier, oracle, area, path))
        d = not_regen.setdefault(k, {"files": 0, "cells": 0})
        d["files"] += 1
        d["cells"] += cells
        if k[3] == "not written on this run":
            d.setdefault("paths", []).append(path)

    for path in sorted(ref):
        p = path.split("/")
        if a.tier != "all" and p[0] != {"small": "golden", "sized": "golden-sized"}[a.tier]:
            continue
        if a.present_only and path not in new:
            continue
        if p[0] == "golden" and len(p) == 4 and "/.hashes/" not in path and p[-1] != "VERSION":
            if path not in new:
                missing.append(path)
                continue
            if written is not None and path not in written:
                rows = rows_of(ref[path], path) or []
                nr("small", p[1], area_of(oracle_jobs.parse_path(golden_rel(path))[2]),
                   sum(len(r) for r in rows[1:]), path)
                continue
            files_compared["golden"] += 1
            if ref[path] == new[path]:
                identical["golden"] += 1
            prob, out = compare_small(path, ref[path], new[path], small)
            if prob:
                shape.append({"file": path, "problem": prob})
            if out:
                outside_files.append({"tier": "small", "file": path, "cells": len(out),
                                      "cause": cause_small(path, out),
                                      "first": [list(map(str, o)) for o in out[:5]]})
        elif p[0] == "golden-sized" and len(p) == 3 and path.endswith(".json.gz"):
            oracle, fixture = p[1], p[2].removesuffix(".json.gz")
            pa = sized_pack(ref[path])
            if path not in new:
                for e, rec in pa["entries"].items():
                    nr("sized", oracle, area_of(e), 1, path)
                continue
            files_compared["golden-sized"] += 1
            pb = sized_pack(new[path])
            if pa["entries"] == pb["entries"]:
                identical["golden-sized"] += 1
            for e, rec in sorted(pa["entries"].items()):
                where = f"{path} {e}"
                if e not in pb["entries"]:
                    a_ = area_of(e)
                    expected = True
                    if (oracle, a_) in KEPT_WITH_CANDIDATES:
                        reason = "kept with the candidates (expected)"
                    elif (oracle, fixture, e) in SLOW_ON_HOSTED:
                        reason = SLOW_ON_HOSTED[(oracle, fixture, e)]
                    else:
                        drop = manifest_drop("sized", oracle, fixture, e)
                        reason = (f"stale in the old pack: the current manifest does not ask for it ({drop})"
                                  if drop else pb["skipped"].get(e, "not computed"))
                        same_input = pa.get("source_sha256") == pb.get("source_sha256")
                        expected = bool(drop) or not same_input or reason.startswith(NOT_PLANNED + ":") \
                            or oracle_jobs.no_answer(e, reason)
                        if oracle_jobs.no_value(rec) and pb["skipped"].get(e):
                            reason, expected = f"held no value (NA), and has none now: {reason}", True
                    skipped_now.append({"file": path, "entry": e, "area": a_, "reason": reason})
                    if not expected:
                        lost.append({"file": path, "entry": e, "reason": reason})
                    continue
                out = compare_record(rec, pb["entries"][e], sized, where)
                if out:
                    outside_files.append({"tier": "sized", "file": path, "entry": e, "cells": len(out),
                                          "cause": cause_sized(oracle, fixture, e, out,
                                                               (pa.get("source_sha256"), pb.get("source_sha256"))),
                                          "first": [list(map(str, o)) for o in out[:5]]})
            for e in pb["entries"]:
                if e not in pa["entries"]:
                    new_values[oracle] = new_values.get(oracle, 0) + 1
    for path in sorted(new):
        p = path.split("/")
        if p[0] == "golden-sized" and path.endswith(".json.gz") and path not in ref:
            new_values[p[1]] = new_values.get(p[1], 0) + len(sized_pack(new[path])["entries"])

    outside_cells = sum(f["cells"] for f in outside_files)
    unwritten = [p for v in not_regen.values() for p in v.get("paths", [])]
    unexplained = [f for f in outside_files if f["cause"] == "unexplained"]
    by_cause: dict[str, list[int]] = {}
    for f in outside_files:
        c = f["cause"].split(" (")[0]
        v = by_cause.setdefault(c, [0, 0])
        v[0] += 1
        v[1] += f["cells"]
    rep = {
        "label": a.label, "tolerance": a.tol,
        "reference": str(a.reference), "candidate": str(a.candidate),
        "files_compared": files_compared, "files_identical": identical,
        "cells": {"small": small.cells, "sized": sized.cells, "total": small.cells + sized.cells,
                  "numeric": small.numeric + sized.numeric, "exact": small.exact + sized.exact},
        "max_abs": {"small": [small.max_abs, small.max_abs_at], "sized": [sized.max_abs, sized.max_abs_at]},
        "max_rel": {"small": [small.max_rel, small.max_rel_at], "sized": [sized.max_rel, sized.max_rel_at]},
        "outside": {"files": len(outside_files), "cells": outside_cells,
                    "by_cause": {k: {"files": v[0], "cells": v[1]} for k, v in sorted(by_cause.items())}},
        "unexplained_cells": sum(f["cells"] for f in unexplained),
        "failing": [{"file": f["file"], "entry": f.get("entry", ""), "tier": f["tier"],
                     "what": f"{f['cells']} cells, {f['cause']}"} for f in unexplained]
                   + [{"file": s["file"], "entry": "", "tier": "?", "what": s["problem"]} for s in shape]
                   + [{"file": m, "entry": "", "tier": "?", "what": "missing from the candidate"} for m in missing]
                   + [{"file": p, "entry": "", "tier": "?", "what": "not written on this run"} for p in unwritten]
                   + [{"file": x["file"], "entry": x["entry"], "tier": "sized",
                       "what": f"committed value not recomputed: {x['reason'][:200]}"} for x in lost],
        "shape_problems": shape, "missing_in_candidate": missing,
        "not_regenerated": [{"tier": k[0], "oracle": k[1], "area": k[2], "reason": k[3], **v}
                            for k, v in sorted(not_regen.items())],
        "skipped_in_regeneration": skipped_now,
        "lost_values": lost,
        "new_values": new_values,
        "versions_moved": {o: [vr[o], vn[o]] for o in sorted(moved)},
        "outside_files": outside_files,
    }
    L = [f"## Reproduction{': ' + a.label if a.label else ''}", "",
         f"Reference `{a.reference.name}`, candidate `{a.candidate.name}`, tolerance {a.tol:g} "
         "(|a-b| <= tol or <= tol * max(|a|,|b|)).", "",
         "| | small corpus | sized tier |", "|---|---|---|",
         f"| files compared | {files_compared['golden']} | {files_compared['golden-sized']} |",
         f"| files byte-identical | {identical['golden']} | {identical['golden-sized']} |",
         f"| cells compared | {small.cells} | {sized.cells} |",
         f"| max abs difference | {small.max_abs:.3g} | {sized.max_abs:.3g} |",
         f"| max rel difference | {small.max_rel:.3g} | {sized.max_rel:.3g} |",
         f"| cells outside {a.tol:g} | {sum(f['cells'] for f in outside_files if f['tier'] == 'small')} "
         f"| {sum(f['cells'] for f in outside_files if f['tier'] == 'sized')} |",
         "", f"Unexplained cells: {rep['unexplained_cells']}. Shape problems: {len(shape)}. "
         f"Reference files missing from the candidate: {len(missing)}. "
         f"Sized values not computed in the regeneration: {len(skipped_now)} "
         f"({sum(1 for x in skipped_now if x['reason'].startswith('kept with'))} kept with the candidates; "
         f"{len(lost)} committed on the same input and not recomputed, which fail).", ""]
    if by_cause:
        L += ["| cause of a cell outside the tolerance | files | cells |", "|---|---|---|"]
        L += [f"| {k} | {v[0]} | {v[1]} |" for k, v in sorted(by_cause.items())]
        L.append("")
    if moved:
        L += ["Tool versions that moved (listed; they explain no difference):", ""] + [f"- {o}: {vr[o]} -> {vn[o]}" for o in sorted(moved)] + [""]
    if not_regen:
        L += ["Not regenerated (reference files the regeneration did not write):", "",
              "| tier | oracle | area | reason | files | cells |", "|---|---|---|---|---|---|"]
        L += [f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {v['files']} | {v['cells']} |"
              for k, v in sorted(not_regen.items())]
        L.append("")
        if unwritten:
            L += ["Not written on this run, with no recorded reason (first 40):", ""]
            L += [f"- `{p}`" for p in unwritten[:40]] + [""]
    if outside_files:
        L += [f"Files with cells outside {a.tol:g} (first 60; all in the report):", ""]
        for f in outside_files[:60]:
            e = f" {f['entry']}" if "entry" in f else ""
            L.append(f"- `{f['file']}`{e}: {f['cells']} cells, {f['cause']}")
        L.append("")
    if shape or missing:
        L += ["Shape problems and missing files (first 30):", ""]
        L += [f"- `{s['file']}`: {s['problem']}" for s in shape[:30]]
        L += [f"- `{m}`: missing" for m in missing[:30]]
        L.append("")
    if skipped_now:
        by: dict[tuple[str, str], int] = {}
        for x in skipped_now:
            k = (x["file"].split("/")[1], x["reason"][:160])
            by[k] = by.get(k, 0) + 1
        L += ["Sized values the regeneration did not compute, by oracle and reason:", "",
              "| oracle | reason | values |", "|---|---|---|"]
        L += [f"| {o} | {r} | {c} |" for (o, r), c in sorted(by.items())]
        L.append("")
    text = "\n".join(L) + "\n"
    print(text)
    if a.summary:
        with a.summary.open("a") as fh:
            fh.write(text)
    if a.report:
        a.report.write_text(json.dumps(rep, indent=1, default=str) + "\n")
    return 1 if (unexplained or shape or missing or unwritten or lost) else 0


if __name__ == "__main__":
    sys.exit(main())
