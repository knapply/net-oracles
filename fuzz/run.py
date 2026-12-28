#!/usr/bin/env python3
"""Differential fuzzing of the tools against each other: seeded random graphs,
every oracle script of harness/ run on them unchanged, and the values they
write collected for a fuzz pack (scripts/fuzzpack.py) and its triage
(fuzz/triage.py).

    python3 fuzz/run.py plan --seed S [--small K] [--medium K] [--large K]
    python3 fuzz/run.py graphs OUT --seed S [...] [--cases]   # OUT/graphs/, OUT/graphs.json
    python3 fuzz/run.py groups                                # JSON list of job groups
    python3 fuzz/run.py scripts GROUP                         # the scripts of a group
    python3 fuzz/run.py handed GROUP                          # what those scripts give their tools of parallel edges
    python3 fuzz/run.py oracles GROUP --graphs DIR --out DIR [--timeout S] [--jobs N]
    python3 fuzz/run.py local --seed S --out DIR [...]        # all groups in this machine

Graphs. A night's graphs are a function of the seed alone: in each tier,
graph i is `generators.draw(seed + i, tier, family)` with the families taken
in turn (FAMILIES, every family K times in the small tier, every family
that the tier can hold K times in the medium tier, and the large tier's K
graphs cycling through the families from an offset given by the seed), so
every night covers every generator family. A graph is named
`<tier letter><index>_<family>` (s000_empty, m016_tree, l002_sbm). With
--cases the triaged known-key cases of fuzz/cases/ are added, named
`case-<case>`, so the known keys are checked on every run.

Oracles. A graph directory is written as a fixture directory
(edges.csv, meta.json per graph, with the tags of harness/common.py), and
NETORACLES_FIXTURES_DIR and NETORACLES_GOLDEN_DIR point each oracle script
at it and at a scratch golden directory: nothing in the scripts is
reimplemented. The scripts are those of the scheduled oracle job groups
(scripts/oracle_jobs.py), all of them but those of LEFT_OUT, for every entry
but those of ENTRIES_LEFT_OUT, on every graph but those above MAX_NODES;
each of the three says why. The event streams, contact times, blocks and
positions that some areas take beside the graph are functions of its edge
list (harness/derived), so a random graph has them too.

A script is written for the curated corpus and may stop on a generated
graph (the null graph, negative weights, a division by zero), or take far
longer on one graph than on the rest. So every script runs once per graph,
on a fixture directory that holds that graph alone: a timeout (--timeout per
graph) or the end of the script costs that graph only, and is recorded with the
script's last lines of output; an error in one entry (harness/unit.py goes on
to the next) costs that entry only, and is recorded with it. A cell the manifest
declares undefined on the graph is not run (NETORACLES_SKIP_DECLARED): the triage
reads no value there, and it can be the one that does not end. Graphs run from the smallest; a script stops
starting new graphs once it has used --budget seconds, and the graphs left
are recorded as timed out. Every
script runs under an address-space limit (NETORACLES_FUZZ_MEM_MB, default
4096) in its own process group.

Output of `oracles`: OUT/values/<oracle>/<graph>/<entry>.csv (the golden
layout; files over MAX_VALUE_BYTES are left out and counted), the VERSION
file of each oracle, and OUT/status.json (per script: status, seconds,
errors with the graph, the entry when it was one entry's, and the error or the last
lines of output, graphs timed out; and `broken`, the scripts that errored on every
graph they ran and wrote nothing). The exit status
is 2 when a script is broken: its environment, not the graphs, is at fault.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatchcase
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HARNESS = ROOT / "harness"
ORACLES_DIR = HARNESS / "oracles"
CASES = HERE / "cases"
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(HERE))

from generators import FAMILIES, SMALL_ONLY, TIERS, FuzzGraph, draw  # noqa: E402
from unit import CELL_DECLINED, CELL_ERROR, CELL_ERRORS, ORACLE_RE  # noqa: E402

# What does not run, each with its reason: whole scripts here, single entries in ENTRIES_LEFT_OUT, graphs
# above a size in MAX_NODES. Every other script of the oracle job groups runs, so a new one is in the lane
# from the start and a skip is a line of these tables. fuzz.md lists them, with the entries that no random
# graph reaches, from here (fuzz/not_reached.py); fuzz/tests/test_not_in_the_lane.py holds it to that.
_CORPUS_INPUT = "reads committed inputs made for the corpus (harness/derived), not a graph"
LEFT_OUT = {
    "cpnet_oracle.py": "heuristics with random starts, each a one-sided bound on the optimum of its own criterion; "
                       "no other tool gives that optimum on a graph too large to enumerate, so there is nothing "
                       "for the bound to be wrong against",
    "epidemics_eon_oracle.py": "stochastic simulation: means over thousands of runs, compared within a sampling error",
    "generators_ext_rustworkx_oracle.py": _CORPUS_INPUT,
    "io_formats_jgrapht_oracle.py": _CORPUS_INPUT,
    "io_formats_networkit_oracle.py": _CORPUS_INPUT,
    "io_formats_pyigraph_oracle.py": _CORPUS_INPUT,
    "io_formats_scipy_oracle.py": _CORPUS_INPUT,
    "layout_random_boost_oracle.py": "positions drawn at random from committed inputs, compared as a distribution",
    "layout_random_rustworkx_oracle.py": "positions drawn at random from committed inputs, compared as a distribution",
    "published_oracle.py": "values printed in papers for named networks",
    "r_siena.R": "means of a simulated process (RSiena's simulated panel), within a sampling error",
    "temporal_pathpy_oracle.py": "a probe, not a source: no entry lists pathpy",
}
# {script: {pattern of entry names: why no random graph is given to them}}.
_FIT = "an estimate: the maximum of a likelihood need not exist on a random graph, and a fit then returns wherever it stopped"
_SIM = "means of a simulation, within a sampling error"
_ERGM_OUT = {"ergm_mple_*": _FIT, "ergm_fit_*": _FIT, "ergm_mcmle_*": _FIT + "; found by simulation", "ergm_sim_*": _SIM}
_REM_OUT = {"rem_fit_*": _FIT}
_REDRAWS = "redraws without an end on some graphs"
ENTRIES_LEFT_OUT = {
    "ergm_definition_oracle.py": {**_ERGM_OUT, "saom_sim_*": _SIM},
    "r_ergm.R": {**_ERGM_OUT,
                 "ergm_terms_valued_only": "ergm is the only side", "ergm_terms_operators": "ergm is the only side",
                 "ergm_terms_tergm_undefined": "ergm is the only side"},
    "rem_definition_oracle.py": _REM_OUT,
    "r_rem.R": _REM_OUT,
    "graphtool_oracle.py": {"epi_*": _SIM, "sbm_posterior*": "a sample of a posterior",
                            "sbm_fit*": "the best of a random search, a bound on the optimum"},
    "rewiring_networkx_oracle.py": {"reference_*": _REDRAWS, "small_world_*": "means of a random search",
                                    "rich_club_normalized": "a mean over random rewirings"},
}
MAX_NODES: dict[str, tuple[int, str]] = {
    "r_latentnet.R": (40, "every entry fits a position for each node before its likelihood is read: five entries take "
                          "45 seconds on 27 nodes and three minutes on 72"),
    "r_rem.R": (100, "remstats fills a table of every ordered pair of nodes at every event: 44 statistics take a minute "
                     "on 81 nodes with 278 events and four minutes on 148 with 147"),
    "rem_definition_oracle.py": (100, "remstats, the only tool it is compared with, gets no larger graph"),
}
MEM_LIMIT_MB = int(os.environ.get("NETORACLES_FUZZ_MEM_MB", "4096"))
MAX_VALUE_BYTES = 40_000_000
DEFAULTS = {"small": 2, "medium": 1, "large": 4}
# Oracle job groups split into shards of at most this many scripts, one CI job each.
SHARD = 8
# Scripts whose per-graph work is long by design (permutation tests, model
# fits) get this many times the --budget. communities_networkx_oracle.py: at a budget of 420 s
# it left the nine largest of 268 graphs (seed 20270101333), Girvan-Newman on the dense ones took it.
BUDGET_SCALE = {"r_inference.R": 4, "readings_definition_oracle.py": 2, "r_blockmodeling.R": 2, "r_communities.R": 2,
                "communities_networkx_oracle.py": 2}
# Per-graph time limit of scripts whose own limits allow more than --timeout:
# r_inference.R gives each of its three lnam() fits up to 300 seconds, and
# lnam alone takes 64 to 142 seconds on graphs of 7 to 11 nodes (sna 2.7.2,
# one process, local), so at 180 seconds the run killed the script mid-graph
# and lost every value it had written for that graph.
# The readings script recomputes what the tools print, entry after entry, and is stopped
# with every reading after the one it was at lost: a known key that names one of them
# (`same_as`) then explains nothing. The densest graphs of seed 20270101333
# (187 nodes and 29,957 arcs, 198 nodes and 19,503 edges) take 300 s each, 170 s of them
# computing (one process of four on four cores, local); no cell may take more than 20 s.
# The budget is process time added up over the --jobs, and it only stops further graphs from
# being started: the largest come last and run to their end, so a group can last its budget
# and then up to PARTS times this limit. Every start goes on where the last one stopped.
# r_inference.R and r_css.R allow a fit 540 seconds on the fixtures; here it stays at 300.
FIT_LIMIT = 300
TIMEOUT = {"r_inference.R": 960, "readings_definition_oracle.py": 600}
# Scripts that run a known-key case only when the case is about an entry of
# their own manifest area. r_inference.R's lnam() runs to its 300-second limit
# and fails on graphs of two or three nodes (sna 2.7.2 locally: 300 s for one
# fit, 600 s for two), so the hundred-odd case graphs of other areas, run first,
# used up its budget before it reached the cases of its own area.
# The scripts of the areas that joined on 25 December 2026 (streams of events, contact times, block models,
# exponential random graphs) likewise: no case of another area says anything about them. A name without .yaml
# is a tool: the entries that list it.
CASE_AREA = {"r_inference.R": "inference.yaml", "r_ergm.R": "ergm", "ergm_definition_oracle.py": "ergm.yaml",
             "r_rem.R": "rem.yaml", "rem_definition_oracle.py": "rem.yaml",
             "r_temporal.R": "temporal.yaml", "temporal_definition_oracle.py": "temporal.yaml",
             "temporal_reticula_oracle.py": "temporal.yaml", "graphtool_oracle.py": "sbm.yaml",
             "sbm_definition_oracle.py": "sbm.yaml", "r_latentnet.R": "latent_space.yaml",
             "latent_definition_oracle.py": "latent_space.yaml"}


def area_entries(area: str) -> set[str]:
    import yaml
    if not area.endswith(".yaml"):
        return {k for p in (HARNESS / "manifest").glob("*.yaml") for k, v in (yaml.safe_load(p.read_text()) or {}).items()
                if isinstance(v, dict) and area in (v.get("oracles") or {})}
    return {k for k, v in (yaml.safe_load((HARNESS / "manifest" / area).read_text()) or {}).items()
            if isinstance(v, dict)}


def case_entries(graph: str) -> set[str]:
    """The entries a known-key case graph checks (its entry and its `also`)."""
    f = CASES / graph[len("case-"):] / "case.json"
    if not f.exists():
        return set()
    c = json.loads(f.read_text())
    return {c["entry"], *c.get("also", [])} | witness_entries().get(graph[len("case-"):], set())


_WITNESS: dict | None = None


def witness_entries() -> dict[str, set[str]]:
    """{case name: the entries whose oracle blocks name it as `witness`} (fuzz/triage.py
    check_witnesses): a case graph is run for those entries too."""
    global _WITNESS
    if _WITNESS is None:
        import yaml
        _WITNESS = {}
        for p in sorted((HARNESS / "manifest").glob("*.yaml")):
            for k, v in (yaml.safe_load(p.read_text()) or {}).items():
                for block in ((v.get("oracles") or {}) if isinstance(v, dict) else {}).values():
                    for w in (block or {}).get("witness") or []:
                        _WITNESS.setdefault(w, set()).add(k)
    return _WITNESS


def log(msg: str) -> None:
    print(msg, flush=True)


# ------------------------------------------------------------------ graphs

def night_seed(day: dt.date | None = None) -> int:
    return int((day or dt.datetime.now(dt.timezone.utc).date()).strftime("%Y%m%d")) * 1000


def plan(seed: int, small: int, medium: int, large: int) -> list[tuple[str, int, str, str]]:
    """[(name, seed, tier, family)]: every family `small` times in the small
    tier, every family the medium tier holds `medium` times, and `large`
    large graphs cycling through those families from an offset of the seed."""
    out = []
    fams = list(FAMILIES)
    big = [f for f in fams if f not in SMALL_ONLY]
    i = 0
    for _ in range(small):
        for f in fams:
            out.append((f"s{i:03d}_{f}", seed + i, "small", f))
            i += 1
    i = 0
    for _ in range(medium):
        for f in big:
            out.append((f"m{i:03d}_{f}", seed + i, "medium", f))
            i += 1
    off = seed % len(big)
    for i in range(large):
        f = big[(off + i) % len(big)]
        out.append((f"l{i:03d}_{f}", seed + i, "large", f))
    return out


def write_fixture(d: Path, name: str, g: FuzzGraph, source: str) -> None:
    p = d / name
    p.mkdir(parents=True, exist_ok=True)
    with open(p / "edges.csv", "w", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["from", "to"] + (["weight"] if g.weights is not None else []))
        for i, (a, b) in enumerate(g.edges):
            w.writerow([a, b] + ([repr(float(g.weights[i]))] if g.weights is not None else []))
    meta = {"n": g.n, "directed": g.directed, "weighted": g.weights is not None,
            "tags": g.tags(), "source": source}
    if g.types is not None:
        meta["type"] = g.types
    (p / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")


def read_fixture(p: Path) -> FuzzGraph:
    meta = json.loads((p / "meta.json").read_text())
    edges, w = [], []
    with open(p / "edges.csv", newline="") as fh:
        for row in csv.DictReader(fh):
            edges.append((int(row["from"]), int(row["to"])))
            if meta["weighted"]:
                w.append(float(row["weight"]))
    return FuzzGraph(meta["n"], edges, meta["directed"], w if meta["weighted"] else None,
                     meta.get("type"))


def case_names() -> list[str]:
    return sorted(p.name for p in CASES.iterdir() if (p / "meta.json").exists()) if CASES.exists() else []


def write_graphs(out: Path, seed: int, small: int, medium: int, large: int, cases: bool) -> list[dict]:
    """Writes the graphs as a fixture directory; returns the index rows."""
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, s, tier, fam in plan(seed, small, medium, large):
        g = draw(s, tier, fam)
        write_fixture(out, name, g, f"fuzz {tier} {s} {fam}")
        rows.append({"graph": name, "kind": "generated", "tier": tier, "seed": s, "family": g.family,
                     "params": json.dumps(g.params, sort_keys=True), "n": g.n, "m": len(g.edges),
                     "directed": g.directed, "weighted": g.weights is not None})
    if cases:
        for c in case_names():
            g = read_fixture(CASES / c)
            write_fixture(out, f"case-{c}", g, f"case {c}")
            rows.append({"graph": f"case-{c}", "kind": "case", "tier": "-", "seed": "-", "family": "-",
                         "params": "{}", "n": g.n, "m": len(g.edges), "directed": g.directed,
                         "weighted": g.weights is not None})
    return rows


# ----------------------------------------------------------------- scripts

def selected(script: Path) -> bool:
    return script.name not in LEFT_OUT


def entries_left_out(script: str, entries) -> dict[str, str]:
    """{entry: why} of the entries (names) the fuzz does not ask a script for."""
    return {e: why for e in entries for pat, why in ENTRIES_LEFT_OUT.get(script, {}).items() if fnmatchcase(e, pat)}


def manifest_entries() -> dict[str, dict]:
    global _MANIFEST
    if _MANIFEST is None:
        import yaml
        _MANIFEST = {k: v for p in sorted((HARNESS / "manifest").glob("*.yaml")) if p.stem != "presets"
                     for k, v in (yaml.safe_load(p.read_text()) or {}).items() if isinstance(v, dict)}
    return _MANIFEST


_MANIFEST: dict | None = None


def only_entries(script: Path, graph: str) -> tuple[dict[str, str], set[str]]:
    """(environment, cells) that keep a script to the entries it is asked for: NETORACLES_MANIFEST_ONLY for a
    Python script (harness/common.py); for an R script the cells of the others, which harness/unit.R leaves out
    (NETORACLES_SKIP_CELLS), and ERGM_ENTRY_FILTER, which r_ergm.R reads in place of them."""
    if script.name not in ENTRIES_LEFT_OUT:
        return {}, set()
    every = manifest_entries()
    out = entries_left_out(script.name, every)
    keep = [e for e in every if e not in out]
    if script.suffix == ".py":
        return {"NETORACLES_MANIFEST_ONLY": ",".join(keep)}, set()
    cells = {f"{o} {e} {graph}" for e in out for o in every[e].get("oracles") or {} if "/" not in o}
    return {"ERGM_ENTRY_FILTER": "^(" + "|".join(e for e in keep if "ergm" in (every[e].get("oracles") or {})) + ")$"}, cells


def groups() -> dict[str, list[Path]]:
    """Job groups: the oracle job groups of scripts/oracle_jobs.py restricted
    to the fuzz scripts, a group of more than SHARD scripts split round-robin
    by size into GROUP.1, GROUP.2, ... (each installed as GROUP)."""
    import oracle_jobs
    out = {}
    for g, scripts in oracle_jobs.groups().items():
        keep = sorted((s for s in scripts if selected(s)), key=lambda s: -s.stat().st_size)
        if not keep:
            continue
        k = -(-len(keep) // SHARD)
        if k == 1:
            out[g] = sorted(keep)
        else:
            for i in range(k):
                out[f"{g}.{i + 1}"] = sorted(keep[i::k])
    return out


def _limit_memory():
    try:
        import resource
        b = MEM_LIMIT_MB * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (b, b))
    except (ImportError, ValueError, OSError):
        pass


def run_bounded(cmd: list[str], env: dict, timeout: float) -> tuple[int | None, str]:
    """Runs a command in its own process group with output to a file; on
    timeout the whole group is killed. Returns (exit code or None, output)."""
    with tempfile.TemporaryFile(mode="w+") as out:
        p = subprocess.Popen(cmd, cwd=HARNESS, env=env, stdout=out, stderr=subprocess.STDOUT, text=True,
                             start_new_session=True, preexec_fn=_limit_memory if os.name == "posix" else None)
        try:
            code = p.wait(timeout=max(1.0, timeout))
        except subprocess.TimeoutExpired:
            code = None
        finally:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            p.wait()
        out.seek(0)
        return code, out.read()


TIME_LIMIT = "time limit"       # the output of a stop at the limit (fuzz/triage.py)
PARTS = 4


def run_parts(cmd: list[str], env: dict, timeout: float, goldir: Path,
              not_asked: set[str] = frozenset()) -> tuple[int | None, str, list[tuple[str, str]]]:
    """(exit code or None, output, [(entry, why)] of the entries that stopped the script). A script that is
    stopped at `timeout`, or that ends in the middle of an entry, is started again for the entries it has not
    answered, so one entry costs its own value and not those of the entries after it. The entry it was at is
    left out from then on; at the time limit only when it alone had run for half of it, otherwise it gets
    another try, now among the first. At most PARTS starts; None: the last one was stopped too. A script that
    does not name its cells (harness/unit.py and unit.R do) gets one start. `not_asked`: cells left out from
    the first start (only_entries)."""
    texts, left_out, lost = [], set(not_asked), []
    with tempfile.TemporaryDirectory() as tmp:
        progress, skip = Path(tmp) / "progress", Path(tmp) / "skip"
        env = dict(env, NETORACLES_PROGRESS=str(progress), NETORACLES_SKIP_CELLS=str(skip))
        for _part in range(PARTS):
            progress.write_text("")
            skip.write_text("".join(c + "\n" for c in sorted(left_out)))
            code, text = run_bounded(cmd, env, timeout)
            texts.append(text)
            begun = progress.read_text().splitlines()
            at = begun[-1] if begun else ""         # an empty line: past the last cell
            if code is None and not begun:
                # the file it was writing may be cut short
                files = sorted(goldir.rglob("*.csv"), key=lambda f: f.stat().st_mtime)
                for f in files[-1:]:
                    f.unlink()
            if code in (0, 3) or not at:
                break
            alone = time.time() - progress.stat().st_mtime
            failed = cell_errors(text)[0]
            # after an entry that met the memory limit the process may fail anywhere: the next one, on which it
            # ended, has another try in a new process
            starved = code is not None and any("MemoryError" in why for _e, why in failed)
            value(goldir, at).unlink(missing_ok=True)       # written in part, if at all
            entry = at.split(" ")[1]
            if starved:
                pass
            elif code is not None:
                lost.append((entry, tail_of(text) or f"exit status {code} without output"))
            elif alone >= timeout / 2:
                lost.append((entry, TIME_LIMIT))
            if not starved and (code is not None or alone >= timeout / 2):
                left_out.add(at)
            errors = {e for e, _why in failed}
            left_out |= {c for c in begun[:-1] if c and (c.split(" ")[1] in errors or value(goldir, c).exists())}
    return code, "\n".join(texts), lost


def value(goldir: Path, cell: str) -> Path:
    """The file of a cell named as harness/unit.py `starting` names it."""
    oracle, entry, graph = cell.split(" ")
    return goldir / oracle / graph / f"{entry}.csv"


def tail_of(text: str) -> str:
    return " | ".join(text.strip().splitlines()[-3:])[-500:]


def cell_errors(text: str) -> tuple[list[tuple[str, str]], bool]:
    """([(entry, its error)], whether the script went on to its end) of a unit's output (harness/unit.py)."""
    found = [m for m in map(CELL_ERROR.match, text.splitlines()) if m]
    return [(m.group(1), m.group(3)) for m in found], bool(found) and CELL_ERRORS in text


def cells_declined(text: str, oracle: str = "") -> list[tuple[str, str, str]]:
    """[(entry, oracle, "declined: REASON" or "refused: REASON")] of the entries a script wrote nothing for and
    said why. `oracle`: the tool of a Python unit; an R script, which runs several, names it in the line."""
    found = [m for m in map(CELL_DECLINED.match, text.splitlines()) if m]
    # once each: a script started again without the entry that stopped it says its other reasons again
    return list(dict.fromkeys((m.group(3), m.group(2) or oracle, f"{m.group(1)}: {m.group(5)}") for m in found))


# A Java machine reserves address space for its whole heap (a quarter of the machine's memory
# unless told), its classes and its compiled code before it starts, more than MEM_LIMIT_MB allows.
JAVA = "-Xmx1536m -XX:CompressedClassSpaceSize=128m -XX:ReservedCodeCacheSize=128m -XX:+UseSerialGC"


def run_script(script: Path, fixdir: Path, goldir: Path, timeout: float, build: Path | None = None):
    """(status, last lines of output, the entries that ended in an error, the entries it gave a reason
    for not answering: cells_declined); status ok, timeout, skipped,
    cells (it went on to its end past those entries) or error (it stopped)."""
    from run_oracles import CPU_KERNEL, interpreter
    cmd, why = interpreter(script)
    if cmd is None:
        return "skipped", why, [], []
    env = dict(os.environ, NETORACLES_FIXTURES_DIR=str(fixdir), NETORACLES_GOLDEN_DIR=str(goldir),
               NETORACLES_SKIP_DECLARED="1", NETORACLES_FIT_LIMIT=str(FIT_LIMIT), PYTHONHASHSEED="0",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               JAVA_TOOL_OPTIONS=JAVA, **CPU_KERNEL)
    if build:                                     # compiled drivers are built once per run
        env["NETORACLES_BUILD_DIR"] = str(build)
    env.pop("NETORACLES_MANIFEST_ONLY", None)
    more, not_asked = only_entries(script, fixdir.name)
    code, text, lost = run_parts(cmd + [str(script)], {**env, **more}, timeout, goldir, not_asked)
    cells, ended = cell_errors(text)
    cells += lost
    own = ORACLE_RE.search(script.read_text(encoding="utf-8")) if script.suffix == ".py" else None
    why_not = cells_declined(text, own.group(1) if own else "")
    if code is None:
        return "timeout", "", cells, why_not
    tail = tail_of(text)
    if code == 3:
        return "skipped", tail, [], []
    if code and ended or not code and cells:
        return "cells", tail, cells, why_not
    if code:
        return "error", tail or f"exit status {code} without output", cells, why_not
    return "ok", tail, [], why_not


def collect(src: Path, dest: Path, too_large: list[str]) -> list[str]:
    """Copies <oracle>/<graph>/<entry>.csv and VERSION files into dest;
    returns conflicts (one file written with different bytes twice)."""
    conflicts = []
    if not src.exists():
        return conflicts
    for f in sorted(src.glob("*/*/*.csv")) + sorted(src.glob("*/VERSION")):
        rel = f.relative_to(src)
        if f.name != "VERSION" and f.stat().st_size > MAX_VALUE_BYTES:
            too_large.append(str(rel))
            continue
        t = dest / rel
        if t.exists() and t.read_bytes() != f.read_bytes():
            if f.name != "VERSION":
                conflicts.append(str(rel))
            continue
        t.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(f, t)
    return conflicts


def handed(group: str) -> int:
    """The tests of fuzz/tests/test_tool_inputs.py for the scripts of the group, in the job that has their tools: a tool
    that is not installed is a failure here, where on the machine of the other tests it is a skip."""
    import unittest
    sys.path.insert(0, str(HERE / "tests"))
    import test_tool_inputs as t
    asked = {*t.COUNTED, *t.HELD_ONCE, *t.BY_THE_BEST, t.TIED} & {p.name for p in groups()[group]}
    log(f"{group}: {', '.join(sorted(asked)) or 'no script'} asked for what it hands over of parallel edges")
    if not asked:
        return 0
    try:
        t.WhatOtherToolsGet.only = asked
        done = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(t.WhatOtherToolsGet))
    finally:
        t.WhatOtherToolsGet.only = None
    return 0 if done.wasSuccessful() and not done.skipped else 1


def run_group(group: str, graphs: Path, out: Path, timeout: float, budget: float, jobs: int) -> int:
    """Every script of the group on every graph, one process per (script,
    graph): a script that fails or times out on a graph loses that graph
    only. A script stops starting new graphs once it has used `budget`
    seconds of them; the graphs left are recorded as over the budget."""
    scripts = groups().get(group)
    if scripts is None:
        log(f"no fuzz scripts in group {group!r}")
        scripts = []
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="fuzz-"))
    def size(nm):
        meta = json.loads((graphs / nm / "meta.json").read_text())
        return meta["n"] + sum(1 for _ in open(graphs / nm / "edges.csv")) - 1, nm
    # Known-key cases first (the night fails if one is not reproduced; the
    # budget does not stop them), then the smallest graphs first, so a script
    # that runs out of budget loses the largest.
    names = sorted((p.name for p in graphs.iterdir() if (p / "meta.json").exists()),
                   key=lambda nm: (not nm.startswith("case-"), size(nm)))
    nodes = {nm: json.loads((graphs / nm / "meta.json").read_text())["n"] for nm in names}
    for nm in names:
        shutil.copytree(graphs / nm, work / "in" / nm / nm)
    log(f"{group}: {len(scripts)} scripts on {len(names)} graphs, {timeout:.0f}s per graph, "
        f"{budget:.0f}s per script")
    spent: dict[str, float] = {s.name: 0.0 for s in scripts}
    ran: dict[str, int] = {s.name: 0 for s in scripts}    # graphs run to an end (ok or error)
    fruitless: dict[str, int] = {s.name: 0 for s in scripts}   # of them, with an error and no value
    status = {s.name: {"status": "ok", "secs": 0.0, "errors": [], "timeouts": [], "over_budget": [],
                       "conflicts": [], "declined": [], "not_given": [],
                       "not_asked": sorted(entries_left_out(s.name, manifest_entries()))}
              for s in scripts}
    too_large: list[str] = []
    lock = threading.Lock()

    own = {name: area_entries(area) for name, area in CASE_AREA.items()}

    def one(job):
        script, nm = job
        rec = status[script.name]
        if script.name in own and nm.startswith("case-") and not case_entries(nm) & own[script.name]:
            with lock:
                rec["not_given"].append(nm)       # a case of another area: nothing of this script's to check
            return
        if nodes[nm] > MAX_NODES.get(script.name, (nodes[nm], ""))[0]:
            with lock:
                rec["not_given"].append(nm)       # above the size the script is given
            return
        # The budget stops generated graphs only: a known-key case always runs.
        if not nm.startswith("case-") and spent[script.name] > budget * BUDGET_SCALE.get(script.name, 1):
            with lock:
                rec["over_budget"].append(nm)
                rec["status"] = "partial"
            return
        t0 = time.monotonic()
        dest = work / "out" / script.stem / nm
        st, tail, cells, why_not = run_script(script, work / "in" / nm, dest,
                                              max(timeout, TIMEOUT.get(script.name, 0)), work / "build")
        secs = time.monotonic() - t0
        with lock:
            # What the saved cases take is not charged to the generated graphs: 199 of them used up the
            # budget of readings_definition_oracle.py before its first small graph (run 51722706999).
            if not nm.startswith("case-"):
                spent[script.name] += secs
            rec["secs"] = round(rec["secs"] + secs, 1)
            if st == "skipped":
                rec["status"] = "skipped"
            elif st == "timeout":
                rec["timeouts"].append(nm)
                rec["status"] = "partial"
            elif st == "error":
                rec["errors"].append({"graph": nm, "tail": tail})
                rec["status"] = "partial"
            if cells:
                rec["errors"] += [{"graph": nm, "entry": e, "tail": why} for e, why in cells]
                rec["status"] = "partial"
            rec["declined"] += [{"graph": nm, "entry": e, "oracle": o, "tail": why} for e, o, why in why_not]
            if st in ("ok", "error", "cells"):
                ran[script.name] += 1
                fruitless[script.name] += st != "ok" and not any(dest.glob("*/*/*.csv"))
            if st in ("ok", "error", "cells", "timeout"):
                # An error or a stop on one graph may come after the values it did compute.
                rec["conflicts"] += collect(dest, out / "values", too_large)
        shutil.rmtree(dest, ignore_errors=True)

    # Scripts first by size (a rough proxy for time), graphs from the smallest.
    todo = [(s, nm) for s in sorted(scripts, key=lambda s: -s.stat().st_size) for nm in names]
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        list(pool.map(one, todo))
    for name, s in sorted(status.items()):
        s["errors"].sort(key=lambda e: (e["graph"], e.get("entry", "")))
        s["declined"].sort(key=lambda e: (e["graph"], e["entry"]))
        s["not_given"].sort()
        s["timeouts"].sort()
        s["over_budget"].sort()
        log(f"{name}: {s['status']}, {s['secs']:.0f}s, {len(s['errors'])} errors, "
            f"{len(s['timeouts'])} graphs timed out, {len(s['over_budget'])} left when the budget was spent")
    bad = broken(fruitless, ran)
    for name in bad:
        log(f"::error title=environment broken::{group}: {name} errored on every graph it ran "
            f"({ran[name]}): {status[name]['errors'][0]['tail']}")
    (out / "status.json").write_text(json.dumps({"group": group, "scripts": status, "too_large": too_large,
                                                 "broken": bad}, indent=1, sort_keys=True) + "\n")
    write_listing(out)
    shutil.rmtree(work, ignore_errors=True)
    return 2 if bad else 0


# A script that errors on every graph it ran, on at least this many, has a
# broken environment (a package that does not load, a missing tool), not a
# disagreement: its group fails at once rather than later as known-key cases
# not reproduced. The most errors a working script has had on one night is 76
# of 201 graphs.
BROKEN_MIN_GRAPHS = 3


def broken(fruitless: dict, ran: dict) -> list[str]:
    """The scripts that errored and wrote nothing on every graph they ran (at least BROKEN_MIN_GRAPHS)."""
    return sorted(k for k, bad in fruitless.items() if ran.get(k, 0) >= BROKEN_MIN_GRAPHS and bad == ran[k])


LISTING = "FILES.sha256"


def listing_ok(d: Path) -> bool:
    """d holds exactly the files its FILES.sha256 lists, with those digests. A listing cut short
    in transfer (a line without its two-space separator, or not text) is an incomplete download,
    not an error: the caller downloads the group again."""
    lst = d / LISTING
    if not lst.is_file():
        return False
    try:
        lines = [line.split("  ", 1) for line in lst.read_text().splitlines() if line.strip()]
    except UnicodeDecodeError:
        return False
    if any(len(parts) != 2 for parts in lines):
        return False
    want = {path: digest for digest, path in lines}
    have = {f.relative_to(d).as_posix() for f in d.rglob("*") if f.is_file() and f.name != LISTING}
    return have == set(want) and all(hashlib.sha256((d / r).read_bytes()).hexdigest() == h
                                     for r, h in want.items())


def receive(groups_json: str, src: Path, dest: Path, final: bool) -> int:
    """Moves into dest/GROUP every group that src/*/fuzz-values-GROUP/GROUP holds
    complete (listing_ok) and dest does not hold yet. Prints, for the workflow,
    `pattern=` the download pattern of the groups still missing (empty when none);
    with --final a missing group is an error."""
    want = json.loads(groups_json)
    dest.mkdir(parents=True, exist_ok=True)
    missing = []
    for g in want:
        if (dest / g).exists():
            continue
        for d in sorted(src.glob(f"*/fuzz-values-{g}/{g}")) + sorted(src.glob(f"*/{g}")):
            if listing_ok(d):
                shutil.move(d, dest / g)       # not a copy: a plan's values fill gigabytes of the disk
                break
            log(f"{g}: {d} differs from its {LISTING} (an incomplete download)")
        else:
            missing.append(g)
    names = [f"fuzz-values-{g}" for g in missing]
    pattern = names[0] if len(names) == 1 else ("{" + ",".join(names) + "}" if names else "")
    print(f"pattern={pattern}")
    for g in missing:
        log(f"{'::error::' if final else ''}fuzz-values-{g}: not received complete")
    return 1 if final and missing else 0


def write_listing(out: Path) -> None:
    """FILES.sha256 in `sha256sum -c` form for every other file under out, so the
    job that collects the groups can check that it received all of them."""
    lines = []
    for f in sorted(out.rglob("*")):
        if f.is_file() and f.name != LISTING:
            lines.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(out).as_posix()}")
    (out / LISTING).write_text("\n".join(lines) + "\n")


def graphs_out(out: Path, a) -> list[dict]:
    """OUT/graphs/ (the fixture directory) and OUT/graphs.json (the index)."""
    rows = write_graphs(out / "graphs", a.seed, a.small, a.medium, a.large, a.cases)
    idx = {"seed": a.seed, "small": a.small, "medium": a.medium, "large": a.large, "cases": a.cases,
           "graphs": rows}
    (out / "graphs.json").write_text(json.dumps(idx, indent=1) + "\n")
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def sizes(p):
        p.add_argument("--seed", type=int, default=None, help="default: the date's seed YYYYMMDD000 (UTC)")
        for t, k in DEFAULTS.items():
            p.add_argument(f"--{t}", type=int, default=k, help=f"graphs per family in the {t} tier"
                           if t != "large" else "graphs in the large tier")
        p.add_argument("--cases", action="store_true", help="add the known-key cases of fuzz/cases/")

    sizes(sub.add_parser("plan"))
    g = sub.add_parser("graphs")
    g.add_argument("dir")
    sizes(g)
    sub.add_parser("groups")
    s = sub.add_parser("scripts")
    s.add_argument("group")
    h = sub.add_parser("handed")
    h.add_argument("group")
    o = sub.add_parser("oracles")
    o.add_argument("group")
    o.add_argument("--graphs", required=True)
    o.add_argument("--out", required=True)
    o.add_argument("--timeout", type=float, default=180, help="per script and graph, s")
    o.add_argument("--budget", type=float, default=3600, help="per script, s")
    o.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    r = sub.add_parser("receive", help="stage the groups' outputs that arrived complete")
    r.add_argument("--groups", required=True, help="JSON list of the groups")
    r.add_argument("--from", dest="src", required=True)
    r.add_argument("--to", dest="dest", required=True)
    r.add_argument("--final", action="store_true")
    loc = sub.add_parser("local")
    sizes(loc)
    loc.add_argument("--out", required=True)
    loc.add_argument("--groups", nargs="*", default=None)
    loc.add_argument("--timeout", type=float, default=180)
    loc.add_argument("--budget", type=float, default=3600)
    loc.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    a = ap.parse_args(argv)
    if a.cmd in ("plan", "graphs", "local") and a.seed is None:
        a.seed = night_seed()
    if a.cmd == "plan":
        for row in plan(a.seed, a.small, a.medium, a.large):
            print("\t".join(map(str, row)))
        if a.cases:
            for c in case_names():
                print(f"case-{c}")
        return 0
    if a.cmd == "graphs":
        rows = graphs_out(Path(a.dir), a)
        log(f"{len(rows)} graphs in {a.dir}/graphs, seed {a.seed}")
        return 0
    if a.cmd == "groups":
        print(json.dumps(sorted(groups())))
        return 0
    if a.cmd == "scripts":
        for p in groups().get(a.group, []):
            print(p.name)
        return 0
    if a.cmd == "handed":
        return handed(a.group)
    if a.cmd == "receive":
        return receive(a.groups, Path(a.src), Path(a.dest), a.final)
    if a.cmd == "oracles":
        return run_group(a.group, Path(a.graphs).resolve(), Path(a.out), a.timeout, a.budget, a.jobs)
    out = Path(a.out)
    graphs_out(out, a)
    st = 0
    for grp in a.groups or sorted(groups()):
        st = max(st, run_group(grp, (out / "graphs").resolve(), out / "groups" / grp, a.timeout, a.budget,
                               a.jobs))
    return st


if __name__ == "__main__":
    sys.exit(main())
