#!/usr/bin/env python3
"""Generate the golden values of the sized tier.

    python3 sizes/run_sized.py [--tier mid,large|all] [--fixture NAME ...]
        [--oracle NAME ...] [--area NAME ...] [--script WORD ...] [--jobs N]
        [--max-minutes M] [--timeout S] [--force] [--dry-run] [--times FILE]
        [--cpus LIST] [--known DIR]

For every sized fixture (gen.py builds them) and every oracle script of
oracles/ whose oracle limits.yaml enables for the fixture's tier,
the existing script runs unchanged on that one fixture, restricted to the
(entry, oracle) pairs sized.admitted() allows: Python scripts through
oracle_driver.py, R scripts in a scratch tree whose manifests hold only
those pairs. A chunk that fails or exceeds its time limit is split in
halves until the culprit entry is isolated; the entry is then recorded as
skipped with the reason (timeout, tool error): a comparison reports it as
"size-limited" instead of "not run". Results are packed per (oracle,
fixture) in golden-sized/ (see sized.py for the format). The
run resumes: pairs already in a pack are not computed again unless --force.

--max-minutes stops starting new work after that time (chain jobs).
--known DIR: packs of an earlier run (a golden-sized/ tree). A pair that run
recorded as timed out is not tried again and is recorded as skipped with the
earlier reason; its time limit also stops larger fixtures, as in a resumed
run. With NETORACLES_GOLDEN_SIZED_DIR pointing at an empty directory this
regenerates every value an earlier run computed without retrying its
timeouts (the `oracles` workflow does this).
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

import common  # noqa: E402
import gen  # noqa: E402
import run_oracles  # noqa: E402
import sized  # noqa: E402

ORACLES = HARNESS / "oracles"
WORK = HARNESS / "golden-sized-work"
REJECT = re.compile(r"^\s+(\S+) on (\S+): (.*)$")
MEM_GB = float(os.environ.get("SIZES_MEM_GB", "10"))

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
        if script_area(s, areas) is None:
            continue    # a script for a particular tool (egor, siena, ...), not an area
        text = s.read_text()
        serves = {o for o in ("igraph", "sna") if re.search(rf"\b{o}\b", text)} & enabled
        serves = serves & oracles if oracles else serves
        if serves:
            out.append((s, serves))
    if words:
        out = [(s, o) for s, o in out if any(w in s.name for w in words)]
    return out


def script_area(script: Path, areas: list[str]) -> str | None:
    """The one area a script is named after, if any (`core_networkx_oracle.py`,
    `r_core.R`); tool scripts such as networkit_oracle.py serve every area."""
    stem = script.stem.removeprefix("r_").removesuffix("_oracle")
    stem = stem.removesuffix("_networkx").removesuffix("_definition")
    return stem if stem in areas else None


def pairs(manifest: dict, areas_of: dict, meta: dict, name: str, fx, serves: set[str],
          area: str | None, area_filter: list[str]) -> dict[str, list[str]]:
    """{oracle: [entry]} admitted for the fixture, for the oracles a script
    serves (and its area)."""
    n, m, tier = meta["n"], meta["m"], meta["size"]
    tags = set(meta["tags"]) | {"directed" if meta["directed"] else "undirected"}
    out: dict[str, list[str]] = {o: [] for o in serves}
    for key, spec in manifest.items():
        if area and areas_of[key] != area:
            continue
        if area_filter and areas_of[key] not in area_filter:
            continue
        if not common.applies(spec, fx):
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


class Task:
    def __init__(self, script: Path, fixture: str, tier: str, wanted: dict[str, list[str]],
                 timeout: float, manifests: dict, n: int, m: int):
        self.script, self.fixture, self.tier = script, fixture, tier
        self.n, self.m = n, m
        self.wanted = wanted
        self.timeout = timeout
        self.manifests = manifests          # file stem -> its entries
        self.id = f"{fixture}/{script.stem}"
        self.dir = WORK / fixture / script.stem
        self.skipped: dict[str, dict[str, str]] = {o: {} for o in wanted}
        self.unavailable = ""
        self.n_runs = 0
        self.source_sha = None              # real networks: sha256 of the pinned source file


def prepare(task: Task, admit: dict[str, list[str]], tag: str) -> tuple[list[str], dict, Path]:
    """Command, environment, and cwd for one run of the script on `admit`."""
    d = task.dir / tag
    shutil.rmtree(d, ignore_errors=True)
    (d / "fixtures").mkdir(parents=True)
    os.symlink(gen.OUT / task.fixture, d / "fixtures" / task.fixture)
    env = dict(os.environ, NETORACLES_FIXTURES_DIR=str(d / "fixtures"),
               NETORACLES_GOLDEN_DIR=str(task.dir / "golden"), PYTHONHASHSEED="0",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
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
        os.symlink(HARNESS / "derived", tree / "derived")
        os.symlink(HARNESS / "oracles", tree / "oracles")
        for stem, entries in task.manifests.items():
            kept = {}
            for key, spec in entries.items():
                oracles = {o: b for o, b in spec["oracles"].items()
                           if key in admit.get(o.split("/")[0], ())}
                if oracles:
                    kept[key] = dict(spec, oracles=oracles)
            (tree / "manifest" / f"{stem}.yaml").write_text(
                yaml.safe_dump(kept, sort_keys=False) if kept else "{}\n")
        if times_file:
            return cmd + [str(HERE / "r_timed.R"), str(task.script)], env, tree
        return cmd + [str(task.script)], env, tree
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


def have_golden(task: Task, oracle: str, variant: str) -> bool:
    return (task.dir / "golden" / oracle / task.fixture / f"{variant}.csv").exists()


def run_chunk(task: Task, admit: dict[str, list[str]], depth: int = 0) -> None:
    """Runs the script on the pairs in `admit`; on failure splits them."""
    todo = {o: [v for v in vs] for o, vs in admit.items() if vs}
    if not todo or task.unavailable:
        return
    count = sum(len(v) for v in todo.values())
    if time.monotonic() > deadline:
        return
    tag = f"run{task.n_runs}"
    task.n_runs += 1
    cmd, env, cwd = prepare(task, todo, tag)
    if not cmd:
        return
    limit = min(7200, 60 + task.timeout * count)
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
        log(f"  {task.id}: {count} pairs stopped at the job's deadline (not recorded; rerun resumes)")
        return
    if status == 3:
        task.unavailable = "tool not installed"
        return
    rejected = {}
    for line in out.splitlines():
        m = REJECT.match(line)
        if m and m.group(2) == task.fixture:
            rejected[m.group(1)] = m.group(3)[:160]
    failed = status != 0
    if show_output:
        for line in (out + err).splitlines()[-40:]:
            log(f"      | {line[:200]}")
    elif failed and err.strip():
        for line in err.strip().splitlines()[-2:]:
            log(f"      | {line[:200]}")
    if failed or verbose or secs > 60:
        log(f"  {task.id}: {count} pairs, {secs:.0f}s, "
            f"{'ok' if not failed else ('timeout' if status == 'timeout' else f'exit {status}')}"
            f"{'' if depth == 0 else f' (split level {depth})'}")
    for o, vs in todo.items():
        for v in vs:
            if v in rejected and not have_golden(task, o, v):
                task.skipped[o][v] = f"rejected by the tool: {rejected[v]}"
    if not failed:
        for o, vs in todo.items():
            for v in vs:
                if not have_golden(task, o, v) and v not in task.skipped[o]:
                    task.skipped[o][v] = "declined: the oracle script wrote no value for this input"
        return
    if count == 1:
        o, v = next((o, vs[0]) for o, vs in todo.items() if vs)
        if not have_golden(task, o, v):
            if status == "timeout":
                task.skipped[o][v] = f"no result within {limit:.0f} s"
                with lock:
                    here = metric(v, task.n, task.m)
                    learned[(o, v)] = min(learned.get((o, v), here), here)
            else:
                last = (err.strip().splitlines() or ["?"])[-1][:200]
                task.skipped[o][v] = f"tool error: {last}"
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


def pack_task(task: Task, modes: dict, tier_meta: dict) -> None:
    """Folds the golden files and skip records of a finished task into the
    packs of its oracles."""
    for oracle, variants in task.wanted.items():
        gdir = task.dir / "golden" / oracle / task.fixture
        entries, skipped = {}, dict(task.skipped[oracle])
        for v in variants:
            vals = sized.read_csv(gdir / f"{v}.csv")
            if vals is None:
                continue
            entries[v] = sized.record(sized.canonical(vals, modes[v]))
            skipped.pop(v, None)
        vf = task.dir / "golden" / oracle / "VERSION"
        version = vf.read_text().strip() if vf.exists() else ""
        with lock:
            old = sized.read_pack(oracle, task.fixture, sized.GOLDEN_SIZED) or {
                "entries": {}, "skipped": {}}
            if sized.stale(old, task.source_sha):
                old = {"entries": {}, "skipped": {}}
            merged_entries = {**old["entries"], **entries}
            merged_skipped = {k: v for k, v in {**old["skipped"], **skipped}.items()
                              if k not in merged_entries}
            if entries or skipped or old["entries"]:
                sized.write_pack(oracle, task.fixture, version or old.get("version") or "unknown",
                                 merged_entries, merged_skipped, source_sha256=task.source_sha)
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
    names = gen.ensure(tier, only=fixtures or None)
    log(f"fixtures: {len(names)}")
    manifests = common.load_manifest_by_area()
    manifest = {k: v for entries in manifests.values() for k, v in entries.items()}
    MANIFEST.update(manifest)
    fixture_dims: dict[str, tuple[int, int]] = {}
    fixture_sha: dict[str, str | None] = {}
    areas_of = {k: a for a, entries in manifests.items() for k in entries}
    area_names = list(manifests)
    modes = {k: v.get("compare", "values") for k, v in manifest.items()}
    common.FIXTURES = gen.OUT
    scripts = scripts_for(oracles, words)
    tasks = []
    for name in names:
        meta = json.loads((gen.OUT / name / "meta.json").read_text())
        fixture_dims[name] = (meta["n"], meta["m"])
        fixture_sha[name] = meta.get("source_sha256")
        fx = common.Fixture(name, meta["n"], meta["directed"], meta["weighted"],
                            meta["tags"], [], [], [0.0] if meta["weighted"] else None)
        per = timeout or (120 if meta["size"] == "mid" else 600)
        for script, serves in scripts:
            area = script_area(script, area_names)
            if areas and area is not None and area not in areas:
                continue
            wanted = pairs(manifest, areas_of, meta, name, fx, serves, area, areas)
            if times_file:
                wanted = {o: [v for v in vs if (o, v, name) not in done]
                          for o, vs in wanted.items()}
                wanted = {o: v for o, v in wanted.items() if v}
            elif not force:
                for o in list(wanted):
                    have = sized.read_pack(o, name, sized.GOLDEN_SIZED)
                    if have and not sized.stale(have, meta.get("source_sha256")):
                        wanted[o] = [v for v in wanted[o] if v not in have["entries"]
                                     and v not in have["skipped"]]
                wanted = {o: v for o, v in wanted.items() if v}
            if not wanted:
                continue
            ms = {a: e for a, e in manifests.items() if not area or a == area}
            tasks.append(Task(script, name, meta["size"], wanted, per, ms, meta["n"], meta["m"]))
            tasks[-1].source_sha = meta.get("source_sha256")
    total = sum(len(v) for t in tasks for v in t.wanted.values())
    log(f"{len(tasks)} script runs, {total} (entry, oracle, fixture) pairs")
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
    timed_out: dict[tuple[str, str, str], str] = {}     # (oracle, fixture, entry) -> reason (--known)
    for root in [sized.GOLDEN_SIZED] + ([known] if known else []):
        for p in sorted(root.glob("*/*.json.gz")):
            pack = sized.read_pack(p.parent.name, p.name.removesuffix(".json.gz"), root)
            if sized.stale(pack, fixture_sha.get(pack["fixture"])):
                continue            # computed on another file than the pinned one
            dims = fixture_dims.get(pack["fixture"])
            for v, why in pack["skipped"].items():
                if why.startswith("no result within") and dims and v in MANIFEST:
                    key = (pack["oracle"], v)
                    learned[key] = min(learned.get(key, float("inf")), metric(v, *dims))
                    if root == known:
                        timed_out[(pack["oracle"], pack["fixture"], v)] = why
    shutil.rmtree(WORK, ignore_errors=True)

    unstarted: list[Task] = []

    def work(task: Task) -> None:
        if time.monotonic() > deadline:
            with lock:
                unstarted.append(task)
            return
        for o in list(task.wanted):
            keep = []
            for v in task.wanted[o]:
                if (o, task.fixture, v) in timed_out:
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
    log(f"done in {(time.monotonic() - t0) / 60:.1f} min")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
