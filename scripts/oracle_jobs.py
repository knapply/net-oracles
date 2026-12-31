#!/usr/bin/env python3
"""Run the oracle scripts of harness/ in groups, one group per CI job, and
check the reference outputs they write against the committed ones.

    python3 scripts/oracle_jobs.py matrix               # JSON list of the hosted jobs (the workflow matrix)
    python3 scripts/oracle_jobs.py scripts GROUP        # the scripts of one group or hosted job
    python3 scripts/oracle_jobs.py fixtures JOB         # the fixtures a hosted job runs on (empty: all)
    python3 scripts/oracle_jobs.py protocol-tools [--shared|--alone]  # the R tools of the protocol step, slowest first
    python3 scripts/oracle_jobs.py jobs [--check]       # every hosted job and its share; --check: the partition
    python3 scripts/oracle_jobs.py times [--source TEXT] [--fill OLD.json] [--entries-only] REPORT...  # the timing table
    python3 scripts/oracle_jobs.py rpkgs                # R packages the R scripts use
    python3 scripts/oracle_jobs.py needs GROUP          # what the group's job installs
    python3 scripts/oracle_jobs.py guard-sized [--allow-fewer]   # before an update commits packs
    python3 scripts/oracle_jobs.py run GROUP|JOB [--all] [--jobs N] [--report FILE] [--written FILE] [--no-skips]
    python3 scripts/oracle_jobs.py compare [--report FILE] [--summary FILE]
    python3 scripts/oracle_jobs.py keep-committed REPORT [--summary FILE]
    python3 scripts/oracle_jobs.py protocol-check TOOL EMITDIR [--written FILE]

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
regeneration here can write (carry_over): the areas whose scripts stay with the candidates
(KEPT_WITH_CANDIDATES) and the sna triad census that a hosted
runner cannot finish in the tier's time limit (SLOW_ON_HOSTED).

Hosted jobs (`matrix`, the `oracles` workflow's matrix) cut the small corpus finer than the
groups, so that no job holds the run for hours; the groups stay what the fuzz and platforms
workflows run. Every job is a list of (script, fixtures) items, and together the jobs run every
script of the small corpus on every fixture exactly once (`jobs --check`, and the test of it):
- env-NAME and system: the group, whole;
- base-KofN: the scripts of base-1..base-4 packed by measured time (scripts/oracle_times.json,
  longest first onto the least loaded job). A script that took longer than SPLIT_SECONDS runs as
  one process per fixture (NETORACLES_FIXTURES_DIR pointing at a directory holding that fixture
  alone, the way `time_scripts` of the workflow times them), and those pieces are packed like
  whole scripts;
- r-KofN: every R script, on the fixtures of share K: the fixtures are packed by the R scripts'
  measured time on each (their `timing` lines), so that the job's adapter protocol step serves
  the R tools on the same fixtures the job's scripts just wrote.
Every script, whole or run on a share of the fixtures, writes its input record (golden/.hashes)
with the oracles it declares (ORACLE of a unit, the run_oracle calls of an R script) rather than
every VERSION that moved while it ran, so the same inputs write the same record whatever ran beside
it, and the jobs that share a script write the same record. In an update
run, whether a script reruns is decided once before its pieces start. `times` rebuilds the
timing table from the report-*.json files of a run's artifacts.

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
manifest says: `compare: sets`, `edges`, `cycles` and `sorted` ignore row order, `partition`
ignores group labels. `ge` / `le` mark a heuristic whose value is only a bound for the candidate;
the oracle's own rerun still reproduces it like any other value (a deterministic or seeded
heuristic returns the same bound), so a `ge` / `le` file is held to the rerun tolerance below.
Only a side marked `sampled` (it draws without a seed the script controls) is reported as `bound`:
its values need not reproduce, its shape (rows, cells, numbers, finiteness) must. On an entry that declares `uniqueness` (HITS), a differing file on a
fixture where the classifier finds the value not unique (runner/hits_spectrum.py: the leading
singular value is repeated, so every vector of its subspace is an answer and the one a tool returns
follows its start and the machine's rounding) is reported as `subspace` when the rerun's vector lies
in the leading singular subspace with the oracle's sign and scale within its tolerance (its block's
`convention` over the entry's params), and as `differs` otherwise: such a file need not reproduce,
but it must be an answer. Hubs and authorities of one oracle must also be one answer, the hubs a
multiple of A times the authorities, or the rewritten file `differs` (not where the oracle's block says
`pair: separate`: the tool has no call that returns both; `pair: opposite_signs` allows the one
mismatch it names). Where the committed file was no answer by
these rules and the rerun's is one, the outcome is `subspace, committed not valid`: it passes and
keep-committed leaves the new file. A differing file on an input that the manifest declares
undefined for this very oracle (`undefined_on`, or `undefined_when` meeting the input's tags in
the oracle's own block) is reported as `documented input`; another oracle's declaration and a
`differs_when` convention difference (which a rerun reproduces) excuse nothing. Only `differs` and `removed`
fail. The rerun tolerance: a deterministic or seeded oracle reproduces its
value, so a rerun is held to 1e-9 (absolute plus relative: |a - b| <= 1e-9 + 1e-9 max(|a|, |b|),
which only rounding passes; but the absolute part is never more than the entry allows the side, or the rounding of the largest
number in the file, since 1e-9 is everything beside a value of 2e-10) and an integer cell (both cells integer literals) to equality, whatever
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

`keep-committed REPORT` (the update runs, after every check of the run's own bytes; the files of a
definition that works in fractions, whole numbers or plain float operations stay as written, for they have no rerun noise) puts the
committed bytes back in every file that compare's REPORT classified `within tolerance` (the smaller of 1e-9 and what the
entry holds the side to; a value that moved further, by less than 1e-9 of itself, is `moved within 1e-9`, and the new one is committed), `bound` or
`subspace` (a value that is not unique, rewritten as another valid vector): the rerun reproduced the committed output by the rule a verify run applies (last
digits within the rerun tolerance; a heuristic's bound of the same shape), so it is no change to
commit. Without this an update run on another CPU or BLAS kernel rewrote hundreds of files of
rounding noise (run 49449714678: 976 files), and taking its fresh input records (.hashes) meant
taking that churn too, so the records were left stale instead. A `documented input` (a value the
manifest declares undefined for that oracle there) is left as written for review: a rerun may move
an arbitrary value, or carry a real change of the script's output (homophily's group shares on
`empty`, run 49651038359). The records are never restored: they state the inputs this run
computed from, which the kept outputs reproduce. A tool whose VERSION moved in the run keeps the
bytes it wrote, reproduced or not: the commit then records the new version with that version's
outputs, never the new VERSION over another version's values.

`protocol-check TOOL EMITDIR --written FILE` (the R jobs' adapter protocol step) holds every file
the protocol wrote for TOOL to the reference output in the tree: byte for byte where this job's
scripts wrote that file (it is in FILE, the run's --written list), else by the rule of `compare`,
since the tree then holds bytes committed from another run. An update run without `all` reruns
only the scripts whose inputs changed, and a byte compare against bytes committed on another CPU
failed on last digits (blockmodeling's structural_equivalence_euclidean_weighted on
real_weights_und, runs 49880307858 and 49966174823). Exit 1 on a written file not byte for byte,
any other beyond the rerun tolerance, or a file the tree lacks.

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
# Hosted jobs (jobs()): how many for the main interpreter's scripts and for the R scripts, and the
# measured time above which a script runs as one process per fixture. Chosen from the timing table
# so that a job takes well under an hour on a hosted runner (4 CPUs, 4 scripts at a time).
BASE_JOBS = 6
R_JOBS = 8
SPLIT_SECONDS = 900
UNTIMED_SECONDS = 300               # a script the timing table does not know yet
PIECE_SECONDS = 5                   # a process of its own: start-up, imports, manifest
SHARED_PEAK_MB = 3000                # a protocol tool this far under half a hosted runner's memory runs two at a time
R_FIXTURE_SECONDS = 30              # an R script's cells under a second, on one fixture
TIMES = ROOT / "scripts" / "oracle_times.json"
R_TIMING_RE = re.compile(r"^timing (\S+) (\S+) on (\S+): ([0-9.]+) s", re.M)
R_SIZED = ("igraph", "sna")           # sized-tier oracles the R scripts serve
TOL = 1e-9
# (oracle, manifest area) whose reference outputs are written by scripts that
# evaluate a candidate implementation's own partitions (communities and
# subgroups quality checks). Those scripts stay with the candidates, so a run
# of this repository never writes these files; they are expected here, and an
# update keeps the committed values (carry_over). NetworkX's subgroups values
# (cores, cliques, the modularity of a fixed partition, the mean modularity of
# its own Louvain partitions) depend on no candidate: oracles/subgroups_networkx_oracle.py
# writes them, byte for byte the files that were kept here before. Likewise the definition's
# Walktrap, Voronoi, map equation of a fixed partition, exact maximum modularity, fluid group
# count and partition comparison (oracles/partitions_exact.py, through
# communities_definition_oracle.py), and the label propagation fixed-point value 1 (the property
# the runner checks on a candidate's own labels); only the rows that evaluate a candidate's own
# Infomap, Leiden and spinglass partitions stay with the candidates.
KEPT_WITH_CANDIDATES = {("definition", "communities"), ("definition", "subgroups")}
# Sized values a hosted runner cannot finish within the tier's time limit
# (measured: the run of 9 December 2026 timed both out at 180 s); the reference
# value was computed with a longer limit and is kept, also by an update. On a faster CPU they
# finish, so run_sized.py gives them a longer limit (SLOW_FACTOR) and a value is kept only when
# that runs out too; golden_audit.py sized then fails until the value is computed or listed.
_SNA_SLOW = ("slow on hosted runners: sna's triad census on a directed network of 3,000 to 4,000 "
             "nodes runs past the mid tier's 180 s; the reference value (longer limit) stays")
_SNA_LOAD_SLOW = ("slow on hosted runners: sna's weighted loadcent on 2,500 to 3,000 nodes ran past the "
                  "mid tier's 180 s on mid_plc_und_real_3000 on two runners (run 51539633606), which also "
                  "keeps it off the two networks with more nodes times edges; the committed value stays")
SLOW_ON_HOSTED = {
    ("sna", "mid_plc_dir_4000", "triad_census"): _SNA_SLOW,
    ("sna", "mid_sbm_dir_3000", "triad_census"): _SNA_SLOW,
    ("sna", "mid_plc_und_real_3000", "cx_load_weighted_definition"): _SNA_LOAD_SLOW,
    ("sna", "mid_gnm_dir_real_2500", "cx_load_weighted_definition"): _SNA_LOAD_SLOW,
    ("sna", "mid_gnm_und_int_2500", "cx_load_weighted_definition"): _SNA_LOAD_SLOW,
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
    if (old.get("source_sha256") != new.get("source_sha256")
            or old.get("graph_sha256", new.get("graph_sha256")) != new.get("graph_sha256")):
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


def own_tolerance(path: str, old: bytes, new: bytes) -> tuple[float, float] | None:
    """(abs, rel) within which the committed bytes stand for what a rerun wrote: the smaller of TOL and what the side is
    held to, its `precision` where it states one, else its tolerance, the absolute part times the size of the values
    where they go with the weights (runner/scaled.py; the smaller size of the two). None for a side whose tool cannot
    reproduce its digits (`sampled`, `rerun`): there the band of rerun_tolerance stands alone, and for a file of no entry."""
    where = parse_path(path)
    e = entries().get(where[2]) if where else None
    if not e:
        return None
    oracle, fixture, _key = where
    oe = (e.get("oracles") or {}).get(oracle)
    oe = oe if isinstance(oe, dict) else {}
    if oe.get("sampled") or oe.get("rerun"):
        return None
    precise = oe.get("precision")
    t = precise if isinstance(precise, dict) else oe.get("tolerance") or e.get("tolerance") or {}
    abs_, rel = float(t.get("abs", 0)), float(t.get("rel", 0))
    if e.get("scaled"):
        if str(ROOT) not in sys.path:
            sys.path.insert(0, str(ROOT))
        from runner import scaled

        def number(c):
            try:
                return float(c)
            except ValueError:
                return math.nan

        def weights():
            for d in ("fixtures", "fixtures-extra"):
                f = HARNESS / d / fixture / "edges.csv"
                if f.exists():
                    return [float(x["weight"]) for x in csv.DictReader(f.read_text().splitlines()) if x.get("weight")]
            return []
        sizes = [scaled.size(e, [number(x) for row in (_rows(b, path) or [])[1:] for c in row for x in c.split()], weights) for b in (old, new)]
        abs_ *= min(sizes)
    return min(abs_, TOL), min(rel, TOL)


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
    """A `ge` / `le` file of a `sampled` side need not reproduce its values, but it keeps its shape: the same header,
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


def small_fixtures() -> list[str]:
    """The fixtures of the small corpus (harness/fixtures, the directory every script loops over)."""
    return sorted(p.name for p in (HARNESS / "fixtures").iterdir() if (p / "meta.json").exists())


def timing_table() -> dict:
    """scripts/oracle_times.json: {"scripts": {script: seconds}, "fixtures": {script or "r":
    {fixture: seconds}}, "source": ...}; empty when absent."""
    try:
        return json.loads(TIMES.read_text())
    except (OSError, ValueError):
        return {}


def _pack(items: list[tuple], costs: list[float], n: int) -> list[list[tuple]]:
    """Longest first onto the least loaded of n bins (ties: the lower bin, then the item's name),
    so the packing is the same on every machine."""
    order = sorted(range(len(items)), key=lambda i: (-costs[i], str(items[i])))
    bins: list[list[tuple]] = [[] for _ in range(n)]
    load = [0.0] * n
    for i in order:
        k = min(range(n), key=lambda b: (load[b], b))
        bins[k].append(items[i])
        load[k] += costs[i]
    return bins


JOB_ESTIMATE: dict[str, float] = {}    # seconds of each hosted job's scripts, from the timing table
Item = tuple  # (script Path, fixtures tuple or None: every fixture, entries tuple or None: every entry)
_UNIT_ENTRIES: dict[Path, tuple[str, ...] | None] = {}
AREA_RE = re.compile(r"^AREA\s*=\s*(.+?)\s*(?:#.*)?$", re.M)


def unit_entries(script: Path) -> tuple[str, ...] | None:
    """The manifest entries a Python unit computes (those of its AREA that list its ORACLE, in file
    order), which NETORACLES_MANIFEST_ONLY can select one by one (harness/common.py); None for a
    script that is not a unit or without PyYAML."""
    if script not in _UNIT_ENTRIES:
        _UNIT_ENTRIES[script] = None
        text = script.read_text()
        oracle, area = UNIT_ORACLE_RE.search(text), AREA_RE.search(text)
        try:
            import ast
            import yaml
            areas = ast.literal_eval(area.group(1)) if area else None
        except (ImportError, ValueError, SyntaxError):
            return None
        if oracle and "unit.main(" in text:
            names = [areas] if isinstance(areas, str) else list(areas or [])
            files = [HARNESS / "manifest" / f"{a}.yaml" for a in names] if names else sorted(
                p for p in (HARNESS / "manifest").glob("*.yaml") if p.stem != "presets")
            keys = []
            for f in files:
                for key, e in (yaml.safe_load(f.read_text()) or {}).items():
                    if isinstance(e, dict) and oracle.group(1) in (e.get("oracles") or {}):
                        keys.append(key)
            _UNIT_ENTRIES[script] = tuple(keys) or None
    return _UNIT_ENTRIES[script]


def jobs() -> dict[str, list[Item]]:
    """The hosted jobs of the `oracles` workflow, each a list of (script, fixtures, entries) items
    (None: every fixture, every entry), in the order the matrix starts them (the longest first).
    Sized groups keep their names and have no items (run_sized). See the module's doc."""
    g = groups()
    table = timing_table()
    secs = table.get("scripts", {})
    per_fx = table.get("fixtures", {})
    per_entry = table.get("entries", {})
    fixtures = small_fixtures()
    out: dict[str, list[Item]] = {}
    est: dict[str, float] = {}

    # main interpreter: whole scripts; a slow one one process per fixture, and on a fixture where it
    # is still slow one process per manifest entry
    items, costs = [], []
    for s in sorted(x for name, scripts in g.items() if name.startswith("base-") for x in scripts):
        t = float(secs.get(s.name, UNTIMED_SECONDS))
        if t <= SPLIT_SECONDS:
            items.append((s, None, None))
            costs.append(t)
            continue
        known = per_fx.get(s.name, {})
        for f in fixtures:
            c = float(known.get(f, t / len(fixtures)))
            keys = unit_entries(s) if c > SPLIT_SECONDS else None
            if not keys:
                items.append((s, (f,), None))
                costs.append(c + PIECE_SECONDS)
                continue
            each = per_entry.get(s.name, {}).get(f, {})
            for k in keys:
                items.append((s, (f,), (k,)))
                costs.append(float(each.get(k, c / len(keys))) + PIECE_SECONDS)
    cost_of = dict(zip(items, costs))
    for k, b in enumerate(_pack(items, costs, BASE_JOBS), 1):
        name = f"base-{k}of{BASE_JOBS}"
        out[name] = sorted(b, key=lambda it: (-cost_of[it], it[0].name, it[1] or (), it[2] or ()))
        est[name] = sum(cost_of[it] for it in b)

    # R: every script on a share of the fixtures
    r_fx = per_fx.get("r", {})
    shares = _pack([(f,) for f in fixtures], [float(r_fx.get(f, 0)) + R_FIXTURE_SECONDS for f in fixtures],
                   R_JOBS)
    for k, share in enumerate(shares, 1):
        fx = tuple(sorted(f for (f,) in share))
        name = f"r-{k}of{R_JOBS}"
        out[name] = [(s, fx, None) for s in g.get("r", [])]
        est[name] = sum(float(r_fx.get(f, 0)) + R_FIXTURE_SECONDS for f in fx)

    for name, scripts in g.items():
        if name.startswith("env-") or name == "system":
            out[name] = [(s, None, None) for s in scripts]
            est[name] = sum(float(secs.get(s.name, UNTIMED_SECONDS)) for s in scripts)
    small = sorted(out, key=lambda j: (-est[j], j))
    JOB_ESTIMATE.update(est)
    sized = [name for name in g if name.startswith("sized-")]
    return {**{j: out[j] for j in small}, **{name: [] for name in sized}}


def job_fixtures(job: str) -> tuple[str, ...] | None:
    """The fixtures every item of a job runs on (None: every fixture, or items that differ)."""
    items = jobs().get(job) or []
    shares = {fx for _s, fx, _e in items}
    return shares.pop() if len(shares) == 1 else None


def _cells(items, fixtures: list[str]):
    """(script, fixture, entries or None) of every item."""
    for s, fx, keys in items:
        for f in (fx if fx is not None else fixtures):
            yield s, f, keys


def check_jobs(job_map: dict[str, list[Item]] | None = None, group_map: dict[str, list[Path]] | None = None,
               fixtures: list[str] | None = None) -> list[str]:
    """Problems of the hosted jobs as a cover of the small corpus: every script of every small group
    runs on every fixture exactly once (no script left out, none run twice on a fixture, no script
    that is in no group), a script run one process per manifest entry on a fixture runs there every
    entry it computes once, and a job holds items of one install kind only. Empty when it holds."""
    job_map = jobs() if job_map is None else job_map
    group_map = groups() if group_map is None else group_map
    fixtures = small_fixtures() if fixtures is None else fixtures
    every = set(fixtures)
    want = {s: name for name, scripts in group_map.items() if not name.startswith("sized-") for s in scripts}
    seen: dict[Path, dict[str, list[tuple[str, tuple | None]]]] = {}
    problems = []
    for job, items in job_map.items():
        if job.startswith("sized-"):
            if items:
                problems.append(f"{job}: a sized job runs no small-corpus script")
            continue
        kinds = {needs(want.get(s, "?")) for s, _fx, _e in items}
        if len(kinds) > 1:
            problems.append(f"{job}: scripts of different installs ({', '.join(sorted(kinds))})")
        if needs(job) not in kinds and items:
            problems.append(f"{job}: installs {needs(job)}, its scripts need {', '.join(sorted(kinds))}")
        for s, fx, keys in items:
            if s not in want:
                problems.append(f"{job}: {s.name} is in no group of the small corpus")
                continue
            unknown = set(fx or ()) - every
            if unknown:
                problems.append(f"{job}: {s.name} on fixtures that do not exist: {', '.join(sorted(unknown))}")
        for s, f, keys in _cells(items, fixtures):
            if s in want:
                seen.setdefault(s, {}).setdefault(f, []).append((job, keys))
    for s in sorted(want):
        got = seen.get(s, {})
        missing = sorted(every - set(got))
        if missing:
            problems.append(f"{s.name}: on no job for {len(missing)} fixture(s): {', '.join(missing[:6])}")
        for f in sorted(got):
            runs = got[f]
            if any(keys is None for _j, keys in runs):
                if len(runs) > 1:
                    problems.append(f"{s.name}: twice on {f} ({', '.join(sorted({j for j, _k in runs}))})")
                continue
            keys = [k for _j, ks in runs for k in ks]
            whole = unit_entries(s) or ()
            twice = sorted({k for k in keys if keys.count(k) > 1})
            left = [k for k in whole if k not in keys]
            other = sorted(set(keys) - set(whole))
            if twice:
                problems.append(f"{s.name}: entry {twice[0]} twice on {f}")
            if left:
                problems.append(f"{s.name}: on {f}, {len(left)} entr{'y' if len(left) == 1 else 'ies'} "
                                f"on no job: {', '.join(left[:4])}")
            if other:
                problems.append(f"{s.name}: on {f}, entries it does not compute: {', '.join(other[:4])}")
    return problems


def uncovered(asked: list[str]) -> list[str]:
    """The small-corpus jobs whose items the names `asked` (hosted jobs or groups) do not run:
    empty for a full run."""
    g, j, fixtures = groups(), jobs(), small_fixtures()
    cells = set()
    for name in asked:
        if name in j:
            cells |= set(_cells(j[name], fixtures))
        elif name in g and not name.startswith("sized-"):
            cells |= {(s, f, None) for s in g[name] for f in fixtures}

    def ran(s, f, keys):
        return (s, f, keys) in cells or (s, f, None) in cells

    return [name for name, items in j.items() if not name.startswith("sized-")
            and not all(ran(*c) for c in _cells(items, fixtures))]


def times_from_reports(reports: list[Path]) -> dict:
    """The timing table from the report-*.json files of a run: each script's seconds summed over the
    jobs that ran it ("ran (Ns)"); the seconds of a script run one process per fixture on each
    fixture, and of one run one process per entry on each entry (summed for the fixture too); and
    the R scripts' measured cells per fixture (the `timing` lines of r_lib/pair.R)."""
    scripts: dict[str, float] = {}
    per_fx: dict[str, dict[str, float]] = {}
    per_entry: dict[str, dict[str, dict[str, float]]] = {}
    peaks: dict[str, int] = {}
    for rep in reports:
        data = json.loads(Path(rep).read_text())
        if "tool" in data and "peaks" in data:
            # an emit report of the adapter protocol step: the highest peak of each tool's cells
            peaks[data["tool"]] = max([peaks.get(data["tool"], 0)] + [int(p["peak_mb"]) for p in data["peaks"]])
            continue
        for r in data.get("results", []):
            m = re.match(r"(?:ran|FAILED) \((\d+)s\)", r.get("status", ""))
            if not m:
                continue
            t = float(m.group(1))
            scripts[r["script"]] = scripts.get(r["script"], 0.0) + t
            fx, keys = r.get("fixtures"), r.get("entries")
            if fx and len(fx) == 1 and not r["script"].endswith(".R"):
                d = per_fx.setdefault(r["script"], {})
                d[fx[0]] = d.get(fx[0], 0.0) + t
                if keys and len(keys) == 1:
                    e = per_entry.setdefault(r["script"], {}).setdefault(fx[0], {})
                    e[keys[0]] = e.get(keys[0], 0.0) + t
            if r["script"].endswith(".R"):
                for _tool, _entry, f, sec in R_TIMING_RE.findall(r.get("output", "")):
                    d = per_fx.setdefault("r", {})
                    d[f] = d.get(f, 0.0) + float(sec)
    rnd = lambda d: {k: round(v) for k, v in sorted(d.items())}  # noqa: E731
    return {"scripts": rnd(scripts), "fixtures": {k: rnd(v) for k, v in sorted(per_fx.items())},
            "entries": {s: {f: rnd(e) for f, e in sorted(d.items())} for s, d in sorted(per_entry.items())},
            "protocol_peak_mb": dict(sorted(peaks.items()))}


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
    m = re.search(r"^#\s*oracle-entries:\s*([A-Za-z0-9_.-]+)(?:\s+in((?:\s+[A-Za-z0-9_.-]+)+))?\s*$", head, re.M)
    if m:
        return m.group(1)
    stem = script.stem.removesuffix("_oracle")
    return "networkx" if stem.endswith("_networkx") else stem


def needs(group: str) -> str:
    """What a group's or hosted job's job installs: main, env NAME, system or r."""
    if group == "r" or group.startswith("r-") or group.startswith("sized-r-"):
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
    if written:         # scripts/provenance.py record keeps it with the job
        cmd += ["--again", str(written.resolve().with_name(f"again-{group}.json"))]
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


def no_value(record) -> bool:
    """Whether a pack's record holds NA (null) and nothing else: an answer the script marked as absent (an iteration
    that ran out of steps, before the scripts wrote nothing there), so no value is lost with it."""
    cells = record.get("full") if isinstance(record, dict) else None
    return bool(cells) and all(x is None for x in cells)


NO_ONE_ANSWER = "no one answer: "


def no_answer(entry: str, why: str) -> bool:
    """Whether a pack's reason is a script's test that the measure has no one answer on the network: only an entry
    that declares `uniqueness` can have it (run_sized.decline). A value committed before was one of several, not lost."""
    return str(why).startswith(NO_ONE_ANSWER) and bool((entries().get(entry) or {}).get("uniqueness"))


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
        undecided = sorted(k for k in set(before) - set(after) if no_answer(k, skipped_after.get(k, "")))
        for k in undecided:
            print(f"::notice::{path}: {k} has no one answer there ({skipped_after[k]})")
        planned_out += undecided
        # NA alone was committed, and the new pack says why there is no value
        never = sorted(k for k in set(before) - set(after) - set(planned_out) if no_value(before[k]) and skipped_after.get(k))
        for k in never:
            print(f"::notice::{path}: {k} held no value (NA), and has none now ({skipped_after[k]})")
        planned_out += never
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


R_RUN_RE = re.compile(r"^\s*run_oracle\(\"([A-Za-z0-9_.-]+)\"", re.M)
UNIT_ORACLE_RE = re.compile(r"^ORACLE\s*=\s*[\"']([A-Za-z0-9_.-]+)[\"']", re.M)


def declared_oracles(script: Path) -> list[str] | None:
    """The oracles a script writes by its own text (harness/run_oracles.py declared_oracles)."""
    sys.path.insert(0, str(HARNESS))
    import run_oracles
    return run_oracles.declared_oracles(script)


def _share_dir(root: Path, fixtures: tuple[str, ...]) -> Path:
    """A directory holding (as links) only these fixtures of harness/fixtures."""
    import hashlib
    d = root / ("fx-" + hashlib.sha256(",".join(fixtures).encode()).hexdigest()[:16])
    if not d.exists():
        d.mkdir(parents=True)
        for f in fixtures:
            (d / f).symlink_to(HARNESS / "fixtures" / f, target_is_directory=True)
    return d


def _label(name: str, fixtures: tuple[str, ...] | None, keys: tuple[str, ...] | None = None) -> str:
    out = name
    if fixtures is not None:
        out += f" on {fixtures[0]}" if len(fixtures) == 1 else f" on {len(fixtures)} fixtures"
    if keys is not None:
        out += f", {keys[0]}" if len(keys) == 1 else f", {len(keys)} entries"
    return out


def cmd_run(group: str, force: bool, jobs_n: int, report: Path | None, written: Path | None = None,
            no_skips: bool = False) -> int:
    sys.path.insert(0, str(HARNESS))
    import run_oracles  # noqa: E402  (the harness's own runner)

    if group.startswith("sized-") and group in groups():
        return run_sized(group, jobs_n, report, written)
    hosted = jobs()
    if group in hosted:
        items = list(hosted[group])
    elif group in groups():
        items = [(s, None, None) for s in groups()[group]]
    else:
        print(f"unknown group or job {group!r}; groups: {', '.join(groups())}; jobs: {', '.join(hosted)}",
              file=sys.stderr)
        return 2
    only = [w.strip() for w in os.environ.get("NETORACLES_ONLY_SCRIPTS", "").split(",") if w.strip()]
    if only:
        # an update split in parts (a group longer than a hosted runner keeps a job): the named
        # scripts of the group only, by file name or stem
        unknown = [w for w in only if not any(w in (s.name, s.stem) for s, _fx, _e in items)]
        if unknown:
            print(f"not scripts of {group}: {', '.join(unknown)}", file=sys.stderr)
            return 2
        items = [it for it in items if it[0].name in only or it[0].stem in only]
    if no_skips:
        os.environ["NETORACLES_UNDECLARED"] = "fail"     # read by harness/unit.py in every script
    import shutil
    import time
    results = []
    # Whether a script reruns is decided once, before any of its pieces runs: a piece that ended
    # writes the script's input record, and a piece started after it would read itself as up to date.
    todo = []
    decided: dict[Path, bool] = {}
    for s, fx, keys in items:
        if s not in decided:
            cmd, _why = run_oracles.interpreter(s)
            decided[s] = force or cmd is None or not run_oracles.up_to_date(s, run_oracles.input_hash(s, cmd))
            if not decided[s]:
                results.append({"script": s.name, "fixtures": None, "entries": None, "status": "unchanged",
                                "output": ""})
        if decided[s]:
            todo.append((s, fx, keys))
    # the longest first (the order of the job's items; a group's scripts by size)
    if group not in hosted:
        todo.sort(key=lambda it: -it[0].stat().st_size)
    tmp = Path(tempfile.mkdtemp(prefix="oracle-shares-", dir=os.environ.get("RUNNER_TEMP") or None))
    # every share's directory made here, before the pool: items of one share run at once
    shares = {fx: _share_dir(tmp, fx) for _s, fx, _e in todo if fx is not None}
    started = time.time() - 1

    def one(item):
        s, fx, keys = item
        if fx is None and keys is None:
            return item, run_oracles.run(s, True)
        env = {}
        if fx is not None:
            env["NETORACLES_FIXTURES_DIR"] = str(shares[fx])
        if keys is not None:
            env["NETORACLES_MANIFEST_ONLY"] = ",".join(keys)     # harness/common.py: these entries only
        return item, run_oracles.run(s, True, env=env, record_oracles=declared_oracles(s))

    try:
        with ThreadPoolExecutor(max_workers=max(1, jobs_n)) as pool:
            futs = [pool.submit(one, it) for it in todo]
            for f in as_completed(futs):
                (s, fx, keys), (name, status, out) = f.result()
                # the whole output in the report (the artifact): the log shows its tail only, and an
                # input a script reported as an error early in its run was lost from both
                results.append({"script": name, "fixtures": list(fx) if fx is not None else None,
                                "entries": list(keys) if keys is not None else None,
                                "status": status, "output": out})
                if status != "unchanged":
                    print(f"== {_label(name, fx, keys)}: {status}", flush=True)
                    if out:
                        # a script that ran prints what it declined or could not compute
                        print("   " + out[-2000:].replace("\n", "\n   "), flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    counts: dict[str, int] = {}
    for r in results:
        k = r["status"].split()[0]
        counts[k] = counts.get(k, 0) + 1
    print(f"{group}: " + ", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    if report:
        report.write_text(json.dumps({"group": group, "counts": counts,
                                      "results": sorted(results, key=lambda r: (r["script"], r["fixtures"] or [],
                                                                                r["entries"] or []))},
                                     indent=1))
    if written:
        # every reference output the scripts wrote, changed or not
        paths = [p.relative_to(ROOT).as_posix() for p in (HARNESS / "golden").rglob("*")
                 if p.is_file() and p.stat().st_mtime >= started and "/.hashes/" not in p.as_posix()]
        written.write_text("".join(x + "\n" for x in sorted(paths)))
    if no_skips and counts.get("skipped"):
        names = sorted({r["script"] for r in results if r["status"].startswith("skipped")})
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
# the committed file of a value that is not unique was no answer (off the subspace, or hubs and
# authorities of two solutions) and the rerun's is one: it passes, and is written, not put back
MENDED = "subspace, committed not valid"
# a rerun reproduced the value to 1e-9 of its size, and yet further from the committed one than the entry holds the side to:
# 0.5000000002 for 0.5 under a tolerance of 1e-12. It passes, and the new value is committed, not put back. A small number that moved
# by more than that (9e-10 for 2e-10, 0 for 9.9e-13 under a tolerance of 1e-14) `differs`, however close the two are.
MOVED = "moved within 1e-9"
ROUNDING = 16 * 2.0 ** -52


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


def _largest(*sides) -> float:
    """The largest finite |number| of the rows of the sides."""
    top = 0.0
    for c in (c for rows in sides for r in rows for cell in r for c in cell.split()):
        try:
            x = abs(float(c))
        except ValueError:
            continue
        top = max(top, x if math.isfinite(x) else 0.0)
    return top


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
    def read(side: str, name: str) -> bytes | None:
        if side == "new":
            return (ROOT / name).read_bytes() if (ROOT / name).exists() else None
        old = subprocess.run(["git", "show", f"HEAD:{name}"], cwd=ROOT, capture_output=True)
        return None if old.returncode else old.stdout
    old, new = read("old", path), read("new", path)
    if old is None:
        return "new"
    if new is None:
        return "removed"
    return compare_bytes(old, new, path, read)


def compare_bytes(old: bytes, new: bytes, path: str, read=None) -> str:
    """The outcome of `new` against `old` for the reference output `path`, by the rerun rule.
    `read(side, path)`: the bytes of another output on the side `old` or `new` (None without one), for
    the other vector of a HITS pair."""
    if new == old:
        return "identical"
    tol, mode, differs_when, undefined = entry_rules(path)
    if mode in ("ge", "le") and sampled(path):
        # an unseeded heuristic's bound: another run is another feasible value, so only its shape holds
        return "bound" if bound_shape_ok(old, new, path) else "differs"
    a, b = _rows(old, path), _rows(new, path)
    if a is not None and b is not None and a[:1] == b[:1]:
        head, a, b = a[:1], a[1:], b[1:]
        if mode in ("sets", "edges", "cycles", "sorted"):
            a, b = sorted(a, key=_num_key), sorted(b, key=_num_key)
        elif mode == "partition":
            a, b = _canonical_partition(a), _canonical_partition(b)
        if _same(a, b, tol, exact_int=not sampled(path)):
            own = own_tolerance(path, old, new)
            if own is None or _same(a, b, own, exact_int=True):
                return "within tolerance"
            # 1e-9 is everything beside 2e-10: the absolute part is what the entry allows, or what rounding leaves of the largest number
            if _same(a, b, (min(TOL, max(own[0], ROUNDING * _largest(a, b))), TOL), exact_int=True):
                return MOVED
    if subspace_rule(path) is not None:
        before = subspace_holds(old, path, read and (lambda p: read("old", p)))
        if subspace_holds(new, path, read and (lambda p: read("new", p))):
            return "subspace" if before else MENDED
        if before or entries()[parse_path(path)[2]]["uniqueness"] != "eigenvector":
            return "differs"                 # a tool's own vector off the space, declared, may be another in each run
    return "documented input" if documented_input(path) else "differs"


def subspace_rule(path: str):
    """(entry, oracle block, fixture directory) when `path` is a reference output of an entry that
    declares `uniqueness` on a fixture where the classifier finds the value not unique
    (runner/not_unique.py), else None: there a rerun need not reproduce the value, but the value must
    be one of the valid answers (subspace_holds)."""
    where = parse_path(path)
    if not where:
        return None
    oracle, fixture, key = where
    e = entries().get(key) or {}
    if e.get("uniqueness") in (None, "eigenpairs"):      # the references write NA for a vector that is not unique
        return None
    d = next((HARNESS / sub / fixture for sub in ("fixtures", "fixtures-extra")
              if (HARNESS / sub / fixture / "meta.json").exists()), None)
    if d is None:
        return None
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from runner import not_unique
    oe = (e.get("oracles") or {}).get(oracle) or {}
    params = dict(e.get("params") or {}, **(oe.get("convention") or {}))
    if not_unique.find({"uniqueness": e["uniqueness"], "params": params}, d) is None:
        return None
    return e, oe, d, params


def subspace_holds(new: bytes, path: str, read=None) -> bool:
    """Whether the rewritten output `new` is one of the valid answers by the oracle's convention (its
    block's `convention` over the entry's params), within the oracle's tolerance (runner/not_unique.py).
    `read(path)` gives the bytes of the oracle's other HITS vector from the same run: hubs and
    authorities that are each valid must also be one answer (runner/hits_spectrum.py pair_check),
    unless the oracle's block says `pair: separate` or declares the mismatch (`pair: opposite_signs`:
    a rerun may meet the tool's defect or not, as the rounding falls). An invalid other vector is its own file's fault."""
    from runner import hits_spectrum, not_unique
    e, oe, d, params = subspace_rule(path)
    spec = {"uniqueness": e["uniqueness"], "params": params}

    def valid(data, name, block, entry, spec):
        rows = _rows(data, name) if data is not None else None
        if not rows or len(rows) < 2:
            return None
        try:
            vals = [float(r[0]) for r in rows[1:]]
        except (ValueError, IndexError):
            return None
        t = block.get("tolerance") or entry.get("tolerance") or {}
        rel, abs_ = float(t.get("rel", 0)), float(t.get("abs", 0))
        return (vals, rel, abs_) if not_unique.check(spec, not_unique.find(spec, d), vals, rel, abs_)[0] else None
    mine = valid(new, path, oe, e, spec)
    if mine is None:
        return False
    oracle, _fixture, key = parse_path(path)
    other = not_unique.partner(entries(), key) if read is not None else None
    e2 = entries().get(other) or {}
    oe2 = (e2.get("oracles") or {}).get(oracle)
    if oe2 is None or not not_unique.joint(oe, oe2):
        return True
    path2 = path.rpartition("/")[0] + "/" + other + path.rpartition("/")[2][len(key):]
    spec2 = {"uniqueness": e2["uniqueness"], "params": dict(e2["params"], **(oe2.get("convention") or {}))}
    second = valid(read(path2), path2, oe2, e2, spec2)
    if second is None:
        return True
    hubs, authorities = (mine, second) if params["which"] == "hubs" else (second, mine)
    ok, why = hits_spectrum.pair_check(not_unique.find(spec, d), hubs[0], authorities[0], max(mine[1], second[1]),
                                       max(mine[2], second[2]))
    return ok or not_unique.known_apart(oe, why)


def changed_outputs(records: bool = False) -> list[str]:
    """Changed reference outputs of harness/golden; with `records`, the changed input records
    (golden/.hashes) instead."""
    # golden-sized/ is compared cell by cell by the sized groups themselves (run_sized).
    out = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all", "--",
                          "harness/golden"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    paths = []
    for line in out.splitlines():
        path = line[3:].split(" -> ")[-1].strip('"')
        if ("/.hashes/" in path) == records:
            paths.append(path)
    return sorted(paths)


# what a verify run accepts as reproduced: a value that is not unique (subspace) is reproduced when
# the rerun's vector is as valid as the committed one, so its committed bytes are kept as well
KEEP_COMMITTED = ("within tolerance", "bound", "subspace")


def keep_committed(paths: list[str]) -> None:
    """Puts the committed bytes back in these reference outputs (compare --keep-committed)."""
    for i in range(0, len(paths), 200):
        subprocess.run(["git", "checkout", "HEAD", "--", *paths[i:i + 200]], cwd=ROOT, check=True,
                       capture_output=True)


NUMERICAL = {"numpy", "scipy", "mpmath", "networkx", "sympy", "gmpy2"}
# The functions of Python's math that are whole-number work or rounded as IEEE 754 asks. The others (log, exp, sin, a power with
# any other exponent than a written whole number) are the C library's, which picks a routine by the processor, and the last digit
# with it. The square of a float goes through its pow too and is let pass: said here, not proven.
ROUNDED = {"sqrt", "isqrt", "gcd", "lcm", "comb", "perm", "factorial", "floor", "ceil", "trunc", "inf", "nan", "isnan", "isinf",
           "isfinite", "isclose", "fsum", "fabs", "copysign", "prod", "ulp", "nextafter", "ldexp", "frexp"}


def imported(script: Path, seen: set[Path] | None = None) -> set[str]:
    """The modules a script imports, in a function too, and those of the helpers of this repository that it imports; with
    them `math.log` and the like for what is not in ROUNDED, and `**` for a power whose exponent is no written whole number."""
    import ast
    seen = set() if seen is None else seen
    if script in seen:
        return set()
    seen.add(script)
    out: set[str] = set()
    for node in ast.walk(ast.parse(script.read_text())):
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or "", *(f"{node.module}.{a.name}" for a in node.names)]
        else:
            if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in ("math", "cmath") \
                    and node.attr not in ROUNDED:
                out.add(f"math.{node.attr}")
            if isinstance(node, (ast.BinOp, ast.AugAssign)) and isinstance(node.op, ast.Pow):
                by = node.right if isinstance(node, ast.BinOp) else node.value
                if not (isinstance(by, ast.Constant) and isinstance(by.value, int)):
                    out.add("**")
            continue
        out |= {f"math.{a.name}" for a in node.names if a.name not in ROUNDED} if getattr(node, "module", "") == "math" else set()
        for name in names:
            ours = [p for d in (script.parent, HARNESS / "oracles", HARNESS, ROOT) if (p := d / (name.replace(".", "/") + ".py")).exists()]
            out |= imported(ours[0], seen) if ours else {name.split(".")[0]}
    return out


def machine_free(script: Path) -> bool:
    """Whether a script works in fractions, whole numbers, or floats by the four operations and the square root alone: its
    last digit then depends neither on a BLAS nor on the processor."""
    return not any(m in NUMERICAL or m == "**" or m.startswith("math.") for m in imported(script))


def plain_definitions() -> set[str]:
    """The entries whose definition gives the same bytes on every machine (machine_free). Their files have no rerun noise."""
    by: dict[bool, set[str]] = {True: set(), False: set()}
    for s in sorted((HARNESS / "oracles").glob("*definition_oracle.py")):
        if re.search(r"^AREAS? = None", s.read_text(), re.M):
            continue        # it picks entries out of every area: which ones, its text does not say
        by[machine_free(s)] |= set(unit_entries(s) or ())
    return by[True] - by[False]


def cmd_keep_committed(report: Path, summary: Path | None) -> int:
    """Restores the files compare's report classified within tolerance; the rest stay as written."""
    rep = json.loads(report.read_text())
    files = rep["files"]
    # A tool whose VERSION moved in this run: its outputs are the bytes the new version wrote, so
    # the commit never pairs a new VERSION with values another version wrote (run 50221748417:
    # boost and JGraphT's JDK moved, and three JGraphT bounds of the new version were put back).
    moved = {v.split("/")[2] for v in rep.get("versions", []) if v.count("/") == 3}
    reproduced = [f["path"] for f in files if f["outcome"] in KEEP_COMMITTED]
    # A definition in fractions, whole numbers or plain float operations writes the same bytes on every machine: where they differ from the
    # committed ones, the script was made more exact since, and its bytes are the better ones.
    plain = plain_definitions() if any(p.split("/")[2] == "definition" for p in reproduced) else set()
    exact = [p for p in reproduced if p.split("/")[2] == "definition" and Path(p).stem in plain]
    kept = [p for p in reproduced if p.split("/")[2] not in moved and p not in exact]
    new_version = [p for p in reproduced if p.split("/")[2] in moved and p not in exact]
    keep_committed(kept)
    text = (f"Kept the committed bytes of {len(kept)} file(s) that this run reproduced "
            "(within the rerun tolerance, or a bound of the same shape): rerun noise is not committed.\n")
    if new_version:
        text += (f"Left as written: {len(new_version)} reproduced file(s) of tools whose version moved "
                 f"({', '.join(sorted(moved))}), so their outputs are the new version's:\n"
                 + "".join(f"- `{p}`\n" for p in new_version[:50]))
    if exact:
        text += (f"Left as written: {len(exact)} file(s) of definitions that work in fractions, whole numbers or plain float operations. Their "
                 "bytes are the same on every machine, so the committed ones were an older script's:\n" + "".join(f"- `{p}`\n" for p in exact[:50]))
    came = [f["path"] for f in files if f["outcome"] == MOVED]
    if came:
        text += (f"Moved: {len(came)} file(s) differ by less than 1e-9 of the value and by more than their entry's own tolerance, so the new "
                 "values are committed:\n" + "".join(f"- `{p}`\n" for p in came))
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
    notes = [(p, c) for p, c in data if c in ("bound", "documented input", "subspace", MENDED, MOVED)]
    lines = ["| Outcome | Files |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(counts.items())]
    # every changed file is counted: a run that wrote only a tool's VERSION and its input record
    # (run 50087498694, pathpy's probe) changed the tree, and "no change" read as nothing to commit
    records = changed_outputs(records=True)
    if versions:
        lines.append(f"| tool version (VERSION) | {len(versions)} |")
    if records:
        lines.append(f"| input record (.hashes) | {len(records)} |")
    if not (data or versions or records):
        lines.append("| no change | 0 |")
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
        report.write_text(json.dumps({"counts": counts, "versions": versions, "records": records,
                                      "files": [{"path": p, "outcome": c} for p, c in rows]}, indent=1))
    return 1 if bad or versions else 0


PROTOCOL_PASS = ("identical", "within tolerance", "bound", "documented input", "subspace", MENDED, MOVED)   # what compare passes


def protocol_check(tool: str, emit: Path, written: set[str]) -> list[tuple[str, str]]:
    """Every file the adapter protocol wrote for `tool` (under emit/tool) against the reference output
    in the tree: byte for byte where this job's scripts wrote it (`written`: the run's --written list),
    else by the rerun rule of `compare`, since the tree then holds bytes committed from another run,
    often on another CPU, whose last digits a rerun here need not reproduce. (path, outcome) per file;
    `missing` when the tree has no such file, `bytes differ` for a written file not byte for byte."""
    out = []
    base = emit / tool

    def read(side: str, name: str) -> bytes | None:
        p = ROOT / name if side == "old" else emit / Path(name).relative_to("harness/golden")
        return p.read_bytes() if p.is_file() else None
    for f in sorted(x for x in base.rglob("*") if x.is_file()):
        rel = f"harness/golden/{tool}/{f.relative_to(base).as_posix()}"
        g = ROOT / rel
        if not g.is_file():
            out.append((rel, "missing"))
        elif rel in written:
            out.append((rel, "identical" if f.read_bytes() == g.read_bytes() else "bytes differ"))
        else:
            out.append((rel, compare_bytes(g.read_bytes(), f.read_bytes(), rel, read)))
    return out


def cmd_protocol_check(tool: str, emit: Path, written_list: Path | None) -> int:
    written = set(written_list.read_text().split()) if written_list and written_list.is_file() else set()
    rows = protocol_check(tool, emit, written)
    bad = [(p, c) for p, c in rows if c not in PROTOCOL_PASS]
    reran = sum(1 for p, _ in rows if p in written)
    for p, c in rows:
        if c not in ("identical",):
            print(f"{p}: {c}" + ("" if p in written else " (not rerun here: held to the rerun tolerance)"))
    n_all = sum(1 for x in (ROOT / "harness/golden" / tool).rglob("*") if x.is_file())
    print(f"{tool}: the protocol wrote {len(rows)} files ({n_all} files of the tool in all): {reran} that "
          f"this job's scripts wrote, compared byte for byte; {len(rows) - reran} not rerun here, compared "
          f"under the rerun tolerance; {len(bad)} differ")
    return 1 if bad else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    cmd, rest = argv[0], argv[1:]

    def opt(name: str) -> str | None:
        return rest[rest.index(name) + 1] if name in rest else None

    if cmd == "matrix":
        print(json.dumps(list(jobs())))
        return 0
    if cmd == "scripts":
        if rest[0] in groups():
            for s in groups()[rest[0]]:
                print(s.name)
        else:
            for s, fx, keys in jobs().get(rest[0], []):
                print(s.name + ("" if fx is None else f" on {','.join(fx)}")
                      + ("" if keys is None else f" entries {','.join(keys)}"))
        return 0
    if cmd == "protocol-tools":
        # the R tools the adapter protocol step serves (harness/unit.py list), the slowest first by
        # the measured time of their scripts; --shared: those whose highest measured peak memory
        # leaves room for two at a time, --alone: the others (and a tool never measured)
        sys.path.insert(0, str(HARNESS))
        import unit  # noqa: E402
        table = timing_table()
        secs, peaks = table.get("scripts", {}), table.get("protocol_peak_mb", {})
        tools = unit.r_unit_files()
        order = sorted(tools, key=lambda t: (-sum(float(secs.get(s.name, 0)) for s in tools[t]), t))
        shared = [t for t in order if t in peaks and peaks[t] <= SHARED_PEAK_MB]
        pick = shared if "--shared" in rest else [t for t in order if t not in shared] if "--alone" in rest else order
        for t in pick:
            print(t)
        return 0
    if cmd == "fixtures":
        fx = job_fixtures(rest[0])
        print(",".join(fx) if fx else "")
        return 0
    if cmd == "jobs":
        if "--check" in rest:
            bad = check_jobs()
            for b in bad:
                print(b)
            j = jobs()
            print(f"{len(j)} hosted jobs: every script of the small corpus on every fixture once"
                  if not bad else f"{len(bad)} problem(s)")
            return 1 if bad else 0
        for name, items in jobs().items():
            if name.startswith("sized-"):
                print(f"{name}\tsized tier\t{needs(name)}")
                continue
            fx = {f for _s, f, _e in items}
            share = "every fixture" if fx == {None} else (
                ", ".join(fx.pop()) if len(fx) == 1 else
                f"{sum(1 for _s, f, e in items if f and not e)} one-fixture pieces, "
                f"{sum(1 for _s, f, e in items if e)} one-entry pieces")
            print(f"{name}\t{len({it[0] for it in items})} scripts\t{share}\t"
                  f"about {JOB_ESTIMATE.get(name, 0) / 60:.0f} min of script time (measured)")
        return 0
    if cmd == "times":
        src = opt("--source") or ""
        fill = opt("--fill")
        reps = [Path(a) for a in rest if a.endswith(".json") and a != fill]
        table = {"source": src, **times_from_reports(reps)}
        if "--entries-only" in rest:
            # a run cut short: its per-entry times are each measured whole, its sums are not
            table = {"source": src, "scripts": {}, "fixtures": {}, "entries": table["entries"],
                     "protocol_peak_mb": {}}
        if fill:
            # a script, a fixture or an entry these reports do not time (a job that failed before
            # its report) keeps its time from the previous table
            old = json.loads(Path(fill).read_text())
            for k, v in old.get("scripts", {}).items():
                table["scripts"].setdefault(k, v)
            for s, d in old.get("fixtures", {}).items():
                for f, v in d.items():
                    table["fixtures"].setdefault(s, {}).setdefault(f, v)
            for s, d in old.get("entries", {}).items():
                for f, e in d.items():
                    for k, v in e.items():
                        table["entries"].setdefault(s, {}).setdefault(f, {}).setdefault(k, v)
            for t, v in old.get("protocol_peak_mb", {}).items():
                table["protocol_peak_mb"].setdefault(t, v)
            table["filled_from"] = "; ".join(x for x in (old.get("source", ""), old.get("filled_from", "")) if x)
        print(json.dumps(table, indent=1, sort_keys=True))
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
    if cmd == "protocol-check":
        wr = opt("--written")
        return cmd_protocol_check(rest[0], Path(rest[1]), Path(wr) if wr else None)
    if cmd == "keep-committed":
        summ = opt("--summary")
        return cmd_keep_committed(Path(rest[0]), Path(summ) if summ else None)
    print(f"unknown command {cmd!r}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
