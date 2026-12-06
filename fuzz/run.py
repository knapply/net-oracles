#!/usr/bin/env python3
"""Differential fuzzing of the tools against each other: seeded random graphs,
every oracle script of harness/ run on them unchanged, and the values they
write collected for a fuzz pack (scripts/fuzzpack.py) and its triage
(fuzz/triage.py).

    python3 fuzz/run.py plan --seed S [--small K] [--medium K] [--large K]
    python3 fuzz/run.py graphs OUT --seed S [...] [--cases]   # OUT/graphs/, OUT/graphs.json
    python3 fuzz/run.py groups                                # JSON list of job groups
    python3 fuzz/run.py scripts GROUP                         # the scripts of a group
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
(scripts/oracle_jobs.py), restricted to the ones the fuzz runs (SELECT): the
definition and NetworkX scripts of each area (except the areas listed in
SKIP_AREAS, whose oracles are stochastic, need derived inputs a generated
graph does not have, or are too slow per batch), the igraph (Python),
NetworKit and rustworkx tool scripts, and the R scripts but R_SKIP.

A script is written for the curated corpus and may stop on a generated
graph (the null graph, negative weights, a division by zero). Scripts visit
fixtures in name order, so the graph it stopped on is the first after the
last one it answered for: that graph is recorded as a script error and the
script resumes on the rest; a script that writes no new value file for
STALL seconds is stopped the same way, the graph it was on recorded as timed
out. The graphs run in batches (the small,
medium and large tiers, the cases), and --timeout bounds a script's time on
one batch, resumes included; graphs left when it runs out are recorded as
timed out. Every script runs under an address-space limit
(NETORACLES_FUZZ_MEM_MB, default 4096) in its own process group.

Output of `oracles`: OUT/values/<oracle>/<graph>/<entry>.csv (the golden
layout; files over MAX_VALUE_BYTES are left out and counted), the VERSION
file of each oracle, and OUT/status.json (per script: status, seconds,
errors with the graph and the last lines of output, graphs timed out).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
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

# Areas whose oracles are stochastic, need derived inputs that do not exist
# for generated graphs (event streams, contact times, models), or are far too
# slow to run per batch.
SKIP_AREAS = {"temporal", "rem", "ergm", "latent", "latent_space", "sbm", "siena", "rewiring",
              "models"}
# Tool scripts (not named after an area) run on generated graphs.
TOOL_SCRIPTS = ["pyigraph_oracle.py", "networkit_oracle.py", "rustworkx_oracle.py"]
R_SKIP = {"r_rem.R", "r_temporal.R", "r_ergm.R", "r_latentnet.R", "r_siena.R"}
MEM_LIMIT_MB = int(os.environ.get("NETORACLES_FUZZ_MEM_MB", "4096"))
MAX_VALUE_BYTES = 40_000_000
DEFAULTS = {"small": 2, "medium": 1, "large": 4}
BATCH = 40
# A script that writes no new value file for this long is stopped, the graph
# it was on is recorded as timed out, and the script resumes after it.
STALL = float(os.environ.get("NETORACLES_FUZZ_STALL", "120"))
# Oracle job groups split into shards of at most this many scripts, one CI job each.
SHARD = 8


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
    name = script.name
    if name.endswith(".R"):
        return name.startswith("r_") and name not in R_SKIP
    if name.endswith("_definition_oracle.py") or name.endswith("_networkx_oracle.py"):
        return name.rsplit("_", 2)[0] not in SKIP_AREAS
    return name in TOOL_SCRIPTS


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


def run_bounded(cmd: list[str], env: dict, timeout: float, watch: Path | None = None,
                stall: float = 0) -> tuple[int | str | None, str]:
    """Runs a command in its own process group with output to a file; on
    timeout the whole group is killed. With `watch` and `stall`, the group is
    also killed when no new file has appeared under `watch` for `stall`
    seconds. Returns (exit code, None on timeout or "stall"; output)."""
    with tempfile.TemporaryFile(mode="w+") as out:
        p = subprocess.Popen(cmd, cwd=HARNESS, env=env, stdout=out, stderr=subprocess.STDOUT, text=True,
                             start_new_session=True, preexec_fn=_limit_memory if os.name == "posix" else None)
        end = time.monotonic() + max(1.0, timeout)
        seen, since = -1, time.monotonic()
        code: int | str | None = None
        try:
            while True:
                try:
                    code = p.wait(timeout=2.0)
                    break
                except subprocess.TimeoutExpired:
                    pass
                now = time.monotonic()
                if now > end:
                    code = None
                    break
                if watch is not None and stall > 0:
                    n = sum(1 for _ in watch.glob("*/*/*.csv")) if watch.exists() else 0
                    if n != seen:
                        seen, since = n, now
                    elif now - since > stall:
                        code = "stall"
                        break
        finally:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
            p.wait()
        out.seek(0)
        return code, out.read()


def run_script(script: Path, fixdir: Path, goldir: Path, timeout: float) -> tuple[str, str]:
    """(status, last lines of output); status ok, timeout (the budget ran
    out), stall (no new value file for STALL seconds), skipped or error."""
    from run_oracles import interpreter
    cmd, why = interpreter(script)
    if cmd is None:
        return "skipped", why
    env = dict(os.environ, NETORACLES_FIXTURES_DIR=str(fixdir), NETORACLES_GOLDEN_DIR=str(goldir),
               PYTHONHASHSEED="0", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
    env.pop("NETORACLES_MANIFEST_ONLY", None)
    code, text = run_bounded(cmd + [str(script)], env, timeout, goldir, STALL)
    if code is None:
        return "timeout", ""
    if code == "stall":
        return "stall", ""
    tail = " | ".join(text.strip().splitlines()[-3:])[-500:]
    if code == 3:
        return "skipped", tail
    if code:
        return "error", tail or f"exit status {code} without output"
    return "ok", tail


class Resilient:
    """One script over a graph directory, resumed past the graphs it stops on."""

    def __init__(self, script: Path, fixdir: Path, work: Path, timeout: float):
        self.script, self.fixdir, self.work = script, fixdir, work
        work.mkdir(parents=True, exist_ok=True)
        self.errors: list[dict] = []
        self.timeouts: list[str] = []
        self.outputs: list[Path] = []
        t0 = time.monotonic()
        self.status = self._run(timeout)
        self.secs = round(time.monotonic() - t0, 1)

    def _alone(self, names: list[str], k: str) -> Path:
        d = self.work / f"in-{self.script.stem}-{k}"
        for nm in names:
            shutil.copytree(self.fixdir / nm, d / nm)
        return d

    def _out(self, k: str) -> Path:
        p = self.work / f"out-{self.script.stem}-{k}"
        self.outputs.append(p)
        return p

    def _run(self, timeout: float) -> str:
        pending = sorted(p.name for p in self.fixdir.iterdir() if (p / "meta.json").exists())
        status, k = "ok", 0
        deadline = time.monotonic() + timeout
        while pending:
            left = deadline - time.monotonic()
            if left < 5:
                self.timeouts += pending
                return "partial"
            fixdir = self.fixdir if k == 0 else self._alone(pending, str(k))
            out = self._out(str(k))
            st, tail = run_script(self.script, fixdir, out, left)
            k += 1
            if st in ("ok", "skipped"):
                return status if st == "ok" else st
            status = "partial"
            wrote = {f.parent.name for f in out.glob("*/*/*.csv")}
            last = max((i for i, nm in enumerate(pending) if nm in wrote), default=-1)
            if last >= 0:
                # The last graph with answers may have been cut off part-way:
                # drop its answers and rerun it alone.
                cand = pending[last]
                for f in out.glob(f"*/{cand}/*.csv"):
                    f.unlink()
                left = deadline - time.monotonic()
                aout = self._out(f"a{k}")
                st1, tail1 = ("timeout", "") if left < 5 else run_script(
                    self.script, self._alone([cand], f"a{k}"), aout, left)
                if st1 != "ok":
                    shutil.rmtree(aout, ignore_errors=True)
                if st1 == "error":
                    self.errors.append({"graph": cand, "tail": tail1})
                    pending = pending[last + 1:]
                    continue
                if st1 == "stall":
                    self.timeouts.append(cand)
                    pending = pending[last + 1:]
                    continue
                if st1 == "timeout":
                    self.timeouts += pending[last:]
                    return status
            rest = pending[last + 1:]
            if not rest:
                if st == "error":
                    self.errors.append({"graph": "(after all graphs)", "tail": tail})
                return status
            if st == "timeout":
                self.timeouts += rest
                return status
            if st == "stall":
                # The graph after the last one answered is the slow one: skip it.
                self.timeouts.append(rest[0])
                pending = rest[1:]
                continue
            self.errors.append({"graph": rest[0], "tail": tail})
            pending = rest[1:]
        return status


def collect(outputs: list[Path], dest: Path, too_large: list[str]) -> list[str]:
    """Copies <oracle>/<graph>/<entry>.csv and VERSION files into dest;
    returns conflicts (one file written with different bytes twice)."""
    conflicts = []
    for out in outputs:
        if not out.exists():
            continue
        for f in sorted(out.glob("*/*/*.csv")) + sorted(out.glob("*/VERSION")):
            rel = f.relative_to(out)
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


def batches(graphs: Path, work: Path) -> list[Path]:
    """The graph directory split by tier (s, m, l) and cases, in batches of at
    most BATCH graphs, each a fixture
    directory of its own, so a script's time budget is per batch and a slow
    graph of one tier does not starve the others."""
    by: dict[str, list[str]] = {}
    for p in sorted(graphs.iterdir()):
        if (p / "meta.json").exists():
            by.setdefault("case" if p.name.startswith("case-") else p.name[0], []).append(p.name)
    for b in list(by):
        names = by.pop(b)
        for i in range(0, len(names), BATCH):
            by[f"{b}{i // BATCH:02d}"] = names[i:i + BATCH]
    out = []
    for b, names in sorted(by.items()):
        d = work / f"batch-{b}"
        for nm in names:
            shutil.copytree(graphs / nm, d / nm)
        out.append(d)
    return out


def run_group(group: str, graphs: Path, out: Path, timeout: float, jobs: int) -> int:
    scripts = groups().get(group)
    if scripts is None:
        log(f"no fuzz scripts in group {group!r}")
        scripts = []
    out.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="fuzz-"))
    parts = batches(graphs, work)
    log(f"{group}: {len(scripts)} scripts on {sum(len(list(b.iterdir())) for b in parts)} graphs "
        f"in {len(parts)} batches, {timeout:.0f}s per script and batch")
    todo = [(s, b) for s in sorted(scripts, key=lambda s: -s.stat().st_size) for b in parts]
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        runs = list(pool.map(lambda sb: Resilient(sb[0], sb[1], work / f"w-{sb[1].name}", timeout), todo))
    too_large: list[str] = []
    status = {}
    rank = {"ok": 0, "skipped": 1, "partial": 2}
    for r in sorted(runs, key=lambda r: (r.script.name, r.fixdir.name)):
        conflicts = collect(r.outputs, out / "values", too_large)
        s = status.setdefault(r.script.name, {"status": r.status, "secs": 0.0, "errors": [], "timeouts": [],
                                              "conflicts": []})
        if rank.get(r.status, 3) > rank.get(s["status"], 3):
            s["status"] = r.status
        s["secs"] = round(s["secs"] + r.secs, 1)
        s["errors"] += r.errors
        s["timeouts"] += r.timeouts
        s["conflicts"] += conflicts
    for name, s in status.items():
        log(f"{name}: {s['status']}, {s['secs']:.0f}s, {len(s['errors'])} errors, "
            f"{len(s['timeouts'])} graphs timed out")
    (out / "status.json").write_text(json.dumps({"group": group, "scripts": status, "too_large": too_large},
                                                indent=1, sort_keys=True) + "\n")
    shutil.rmtree(work, ignore_errors=True)
    return 0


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
    o = sub.add_parser("oracles")
    o.add_argument("group")
    o.add_argument("--graphs", required=True)
    o.add_argument("--out", required=True)
    o.add_argument("--timeout", type=float, default=900, help="per script and batch, resumes included, s")
    o.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    loc = sub.add_parser("local")
    sizes(loc)
    loc.add_argument("--out", required=True)
    loc.add_argument("--groups", nargs="*", default=None)
    loc.add_argument("--timeout", type=float, default=900)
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
    if a.cmd == "oracles":
        return run_group(a.group, Path(a.graphs).resolve(), Path(a.out), a.timeout, a.jobs)
    out = Path(a.out)
    graphs_out(out, a)
    for grp in a.groups or sorted(groups()):
        run_group(grp, (out / "graphs").resolve(), out / "groups" / grp, a.timeout, a.jobs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
