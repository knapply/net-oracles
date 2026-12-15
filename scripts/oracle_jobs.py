#!/usr/bin/env python3
"""Run the oracle scripts of harness/ in groups, one group per CI job, and
check the reference outputs they write against the committed ones.

    python3 scripts/oracle_jobs.py matrix               # JSON list of the groups (for the workflow matrix)
    python3 scripts/oracle_jobs.py scripts GROUP        # the scripts of one group
    python3 scripts/oracle_jobs.py rpkgs                # R packages the R scripts use
    python3 scripts/oracle_jobs.py needs GROUP          # what the group's job installs
    python3 scripts/oracle_jobs.py guard-sized [--allow-fewer]   # before an update commits packs
    python3 scripts/oracle_jobs.py run GROUP [--all] [--jobs N] [--report FILE] [--written FILE] [--no-skips]
    python3 scripts/oracle_jobs.py compare [--report FILE] [--summary FILE]
    python3 scripts/oracle_jobs.py keep-committed REPORT [--summary FILE]

Groups follow what a script needs installed:
- base-1..base-4: Python scripts that run in the main interpreter
  (NetworkX, NumPy, SciPy and exact arithmetic), split in four by size;
- env-NAME: scripts that declare `# oracle-env: NAME` (their own environment,
  harness/oracles/envs/NAME.txt, or a conda environment for graph-tool);
- system: scripts driving native tools through oracles/system_run.py
  (Octave, Boost, nauty, JVM tools), bootstrapped by harness/tools/oracle_env.sh;
- r: the R scripts;
- sized-ORACLE-TIER (sized-r-TIER for the R tools): the sized tier
  (harness/sizes/), one group per oracle and tier that sizes/limits.yaml
  enables. A group that `hosted_shards` of limits.yaml names runs as N groups
  sized-ORACLE-TIER-KofN, group K taking the tier's fixtures K, K + N, ... in
  name order (run_sized.py --shard K/N; the reason is recorded there). `run` builds the tier's fixtures, regenerates into an empty
  directory every value the committed packs of that oracle hold (pairs that
  timed out before are not retried), compares the new packs with the
  committed ones cell by cell (scripts/reproduce.py) and then puts them in
  harness/golden-sized/. SIZED_MAX_MINUTES (default 300) stops starting new
  work after that time, so a job ends within the hosted runner's limit.

`guard-sized` compares every changed or deleted pack of harness/golden-sized/
with the committed one and fails when it computes fewer values or drops a
value the committed pack has (a group cut short by its time limit, or a tool
that failed), unless --allow-fewer; a pack now computed on a pinned real-network file
that the committed one did not record may lose values only where each is recorded as
skipped with its reason; the update job runs it before committing.
`run` of a sized group keeps, in the packs it writes, the committed values that no
regeneration here can write (carry_over): the networkx values of the subgroups area
(their scripts stay with the candidates) and the sna triad census that a hosted
runner cannot finish in the tier's time limit (SLOW_ON_HOSTED).

`needs GROUP` prints what the group's job installs: `main` (the main
interpreter only), `env NAME` (an isolated environment), `system`, or `r`.
`--written FILE` records the reference outputs the run wrote, one per line
(scripts/reproduce.py counts every other file as not regenerated).

`run` calls harness/run_oracles.py's own runner for each script of the group
(the same hashing and records), so a group run here is what
`python3 run_oracles.py` would do for those scripts. A script whose interpreter, environment
or tool is missing is `skipped`: it writes nothing, so its committed outputs would pass as
unchanged. On a machine that may lack tools that is reported; with `--no-skips` (the hosted
jobs, which install what the group needs) a skipped script fails the group like a failed one,
and so does a unit that refuses an input the manifest does not declare undefined for its tool
(harness/unit.py; the scripts run with NETORACLES_UNDECLARED=fail). `compare` reads
`git status` after a run and classifies every changed reference output
against the committed file: `identical` (byte for byte), `within tolerance`
(every number within the rerun tolerance below; every other cell equal), `differs`, `new` or
`removed`. Entries are compared the way the
manifest says: `compare: sets` and `sorted` ignore row order, `partition`
ignores group labels, and `ge` / `le` mark a heuristic whose value is only a
bound, so a rerun is reported as `bound`: its values need not reproduce, its shape (rows, cells,
numbers, finiteness) must. A differing file on an input that the manifest declares
undefined for this very oracle (`undefined_on`, or `undefined_when` meeting the input's tags in
the oracle's own block) is reported as `documented input`; another oracle's declaration and a
`differs_when` convention difference (which a rerun reproduces) excuse nothing. Only `differs` and `removed`
fail. The rerun tolerance: a deterministic or seeded oracle reproduces its
value, so a rerun is held to 1e-9 (absolute plus relative: |a - b| <= 1e-9 + 1e-9 max(|a|, |b|),
which only rounding passes) and an integer cell (both cells integer literals) to equality, whatever
tolerance the manifest gives a candidate. Only an oracle side marked `sampled: <why>` in the
manifest (one that draws without a seed it controls, so two runs are two samples) keeps twice its
tolerance (the oracle's own, else the entry's): that tolerance bounds each run's distance from the
reference value, so two runs can be twice as far from each other. A deterministic side whose tool
cannot reproduce its last digits from one CPU to another (an optimizer the tool stops on a flat
objective, which a script cannot change) declares `rerun: {abs, rel}` with `rerun_reason`, the
measured cause, and is held to that band. A file harness/golden/ORACLE/FIXTURE/
ENTRY.csv takes the rule of manifest entry ENTRY. A changed VERSION file is a
tool version that moved: the committed outputs then name a version that the locks no
longer install (or the run installed another one), whatever the values did, so it fails
like a difference; a lock change comes with the update that rewrites VERSION. Exit 1 when
anything differs, so a scheduled run that cannot reproduce the committed outputs shows up
as a failure.

`keep-committed REPORT` (the update runs, after every check of the run's own bytes) puts the
committed bytes back in every file that compare's REPORT classified `within tolerance` or
`bound`: the rerun reproduced the committed output by the rule a verify run applies (last
digits within the rerun tolerance; a heuristic's bound of the same shape), so it is no change to
commit. Without this an update run on another CPU or BLAS kernel rewrote hundreds of files of
rounding noise (run 49449714678: 976 files), and taking its fresh input records (.hashes) meant
taking that churn too, so the records were left stale instead. A `documented input` (a value the
manifest declares undefined for that oracle there) is left as written for review: a rerun may move
an arbitrary value, or carry a real change of the script's output (homophily's group shares on
`empty`, run 49651038359). The records are never restored: they state the inputs this run
computed from, which the kept outputs reproduce.

Standard library only, plus PyYAML for the tolerances (without it every
file is compared at 1e-9).
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import math
import os
import tempfile
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARNESS = ROOT / "harness"
ORACLES = HARNESS / "oracles"
ENV_RE = re.compile(r"^#\s*oracle-env:\s*([A-Za-z0-9_.-]+)\s*$", re.M)
R_PKG_RE = re.compile(r"([A-Za-z][\w.]*)::|library\(([\w.]+)\)|requireNamespace\(\"([\w.]+)\"")
BASE_SHARDS = 4
R_SIZED = ("igraph", "sna")           # sized-tier oracles the R scripts serve
TOL = 1e-9
# (oracle, manifest area) whose reference outputs are written by scripts that
# evaluate a candidate implementation's own partitions (communities and
# subgroups quality checks). Those scripts stay with the candidates, so a run
# of this repository never writes these files; they are expected here, and an
# update keeps the committed values (carry_over).
KEPT_WITH_CANDIDATES = {("definition", "communities"), ("definition", "subgroups"),
                        ("networkx", "subgroups")}
# Sized values a hosted runner cannot finish within the tier's time limit
# (measured: the run of 9 December 2026 timed both out at 180 s); the reference
# value was computed with a longer limit and is kept, also by an update.
_SNA_SLOW = ("slow on hosted runners: sna's triad census on a directed network of 3,000 to 4,000 "
             "nodes runs past the mid tier's 180 s; the reference value (longer limit) stays")
SLOW_ON_HOSTED = {
    ("sna", "mid_plc_dir_4000", "triad_census"): _SNA_SLOW,
    ("sna", "mid_sbm_dir_3000", "triad_census"): _SNA_SLOW,
}
_ENTRIES: dict[str, dict] | None = None
_TAGS: dict[str, set[str]] = {}


def entries() -> dict[str, dict]:
    """Manifest entries by key (empty without PyYAML)."""
    global _ENTRIES
    if _ENTRIES is None:
        _ENTRIES = {}
        try:
            import yaml
        except ImportError:
            return _ENTRIES
        for f in sorted((HARNESS / "manifest").glob("*.yaml")):
            for key, e in (yaml.safe_load(f.read_text()) or {}).items():
                if isinstance(e, dict):
                    _ENTRIES[key] = e
    return _ENTRIES


def entry_areas() -> dict[str, str]:
    """Manifest area (file stem) of every entry key."""
    out: dict[str, str] = {}
    try:
        import yaml
    except ImportError:
        return out
    for f in sorted((HARNESS / "manifest").glob("*.yaml")):
        for key, e in (yaml.safe_load(f.read_text()) or {}).items():
            if isinstance(e, dict):
                out[key] = f.stem
    return out


NOT_ATTEMPTED = "not attempted"     # run_sized.py: the pair's script never started (time budget)
NOT_PLANNED = "not planned"         # the current plan no longer includes the pair (mark_unplanned)


def mark_unplanned(old: dict | None, new: dict, dropped=None) -> list[str]:
    """Record, in the regenerated pack `new`, the committed values `old` that the current plan no
    longer asks for (a size_limit or budget now excludes the pair, the manifest dropped the entry
    or its oracle, undefined_on now lists the input): each leaves the pack as skipped with
    "not planned: <why>", which is what guard-sized accepts as gone. A value whose pair is still
    planned and that is missing stays a loss. `dropped(oracle, fixture, entry)` is the reason
    the plan no longer includes the pair, or None (default: reproduce.manifest_drop on the
    sized tier). Nothing is marked on a pack computed on another source file. Returns the
    entries marked."""
    if not old or old.get("source_sha256") != new.get("source_sha256"):
        return []
    if dropped is None:
        import reproduce
        dropped = lambda o, f, k: reproduce.manifest_drop("sized", o, f, k)  # noqa: E731
    marked = []
    for key in old["entries"]:
        if key in new["entries"] or key in new["skipped"]:
            continue
        why = dropped(new["oracle"], new["fixture"], key)
        if why:
            new["skipped"][key] = f"{NOT_PLANNED}: {why}"
            marked.append(key)
    return sorted(marked)


def carry_over(old: dict | None, new: dict, areas: dict[str, str]) -> list[str]:
    """Put back into the regenerated pack `new` the committed values `old` that no
    regeneration can write here, so that an update does not drop a reference value:
    entries of an (oracle, area) kept with the candidates that the scripts declined,
    and the SLOW_ON_HOSTED values the hosted run timed out on. Returns the entries
    carried; they leave `new["skipped"]`. Nothing is carried from a pack computed on
    another source file than the new one (sized.stale): its committed values stay out of
    the new pack, and a value of a kept-with-candidates area is recorded as skipped with
    that reason instead of the script's bare "declined". A carried value is marked in the pack
    (`carried`: entry -> why no run recomputes it), so that a reader can tell a value this run
    computed, under the pack's `version`, from one it only kept."""
    if not old:
        return []
    if old.get("source_sha256") != new.get("source_sha256"):
        for key in old["entries"]:
            why = new["skipped"].get(key)
            if (key not in new["entries"] and why and why.startswith("declined")
                    and (new["oracle"], areas.get(key)) in KEPT_WITH_CANDIDATES):
                new["skipped"][key] = ("not computed on the pinned source file: its script stays with "
                                       "the candidates, and the committed value was computed on a file "
                                       "that is not the pinned one")
        return []
    carried = []
    for key, rec in old["entries"].items():
        if key in new["entries"]:
            continue
        why = new["skipped"].get(key)
        if why is None:
            continue
        kept = (new["oracle"], areas.get(key)) in KEPT_WITH_CANDIDATES and why.startswith("declined")
        # never started: the job's time budget ran out first (run_sized.py), so nothing was run
        # that could have failed; the committed value stays and is not a loss
        kept = kept or why.startswith(NOT_ATTEMPTED)
        slow = ((new["oracle"], new["fixture"], key) in SLOW_ON_HOSTED
                and why.startswith("no result within"))
        if kept or slow:
            new["entries"][key] = rec
            del new["skipped"][key]
            new.setdefault("carried", {})[key] = (
                "kept from the committed pack, not recomputed: "
                + ("its script stays with the candidates" if kept else "slow on hosted runners (longer limit)"))
            carried.append(key)
    return sorted(carried)


def fixture_tags(name: str) -> set[str]:
    if name not in _TAGS:
        tags: set[str] = set()
        for d in ("fixtures", "fixtures-extra"):
            meta = HARNESS / d / name / "meta.json"
            if meta.exists():
                m = json.loads(meta.read_text())
                tags = set(m.get("tags", [])) | {"directed" if m.get("directed") else "undirected"}
                break
        _TAGS[name] = tags
    return _TAGS[name]


def parse_path(path: str) -> tuple[str, str, str] | None:
    """(oracle, fixture, entry) of harness/golden*/ORACLE/FIXTURE/ENTRY.ext."""
    parts = path.split("/")
    if len(parts) == 5 and parts[1] in ("golden", "golden-sized"):
        return parts[2], parts[3], re.sub(r"\.(csv|tsv|json)(\.gz)?$", "", parts[4])
    return None


def rerun_tolerance(e: dict, oracle: str) -> tuple[tuple[float, float], bool]:
    """((abs, rel), sampled) for a rerun of `oracle`'s side of manifest entry `e`. A side marked
    `sampled` keeps twice its tolerance (two samples, each within it of the reference); every
    other side is deterministic or seeded and reproduces: (TOL, TOL), integers exactly. Neither a
    candidate's tolerance nor an exact side's `precision` widens a rerun."""
    oe = ((e or {}).get("oracles") or {}).get(oracle) or {}
    oe = oe if isinstance(oe, dict) else {}
    r = oe.get("rerun")
    if isinstance(r, dict) and not oe.get("sampled"):
        # a deterministic side whose tool stops an optimizer on a flat objective: the band it
        # declares (with rerun_reason, the measured cause), not doubled; integers still exact
        return (max(float(r.get("abs", 0)), TOL), max(float(r.get("rel", 0)), TOL)), False
    if not oe.get("sampled"):
        return (TOL, TOL), False
    t = oe.get("tolerance") or e.get("tolerance") or {}
    return (max(2 * float(t.get("abs", 0)), TOL), max(2 * float(t.get("rel", 0)), TOL)), True


def sampled(path: str) -> bool:
    """True when the file's oracle side is marked `sampled` in the manifest."""
    where = parse_path(path)
    return bool(where) and rerun_tolerance(entries().get(where[2]) or {}, where[0])[1]


def entry_rules(path: str) -> tuple[tuple[float, float], str, set[str], set[str]]:
    """Rerun tolerance (abs, rel) (rerun_tolerance), compare mode, the oracle's differs_when
    tags, and the fixtures on which any oracle of the entry declares the
    value undefined (no unique answer, so any rerun may differ)."""
    where = parse_path(path)
    if not where:
        return (TOL, TOL), "", set(), set()
    oracle, _, key = where
    e = entries().get(key) or {}
    oe = (e.get("oracles") or {}).get(oracle) or {}
    oe = oe if isinstance(oe, dict) else {}
    tol = rerun_tolerance(e, oracle)[0]
    mode = str(oe.get("compare") or e.get("compare") or "")
    undefined = {f for o in (e.get("oracles") or {}).values() if isinstance(o, dict)
                 for f in (o.get("undefined_on") or [])}
    return tol, mode, set(oe.get("differs_when") or []), undefined


def documented_input(path: str) -> str:
    """Why a changed reference output is excused as a documented input, or "": only the manifest's
    own declaration for this oracle on this fixture and measure counts (`undefined_on`, or
    `undefined_when` meeting the fixture's tags, in the oracle's own block): the judge does not
    value-check that row, so no reference is lost. Another oracle's `undefined_on` does not excuse
    this oracle's file (the judge reads this file for a row of its own), and a `differs_when`
    convention difference is deterministic, so a rerun reproduces it."""
    where = parse_path(path)
    if not where:
        return ""
    oracle, fixture, key = where
    oe = ((entries().get(key) or {}).get("oracles") or {}).get(oracle)
    if not isinstance(oe, dict):
        return ""
    if fixture in (oe.get("undefined_on") or []):
        return "undefined_on"
    if fixture_tags(fixture) & set(oe.get("undefined_when") or []):
        return "undefined_when"
    return ""


def bound_shape_ok(old: bytes, new: bytes, path: str) -> bool:
    """A `ge` / `le` file need not reproduce its values, but it keeps its shape: the same header,
    the same number of rows and cells, a number where there was a number, and finite where it was
    finite."""
    a, b = _rows(old, path), _rows(new, path)
    if a is None or b is None or len(a) != len(b) or a[:1] != b[:1]:
        return False
    for ra, rb in zip(a[1:], b[1:]):
        if len(ra) != len(rb):
            return False
        for x, y in zip(ra, rb):
            ux, uy = x.split(), y.split()
            if len(ux) != len(uy):
                return False
            for u, v in zip(ux, uy):
                fu, fv = _num(u), _num(v)
                if (fu is None) != (fv is None) or (fu is None and u != v):
                    return False
                if fu is not None and math.isfinite(fu) != math.isfinite(fv):
                    return False
    return True


def _num(c: str) -> float | None:
    try:
        return float(c)
    except ValueError:
        return None


def groups() -> dict[str, list[Path]]:
    g: dict[str, list[Path]] = {}
    base = []
    for s in sorted(ORACLES.glob("*_oracle.py")):
        text = s.read_text()
        m = ENV_RE.search("\n".join(text.splitlines()[:10]))
        if m:
            g.setdefault("env-" + m.group(1), []).append(s)
        elif "system_run" in text:
            g.setdefault("system", []).append(s)
        else:
            base.append(s)
    # Round-robin by size (a rough proxy for time) so the shards take about as long.
    base.sort(key=lambda s: -s.stat().st_size)
    for i in range(BASE_SHARDS):
        g[f"base-{i + 1}"] = sorted(base[i::BASE_SHARDS])
    g["r"] = sorted(ORACLES.glob("*.R"))
    shards = hosted_shards()
    for oracle, tiers in sized_oracles().items():
        for tier in tiers:
            base = f"{'r' if oracle in R_SIZED else oracle}-{tier}"
            n = shards.get(base, 1)
            for name in ([f"sized-{base}"] if n == 1 else [f"sized-{base}-{k}of{n}" for k in range(1, n + 1)]):
                g.setdefault(name, [])
    return dict(sorted(g.items()))


SIZED_GROUP_RE = re.compile(r"^sized-(.+)-(mid|large)(?:-(\d+)of(\d+))?$")


def sized_group(group: str) -> tuple[str, str, tuple[int, int] | None]:
    """(oracle, tier, (K, N) or None) of a sized group name: sized-ORACLE-TIER or, for a group
    split in hosted jobs, sized-ORACLE-TIER-KofN."""
    m = SIZED_GROUP_RE.match(group)
    if not m:
        raise ValueError(f"not a sized group: {group!r}")
    shard = (int(m.group(3)), int(m.group(4))) if m.group(3) else None
    if shard and not 1 <= shard[0] <= shard[1]:
        raise ValueError(f"shard {shard[0]} of {shard[1]}: {group!r}")
    return m.group(1), m.group(2), shard


def hosted_shards() -> dict[str, int]:
    """{ORACLE-TIER: N} of `hosted_shards` in harness/sizes/limits.yaml (read without PyYAML,
    like sized_oracles): the sized groups that run as N hosted jobs, one share of the tier's
    fixtures each."""
    f = HARNESS / "sizes" / "limits.yaml"
    if not f.exists():
        return {}
    out, inside = {}, False
    for line in f.read_text().splitlines():
        if re.match(r"^hosted_shards:\s*$", line):
            inside = True
            continue
        if inside and re.match(r"^\S", line):
            break
        m = re.match(r"^  ([A-Za-z0-9_.-]+-(?:mid|large)):\s*(\d+)\s*(?:#.*)?$", line)
        if inside and m:
            out[m.group(1)] = int(m.group(2))
    return out


def sized_oracles() -> dict[str, list[str]]:
    """{oracle: [tier]} of harness/sizes/limits.yaml (read without PyYAML:
    the plan job has only the standard library)."""
    f = HARNESS / "sizes" / "limits.yaml"
    if not f.exists():
        return {}
    out, inside, name = {}, False, None
    for line in f.read_text().splitlines():
        if re.match(r"^oracles:\s*$", line):
            inside = True
            continue
        if inside and re.match(r"^\S", line):
            break
        m = re.match(r"^  ([A-Za-z0-9_.-]+):\s*$", line)
        if inside and m:
            name = m.group(1)
            continue
        m = re.match(r"^    tiers:\s*\[(.*)\]", line)
        if inside and name and m:
            out[name] = [t.strip() for t in m.group(1).split(",") if t.strip()]
    return out


def script_oracle(script: Path) -> str:
    """The oracle a Python script writes (as harness/sizes/sized.py names it)."""
    head = "\n".join(script.read_text().splitlines()[:10])
    m = re.search(r"^#\s*oracle-entries:\s*([A-Za-z0-9_.-]+)\s*$", head, re.M)
    if m:
        return m.group(1)
    stem = script.stem.removesuffix("_oracle")
    return "networkx" if stem.endswith("_networkx") else stem


def needs(group: str) -> str:
    """What a group's job installs: main, env NAME, system or r."""
    if group == "r" or group.startswith("sized-r-"):
        return "r"
    if group == "system":
        return "system"
    if group.startswith("env-"):
        return "env " + group[4:]
    if group.startswith("sized-"):
        oracle = sized_group(group)[0]
        envs = set()
        for s in ORACLES.glob("*_oracle.py"):
            if not s.name.endswith("_definition_oracle.py") and script_oracle(s) == oracle:
                m = ENV_RE.search("\n".join(s.read_text().splitlines()[:10]))
                envs.add(m.group(1) if m else "")
        envs.discard("")
        return f"env {sorted(envs)[0]}" if envs else "main"
    return "main"


STAGE_FILE = HARNESS / "sizes" / "STAGE"


def sized_hold(path: Path | None = None) -> dict[str, str] | None:
    """The explicit hold on the sized tiers: harness/sizes/STAGE with `non_blocking_until: <stage>`
    and `reason: <why>`. While the file exists, the sized groups still run and print every
    difference, and only their differences stop failing the run. None when the file is absent
    (sized differences block) or does not name a stage."""
    path = path or STAGE_FILE
    if not path.exists():
        return None
    kv = {}
    for line in path.read_text().splitlines():
        if line.strip() and not line.lstrip().startswith("#") and ":" in line:
            k, v = line.split(":", 1)
            kv[k.strip()] = v.strip()
    return kv if kv.get("non_blocking_until") else None


def sized_verdict(group: str, status: int, differs: int, report: Path | None,
                  hold: dict[str, str] | None, out=None) -> int:
    """Exit status of a sized group. Without a hold, any failure blocks. With one, only the
    differences of the comparison are held back (counted and listed); a failed regeneration
    (`status`) or a comparison that did not run (`differs` not 0 or 1) still blocks."""
    out = out or sys.stdout
    if not (hold and differs == 1):
        return 1 if status or differs else 0
    failing = []
    if report and report.exists():
        failing = json.loads(report.read_text()).get("failing", [])
    lines = [f"sized: {len(failing)} differ, non-blocking until stage {hold['non_blocking_until']}"
             f" ({group}; {hold.get('reason', 'no reason given')})"]
    lines += [f"  - {f['file']} {f['entry']}: {f['what']}" for f in failing]
    text = "\n".join(lines) + "\n"
    out.write(text)
    summ = os.environ.get("GITHUB_STEP_SUMMARY")
    if summ:
        with open(summ, "a") as fh:
            fh.write("\n" + text)
    return 1 if status else 0


def run_sized(group: str, jobs: int, report: Path | None, written: Path | None) -> int:
    """Regenerate one oracle's (or the R tools') packs of one tier into an
    empty directory, compare them with the committed packs, then put them in
    harness/golden-sized/."""
    import os
    import shutil
    oracle, tier, shard = sized_group(group)
    oracles = list(R_SIZED) if oracle == "r" else [oracle]
    out_root = HARNESS / "golden-sized-new"
    out = out_root / "golden-sized"
    shutil.rmtree(out_root, ignore_errors=True)
    out.mkdir(parents=True)
    # A hosted runner has 4 CPUs and 16 GB: the large tier runs two scripts at
    # a time under 7 GB each (four at 10 GB lost a runner to memory).
    if tier == "large":
        jobs = min(jobs, 2)
    env = dict(os.environ, NETORACLES_GOLDEN_SIZED_DIR=str(out),
               SIZES_MEM_GB=os.environ.get("SIZES_MEM_GB", "7" if tier == "large" else "10"))
    cmd = [sys.executable, "sizes/run_sized.py", "--tier", tier, "--jobs", str(jobs),
           "--max-minutes", os.environ.get("SIZED_MAX_MINUTES", "300"), "--known", "golden-sized"]
    for o in oracles:
        cmd += ["--oracle", o]
    if shard:
        cmd += ["--shard", f"{shard[0]}/{shard[1]}"]
    print("$ " + " ".join(cmd), flush=True)
    status = subprocess.run(cmd, cwd=HARNESS, env=env).returncode
    if status:
        print(f"{group}: run_sized.py exit {status}", file=sys.stderr)
    cmp = [sys.executable, str(ROOT / "scripts" / "reproduce.py"), "--reference", str(HARNESS),
           "--candidate", str(out_root), "--tier", "sized", "--present-only", "--label", group]
    if report:
        cmp += ["--report", str(report)]
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        cmp += ["--summary", os.environ["GITHUB_STEP_SUMMARY"]]
    hold = sized_hold()
    if hold and not report:
        report = Path(tempfile.mkstemp(suffix=".json")[1])
        cmp += ["--report", str(report)]
    differs = subprocess.run(cmp, cwd=ROOT).returncode
    paths = []
    areas = entry_areas()
    for p in sorted(out.glob("*/*.json.gz")):
        dest = HARNESS / "golden-sized" / p.parent.name / p.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        new = json.loads(gzip.decompress(p.read_bytes()))
        old = json.loads(gzip.decompress(dest.read_bytes())) if dest.exists() else None
        carried = carry_over(old, new, areas)
        unplanned = mark_unplanned(old, new)
        if carried or unplanned:
            blob = json.dumps(new, separators=(",", ":"), allow_nan=True).encode()
            with open(p, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0,
                                                     compresslevel=9) as gz:
                gz.write(blob)
        if carried:
            print(f"{dest.relative_to(ROOT).as_posix()}: {len(carried)} committed value(s) kept "
                  f"(no regeneration writes them here, or their script never started): {', '.join(carried)}")
        if unplanned:
            print(f"{dest.relative_to(ROOT).as_posix()}: {len(unplanned)} committed value(s) no longer "
                  f"planned (recorded as skipped, not planned): {', '.join(unplanned)}")
        shutil.copyfile(p, dest)
        paths.append(dest.relative_to(ROOT).as_posix())
    if written:
        written.write_text("".join(x + "\n" for x in paths))
    print(f"{group}: {len(paths)} packs written")
    shutil.rmtree(out_root, ignore_errors=True)
    return sized_verdict(group, status, differs, report, hold)


def cmd_guard_sized(allow: bool) -> int:
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no", "--", "harness/golden-sized"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    bad = []
    for line in out.splitlines():
        path = line[3:].split(" -> ")[-1].strip('"')
        if not path.endswith(".json.gz"):
            continue
        old = subprocess.run(["git", "show", f"HEAD:{path}"], cwd=ROOT, capture_output=True)
        if old.returncode:
            continue
        before_pack = json.loads(gzip.decompress(old.stdout))
        before = before_pack["entries"]
        p = ROOT / path
        after_pack = json.loads(gzip.decompress(p.read_bytes())) if p.exists() else {}
        after = after_pack.get("entries", {})
        # a value gone because the current plan no longer includes its pair (mark_unplanned)
        # is recorded as such; every other missing value is a loss
        skipped_after = after_pack.get("skipped", {}) if after_pack else {}
        planned_out = sorted(k for k in set(before) - set(after)
                             if str(skipped_after.get(k, "")).startswith(NOT_PLANNED + ":"))
        for k in planned_out:
            print(f"::notice::{path}: {k} is no longer planned ({skipped_after[k]})")
        lost = sorted(set(before) - set(after) - set(planned_out))
        if (after_pack.get("source_sha256") and before_pack.get("source_sha256") != after_pack["source_sha256"]
                and all(k in after_pack["skipped"] for k in lost)):
            continue    # computed on another file than the committed values (sized.stale); each loss has its reason
        if lost or len(after) + len(planned_out) < len(before):
            bad.append(f"{path}: {len(before)} values committed, {len(after)} now; dropped {', '.join(lost[:8])}"
                       + (" ..." if len(lost) > 8 else ""))
    for b in bad:
        print(("::warning::" if allow else "::error::") + b)
    print(f"guard-sized: {len(bad)} pack(s) with fewer computed values" + (" (allowed)" if allow and bad else ""))
    return 1 if bad and not allow else 0


def r_packages() -> list[str]:
    pkgs: set[str] = set()
    for s in ORACLES.glob("*.R"):
        pkgs |= {a or b or c for a, b, c in R_PKG_RE.findall(s.read_text())}
    return sorted(pkgs - {"utils", "base", "stats", "methods", "graphics", "grDevices", "tools", "parallel"})


def run_status(counts: dict[str, int], no_skips: bool) -> int:
    """Exit status of a group from its scripts' outcomes: a failed script fails it, and so does a
    script that did not run when every script must (`--no-skips`)."""
    return 1 if counts.get("FAILED") or (no_skips and counts.get("skipped")) else 0


def cmd_run(group: str, force: bool, jobs: int, report: Path | None, written: Path | None = None,
            no_skips: bool = False) -> int:
    sys.path.insert(0, str(HARNESS))
    import run_oracles  # noqa: E402  (the harness's own runner)

    if group.startswith("sized-") and group in groups():
        return run_sized(group, jobs, report, written)
    scripts = groups().get(group)
    if scripts is None:
        print(f"unknown group {group!r}; groups: {', '.join(groups())}", file=sys.stderr)
        return 2
    only = [w.strip() for w in os.environ.get("NETORACLES_ONLY_SCRIPTS", "").split(",") if w.strip()]
    if only:
        # an update split in parts (a group longer than a hosted runner keeps a job): the named
        # scripts of the group only, by file name or stem
        unknown = [w for w in only if not any(w in (s.name, s.stem) for s in scripts)]
        if unknown:
            print(f"not scripts of group {group}: {', '.join(unknown)}", file=sys.stderr)
            return 2
        scripts = [s for s in scripts if s.name in only or s.stem in only]
    scripts = sorted(scripts, key=lambda s: -s.stat().st_size)
    if no_skips:
        os.environ["NETORACLES_UNDECLARED"] = "fail"     # read by harness/unit.py in every script
    import time
    started = time.time() - 1
    results = []
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        futs = [pool.submit(run_oracles.run, s, force) for s in scripts]
        for f in as_completed(futs):
            name, status, out = f.result()
            # the whole output in the report (the artifact): the log shows its tail only, and an
            # input a script reported as an error early in its run was lost from both
            results.append({"script": name, "status": status, "output": out})
            if status != "unchanged":
                print(f"== {name}: {status}", flush=True)
                if out:
                    # a script that ran prints what it declined or could not compute
                    print("   " + out[-2000:].replace("\n", "\n   "), flush=True)
    counts: dict[str, int] = {}
    for r in results:
        k = r["status"].split()[0]
        counts[k] = counts.get(k, 0) + 1
    print(f"{group}: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    if report:
        report.write_text(json.dumps({"group": group, "counts": counts,
                                      "results": sorted(results, key=lambda r: r["script"])}, indent=1))
    if written:
        # every reference output the scripts wrote, changed or not
        paths = [p.relative_to(ROOT).as_posix() for p in (HARNESS / "golden").rglob("*")
                 if p.is_file() and p.stat().st_mtime >= started and "/.hashes/" not in p.as_posix()]
        written.write_text("".join(x + "\n" for x in sorted(paths)))
    if no_skips and counts.get("skipped"):
        names = sorted(r["script"] for r in results if r["status"].startswith("skipped"))
        print(f"{group}: {len(names)} script(s) did not run (--no-skips): {', '.join(names)}", file=sys.stderr)
    return run_status(counts, no_skips)


def _rows(data: bytes, name: str) -> list[list[str]] | None:
    if name.endswith(".gz"):
        try:
            data = gzip.decompress(data)
        except OSError:
            return None
        name = name[:-3]
    text = data.decode("utf-8", "replace")
    if name.endswith(".json"):
        try:
            return [[json.dumps(json.loads(text), sort_keys=True)]]
        except ValueError:
            return None
    delim = "\t" if name.endswith(".tsv") else ","
    return list(csv.reader(io.StringIO(text), delimiter=delim))


INT_RE = re.compile(r"[+-]?\d+")


def _close(a: str, b: str, tol: tuple[float, float], exact_int: bool = False) -> bool:
    if a == b:
        return True
    # A cell may hold a vector as space-separated numbers (a matrix row).
    if " " in a.strip() or " " in b.strip():
        xa, xb = a.split(), b.split()
        return len(xa) == len(xb) and all(_close(x, y, tol, exact_int) for x, y in zip(xa, xb))
    if exact_int and INT_RE.fullmatch(a.strip()) and INT_RE.fullmatch(b.strip()):
        return int(a) == int(b)  # a count reproduces exactly (a relative 1e-9 would pass 1 in 1e9)
    try:
        x, y = float(a), float(b)
    except ValueError:
        return False
    if math.isnan(x) and math.isnan(y):
        return True
    if x == y:
        return True
    if math.isinf(x) or math.isinf(y):  # an infinity matches only itself
        return False
    return abs(x - y) <= tol[0] + tol[1] * max(abs(x), abs(y))


def _same(a: list[list[str]], b: list[list[str]], tol: tuple[float, float], exact_int: bool = False) -> bool:
    return len(a) == len(b) and all(
        len(ra) == len(rb) and all(_close(x, y, tol, exact_int) for x, y in zip(ra, rb)) for ra, rb in zip(a, b))


def _num_key(row: list[str]) -> tuple:
    out = []
    for c in row:
        try:
            out.append((0, float(c), ""))
        except ValueError:
            out.append((1, 0.0, c))
    return tuple(out)


def _canonical_partition(rows: list[list[str]]) -> list[list[str]]:
    seen: dict[str, str] = {}
    return [[seen.setdefault(c, str(len(seen))) for c in r] for r in rows]


def classify(path: str) -> str:
    p = ROOT / path
    old = subprocess.run(["git", "show", f"HEAD:{path}"], cwd=ROOT, capture_output=True)
    if old.returncode:
        return "new"
    if not p.exists():
        return "removed"
    new = p.read_bytes()
    if new == old.stdout:
        return "identical"
    tol, mode, differs_when, undefined = entry_rules(path)
    if mode in ("ge", "le"):
        return "bound" if bound_shape_ok(old.stdout, new, path) else "differs"
    a, b = _rows(old.stdout, path), _rows(new, path)
    if a is not None and b is not None and a[:1] == b[:1]:
        head, a, b = a[:1], a[1:], b[1:]
        if mode in ("sets", "sorted"):
            a, b = sorted(a, key=_num_key), sorted(b, key=_num_key)
        elif mode == "partition":
            a, b = _canonical_partition(a), _canonical_partition(b)
        if _same(a, b, tol, exact_int=not sampled(path)):
            return "within tolerance"
    return "documented input" if documented_input(path) else "differs"


def changed_outputs() -> list[str]:
    # golden-sized/ is compared cell by cell by the sized groups themselves (run_sized).
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--",
                          "harness/golden"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    paths = []
    for line in out.splitlines():
        path = line[3:].split(" -> ")[-1].strip('"')
        if "/.hashes/" not in path:
            paths.append(path)
    return sorted(paths)


KEEP_COMMITTED = ("within tolerance", "bound")   # what a verify run accepts as reproduced


def keep_committed(paths: list[str]) -> None:
    """Puts the committed bytes back in these reference outputs (compare --keep-committed)."""
    for i in range(0, len(paths), 200):
        subprocess.run(["git", "checkout", "HEAD", "--", *paths[i:i + 200]], cwd=ROOT, check=True,
                       capture_output=True)


def cmd_keep_committed(report: Path, summary: Path | None) -> int:
    """Restores the files compare's report classified within tolerance; the rest stay as written."""
    files = json.loads(report.read_text())["files"]
    kept = [f["path"] for f in files if f["outcome"] in KEEP_COMMITTED]
    keep_committed(kept)
    text = (f"Kept the committed bytes of {len(kept)} file(s) that this run reproduced "
            "(within the rerun tolerance, or a bound of the same shape): rerun noise is not committed.\n")
    print(text)
    if summary:
        with summary.open("a") as f:
            f.write(text)
    return 0


def cmd_compare(report: Path | None, summary: Path | None) -> int:
    rows = [(p, classify(p)) for p in changed_outputs()]
    versions = [p for p, _ in rows if p.endswith("/VERSION")]
    data = [(p, c) for p, c in rows if not p.endswith("/VERSION")]
    counts: dict[str, int] = {}
    for _, c in data:
        counts[c] = counts.get(c, 0) + 1
    bad = [(p, c) for p, c in data if c in ("differs", "removed")]
    notes = [(p, c) for p, c in data if c in ("bound", "documented input")]
    lines = ["| Outcome | Files |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(counts.items())] or ["| no change | 0 |"]
    if versions:
        lines += ["", f"Tool versions that moved ({len(versions)}; the committed outputs name another version "
                  "than this run installed):", ""]
        for v in versions:
            old = subprocess.run(["git", "show", f"HEAD:{v}"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
            new = (ROOT / v).read_text().strip() if (ROOT / v).exists() else ""
            lines.append(f"- `{v}`: {old or '(none)'} -> {new or '(none)'}")
    if notes:
        lines += ["", f"Changed but allowed by the manifest ({len(notes)}, first 20):", ""]
        lines += [f"- `{p}` ({c})" for p, c in notes[:20]]
    if bad:
        lines += ["", f"Outputs that differ ({len(bad)}, first 50):", ""]
        lines += [f"- `{p}` ({c})" for p, c in bad[:50]]
    text = "\n".join(lines) + "\n"
    print(text)
    if summary:
        with summary.open("a") as f:
            f.write(text)
    if report:
        report.write_text(json.dumps({"counts": counts, "versions": versions,
                                      "files": [{"path": p, "outcome": c} for p, c in rows]}, indent=1))
    return 1 if bad or versions else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    cmd, rest = argv[0], argv[1:]

    def opt(name: str) -> str | None:
        return rest[rest.index(name) + 1] if name in rest else None

    if cmd == "matrix":
        print(json.dumps(list(groups())))
        return 0
    if cmd == "scripts":
        for s in groups().get(rest[0], []):
            print(s.name)
        return 0
    if cmd == "rpkgs":
        print(" ".join(r_packages()))
        return 0
    if cmd == "guard-sized":
        return cmd_guard_sized("--allow-fewer" in rest)
    if cmd == "needs":
        print(needs(rest[0]))
        return 0
    if cmd == "run":
        rep, wr = opt("--report"), opt("--written")
        return cmd_run(rest[0], "--all" in rest, int(opt("--jobs") or 4), Path(rep) if rep else None,
                       Path(wr) if wr else None, "--no-skips" in rest)
    if cmd == "compare":
        rep, summ = opt("--report"), opt("--summary")
        return cmd_compare(Path(rep) if rep else None, Path(summ) if summ else None)
    if cmd == "keep-committed":
        summ = opt("--summary")
        return cmd_keep_committed(Path(rest[0]), Path(summ) if summ else None)
    print(f"unknown command {cmd!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
