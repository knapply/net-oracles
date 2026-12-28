#!/usr/bin/env python3
"""Where every committed value comes from, and the alarm when a value, its inputs or its network
changed without the run that would have written it.

    python3 scripts/provenance.py check                 # every push (checks.yml); needs PyYAML only
    python3 scripts/provenance.py where TOOL/NETWORK/MEASURE   # the script, the run and the machine of a value
    python3 scripts/provenance.py machine GROUP --out DIR      # a hosted job records itself
    python3 scripts/provenance.py record --artifacts DIR --groups JSON   # the update job, after apply
    python3 scripts/provenance.py list                  # relist the tree, only while an update is pending
    python3 scripts/provenance.py convert COMMIT        # the input records, after the rule of the hash changed
    python3 scripts/provenance.py generated [--write]   # the networks sizes/gen.py makes, against their lock
    python3 scripts/provenance.py summary [--write]     # how many values have which kind of run

Files, all under harness/provenance/ (a reference pack and a sized asset carry them):

    golden/TOOL.tsv, golden-sized/TOOL.tsv
                    one line per value file: its path under the tool's directory, its sha256, `made`
                    and `rerun`. `made` is the run and job (RUN/JOB) that wrote these very bytes;
                    `rerun` the latest one that computed the value again and got these bytes or a
                    value within the rerun tolerance (scripts/oracle_jobs.py keep-committed, which then
                    keeps the older bytes). `-`: none is known.
    runs/RUN.json   one file per run a line names: the commit, and per job the attempt, the runner
                    image and its version, the processor model, the BLAS kernel and the Python version,
                    written by the job itself; `outcome` is that of the step that ran the scripts, and
                    `failed` names the scripts (and their networks) that ended it as a failure.
    summary.tsv     how many values have which kind of run: README.md quotes it.
    pending.toml    the named hosted updates the tree waits for, each with a reason, a date and what it
                    will bring; `record` drops what has arrived, and an entry that waits for nothing fails.
    unmade.tsv      the values no script of the hosted update writes, each with its reason.

`check` fails when

- a value file is not listed, is gone, or has other bytes than its line: a value changes only through a
  run of the tools, and the update job of the oracles workflow writes the line. The listing is a file
  like any other, so someone who changes a value and its line together passes here; the line then names
  a run whose outputs anyone can compare, and the change stands in the diff of two files;
- a value has only jobs whose run step failed, unless the job names the scripts that failed and none of them
  is the value's: such a job goes on with its other scripts, whose files are whole. Every other value of a
  failed job stands because a job that succeeded wrote it, or computed it again;
- summary.tsv is not what the listing gives;
- a value has no run (`made` and `rerun` both `-`) and is not in unmade.tsv (waits: `values`), or names a
  run no file describes;
- an input record (harness/golden/.hashes/SCRIPT.json) is not the one the tree gives: the script, its
  helpers, its lock, the fixtures or what it can read of the manifest (run_oracles.py JUDGED_KEYS says what is
  left out) changed since the values were computed, or a recorded
  tool version is not the locked one (waits: `inputs`, for the scripts it names);
- a network of sizes/gen.py is not the one of sizes/generated.lock.tsv (a changed seed, size or
  generator), or a sized pack was computed on another network than the lock's (a pack that does not say
  which: waits for `sized-graphs`);
- the R lock has a package without a hash (harness/tools/r_lock.py; waits: `r-packages`).

Values a sized pack marks `carried` were kept from an earlier pack and not computed by the run its line
names (harness/sizes/carried.tsv lists them); `check` counts them.
"""
from __future__ import annotations

import argparse
import fnmatch
import gzip
import hashlib
import json
import os
import platform
import re
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from value_trail import HEADER, TIERS, Row, Trail, harness_modules, prov, read_listing, script_areas, scripts_of  # noqa: E402

KEPT = ("within tolerance", "bound", "subspace")        # oracle_jobs.py KEEP_COMMITTED: the committed bytes stay
WAITS = ("values", "inputs", "sized-graphs", "r-packages")
RUN_FIELDS = ("attempt", "image", "image_version", "cpu", "arch", "blas_kernel", "python", "outcome")
BY_CPU = "chosen by the processor"      # no kernel is fixed (KERNEL of harness/run_oracles.py)


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# ------------------------------------------------------------------ the listing

def value_files(root: Path) -> list[str]:
    """Every file under golden/TOOL and golden-sized/TOOL (values and VERSION), as harness/... paths."""
    out = []
    for tier in TIERS:
        base = root / "harness" / tier
        for d in sorted(base.iterdir()) if base.is_dir() else []:
            if d.is_dir() and not d.name.startswith("."):
                for at, _dirs, files in os.walk(d):
                    rel = Path(at).relative_to(root).as_posix()
                    out += [f"{rel}/{f}" for f in files]
    return sorted(out)


def tree_values(root: Path) -> dict[str, str]:
    return {p: sha((root / p).read_bytes()) for p in value_files(root)}


def write_listing(root: Path, rows: dict[str, Row]) -> None:
    by: dict[tuple[str, str], list[str]] = {}
    for path in sorted(rows):
        _h, tier, tool, rest = path.split("/", 3)
        by.setdefault((tier, tool), []).append("\t".join((rest, *rows[path])))
    for tier in TIERS:
        d = prov(root) / tier
        d.mkdir(parents=True, exist_ok=True)
        for f in d.glob("*.tsv"):
            if (tier, f.stem) not in by:
                f.unlink()
    for (tier, tool), lines in by.items():
        (prov(root) / tier / f"{tool}.tsv").write_text("\n".join([HEADER, *lines]) + "\n", newline="")


def read_runs(root: Path) -> dict[str, dict]:
    return {f.stem: json.loads(f.read_text()) for f in sorted((prov(root) / "runs").glob("*.json"))}


def unmade(root: Path, runless: list[str]) -> tuple[set[str], list[str]]:
    """(the values of `runless` that unmade.tsv explains, problems of the file)."""
    f = prov(root) / "unmade.tsv"
    known, bad = set(), []
    for n, line in enumerate(f.read_text().splitlines() if f.exists() else [], 1):
        if line.startswith("#") or line == "file\treason":
            continue
        glob, _, why = line.partition("\t")
        hit = set(fnmatch.filter(runless, f"harness/{glob}"))
        if not why.strip():
            bad.append(f"harness/provenance/unmade.tsv:{n}: no reason")
        elif not hit:
            bad.append(f"harness/provenance/unmade.tsv:{n}: no value without a run matches {glob}: delete the line")
        known |= hit
    return known, bad


def run_problem(key: str, runs: dict[str, dict]) -> str | None:
    """Why the run a line names (RUN/JOB) says nothing, or None."""
    run, _, job = key.partition("/")
    rec = runs.get(run)
    if rec is None:
        return f"no harness/provenance/runs/{run}.json"
    if not re.fullmatch(r"[0-9a-f]{40}", str(rec.get("commit"))):
        return f"runs/{run}.json names no commit"
    j = (rec.get("jobs") or {}).get(job)
    if j is None:
        return f"runs/{run}.json has no job {job}"
    lacks = [k for k in RUN_FIELDS if not str(j.get(k) or "").strip()]
    return f"runs/{run}.json: job {job} does not say its {', '.join(lacks)}" if lacks else None


def listing_problems(tree: dict[str, str], rows: dict[str, Row], runs: dict[str, dict]) -> tuple[list[str], list[str]]:
    """(values that are not what the listing says, values without a run)."""
    bad = [f"{p}: not listed in harness/provenance: a value file no update run wrote" for p in sorted(set(tree) - set(rows))]
    bad += [f"{p}: listed in harness/provenance, but gone from the tree" for p in sorted(set(rows) - set(tree))]
    bad += [f"{p}: its bytes are not those of its line in harness/provenance: a value changes only through a run "
            "of the tools" for p in sorted(set(tree) & set(rows)) if tree[p] != rows[p][0]]
    why = {k: run_problem(k, runs) for k in {k for r in rows.values() for k in r[1:]} if k != "-"}
    none = []
    for p, (_s, made, rerun) in sorted(rows.items()):
        named = [k for k in (made, rerun) if k != "-"]
        if not named:
            none.append(f"{p}: no run is recorded for it")
        bad += [f"{p}: names {k}, but {why[k]}" for k in named if why[k]]
    used = {k.split("/")[0] for r in rows.values() for k in r[1:]}
    bad += [f"harness/provenance/runs/{r}.json: no value names this run" for r in sorted(set(runs) - used)]
    return bad, none


# ------------------------------------------------------------- the hosted jobs

def machine(group: str, environ=os.environ, cpuinfo: str | None = None) -> dict:
    """What this hosted job is. Outside GitHub Actions there is no run to name, so nothing is written."""
    run = environ.get("GITHUB_RUN_ID", "")
    if not run.isdigit() or not re.fullmatch(r"[0-9a-f]{40}", environ.get("GITHUB_SHA", "")):
        raise SystemExit("provenance.py machine: not a GitHub Actions job (GITHUB_RUN_ID, GITHUB_SHA)")
    if cpuinfo is None:
        f = Path("/proc/cpuinfo")
        cpuinfo = f.read_text() if f.exists() else ""
    cpu = re.search(r"^model name\s*:\s*(.+?)\s*$", cpuinfo, re.M)
    job = {"attempt": environ.get("GITHUB_RUN_ATTEMPT", ""), "image": environ.get("ImageOS", ""),
           "image_version": environ.get("ImageVersion", ""), "cpu": cpu.group(1) if cpu else "",
           "arch": platform.machine(), "blas_kernel": environ.get("OPENBLAS_CORETYPE") or BY_CPU,
           "python": platform.python_version()}
    lacks = [k for k in RUN_FIELDS if k != "outcome" and not job[k]]
    if lacks:
        raise SystemExit(f"provenance.py machine: this job does not say its {', '.join(lacks)}")
    return {"run": run, "group": group, "repository": environ.get("GITHUB_REPOSITORY", ""),
            "commit": environ["GITHUB_SHA"], "job": job}


def kernel(recorded: str, host: str) -> str:
    """The BLAS kernel of a job: the fixed one, or those OpenBLAS said it chose (the step Host writes host.txt
    once the tools are installed: "OpenBLAS in PROGRAM: Core: NAME")."""
    if recorded != BY_CPU:
        return recorded
    seen = {c for ln in re.findall(r"^OpenBLAS in .*$", host, re.M) for c in re.findall(r"Core: (\S+)", ln)}
    return f"{BY_CPU}: {', '.join(sorted(seen))}" if seen else BY_CPU


def failed_scripts(report: dict) -> list[dict]:
    """The scripts of a job's report (oracle_jobs.py run --report) that failed, with the networks and entries they were on; a
    report of a sized run names none."""
    return [{k: r[k] for k in ("script", "fixtures", "entries") if r.get(k)} for r in report.get("results", []) if r["status"].startswith("FAILED")]


def outcome_of(key: str, runs: dict[str, dict]) -> str:
    """How the run step of RUN/JOB ended: "success", "failure", or "-" where no run is named."""
    if key == "-":
        return "-"
    run, _, job = key.partition("/")
    return str(((runs.get(run) or {}).get("jobs") or {}).get(job, {}).get("outcome") or "-")


def failed_problems(rows: dict[str, Row], runs: dict[str, dict], scripts) -> list[str]:
    """Values that no job with a good end wrote or computed again, and that the failure may have touched.
    `scripts`: a function, value file -> the scripts it may come from."""
    out = []
    for p, (_s, made, rerun) in sorted(rows.items()):
        ends = {k: outcome_of(k, runs) for k in (made, rerun) if k != "-"}
        if not ends or "success" in ends.values():
            continue
        for k in ends:
            run, _, job = k.partition("/")
            named = ((runs.get(run) or {}).get("jobs") or {}).get(job, {}).get("failed")
            on = p.split("/")[3]
            hit = sorted({f["script"] for f in named or [] if f["script"] in scripts(p) and (not f.get("fixtures") or on in f["fixtures"])})
            if not named or hit:
                out.append(f"{p}: only the failed job {k} wrote or computed it, "
                           + (f"and {', '.join(hit)} failed there" if hit else "and it does not say which script failed") + ": compute it again")
    return out


def scripts_behind(root: Path):
    areas, own = script_areas(root), manifest_areas(root)

    def of(path: str) -> list[str]:
        _h, tier, tool, rest = path.split("/", 3)
        return scripts_of(tool, Path(rest).stem, areas, own) if tier == "golden" else []
    return of


def summary(rows: dict[str, Row], runs: dict[str, dict]) -> str:
    ends = [(outcome_of(r[1], runs), outcome_of(r[2], runs)) for r in rows.values()]

    def n(f) -> int:
        return sum(map(f, ends))
    lines = [(len(ends), "value files"),
             (n(lambda e: e[0] == "-"), "no run is known to have written these very bytes"),
             (n(lambda e: e == ("-", "success")), "of those, computed again within the tolerance by a job that succeeded"),
             (n(lambda e: e == ("-", "failure")), "of those, computed again within the tolerance by a job in which another script failed"),
             (n(lambda e: e == ("-", "-")), "of those, never computed by a recorded run"),
             (n(lambda e: e[0] == "failure"), "written by a job that failed"),
             (n(lambda e: e == ("failure", "success")), "of those, computed again by a job that succeeded"),
             (n(lambda e: e[1] == "failure"), "computed again last by a job that failed"),
             (n(lambda e: e == ("success", "failure")), "of those, written by a job that succeeded")]
    return "\n".join(["# Generated by scripts/provenance.py from the listing and runs/.", "count\twhat", *(f"{c}\t{w}" for c, w in lines)]) + "\n"


def summary_problems(root: Path, rows: dict[str, Row], runs: dict[str, dict]) -> list[str]:
    f = prov(root) / "summary.tsv"
    return [] if f.exists() and f.read_text() == summary(rows, runs) else [
        "harness/provenance/summary.tsv is not what the listing gives (python3 scripts/provenance.py summary --write)"]


def update_rows(rows: dict[str, Row], key: str, written: set[str], changed: dict[str, str],
                outcomes: dict[str, str], tree_sha) -> None:
    """The lines of what one job wrote. `changed`: {path: sha256} of the files it carries to the update;
    `outcomes`: its compare report. A file it wrote and does not carry has the committed bytes: put back
    because the rerun agreed (`rerun`), or written byte for byte again (`made` too, when none was known)."""
    for p in sorted(written | set(changed)):
        if p in changed:
            rows[p] = (changed[p], key, "-")
            continue
        s, made, _old = rows.get(p) or (tree_sha(p), "-", "-")
        if made == "-" and outcomes.get(p) not in KEPT:
            made = key
        rows[p] = (s, made, key)


def record(artifacts: Path, groups: list[str], root: Path = ROOT) -> str:
    rows, runs = read_listing(root), read_runs(root)
    for g in groups:
        d = artifacts / f"oracles-{g}"
        me = json.loads((d / f"machine-{g}.json").read_text())
        out = json.loads((d / f"outputs-{g}.json").read_text())
        if me["group"] != g or me["commit"] != out["commit"]:
            raise SystemExit(f"{g}: its machine record is of {me['group']} at {me['commit']}, its outputs of {out['commit']}")
        run = runs.setdefault(me["run"], {"commit": me["commit"], "repository": me["repository"], "jobs": {}})
        host = d / "host.txt"
        blas = kernel(me["job"]["blas_kernel"], host.read_text() if host.exists() else "")
        more = d / f"again-{g}.json"        # sized pairs run once more with a longer limit (run_sized.py once_more)
        twice = json.loads(more.read_text()) if more.exists() else []
        run["jobs"][g] = {**me["job"], "blas_kernel": blas, "outcome": out["run_outcome"], **({"again": twice} if twice else {})}
        said = d / f"report-{g}.json"
        if out["run_outcome"] == "failure" and said.exists() and (bad := failed_scripts(json.loads(said.read_text()))):
            run["jobs"][g]["failed"] = bad
        w = d / f"written-{g}.txt"
        written = {x for x in (w.read_text().split("\n") if w.exists() else []) if x}
        rep = d / f"compare-{g}.json"
        outcomes = {f["path"]: f["outcome"] for f in json.loads(rep.read_text())["files"]} if rep.exists() else {}
        changed = {p: s for p, s in out["written"].items() if p.count("/") >= 3 and "/.hashes/" not in p}
        for p in out["deleted"]:
            rows.pop(p, None)
        update_rows(rows, f"{me['run']}/{g}", {p for p in written if (root / p).is_file()}, changed, outcomes,
                    lambda p: sha((root / p).read_bytes()))
    used = {k.split("/")[0] for r in rows.values() for k in r[1:]}
    d = prov(root) / "runs"
    d.mkdir(parents=True, exist_ok=True)
    for r in sorted(set(runs) | {f.stem for f in d.glob("*.json")}):
        if r in used:
            (d / f"{r}.json").write_text(json.dumps(runs[r], indent=1, sort_keys=True) + "\n", newline="")
        else:
            (d / f"{r}.json").unlink(missing_ok=True)
    write_listing(root, rows)
    (prov(root) / "summary.tsv").write_text(summary(rows, runs), newline="")
    gone = settle(root)
    waiting = [e["name"] for e in read_pending(root)]
    left = [p for p, r in sorted(rows.items()) if r[1:] == ("-", "-")]
    for p in left[:2000]:
        print(f"no run: {p}")
    return (f"{len(rows)} value files listed, {sum(r[1:] == ('-', '-') for r in rows.values())} without a run; "
            + (f"arrived: {', '.join(gone)}; " if gone else "")
            + (f"still pending: {', '.join(waiting)}" if waiting else "no update is pending"))


# ------------------------------------------------------------- pending updates

def read_pending(root: Path) -> list[dict]:
    f = prov(root) / "pending.toml"
    return tomllib.loads(f.read_text()).get("update", []) if f.exists() else []


def write_pending(root: Path, entries: list[dict]) -> None:
    f = prov(root) / "pending.toml"
    if not entries:
        f.unlink(missing_ok=True)
        return
    head = [ln for ln in (f.read_text().splitlines() if f.exists() else []) if ln.startswith("#")]
    for e in entries:
        head += ["", "[[update]]"] + [f"{k} = {json.dumps(v, ensure_ascii=False)}" for k, v in e.items()]
    f.write_text("\n".join(head) + "\n", newline="")


def pending_problems(entries: list[dict]) -> list[str]:
    out = []
    for e in entries:
        if not all(str(e.get(k) or "").strip() for k in ("name", "why", "added")):
            out.append(f"pending.toml: an update needs name, why and added: {e}")
        waits = e.get("waits") or []
        if not waits or set(waits) - set(WAITS):
            out.append(f"pending.toml: {e.get('name')}: waits is a list of {', '.join(WAITS)}")
        if ("inputs" in waits) != bool(e.get("scripts")):
            out.append(f"pending.toml: {e.get('name')}: scripts (names, or [\"*\"]) goes with waits = [\"inputs\"]")
    return out


def split(found: dict[str, list[tuple[str, str]]], entries: list[dict]) -> tuple[list[str], dict[str, int], list[str]]:
    """What a pending update excuses. `found`: {wait: [(subject, problem)]}. (problems no update covers,
    {`NAME: wait`: how many wait}, entries that wait for nothing)."""
    red, waiting, idle = [], {}, []
    covered: set[tuple[str, str]] = set()
    for e in entries:
        for w in e.get("waits") or []:
            names = e.get("scripts") if w == "inputs" else ["*"]
            hit = [s for s, _p in found.get(w, []) if "*" in names or s in names]
            covered |= {(w, s) for s in hit}
            if hit:
                waiting[f"{e['name']}: {w}"] = len(hit)
            else:
                idle.append(f"pending.toml: {e['name']} waits for {w}, and nothing does: drop it")
            if w == "inputs" and "*" not in names:
                idle += [f"pending.toml: {e['name']} names {s}, whose record is true: drop it" for s in names if s not in hit]
    for w, ps in found.items():
        red += [p for s, p in ps if (w, s) not in covered]
    return red, waiting, idle


def settle(root: Path) -> list[str]:
    """Drops from pending.toml what the tree no longer waits for (the update job, after `record`)."""
    found, _hard, _notes = waits(root)
    kept, gone = [], []
    for e in read_pending(root):
        left = []
        for w in e["waits"]:
            hit = [s for s, _p in found.get(w, []) if w != "inputs" or "*" in e["scripts"] or s in e["scripts"]]
            if hit:
                left.append(w)
                if w == "inputs" and "*" not in e["scripts"]:
                    e["scripts"] = sorted(set(hit))
            else:
                gone.append(f"{e['name']}: {w}")
        if "inputs" not in left:
            e.pop("scripts", None)
        if left:
            kept.append({**e, "waits": left})
    write_pending(root, kept)
    return gone


# ------------------------------------------------------------- the input records

def locked_versions(ro, script: Path) -> dict[str, str]:
    """{package, lower case: version} of the lock that installs what the script runs with."""
    import version_lock as vl
    lock = ro.lock_of(script)
    if lock is None:
        return {}
    if lock.name == "r.txt":
        import r_lock
        return {k.lower(): v["version"] for k, v in r_lock.read(lock.parent / "r-packages.txt")[1].items()}
    if lock.name.endswith(".conda.lock"):
        return vl._conda(lock)
    return {re.sub(r"[-_.]+", "-", k): v for k, v in vl._pip(lock).items()}


def record_problem(ro, script: Path, rec: dict | None) -> str | None:
    """Why the input record of a script is not the one this tree gives, or None."""
    rel = f"harness/golden/.hashes/{script.name}.json"
    if rec is None:
        return f"{rel}: no record: the script never ran in an update"
    if rec.get("oracles") != ro.declared_oracles(script):
        return f"{rel}: names the oracles {rec.get('oracles')}, the script declares {ro.declared_oracles(script)}"
    parts = rec.get("parts")
    if not parts or not isinstance(rec.get("tools"), list):
        return f"{rel}: an old record, which does not say the hash of each input"
    now = ro.inputs_of(script, None)["parts"]
    moved = [k for k in ro.PARTS if parts.get(k) != now[k]]
    if moved:
        return f"{rel}: stale: changed since the values were computed: {', '.join(moved)}"
    lock = locked_versions(ro, script)
    for line in rec["tools"]:
        name, _, version = line.partition("==")
        want = lock.get(re.sub(r"[-_.]+", "-", name.lower())) or lock.get(name.lower())
        if want and want.replace("-", ".") != version.replace("-", "."):
            return f"{rel}: computed with {name} {version}, the lock has {want}"
    return None


def input_problems(root: Path) -> list[tuple[str, str]]:
    ro = harness_modules(root)
    seen: dict[Path, bytes] = {}
    real = ro.source_bytes

    def cached(p: Path) -> bytes:       # 210 scripts read the same fixtures
        if p not in seen:
            seen[p] = real(p)
        return seen[p]
    ro.source_bytes = cached
    try:
        out = []
        scripts = sorted(ro.ORACLES.glob("*_oracle.py")) + sorted(ro.ORACLES.glob("*.R"))
        for s in scripts:
            f = ro.record_path(s)
            why = record_problem(ro, s, json.loads(f.read_text()) if f.exists() else None)
            if why:
                out.append((s.name, why))
        names = {s.name for s in scripts}
        out += [(f.name[:-5], f"harness/golden/.hashes/{f.name}: a record of no script")
                for f in sorted(ro.HASHES.glob("*.json")) if f.name[:-5] not in names]
        return out
    finally:
        ro.source_bytes = real


# Run in an exported tree by its own run_oracles.py: the hashes of every script's inputs. The tools' versions are those
# the record states, so no tool is needed.
INPUTS_OF = """
import json, sys
sys.path[:0] = ["harness", "harness/tools", "scripts"]
import run_oracles as ro
real, seen = ro.source_bytes, {}
ro.source_bytes = lambda p: seen[p] if p in seen else seen.setdefault(p, real(p))
tools = json.load(open(sys.argv[1]))
ro.tool_versions = lambda script, cmd: "".join(t + "\\n" for t in tools[script.name])
out = {}
for s in sorted(ro.ORACLES.glob("*_oracle.py")) + sorted(ro.ORACLES.glob("*.R")):
    if s.name in tools:
        got = ro.inputs_of(s, ["-"])
        out[s.name] = {"inputs": got["inputs"], "parts": got["parts"]}
json.dump(out, sys.stdout)
"""
RULE = ("harness/run_oracles.py", "harness/manifest_reads.py")      # what decides how an input record is hashed


def convert(root: Path, commit: str) -> tuple[int, list[str]]:
    """After a change to the rule by which inputs are hashed: writes every input record by the present rule, without
    running a tool and without taking anything on trust. COMMIT is the tree the records were made on. Under that tree's
    own rule each record must be, hash for hash, the one the tree gives; only then the present rule is applied to that
    same tree (never to the present one) and its result written. A record that does not match stays as it is, and `check`
    calls it stale. Returns (records written, what did not match)."""
    import io
    import subprocess
    import tarfile
    ro = harness_modules(root)
    records = {f.name[:-5]: json.loads(f.read_text()) for f in sorted(ro.HASHES.glob("*.json"))}

    def ask(tree: Path, listing: Path) -> dict:
        return json.loads(subprocess.run([sys.executable, "-c", INPUTS_OF, str(listing)], cwd=tree, check=True,
                                         stdout=subprocess.PIPE, text=True).stdout)
    with tempfile.TemporaryDirectory(prefix="convert-") as tmp:
        tree, listing = Path(tmp) / "tree", Path(tmp) / "tools.json"
        tar = subprocess.run(["git", "archive", commit, "harness", "runner", "scripts", ":(exclude)harness/golden",
                              ":(exclude)harness/golden-sized", ":(exclude)harness/provenance"],
                             cwd=root, check=True, stdout=subprocess.PIPE).stdout
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(tree, filter="data")
        del tar
        listing.write_text(json.dumps({k: r.get("tools", []) for k, r in records.items()}))
        then = ask(tree, listing)
        for f in RULE:
            (tree / f).write_bytes((root / f).read_bytes())
        now = ask(tree, listing)
    done, bad = 0, []
    for name, rec in records.items():
        if then.get(name) != {"inputs": rec.get("inputs"), "parts": rec.get("parts")}:
            bad.append(f"{name}: its record is not the one {commit[:9]} gives under its own rule: left as it is")
            continue
        ro.record_path(ro.ORACLES / name).write_text(
            ro.record_text(now[name]["inputs"], rec["oracles"], {"parts": now[name]["parts"], "tools": rec["tools"]}), newline="")
        done += 1
    return done, bad


# ------------------------------------------------------------- generated networks

def generated_lock(root: Path) -> Path:
    return root / "harness" / "sizes" / "generated.lock.tsv"


GENERATED_HEAD = ["# The networks harness/sizes/gen.py makes from its seeds: the graph_sha256 of each (sizes/sized.py",
                  "# graph_digest: node count, direction, weights and the edge rows). scripts/provenance.py check builds them",
                  "# again on every push; a changed seed, size or generator is refused. After a deliberate change:",
                  "# python3 scripts/provenance.py generated --write, and an update run of the sized groups.",
                  "network\ttier\tgraph_sha256"]


def generated(root: Path, only: str = "all") -> dict[str, tuple[str, str]]:
    """{network: (tier, graph_sha256)} built now, in a directory that is removed."""
    harness_modules(root)
    import gen
    import sized
    out = {}
    with tempfile.TemporaryDirectory(prefix="generated-") as tmp:
        for spec in gen.SPECS:
            if only not in ("all", spec.tier):
                continue
            meta = gen.make(spec, Path(tmp))
            f = Path(tmp) / spec.name / "edges.csv"
            out[spec.name] = (spec.tier, sized.graph_digest(meta["n"], meta["directed"], meta["weighted"], f.read_bytes()))
            f.unlink()
    return out


def read_generated(root: Path) -> dict[str, tuple[str, str]]:
    f = generated_lock(root)
    lines = f.read_text().splitlines() if f.exists() else []
    return {c[0]: (c[1], c[2]) for c in (ln.split("\t") for ln in lines
                                         if ln and not ln.startswith(("#", "network\t"))) if len(c) == 3}


def generated_problems(have: dict, lock: dict) -> list[str]:
    where = "harness/sizes/generated.lock.tsv"
    out = [f"{where}: {n}: sizes/gen.py makes another network ({have[n][1][:16]}) than the one the values were "
           f"computed on ({lock[n][1][:16]})" for n in sorted(set(have) & set(lock)) if have[n] != lock[n]]
    out += [f"{where}: {n}: made by sizes/gen.py, not in the lock" for n in sorted(set(have) - set(lock))]
    return out + [f"{where}: {n}: in the lock, not made by sizes/gen.py" for n in sorted(set(lock) - set(have))]


def pack_problems(root: Path) -> tuple[list[tuple[str, str]], list[str], int]:
    """(packs that do not name their network, packs computed on another one, values kept from an earlier pack)."""
    graphs = {n: g for n, (_t, g) in read_generated(root).items()}
    src = root / "harness" / "sizes" / "sources.lock.json"
    if src.exists():
        graphs.update({n: e["graph_sha256"] for n, e in json.loads(src.read_text()).items() if e.get("graph_sha256")})
    silent, wrong, carried = [], [], 0
    for f in sorted((root / "harness" / "golden-sized").glob("*/*.json.gz")):
        pack = json.loads(gzip.decompress(f.read_bytes()))
        rel, want, have = f.relative_to(root).as_posix(), graphs.get(pack["fixture"]), pack.get("graph_sha256")
        carried += len(pack.get("carried") or {})
        if want is None:
            wrong.append(f"{rel}: neither generated.lock.tsv nor sources.lock.json has its network {pack['fixture']}")
        elif have is None:
            silent.append((rel, f"{rel}: does not say which network it was computed on (graph_sha256)"))
        elif have != want:
            wrong.append(f"{rel}: computed on the network {have[:16]}, the lock has {want[:16]}")
    return silent, wrong, carried


# ------------------------------------------------------------------ check

def waits(root: Path) -> tuple[dict[str, list[tuple[str, str]]], list[str], list[str]]:
    """({wait: [(subject, problem)]}, problems no update excuses, notes)."""
    rows, runs = read_listing(root), read_runs(root)
    hard, none = listing_problems(tree_values(root), rows, runs)
    known, bad = unmade(root, [p.split(":")[0] for p in none])
    none, hard = [p for p in none if p.split(":")[0] not in known], hard + bad
    silent, wrong, carried = pack_problems(root)
    harness_modules(root)
    import r_lock
    r_hard, r_open = r_lock.problems(root / "harness" / "tools" / "locks")
    found = {"values": [(p.split(":")[0], p) for p in none], "inputs": input_problems(root),
             "sized-graphs": silent, "r-packages": [(p, p) for p in r_open]}
    return found, hard + wrong + r_hard, [f"{len(rows)} value files listed, {len(runs)} runs",
                                          f"{carried} sized values kept from an earlier pack (harness/sizes/carried.tsv)",
                                          f"{len(known)} values that no hosted script writes (harness/provenance/unmade.tsv)"]


def check(root: Path = ROOT, build: bool = True) -> tuple[list[str], list[str]]:
    found, hard, notes = waits(root)
    entries = read_pending(root)
    form = pending_problems(entries)
    red, waiting, idle = split(found, [] if form else entries)
    rows, runs = read_listing(root), read_runs(root)
    hard += failed_problems(rows, runs, scripts_behind(root)) + summary_problems(root, rows, runs)
    if build:
        hard += generated_problems(generated(root), read_generated(root))
    notes += [f"{n} wait for the update {k}" for k, n in waiting.items()]
    return hard + form + idle + red, notes


# ------------------------------------------------------------------ the trail of one value

def manifest_areas(root: Path) -> dict[str, str]:
    ro = harness_modules(root)
    return {k: p.stem for p in sorted((root / "harness" / "manifest").glob("*.yaml")) for k in ro._parsed(p.read_text())}


def versions(root: Path, path: str, scripts: list[str]) -> list[str]:
    """What the value was computed with: the packages in the input record of each script that may have written it, or
    the version a sized pack names."""
    if path.endswith(".json.gz"):
        return [json.loads(gzip.decompress((root / path).read_bytes()))["version"]]
    out = []
    for x in scripts:
        f = root / "harness" / "golden" / ".hashes" / f"{x}.json"
        if f.exists():
            tools = [t.replace("==", " ") for t in json.loads(f.read_text())["tools"] if not t.startswith("--")]
            out.append((", ".join(tools) or "standard library only") + (f" ({x})" if len(scripts) > 1 else ""))
    return out


def where(root: Path, what: str) -> list[str]:
    rows, runs = read_listing(root), read_runs(root)
    tool, _, rest = what.partition("/")
    fixture, _, entry = rest.partition("/")
    path = next((p for p in (f"harness/golden/{tool}/{fixture}/{entry}.csv", f"harness/golden-sized/{tool}/{fixture}.json.gz")
                 if p in rows), None)
    if path is None:
        return []
    s, made, rerun = rows[path]
    scripts = scripts_of(tool, entry, script_areas(root), manifest_areas(root))
    out = [f"file    {path}", f"sha256  {s}", "script  " + " or ".join(f"harness/oracles/{x}" for x in scripts),
           "version " + "; ".join(versions(root, path, scripts) or ["not recorded"])]
    for label, key in (("made", made), ("rerun", rerun)):
        if key == "-":
            out.append(f"{label:<7} no run is recorded" + (": older than these records" if label == "made" else ""))
            continue
        run, _, job = key.partition("/")
        rec = runs[run]
        j = rec["jobs"][job]
        out.append(f"{label:<7} https://github.com/{rec['repository']}/actions/runs/{run} job {job}, commit {rec['commit']}, "
                   f"image {j['image']} {j['image_version']}, processor {j['cpu']}, BLAS kernel {j['blas_kernel']}, Python {j['python']}; "
                   f"its run step: {j['outcome']}")
        if j["outcome"] != "success":
            what = ", ".join(sorted({f["script"] for f in j.get("failed", [])}))
            out.append("        " + (f"failed there: {what}; " if what else "")
                       + ("the value counts because the other job, which succeeded, " + ("computed it again" if label == "made" else "wrote it")
                          if "success" in (outcome_of(made, runs), outcome_of(rerun, runs))
                          else "the value counts because its own script ran to the end: a job goes on after a script that fails"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("list")
    w = sub.add_parser("where")
    w.add_argument("value", help="TOOL/NETWORK/MEASURE")
    m = sub.add_parser("machine")
    m.add_argument("group")
    m.add_argument("--out", required=True, type=Path)
    r = sub.add_parser("record")
    r.add_argument("--artifacts", required=True, type=Path)
    r.add_argument("--groups", required=True)
    sub.add_parser("convert").add_argument("commit", help="the tree the records were made on")
    for name in ("generated", "summary"):
        sub.add_parser(name).add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "machine":
        a.out.mkdir(parents=True, exist_ok=True)
        (a.out / f"machine-{a.group}.json").write_text(json.dumps(machine(a.group), indent=1, sort_keys=True) + "\n")
        return 0
    if a.cmd == "record":
        print(record(a.artifacts, json.loads(a.groups)))
        return 0
    if a.cmd == "where":
        out = where(ROOT, a.value)
        print("\n".join(out) or f"no value {a.value} (TOOL/NETWORK/MEASURE)")
        return 0 if out else 1
    if a.cmd == "list":
        if not any("values" in e.get("waits", []) for e in read_pending(ROOT)):
            print("no update that brings the runs of the values is pending: only an update run writes the listing",
                  file=sys.stderr)
            return 1
        old, tree = read_listing(ROOT), tree_values(ROOT)
        write_listing(ROOT, {p: old[p] if p in old and old[p][0] == s else (s, "-", "-") for p, s in tree.items()})
        print(f"{len(tree)} value files listed, {sum(old.get(p, ('',))[0] != s for p, s in tree.items())} of them new or changed")
        return 0
    if a.cmd == "convert":
        done, bad = convert(ROOT, a.commit)
        print("\n".join([*bad, f"{done} input records written by the present rule, {len(bad)} left as they are"]))
        return 1 if bad else 0
    if a.cmd == "summary":
        text = summary(read_listing(ROOT), read_runs(ROOT))
        if a.write:
            (prov(ROOT) / "summary.tsv").write_text(text, newline="")
        print(text, end="")
        return 0
    if a.cmd == "generated":
        have = generated(ROOT)
        if a.write:
            generated_lock(ROOT).write_text("\n".join(GENERATED_HEAD + [f"{n}\t{t}\t{s}" for n, (t, s) in have.items()]) + "\n",
                                            newline="")
        bad = generated_problems(have, read_generated(ROOT))
        print("\n".join(bad) or f"{len(have)} generated networks as locked")
        return 1 if bad else 0
    bad, notes = check()
    for n in notes:
        print(n)
    for b in bad[:60]:
        print(f"::error title=provenance::{b}", file=sys.stderr)
    print(f"{len(bad)} problems" + (" (first 60 printed)" if len(bad) > 60 else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
