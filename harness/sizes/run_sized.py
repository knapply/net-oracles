#!/usr/bin/env python3
"""Generate the golden values of the sized tier.

    python3 sizes/run_sized.py [--tier mid,large|all] [--fixture NAME ...]
        [--oracle NAME ...] [--area NAME ...] [--script WORD ...] [--jobs N]
        [--max-minutes M] [--timeout S] [--force] [--dry-run] [--times FILE]
        [--cpus LIST] [--known DIR] [--shard K/N]

For every sized fixture (gen.py builds them) and every oracle script of
oracles/ whose oracle limits.yaml enables for the fixture's tier,
the existing script runs unchanged on that one fixture, restricted to the
(entry, oracle) pairs sized.admitted() allows: Python scripts through
oracle_driver.py, R scripts in a scratch tree whose manifests hold only
those pairs. A chunk that fails or exceeds its time limit is split in
halves until the culprit entry is isolated; the entry is then recorded as
skipped with the reason: a comparison reports it as "size-limited" instead
of "not run". A skip is in one of three states (sized.skip_state): a size
limit (no result within the time, or out of memory), the tool's rejection
(the tool or the script declined, rejected or failed on the entry), or a
script error: the script failed before it computed any entry (it could not
load, a file it sources is missing, ...), recorded once for the whole chunk.
A failure that escaped the script after an entry started (`tool error`) is
recorded too, and ends the run 1 like on the small corpus. So does a rejection the script
reports (`rejected by the tool`): the plan runs no pair the manifest declares undefined for
the tool (`undefined_on`, `undefined_when`), so a rejection that reaches a pack is one the
manifest does not declare, and on the small corpus an undeclared refusal fails its script
too. Each one is declared with the tool's own message (or the plan is cut with `size_limit`)
before the group passes again. The run ends 1 on a script error, on a script whose tool or environment is
not installed, and when limits.yaml admits no pair at all, so that a group
that checked nothing cannot pass. Results are packed per (oracle,
fixture) in golden-sized/ (see sized.py for the format). The
run resumes: pairs already in a pack are not computed again unless --force.

--max-minutes stops starting new work after that time (chain jobs).
--known DIR: packs of an earlier run (a golden-sized/ tree). A pair that run
recorded as timed out is not tried again and is recorded as skipped with the
earlier reason; its time limit also stops larger fixtures, as in a resumed
run. With NETORACLES_GOLDEN_SIZED_DIR pointing at an empty directory this
regenerates every value an earlier run computed without retrying its
timeouts (the `oracles` workflow does this).
A pair with a committed value (in DIR, or in the packs this run adds to) that runs out of time is run once more
with AGAIN times the limit, since the machine may have been slow; a timeout on another network does not stop it.
The value is lost only when the second run ends without one too, and the reason names both limits.
--again FILE: write each pair that was run once more, with both limits and what came of it (the update keeps it in
the run's record, harness/provenance/runs/).
--shard K/N: only the tier's fixtures K, K + N, K + 2N, ... of their names in order
(gen.tier_names), so that N jobs together cover the tier once (limits.yaml
`hosted_shards`, the `oracles` workflow's split groups). A shard none of whose
fixtures can be built admits no pair and fails.
--show-output also prints the end of every script's output.
--verbose logs every chunk (default: failures and chunks over a minute).
--timeout is the time allowed per entry (default 120 s mid, 600 s large).
--times FILE: time every value
the oracle scripts compute (Python through oracle_driver.py, R through
r_timed.R; SIZES_TIMES) and append the rows to FILE. Leaves
golden-sized/ unchanged and recomputes the pairs the packs hold.
It resumes: (oracle, entry, fixture) rows already in FILE are not timed
again unless --force. Scripts run one at a time, each pinned to one CPU:
--cpus LIST (e.g. 2,6,10) runs that many at once, each on its own CPU from
LIST (default: the last CPU this process may use).
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import queue
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent
sys.path.insert(0, str(HARNESS))
sys.path.insert(0, str(HERE))
sys.path.append(str(HARNESS.parent / "scripts"))

import common  # noqa: E402
import gen  # noqa: E402
import oracle_jobs  # noqa: E402
import run_oracles  # noqa: E402
import sized  # noqa: E402

ORACLES = HARNESS / "oracles"
WORK = HARNESS / "golden-sized-work"
# What a script says of a pair without a value: `  ENTRY on FIXTURE: message` (R: the tool's error),
# `  refused (declared|undeclared): ENTRY on FIXTURE: why` (unit.py) and
# `  declined: ENTRY on FIXTURE: the condition` (oracle_driver.py, unit.R decline).
REJECT = re.compile(r"^\s+(?:(refused) (?:\([a-z]+\)|\[\S+\]): |(declined)(?: \[\S+\])?: )?(\S+) on (\S+): (.*)$")
MEM_GB = float(os.environ.get("SIZES_MEM_GB", "10"))
# oracle_driver.py and r_timed.R print this line to stderr when the script first asks
# applies() and gets TRUE, that is when it starts computing an entry. A failure
# before it is the script's (a script error), unless memory ran out; after it, the tool's.
STARTED = "netoracles-sized: entry started"
# The process ran out of the memory it is given (ulimit -v MEM_GB, or the kernel's OOM
# killer: SIGKILL): a size limit, not an error of the tool or the script.
OUT_OF_MEMORY = re.compile(r"cannot allocate (vector|memory|buffer)|std::bad_alloc|MemoryError|"
                           r"Unable to allocate|out of memory", re.I)
# Lines of stderr that say nothing about the failure.
NOISE = re.compile(r"^(Execution halted|In addition: .*|Warning messages?:.*|Calls: .*)$")
# The names under harness/ that R scripts reach as file.path(root, "NAME", ...) (their `root`
# is the working directory: harness/ in the small tier, the scratch tree here); the tree
# provides its own manifest/, and the fixtures and golden directories come from the
# environment (NETORACLES_FIXTURES_DIR, NETORACLES_GOLDEN_DIR).
R_ROOT_REF = re.compile(r'file\.path\(\s*(?:root|normalizePath\("\."\))\s*,\s*"([^"/]+)"')
R_TREE_OWN = {"manifest", "fixtures", "golden"}


def r_tree_links() -> list[str]:
    """Every name under harness/ that an R oracle script, or a file it sources, reads
    through its root, found in the scripts' text (not a hand-kept list): the scratch
    tree links each, so a script that sources a new helper file still runs here."""
    names = {"derived", "oracles"}
    for f in sorted([*HARNESS.glob("*.R"), *ORACLES.glob("*.R"), *ORACLES.glob("r_lib/*.R")]):
        names |= set(R_ROOT_REF.findall(f.read_text()))
    names -= R_TREE_OWN
    missing = sorted(n for n in names if not (HARNESS / n).exists())
    if missing:
        raise SystemExit(f"run_sized: R scripts read {missing} under harness/, which do not exist")
    return sorted(names)


def stderr_tail(err: str, lines: int = 3, width: int = 300) -> str:
    """The last lines of stderr that say something (more than the last line, which for R
    is mostly "Execution halted"), joined with " / "."""
    keep = [x.strip() for x in err.strip().splitlines()
            if x.strip() and x.strip() != STARTED and not NOISE.match(x.strip())]
    # Paths in the scratch tree are the machine's: keep them relative to the work directory.
    return (" / ".join(keep[-lines:]) or "?").replace(str(WORK), "golden-sized-work")[:width]


def failure(status, err: str) -> tuple[str, str]:
    """(state, reason) of a failed run (not a timeout): `size` when memory ran out,
    `script` when the script failed before it computed any entry, `tool` otherwise.
    The states are sized.skip_state's."""
    oom = [x.strip() for x in err.splitlines() if OUT_OF_MEMORY.search(x)]
    if oom or status in (-9, 137):
        what = oom[-1][:200] if oom else "killed by SIGKILL (the kernel's out-of-memory killer)"
        return "size", f"out of memory (process limit {MEM_GB:g} GB): {what}"
    if STARTED not in err:
        return "script", ("script error: the script failed before it computed any entry "
                          f"(exit {status}): {stderr_tail(err)}")
    return "tool", f"tool error: {stderr_tail(err)}"

lock = threading.Lock()
cpu_pool: "queue.Queue[int] | None" = None    # --times: one CPU per running script
deadline = float("inf")
verbose = False
show_output = False
times_file: str | None = None
MANIFEST: dict = {}
learned: dict[tuple[str, str], float] = {}     # (oracle, entry) -> smallest measure that timed out


def metric(entry: str, n: int, m: int) -> float:
    """The fixture's size in the entry's cost class (sized.measure)."""
    cls = sized.cost_class(MANIFEST[entry]["params"])
    return sized.measure(sized.limits()["classes"][cls], n, m) if cls else 0
report: list[tuple[str, str, int, int, dict]] = []   # oracle, fixture, entries, skipped, reasons


def log(msg: str) -> None:
    print(msg, flush=True)


def scripts_for(oracles: set[str] | None, words: list[str]):
    """(script, oracle names it can serve) for every usable oracle script."""
    enabled = set(sized.limits()["oracles"])
    out = []
    for s in sorted(ORACLES.glob("*_oracle.py")):
        if s.name.endswith("_definition_oracle.py"):
            continue
        name = sized.oracle_name(s)
        if name in enabled and (not oracles or name in oracles):
            out.append((s, {name}))
    areas = list(common.load_manifest_by_area())
    for s in sorted(ORACLES.glob("*.R")):
        if script_areas(s, areas) is None:
            continue    # a script for a particular tool (egor, siena, ...), not an area
        text = s.read_text()
        serves = {o for o in ("igraph", "sna") if re.search(rf"\b{o}\b", text)} & enabled
        serves = serves & oracles if oracles else serves
        if serves:
            out.append((s, serves))
    if words:
        out = [(s, o) for s, o in out if any(w in s.name for w in words)]
    return out


def script_areas(script: Path, areas: list[str]) -> set[str] | None:
    """The manifest areas a script serves, None for every area: what a unit declares in AREA
    (layout_random_networkx_oracle.py: "layout"), or its `# oracle-entries: ORACLE in AREA ...` line,
    or else the area the script is named after.
    A script planned for areas it does not serve writes nothing for their pairs, which then
    reads as a silent decline of the tool."""
    if script.suffix == ".py":
        for node in ast.parse(script.read_text()).body:
            if isinstance(node, ast.Assign) and [getattr(t, "id", None) for t in node.targets] == ["AREA"]:
                declared = ast.literal_eval(node.value)
                if declared is not None:
                    return {declared} if isinstance(declared, str) else set(declared)
    line = run_oracles.ENTRIES_RE.search("\n".join(script.read_text().splitlines()[:10]))
    if line and line.group(2):
        return set(line.group(2).split())
    named = script_area(script, areas)
    return None if named is None else {named}


def script_area(script: Path, areas: list[str]) -> str | None:
    """The one area a script is named after, if any (`core_networkx_oracle.py`,
    `r_core.R`); tool scripts such as networkit_oracle.py serve every area."""
    stem = script.stem.removeprefix("r_").removesuffix("_oracle")
    stem = stem.removesuffix("_networkx").removesuffix("_definition")
    return stem if stem in areas else None


def pairs(manifest: dict, areas_of: dict, meta: dict, name: str, fx, serves: set[str],
          area: set[str] | None, area_filter: list[str]) -> dict[str, list[str]]:
    """{oracle: [entry]} admitted for the fixture, for the oracles a script
    serves (and its areas)."""
    n, m, tier = meta["n"], meta["m"], meta["size"]
    tags = set(meta["tags"]) | {"directed" if meta["directed"] else "undirected"}
    out: dict[str, list[str]] = {o: [] for o in serves}
    for key, spec in manifest.items():
        if area and areas_of[key] not in area:
            continue
        if area_filter and areas_of[key] not in area_filter:
            continue
        if not common.applies(spec, fx) or sized.no_one_answer(spec, meta):
            continue
        for o in serves:
            ospec = spec["oracles"].get(o)
            if ospec is None or not sized.admitted(o, spec, ospec, n, m, tier):
                continue
            if (name in ospec.get("undefined_on", []) or tags & set(ospec.get("undefined_when", []))
                    or ("only_on" in ospec and name not in ospec["only_on"])):
                continue
            out[o].append(key)
    return {o: v for o, v in out.items() if v}


def unserved_pairs(manifest: dict, areas_of: dict, meta: dict, name: str, fx, scripts: list,
                   served_areas: dict, area_filter: list[str]) -> list[str]:
    """The admitted pairs of a fixture that no oracle script serves ("ORACLE FIXTURE: entries"):
    planned comparisons nothing would ever run."""
    out = []
    for o in sorted({o for _, serves in scripts for o in serves}):
        every = pairs(manifest, areas_of, meta, name, fx, {o}, None, area_filter).get(o, [])
        reached = [served_areas[s] for s, serves in scripts if o in serves]
        lost = [k for k in every if not any(a is None or areas_of[k] in a for a in reached)]
        if lost:
            out.append(f"{o} {name}: {', '.join(lost)}")
    return out


class Task:
    def __init__(self, script: Path, fixture: str, tier: str, wanted: dict[str, list[str]],
                 timeout: float, manifests: dict, n: int, m: int):
        self.script, self.fixture, self.tier = script, fixture, tier
        self.n, self.m = n, m
        self.wanted = wanted
        self.planned = {o: list(vs) for o, vs in wanted.items()}    # wanted loses the pairs not started
        self.timeout = timeout
        self.manifests = manifests          # file stem -> its entries
        self.id = f"{fixture}/{script.stem}"
        self.dir = WORK / fixture / script.stem
        self.skipped: dict[str, dict[str, str]] = {o: {} for o in wanted}
        self.unavailable = ""
        self.script_errors: list[str] = []  # reasons of the script errors (sized.skip_state)
        self.tool_failures: list[str] = []  # entries whose failure escaped the script (`tool error`)
        self.rejections: list[str] = []     # entries the tool rejected on an input the manifest does not declare
        self.n_runs = 0
        self.told: int | None = None        # pairs with a value or a reason once the run is folded (pack_task)
        self.cut = False                    # stopped at the job's deadline, its pairs left for a rerun
        self.source_sha = None              # real networks: sha256 of the pinned source file
        self.graph_sha = None               # sha256 of the network itself (sized.graph_digest)
        self.tags: set[str] = set()         # the fixture's structure tags (meta.json)
        self.committed: set[tuple[str, str]] = set()    # (oracle, entry) pairs with a committed value (once_more)


def prepare(task: Task, admit: dict[str, list[str]], tag: str) -> tuple[list[str], dict, Path]:
    """Command, environment, and cwd for one run of the script on `admit`."""
    d = task.dir / tag
    shutil.rmtree(d, ignore_errors=True)
    (d / "fixtures").mkdir(parents=True)
    os.symlink(gen.OUT / task.fixture, d / "fixtures" / task.fixture)
    env = dict(os.environ, NETORACLES_FIXTURES_DIR=str(d / "fixtures"),
               NETORACLES_GOLDEN_DIR=str(task.dir / "golden"), PYTHONHASHSEED="0",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", **run_oracles.CPU_KERNEL)
    if times_file:
        env["SIZES_TIMES"] = str(task.dir / "times.jsonl")
    for o in set(task.wanted) | ({"igraph", "sna"} if task.script.suffix == ".R" else set()):
        (task.dir / "golden" / o).mkdir(parents=True, exist_ok=True)   # R writes VERSION there
    cmd, why = run_oracles.interpreter(task.script)
    if cmd is None:
        task.unavailable = why
        return [], env, d
    if task.script.suffix == ".R":
        tree = d / "tree"
        (tree / "manifest").mkdir(parents=True)
        for name in r_tree_links():
            os.symlink(HARNESS / name, tree / name)
        for stem, entries in task.manifests.items():
            kept = {}
            for key, spec in entries.items():
                oracles = {o: b for o, b in spec["oracles"].items()
                           if key in admit.get(o.split("/")[0], ())}
                if oracles:
                    kept[key] = dict(spec, oracles=oracles)
            (tree / "manifest" / f"{stem}.yaml").write_text(
                yaml.safe_dump(kept, sort_keys=False) if kept else "{}\n")
        # r_timed.R runs the script unchanged and prints STARTED (and times its calls
        # with SIZES_TIMES set).
        return cmd + [str(HERE / "r_timed.R"), str(task.script)], env, tree
    (d / "admit.json").write_text(json.dumps(admit))
    env["SIZES_ADMIT"] = str(d / "admit.json")
    return cmd + [str(HERE / "oracle_driver.py"), str(task.script)], env, HARNESS


def collect_times(task: Task) -> None:
    """--times: move the rows the script's run wrote into the times file."""
    part = task.dir / "times.jsonl"
    if not times_file or not part.exists():
        return
    text = part.read_text()
    part.unlink()
    good, bad = [], 0
    for line in text.splitlines():
        try:
            r = json.loads(line)
            ok = (all(isinstance(r.get(k), str) and r[k] for k in ("oracle", "entry", "fixture"))
                  and isinstance(r.get("seconds"), (int, float)) and r["entry"] in MANIFEST)
        except (ValueError, AttributeError):
            ok = False
        if ok:
            good.append(json.dumps({k: r[k] for k in ("oracle", "entry", "fixture", "seconds")}))
        else:
            bad += 1
    if bad:
        log(f"  {task.id}: {bad} malformed timing rows dropped")
    if good:
        with lock, open(times_file, "a") as f:
            f.write("".join(g + "\n" for g in good))


def timed_pairs(path: str) -> set[tuple[str, str, str]]:
    """(oracle, entry, fixture) rows already in the times file."""
    out = set()
    if Path(path).exists():
        for line in Path(path).read_text().splitlines():
            if line.strip():
                r = json.loads(line)
                out.add((r["oracle"], r["entry"], r["fixture"]))
    return out


def decline(said: str, spec: dict | None = None) -> str:
    """The record of a pair the script ran and wrote nothing for: the condition it declined on, as
    oracle_driver.py traced it or the R script gave it (unit.R decline), else unexplained, which is a
    script error (sized.skip_state) and fails the group. A script that tests on the network itself
    whether the value is unique says `no one answer: WHY`: a reason, where the entry (`spec`) declares
    `uniqueness`; anywhere else it is a condition like any other."""
    if said.startswith("no one answer: ") and (spec or {}).get("uniqueness"):
        return said
    return f"declined: {said}" if said else sized.UNEXPLAINED


def have_golden(task: Task, oracle: str, variant: str) -> bool:
    return (task.dir / "golden" / oracle / task.fixture / f"{variant}.csv").exists()


def spec_of(task: Task, entry: str) -> dict:
    return next((es[entry] for es in task.manifests.values() if entry in es), {})


# The pairs known to run past the tier's limit on some hosted CPUs and not on others
# (scripts/oracle_jobs.py SLOW_ON_HOSTED) get this many times the limit, so that whether a run
# computes their value does not depend on the machine it lands on; each runs by itself from the
# start, so that it takes no other pair's time and no other pair runs twice for it. sna's triad
# census on mid_plc_dir_4000 ran past 660 s alone on two machines: 20 times 120 s is 40 minutes.
SLOW_FACTOR = 20
AGAIN = 3       # times the limit, for the second run of a pair that has a committed value
again: list[dict] = []      # each second run (--again)


def allowance(task: Task, todo: dict[str, list[str]]) -> float:
    """Seconds the pairs of one chunk may take together."""
    return sum(task.timeout * (SLOW_FACTOR if (o, task.fixture, v) in oracle_jobs.SLOW_ON_HOSTED else 1)
               for o, vs in todo.items() for v in vs)


def once_more(task: Task, oracle: str, entry: str, limit: float, depth: int) -> None:
    """The second run of a pair that has a committed value and ran out of time."""
    first = f"no result within {limit:.0f} s"
    log(f"  {task.id}: {oracle} {entry} has a committed value and gave {first}; run once more with {AGAIN} times the limit")
    t0 = time.monotonic()
    run_chunk(task, {oracle: [entry]}, depth + 1, AGAIN)
    secs = time.monotonic() - t0
    if have_golden(task, oracle, entry):
        end = f"a value after {secs:.0f} s"
    else:
        then = task.skipped[oracle].get(entry, "the job's time ended before the second run did")
        end = task.skipped[oracle][entry] = f"{first}; run once more: {then}"
    with lock:
        again.append({"oracle": oracle, "fixture": task.fixture, "entry": entry, "first": first,
                      "limit": round(min(7200, AGAIN * limit)), "end": end})
    log(f"  {task.id}: {oracle} {entry}, the second run: {end}")


def run_chunk(task: Task, admit: dict[str, list[str]], depth: int = 0, times: int = 1) -> None:
    """Runs the script on the pairs in `admit`, with `times` the limit; on failure splits them.
    A pair of SLOW_ON_HOSTED runs by itself, after the others."""
    todo = {o: [v for v in vs] for o, vs in admit.items() if vs}
    if not todo or task.unavailable:
        return
    count = sum(len(v) for v in todo.values())
    slow = [(o, v) for o, vs in todo.items() for v in vs if (o, task.fixture, v) in oracle_jobs.SLOW_ON_HOSTED]
    if slow and count > 1:
        run_chunk(task, {o: [v for v in vs if (o, v) not in slow] for o, vs in todo.items()}, depth, times)
        for o, v in slow:
            run_chunk(task, {o: [v]}, depth, times)
        return
    if time.monotonic() > deadline:
        task.cut = True
        return
    tag = f"run{task.n_runs}"
    task.n_runs += 1
    cmd, env, cwd = prepare(task, todo, tag)
    if not cmd:
        return
    limit = min(7200, times * (60 + allowance(task, todo)))
    # No chunk outlives the job's own deadline by more than a minute: the job
    # pushes its packs only when this script ends.
    limit = min(limit, max(60.0, deadline - time.monotonic() + 60))
    cpu = cpu_pool.get() if cpu_pool else None
    if cpu is not None:
        cmd = ["taskset", "-c", str(cpu)] + cmd
    t0 = time.monotonic()
    try:
        cap_kb = int(MEM_GB * 2**20)
        p = subprocess.run(["bash", "-c", f'ulimit -v {cap_kb}; exec "$@"', "--"] + cmd,
                           cwd=cwd, env=env, capture_output=True, text=True, timeout=limit)
        status, out, err = p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired as e:
        status = "timeout"
        out = (e.stdout or b"").decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = ""
    secs = time.monotonic() - t0
    if cpu is not None:
        cpu_pool.put(cpu)
    collect_times(task)
    shutil.rmtree(task.dir / tag, ignore_errors=True)
    if status == "timeout" and time.monotonic() >= deadline:
        task.cut = True
        log(f"  {task.id}: {count} pairs stopped at the job's deadline (not recorded; rerun resumes)")
        return
    if status == 3:
        task.unavailable = "tool not installed"
        return
    rejected, declined = {}, {}
    # The R scripts' loop reports a tool's error on stderr ("  entry on fixture: message").
    for line in (out + err if task.script.suffix == ".R" else out).splitlines():
        m = REJECT.match(line)
        if m and m.group(4) == task.fixture:
            (declined if m.group(2) else rejected)[m.group(3)] = m.group(5)[:240 if m.group(2) else 160]
    failed = status != 0
    if show_output:
        for line in (out + err).splitlines()[-40:]:
            log(f"      | {line[:200]}")
    elif failed and err.strip():
        for line in err.strip().splitlines()[-12:]:
            log(f"      | {line[:200]}")
    if failed or verbose or secs > 60:
        log(f"  {task.id}: {count} pairs, {secs:.0f}s, "
            f"{'ok' if not failed else ('timeout' if status == 'timeout' else f'exit {status}')}"
            f"{'' if depth == 0 else f' (split level {depth})'}")
    for o, vs in todo.items():
        for v in vs:
            if v in rejected and not have_golden(task, o, v):
                task.skipped[o][v] = (
                    f"out of memory (process limit {MEM_GB:g} GB): {rejected[v]}"
                    if OUT_OF_MEMORY.search(rejected[v]) else f"rejected by the tool: {rejected[v]}")
                if sized.skip_state(task.skipped[o][v]) == "tool":
                    # the plan left out every pair the manifest declares undefined for this tool
                    # (plan_pairs), so this refusal is undeclared
                    task.rejections.append(f"{o} {v}: {rejected[v]}")
    if not failed:
        for o, vs in todo.items():
            for v in vs:
                if not have_golden(task, o, v) and v not in task.skipped[o]:
                    task.skipped[o][v] = decline(declined.get(v, ""), spec_of(task, v))
        return
    state, why = failure(status, err) if status != "timeout" else ("size", "")
    if status != "timeout" and STARTED not in err:
        # Failed before any entry started (loading the script or the fixture): the same
        # for every pair of the chunk, so it is recorded once for all of them instead of
        # being split down to single entries that each fail the same way.
        for o, vs in todo.items():
            for v in vs:
                if not have_golden(task, o, v) and v not in task.skipped[o]:
                    task.skipped[o][v] = why
        if state == "script":
            task.script_errors.append(why)
            log(f"  {task.id}: SCRIPT ERROR on {count} pairs: {why}")
        return
    if count == 1:
        o, v = next((o, vs[0]) for o, vs in todo.items() if vs)
        if not have_golden(task, o, v):
            # a pair of SLOW_ON_HOSTED has had SLOW_FACTOR times the limit already
            if (status == "timeout" and times == 1 and (o, v) in task.committed
                    and (o, task.fixture, v) not in oracle_jobs.SLOW_ON_HOSTED):
                once_more(task, o, v, limit, depth)
            elif status == "timeout":
                task.skipped[o][v] = f"no result within {limit:.0f} s"
                if teaches_size(task.tags):
                    with lock:
                        here = metric(v, task.n, task.m)
                        learned[(o, v)] = min(learned.get((o, v), here), here)
            else:
                task.skipped[o][v] = why
                if why.startswith("tool error"):
                    task.tool_failures.append(f"{o} {v}: {why}")
        return
    flat = [(o, v) for o, vs in todo.items() for v in vs if not have_golden(task, o, v)
            and v not in task.skipped[o]]
    if not flat:
        return
    half = len(flat) // 2 or 1
    for part in (flat[:half], flat[half:]):
        sub: dict[str, list[str]] = {}
        for o, v in part:
            sub.setdefault(o, []).append(v)
        run_chunk(task, sub, depth + 1)


# Inputs on which a search can run forever whatever their size: with negative lengths a
# shortest-path search need not settle (NetworKit's all-pairs search did not end on
# real_small_senate_month in 60 s, nor on four 1,000 to 10,000 node real networks with
# negative weights in 180 s, while it finished on larger networks without them). A timeout
# there says nothing about larger inputs, so it is recorded for its pair only.
NOT_A_SIZE_EFFECT = {"negative_weights"}


def teaches_size(tags: set[str]) -> bool:
    """Whether a timeout on a fixture with these tags may stop the entry on larger fixtures."""
    return not (tags & NOT_A_SIZE_EFFECT)


def still_planned(oracle: str, entry: str, name: str, meta: dict) -> bool:
    """Whether the current manifest still asks `oracle` for `entry` on the fixture of `meta`
    (not declared undefined for it by name or by tag, not left out by only_on)."""
    ospec = (MANIFEST.get(entry, {}).get("oracles") or {}).get(oracle)
    if not isinstance(ospec, dict):
        return False
    tags = set(meta.get("tags", [])) | {"directed" if meta.get("directed") else "undirected"}
    return not (name in (ospec.get("undefined_on") or []) or tags & set(ospec.get("undefined_when") or [])
                or ("only_on" in ospec and name not in ospec["only_on"]))


def silence(why: str) -> bool:
    """Whether a skip record says only that the script wrote nothing: with the condition it fell on
    (`declined: ...`) or with none (sized.UNEXPLAINED). Neither is a declared reason or a limit."""
    return why.startswith("declined") or why == sized.UNEXPLAINED


NO_CASE = "the script has no case for this entry"       # oracle_driver.py _guard


def merge_skips(old: dict[str, str], new: dict[str, str]) -> dict[str, str]:
    """The skip records of a pack after one more script ran: the newer reason, but "wrote nothing"
    (silence) never replaces a reason, since several scripts serve one tool and one that has no
    code for a pair knows nothing about why the other gave none; nor does a script without a case
    for the entry replace the condition the script with one fell on."""
    return {**old, **{k: v for k, v in new.items()
                      if k not in old or not silence(v) or silence(old[k]) and NO_CASE not in v}}


def silent(oracle: str, fixture: str, entries) -> list[str]:
    """The pairs of a finished pack without a value, a declared reason or a limit among `entries`:
    every script of the tool ran and wrote nothing (silence), or the pack holds no record."""
    pack = sized.read_pack(oracle, fixture, sized.GOLDEN_SIZED) or {"entries": {}, "skipped": {}}
    return sorted(k for k in entries
                  if k not in pack["entries"] and silence(pack["skipped"].get(k, "declined")))


def pack_task(task: Task, modes: dict, tier_meta: dict) -> None:
    """Folds the golden files and skip records of a finished task into the
    packs of its oracles."""
    task.told = task.told or 0
    # A tool none of whose pairs was started (each is over a time limit learned on a smaller fixture)
    # is no longer in task.wanted, and its reasons are packed all the same.
    left = {o: [] for o, why in task.skipped.items() if why and o not in task.wanted}
    for oracle, variants in {**left, **task.wanted}.items():
        gdir = task.dir / "golden" / oracle / task.fixture
        entries, skipped = {}, dict(task.skipped[oracle])
        for v in variants:
            vals = sized.read_csv(gdir / f"{v}.csv")
            if vals is None:
                continue
            entries[v] = sized.record(sized.canonical(vals, modes[v]))
            skipped.pop(v, None)
        task.told += len(entries) + sum(not w.startswith(sized.UNEXPLAINED) for w in skipped.values())
        vf = task.dir / "golden" / oracle / "VERSION"
        version = vf.read_text().strip() if vf.exists() else ""
        with lock:
            old = sized.read_pack(oracle, task.fixture, sized.GOLDEN_SIZED) or {
                "entries": {}, "skipped": {}}
            if sized.stale(old, task.source_sha, task.graph_sha):
                old = {"entries": {}, "skipped": {}}
            merged_entries = {**old["entries"], **entries}
            merged_skipped = {k: v for k, v in merge_skips(old["skipped"], skipped).items()
                              if k not in merged_entries}
            if entries or skipped or old["entries"]:
                sized.write_pack(oracle, task.fixture, version or old.get("version") or "unknown",
                                 merged_entries, merged_skipped, source_sha256=task.source_sha,
                                 graph_sha256=task.graph_sha)
                sized._cache.pop((oracle, task.fixture), None)
        reasons: dict[str, int] = {}
        for why in skipped.values():
            key = re.sub(r"\d+", "N", why)[:90]
            reasons[key] = reasons.get(key, 0) + 1
        with lock:
            report.append((oracle, task.fixture, len(entries), len(skipped), reasons))
    shutil.rmtree(task.dir, ignore_errors=True)


def main(argv: list[str]) -> int:
    global deadline, verbose, show_output, times_file, cpu_pool
    if {"-h", "--help"} & set(argv):
        print(__doc__.strip())
        return 0
    tier, fixtures, oracles, areas, words = "all", [], set(), [], []
    jobs, max_minutes, timeout, force, dry = os.cpu_count() or 2, None, None, False, False
    cpus: list[int] = []
    known: Path | None = None
    again_file: Path | None = None
    shard: tuple[int, int] | None = None
    it = iter(argv)
    for a in it:
        if a == "--tier":
            tier = next(it)
        elif a == "--fixture":
            fixtures.append(next(it))
        elif a == "--oracle":
            oracles.add(next(it))
        elif a == "--area":
            areas.append(next(it))
        elif a == "--script":
            words.append(next(it))
        elif a == "--jobs":
            jobs = int(next(it))
        elif a == "--max-minutes":
            max_minutes = float(next(it))
        elif a == "--timeout":
            timeout = float(next(it))
        elif a == "--force":
            force = True
        elif a == "--times":
            times_file = str(Path(next(it)).resolve())
        elif a == "--cpus":
            cpus = [int(c) for c in next(it).split(",") if c.strip()]
        elif a == "--known":
            known = Path(next(it))
        elif a == "--again":
            again_file = Path(next(it))
        elif a == "--shard":
            k, _, n = next(it).partition("/")
            shard = (int(k), int(n))
            if not 1 <= shard[0] <= shard[1]:
                log(f"--shard {k}/{n}: K must be 1 to N")
                return 2
        elif a == "--dry-run":
            dry = True
        elif a == "--verbose":
            verbose = True
        elif a == "--show-output":
            show_output = verbose = True
    done: set[tuple[str, str, str]] = set()
    if times_file:
        cpus = cpus or [max(os.sched_getaffinity(0))]
        cpu_pool = queue.Queue()
        for c in cpus:
            cpu_pool.put(c)
        jobs = len(cpus)
        done = set() if force else timed_pairs(times_file)
    if max_minutes:
        deadline = time.monotonic() + max_minutes * 60
    t0 = time.monotonic()
    if shard:
        share = gen.tier_names(tier)[shard[0] - 1::shard[1]]
        fixtures = [f for f in share if not fixtures or f in fixtures]
        log(f"shard {shard[0]}/{shard[1]}: {', '.join(fixtures) or 'no fixture'}")
        if not fixtures:
            log("FAILED: the shard holds no fixture of the tier")
            return 1
    names = gen.ensure(tier, only=fixtures or None)
    log(f"fixtures: {len(names)}")
    manifests = common.load_manifest_by_area()
    manifest = {k: v for entries in manifests.values() for k, v in entries.items()}
    MANIFEST.update(manifest)
    fixture_dims: dict[str, tuple[int, int]] = {}
    fixture_sha: dict[str, str | None] = {}
    graph_sha: dict[str, str] = {}
    fixture_meta: dict[str, dict] = {}
    areas_of = {k: a for a, entries in manifests.items() for k in entries}
    area_names = list(manifests)
    modes = {k: v.get("compare", "values") for k, v in manifest.items()}
    common.FIXTURES = gen.OUT
    scripts = scripts_for(oracles, words)
    served_areas = {s: script_areas(s, area_names) for s, _ in scripts}
    tasks = []
    unserved: list[str] = []    # admitted pairs that no oracle script serves
    admitted = 0        # pairs the plan admits, before a resumed run drops the done ones
    for name in names:
        meta = json.loads((gen.OUT / name / "meta.json").read_text())
        fixture_dims[name] = (meta["n"], meta["m"])
        fixture_meta[name] = meta
        fixture_sha[name] = meta.get("source_sha256")
        graph_sha[name] = sized.graph_digest(meta["n"], meta["directed"], meta["weighted"],
                                             (gen.OUT / name / "edges.csv").read_bytes())
        fx = common.Fixture(name, meta["n"], meta["directed"], meta["weighted"],
                            meta["tags"], [], [], [0.0] if meta["weighted"] else None)
        per = timeout or (120 if meta["size"] == "mid" else 600)
        if not words:
            unserved += unserved_pairs(manifest, areas_of, meta, name, fx, scripts, served_areas, areas)
        for script, serves in scripts:
            area = served_areas[script]
            if areas and area is not None and not area & set(areas):
                continue
            wanted = pairs(manifest, areas_of, meta, name, fx, serves, area, areas)
            admitted += sum(len(v) for v in wanted.values())
            if times_file:
                wanted = {o: [v for v in vs if (o, v, name) not in done]
                          for o, vs in wanted.items()}
                wanted = {o: v for o, v in wanted.items() if v}
            elif not force:
                for o in list(wanted):
                    have = sized.read_pack(o, name, sized.GOLDEN_SIZED)
                    if have and not sized.stale(have, meta.get("source_sha256"), graph_sha[name]):
                        wanted[o] = [v for v in wanted[o] if v not in have["entries"]
                                     and v not in have["skipped"]]
                wanted = {o: v for o, v in wanted.items() if v}
            if not wanted:
                continue
            ms = {a: e for a, e in manifests.items() if not area or a in area}
            tasks.append(Task(script, name, meta["size"], wanted, per, ms, meta["n"], meta["m"]))
            tasks[-1].source_sha, tasks[-1].graph_sha = meta.get("source_sha256"), graph_sha[name]
            tasks[-1].tags = set(meta.get("tags", []))
    for line in unserved:
        log(f"FAILED no script: {line}")
    total = sum(len(v) for t in tasks for v in t.wanted.values())
    log(f"{len(tasks)} script runs, {total} (entry, oracle, fixture) pairs")
    if not admitted:
        # A group that admits nothing checks nothing: it must not pass (an oracle whose
        # functions have no cost class in limits.yaml, a tool no script serves, ...).
        log(f"FAILED: limits.yaml admits no (entry, oracle, fixture) pair for "
            f"oracles {sorted(oracles) or 'all'}, tier {tier}")
        return 1
    if dry:
        by: dict[str, int] = {}
        for t in tasks:
            for o, v in t.wanted.items():
                by[f"{o}/{t.fixture}"] = by.get(f"{o}/{t.fixture}", 0) + len(v)
        for k, v in sorted(by.items()):
            log(f"  {k}: {v}")
        return 0
    # Smallest fixtures first, so that an entry that times out on one is not
    # tried on the larger ones (`learned`); mid before large.
    tasks.sort(key=lambda t: (t.tier == "large", t.n + t.m,
                              -sum(len(v) for v in t.wanted.values())))
    committed: set[tuple[str, str, str]] = set()        # (oracle, fixture, entry) with a value
    timed_out: dict[tuple[str, str, str], str] = {}     # (oracle, fixture, entry) -> reason (--known)
    for root in [sized.GOLDEN_SIZED] + ([known] if known else []):
        for p in sorted(root.glob("*/*.json.gz")):
            pack = sized.read_pack(p.parent.name, p.name.removesuffix(".json.gz"), root)
            if sized.stale(pack, fixture_sha.get(pack["fixture"]), graph_sha.get(pack["fixture"])):
                continue            # computed on another file than the pinned one
            dims = fixture_dims.get(pack["fixture"])
            committed.update((pack["oracle"], pack["fixture"], v) for v in pack["entries"])
            for v, why in pack["skipped"].items():
                if why.startswith("no result within") and dims and v in MANIFEST:
                    if (not teaches_size(set(fixture_meta[pack["fixture"]].get("tags", [])))
                            or not still_planned(pack["oracle"], v, pack["fixture"], fixture_meta[pack["fixture"]])):
                        # the manifest now declares the input undefined for this tool (a search
                        # that never ends on negative lengths is no size limit): it teaches nothing
                        # about larger inputs, and the pair is not run again
                        continue
                    key = (pack["oracle"], v)
                    learned[key] = min(learned.get(key, float("inf")), metric(v, *dims))
                    if root == known:
                        timed_out[(pack["oracle"], pack["fixture"], v)] = why
    shutil.rmtree(WORK, ignore_errors=True)

    unstarted: list[Task] = []
    unavailable: list[str] = []

    def work(task: Task) -> None:
        if time.monotonic() > deadline:
            with lock:
                unstarted.append(task)
            return
        task.committed = {(o, v) for o, vs in task.wanted.items() for v in vs if (o, task.fixture, v) in committed}
        for o in list(task.wanted):
            keep = []
            for v in task.wanted[o]:
                if (o, v) in task.committed:
                    keep.append(v)
                elif (o, task.fixture, v) in timed_out:
                    task.skipped[o][v] = timed_out[(o, task.fixture, v)]
                elif metric(v, task.n, task.m) >= learned.get((o, v), float("inf")):
                    task.skipped[o][v] = ("no result within the time limit on a smaller "
                                          "fixture (not run here)")
                else:
                    keep.append(v)
            task.wanted[o] = keep
        task.wanted = {o: v for o, v in task.wanted.items() if v}
        run_chunk(task, task.wanted)
        if task.unavailable:
            log(f"  {task.id}: skipped ({task.unavailable})")
            with lock:
                unavailable.append(f"{task.id}: {task.unavailable}")
            shutil.rmtree(task.dir, ignore_errors=True)
            return
        if not times_file:
            pack_task(task, modes, {})

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        list(pool.map(work, tasks))
    # A task the time budget ended before it started ran nothing, so nothing it was to compute has
    # failed: each of its pairs is recorded as "not attempted", never left to look lost
    # (oracle_jobs.carry_over keeps the committed value of such a pair).
    for task in unstarted:
        for o, vs in task.wanted.items():
            for v in vs:
                task.skipped[o][v] = (f"not attempted: the job's time budget of {max_minutes:g} min "
                                      f"ended before {task.script.name} ran on this fixture")
        if not times_file:
            pack_task(task, modes, {})
    if unstarted:
        log(f"{len(unstarted)} script run(s) not started: time budget of {max_minutes:g} min used up")
    shutil.rmtree(WORK, ignore_errors=True)
    agg: dict[tuple[str, str], list] = {}
    for o, f, e, k, reasons in report:
        row = agg.setdefault((o, f), [0, 0, {}])
        row[0] += e
        row[1] += k
        for r, c in reasons.items():
            row[2][r] = row[2].get(r, 0) + c
    for (o, f), (e, k, reasons) in sorted(agg.items()):
        log(f"packed {o}/{f}: +{e} entries, +{k} skipped")
    why: dict[tuple[str, str], int] = {}
    for (o, f), (e, k, reasons) in agg.items():
        for r, c in reasons.items():
            why[(o, r)] = why.get((o, r), 0) + c
    for (o, r), c in sorted(why.items(), key=lambda kv: -kv[1])[:40]:
        log(f"skipped {c:>4} {o}: {r}")
    if again_file:
        again_file.write_text(json.dumps(sorted(again, key=lambda r: (r["oracle"], r["fixture"], r["entry"])), indent=1) + "\n")
    log(f"done in {(time.monotonic() - t0) / 60:.1f} min")
    ran: dict[tuple[str, str], set[str]] = {}
    for t in tasks:
        for o, vs in t.planned.items():
            ran.setdefault((o, t.fixture), set()).update(vs)
    quiet = [] if times_file else [f"{o} {f}: {k}" for (o, f), ks in sorted(ran.items())
                                   for k in silent(o, f, ks)]
    return max(verdict(tasks, unavailable, unserved, quiet), 0 if times_file else unreported(tasks))


def unreported(tasks: list[Task]) -> int:
    """1, with one sentence, when fewer script runs reported than the plan started: a run reports when at
    least one of its pairs has a value or a reason."""
    lost = [t for t in tasks if not t.told and not t.unavailable and not t.cut]
    if not lost:
        return 0
    log(f"FAILED: {len(tasks)} script runs were planned and {len(tasks) - len(lost)} reported a value or a reason; "
        f"nothing came from {', '.join(t.id for t in lost[:5])}{' ...' if len(lost) > 5 else ''}")
    return 1


def verdict(tasks: list[Task], unavailable: list[str], unserved: list[str] = (),
            quiet: list[str] = ()) -> int:
    """1 when a script did not run: it failed before computing any entry (a script
    error, sized.skip_state) or its tool or environment is not installed; and 1 when a
    failure escaped the script after an entry started (`tool error`): on the small corpus
    such a failure fails the script and its group, and here it does too, so that every one is
    explained (the input declared undefined for the tool in the manifest, or the tool's
    refusal caught by the script and printed as a rejection) instead of passing as the
    tool's (review B7: 17 NetworkX entries on real_mid_copenhagen raised on negative
    lengths because the plan admitted an input the manifest declared undefined by fixture
    name only); and 1 when the tool rejected an input and the script reported it
    (`rejected by the tool`): the plan runs no pair the manifest declares undefined for the
    tool, so the rejection is undeclared, as 16 of R igraph were in the committed packs
    (negative weights taken as lengths, negative cycles, parallel edges under Barrat's
    clustering, one ARPACK run that did not converge) until each was declared. The skip is
    recorded either way. A size limit (time, memory) is recorded and does not fail.
    1 also when an admitted pair has no script at all (`unserved`), and when a pair ended with
    neither a value nor a reason (`quiet`: the scripts ran and wrote nothing for it, 867 pairs of
    the packs before each was answered or declared)."""
    errors = [(t.id, why) for t in tasks for why in t.script_errors]
    silent: dict[str, list[str]] = {}       # one line a script for the pairs it said nothing of
    for tid, why in errors:
        if sized.UNEXPLAINED in why:
            silent.setdefault(tid.rpartition("/")[2], []).append(f"{tid.rpartition('/')[0]} {why.split(':')[0]}")
        else:
            log(f"FAILED script error {tid}: {why}")
    for script, which in sorted(silent.items()):
        log(f"FAILED script error {script}: {len(which)} pair(s) {sized.UNEXPLAINED}: "
            f"{'; '.join(which[:5])}{' ...' if len(which) > 5 else ''}")
    uncaught = [(t.id, why) for t in tasks for why in t.tool_failures]
    for tid, why in uncaught:
        log(f"FAILED uncaught tool failure {tid}: {why}")
    undeclared = [(t.id, why) for t in tasks for why in t.rejections]
    for tid, why in undeclared:
        log(f"FAILED undeclared rejection {tid}: {why} (declare the input undefined for the tool in the "
            f"manifest, with the tool's message)")
    for line in unavailable:
        log(f"FAILED not installed {line}")
    for line in quiet:
        log(f"FAILED silent {line}: the script wrote no value and no refusal of the tool (make it answer, or "
            f"declare the input undefined for the tool in the manifest)")
    if errors or unavailable or uncaught or undeclared or unserved or quiet:
        log(f"FAILED: {len(errors)} script error(s), {len(uncaught)} uncaught tool failure(s), "
            f"{len(undeclared)} undeclared rejection(s), {len(unavailable)} script(s) not installed, "
            f"{len(unserved)} oracle and fixture pair(s) with entries no script serves, "
            f"{len(quiet)} silent pair(s)")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
