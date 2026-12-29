#!/usr/bin/env python3
"""Regenerate golden values from the oracles whose inputs changed.

Runs each Python oracle script in oracles/ (files ending in
`_oracle.py`) and, unless --python-only is given, each R oracle script
(files ending in `.R`). Scripts that need a package that is not installed
report it and are skipped, so a partial environment still produces every
golden file it can.

Incremental by default: a script runs only when its inputs changed since
the golden files were last written. Its inputs are the script itself,
common.py (Python; and unit.py for a unit, whose loop is the shared one),
every helper module of harness/ and harness/oracles/ it imports (directly or through
another helper), the lock its tools are installed from (tools/locks/main.txt, its
environment's oracles/envs/NAME.txt or the conda lock, tools/locks/r.txt, or
tools/oracle_env.sh and its explicit lock tools/locks/system-linux-64.conda.lock for the native
tools: a lock also moves what no script imports
directly, such as NumPy under NetworkX), the fixtures and derived data, its area's
manifest entries (or every entry for a script not named after an area; without the keys that say why and
how a difference is judged, JUDGED_KEYS, unless the script or a helper may read them), and the installed
versions of the packages the script imports (read in the interpreter that runs it), so an upgraded tool reruns too. The hash of those inputs and the oracles the
script declares (declared_oracles: ORACLE of a unit, the run_oracle calls of an R script) are kept
in golden/.hashes/<script>.json (one small committed file per script), with the hash of each part (the
script, its helpers, its lock, the fixtures, the manifest) and the tools' versions, by which
scripts/provenance.py check holds every record to the tree on each push without a tool installed. The record is a function
of the script's text and its inputs alone: the same inputs always write the same bytes, whatever
ran beside it (it once listed every VERSION file that moved while the script ran, so a neighbour's
oracle entered it and update diffs depended on the order of the run). A script whose hash is unchanged is
skipped only if the golden files of every oracle it wrote are present.

Each Python oracle that needs its own environment says so in its first
lines with `# oracle-env: <name>`; it then runs with
$NETORACLES_ORACLE_ENVS/<name>/bin/python (default ~/oracle-envs), built
from oracles/envs/<name>.txt by tools/oracle_envs.sh. When that
environment is missing the script is skipped.

    python3 run_oracles.py                 # changed scripts only
    python3 run_oracles.py --all           # every script
    python3 run_oracles.py --python-only
    python3 run_oracles.py --jobs 4 core   # scripts matching a word
    python3 run_oracles.py --rehash        # see below

--rehash records the current input hash of every script that has a record,
without running anything and without touching the golden files. Use it only
after a pure move (the files changed place or wording, not what the scripts
compute), when the goldens are known to be unchanged, in the environment that
wrote them: a script whose interpreter is missing is left alone, and the
installed tool versions enter the hash.
"""

from __future__ import annotations

import functools
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE
sys.path.insert(0, str(HERE))
import manifest_reads  # noqa: E402

ORACLES = HERE / "oracles"
GOLDEN = HERE / "golden"
HASHES = GOLDEN / ".hashes"
ENVS = Path(os.environ.get("NETORACLES_ORACLE_ENVS", Path.home() / "oracle-envs"))

# A script that computes only the manifest entries listing one oracle says
# so with `# oracle-entries: <oracle>` in its first lines, and one that computes
# only those of some areas (manifest file stems) with
# `# oracle-entries: <oracle> in <area> <area> ...`: two scripts of one tool
# that split its entries by area then rerun only when their own entries change.
ENTRIES_RE = re.compile(r"^#\s*oracle-entries:\s*([A-Za-z0-9_.-]+)(?:\s+in((?:\s+[A-Za-z0-9_.-]+)+))?\s*$", re.M)
# Every script runs with its numerical libraries on one thread: a threaded BLAS or a thread pool
# sums in an order that depends on the thread count, so the last digits of a value would follow
# the machine's core count. The adapter protocol's children run the same way
# (runner/config.toml, [children.thread_vars]).
ONE_THREAD = {name: "1" for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                                     "RAYON_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")}
# NumPy, SciPy and R's OpenBLAS pick their kernel from the CPU, and hosted runners are not one CPU:
# the last digits of dense linear algebra then follow the machine, and a rerun is held to a tolerance.
# No kernel is fixed (probe run 51665150157, 16 hosted jobs on six CPU models, unify.md finding 3):
# Haswell, once fixed here, kills the process (segmentation fault, every try) on the EPYC 9V45 and
# 9V74, and those that run on every x86-64 CPU (Sandybridge, Nehalem) still give two sets of last
# digits, one there and one elsewhere. The hosted jobs record the CPU and the kernel instead. A kernel
# named here goes to every script and into its input hash.
KERNEL: dict[str, str] = {}
CPU_KERNEL = KERNEL if platform.machine().lower() in ("x86_64", "amd64") else {}
SCRIPT_ENV = {**ONE_THREAD, **CPU_KERNEL}
ENV_RE = re.compile(r"^#\s*oracle-env:\s*([A-Za-z0-9_.-]+)\s*$", re.M)

# Versions of the packages a script uses, read in the interpreter that runs
# it: an upgraded tool reruns its scripts, an unrelated upgrade does not.
PY_VERSIONS = ("import importlib.metadata as m, sys\n"
               "dists = m.packages_distributions()\n"
               "for mod in sys.argv[1:]:\n"
               "    for d in sorted(set(dists.get(mod, []))):\n"
               "        print(f'{d}=={m.version(d)}')\n")
R_VERSIONS = ('for (p in commandArgs(TRUE)) cat(p, "==", tryCatch(format(utils::packageVersion(p)), '
              'error = function(e) "missing"), "\\n", sep = "")')
PY_IMPORT_RE = re.compile(r"^\s*(?:import|from)\s+([A-Za-z_]\w*)", re.M)
PKG_FROM_RE = re.compile(r"^\s*from\s+(\.*)([A-Za-z_][\w.]*)?\s+import\s+(\([^)]*\)|[^\n#]+)", re.M)
PKG_IMPORT_RE = re.compile(r"^\s*import\s+([A-Za-z_]\w*\.[A-Za-z_]\w*)", re.M)
R_SOURCE_RE = re.compile(r'^\s*source\(file\.path\(root((?:,\s*"[^"]+")+)\)', re.M)
# unit.R sources its two helpers in one call: `for (f in c("declared.R", "pair.R")) sys.source(file.path(lib, f), ...)`
R_LIB_RE = re.compile(r'^\s*for \(f in c\(((?:"[^"]+"(?:,\s*)?)+)\)\) sys\.source\(file\.path\(lib, f\)', re.M)
R_PKG_RE = re.compile(r"([A-Za-z][\w.]*)::|library\(([\w.]+)\)|requireNamespace\(\"([\w.]+)\"")
LOCAL_MODULES = {"common", "fixtures", "unit"}


def interpreter(script: Path) -> tuple[list[str] | None, str]:
    """The command that runs a script, or None and the reason it cannot."""
    if script.suffix == ".R":
        rscript = shutil.which("Rscript")
        return ([rscript], "") if rscript else (None, "Rscript not found")
    head = "\n".join(script.read_text().splitlines()[:10])
    m = ENV_RE.search(head)
    if not m:
        return [sys.executable, "-X", "faulthandler"], ""
    py = ENVS / m.group(1) / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        return None, f"environment {m.group(1)} not installed ({py})"
    return [str(py), "-X", "faulthandler"], ""


def tool_versions(script: Path, cmd: list[str]) -> str:
    """name==version of every package the script uses."""
    text = script.read_text()
    if script.suffix == ".R":
        pkgs = sorted({a or b or c for a, b, c in R_PKG_RE.findall(text)} - {"utils", "base"})
        code = ["-e", R_VERSIONS, "--args"]
    else:
        pkgs = sorted({m for m in PY_IMPORT_RE.findall(text)}
                      - set(sys.stdlib_module_names) - LOCAL_MODULES)
        code = ["-c", PY_VERSIONS]
    if not pkgs:
        return ""
    out = subprocess.run(cmd + code + pkgs, capture_output=True, text=True, cwd=ROOT)
    return out.stdout


def area_of(script: Path, areas: list[str]) -> str | None:
    stem = script.stem.removeprefix("r_")
    for area in sorted(areas, key=len, reverse=True):
        if stem == area or stem.startswith(area + "_"):
            return area
    return None


def package_modules(path: Path, text: str) -> list[Path]:
    """The modules of the repository's own packages (a directory beside harness/ with an
    __init__.py, such as runner/) that a source imports: `from runner import a, b`, `from runner.a
    import x`, `import runner.a`, and in a module of such a package `from . import a` and `from .a
    import x`; each with its package's __init__.py, which the import runs."""
    out = []

    def add(pkg: Path, names) -> None:
        if not (pkg / "__init__.py").is_file():
            return
        out.append(pkg / "__init__.py")
        for name in names:
            if (pkg / f"{name}.py").is_file():
                out.append(pkg / f"{name}.py")

    for m in PKG_FROM_RE.finditer(text):
        dots, mod, names = m.group(1), m.group(2) or "", m.group(3)
        if dots:
            if dots != "." or path.parent == HERE.parent:
                continue
            pkg = path.parent
        else:
            pkg = HERE.parent / mod.split(".")[0]
            mod = ".".join(mod.split(".")[1:])
        if mod:
            add(pkg, [mod.split(".")[0]])
        else:
            add(pkg, [n.strip().split(" as ")[0].strip() for n in names.strip("()").split(",") if n.strip()])
    for m in PKG_IMPORT_RE.finditer(text):
        parts = m.group(1).split(".")
        add(HERE.parent / parts[0], parts[1:2])
    return out


def local_modules(script: Path) -> list[Path]:
    """The helper modules a Python script imports, directly or through another helper (the
    script itself left out), sorted: those of harness/oracles/ and harness/, and those of the
    repository's own packages (runner/: package_modules)."""
    found: dict[Path, None] = {}
    todo = [script]
    while todo:
        path = todo.pop()
        text = path.read_text()
        for name in sorted(set(PY_IMPORT_RE.findall(text))):
            for d in (ORACLES, HERE, HERE / "tools"):
                p = d / f"{name}.py"
                if p.is_file() and p != script and p not in found:
                    found[p] = None
                    todo.append(p)
                    break
        for p in package_modules(path, text):
            if p != script and p not in found:
                found[p] = None
                todo.append(p)
    return sorted(found)


def r_sources(script: Path) -> list[Path]:
    """The files an R script sources, `source(file.path(root, "oracles", "r_lib", "pair.R"))`, directly
    or through another, sorted; one that does not exist stops the run."""
    found: dict[Path, None] = {}
    todo = [script]
    while todo:
        text = todo.pop().read_text()
        for p in ([HERE.joinpath(*re.findall(r'"([^"]+)"', parts)) for parts in R_SOURCE_RE.findall(text)]
                  + [ORACLES / "r_lib" / f for names in R_LIB_RE.findall(text) for f in re.findall(r'"([^"]+)"', names)]):
            if p not in found:
                found[p] = None
                todo.append(p)
    return sorted(found)


def lock_of(script: Path) -> Path | None:
    """The lock that installs what the script runs with, or None when there is none to read."""
    if script.suffix == ".R":
        lock = HERE / "tools" / "locks" / "r.txt"
    else:
        text = script.read_text()
        m = ENV_RE.search("\n".join(text.splitlines()[:10]))
        if m:
            lock = ORACLES / "envs" / f"{m.group(1)}.txt"
            if not lock.is_file():
                lock = HERE / "tools" / "locks" / f"{m.group(1)}.conda.lock"
        elif "system_run" in text:
            lock = HERE / "tools" / "oracle_env.sh"
        else:
            lock = HERE / "tools" / "locks" / "main.txt"
    return lock if lock.is_file() else None


def source_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


PARTS = ("script", "helpers", "lock", "fixtures", "manifest")     # what a record keeps apart, so that a check names what moved


# The keys of an entry and of its tool blocks that say in words what was called and why a value differs, or how the judge
# takes a difference. A script that asks for none of them computes the same value whatever they say, so a sentence put
# right makes no value stale. Such a key is left out of a script's inputs only when manifest_reads.py can follow the
# entries through its source (else the whole entry is an input) and neither the script nor a helper names the key
# (as a string, or after R's `$`): groups_networkx_oracle.py asks `differs_on`, which stays. No other key is ever left out.
# scripts/unread_keys.py shows it by running: with other text under these keys the script writes the same bytes.
JUDGED_KEYS = ("call", "conditioned", "differs_on", "differs_when", "everywhere", "expect", "most", "note", "reason",
               "rerun_reason", "scaled", "size_reason", "tolerance", "undefined_reason", "witness")


@functools.lru_cache(maxsize=None)
def _unread_keys(paths: tuple[Path, ...], texts: tuple[str, ...]) -> frozenset[str]:
    if manifest_reads.reads_whole([p for p in paths if p.suffix in (".py", ".R")]):
        return frozenset()
    return frozenset(JUDGED_KEYS).difference(*(manifest_reads.names(p, JUDGED_KEYS) for p in paths))


def unread_keys(paths: list[Path]) -> frozenset[str]:
    """The JUDGED_KEYS that a script does not read: `paths` are its file and those of its helpers."""
    paths = sorted(paths)
    return _unread_keys(tuple(paths), tuple(p.read_text(errors="replace") for p in paths))


CALL_KEYS = ("params", "applies_to", "requires_weights")          # always inputs of a script that names its entries


def _asked_keys(paths: list[Path]):
    """asked(spec): the keys of an entry beside CALL_KEYS and `oracles` that the script can read, by the same two rules as
    unread_keys: every one when the entries cannot be followed through its sources, else those that a source names."""
    sources = [p for p in sorted(paths) if p.suffix in (".py", ".R")]
    whole = bool(manifest_reads.reads_whole(sources))
    named: dict = {}

    def asked(spec: dict) -> set[str]:
        new = tuple(sorted(set(spec) - {*CALL_KEYS, "oracles"} - set(named)))
        if new:
            said = set(new) if whole else set().union(*(manifest_reads.names(p, new) for p in sources))
            named.update((k, k in said) for k in new)
        return {k for k in spec if named.get(k)}
    return asked


def left_out(script: Path) -> frozenset[str]:
    """The keys of its manifest entries that a script's input record leaves out."""
    return inputs_of(script, None)["left_out"]


def _input_block(block, left: frozenset[str]):
    return {k: v for k, v in block.items() if k not in left} if isinstance(block, dict) else block


def entry_inputs(spec: dict, left: frozenset[str]) -> dict:
    """An entry as an input of a script: without the keys the script does not read, at the entry and in its tool blocks."""
    out = _input_block(spec, left)
    if isinstance(out.get("oracles"), dict):
        out["oracles"] = {o: _input_block(b, left) for o, b in out["oracles"].items()}
    return out


def input_hash(script: Path, cmd: list[str]) -> str:
    return inputs_of(script, cmd)["inputs"]


@functools.lru_cache(maxsize=256)
def _parsed(text: str) -> dict:
    """A manifest file's entries (read only): parsed once per text, not once per script."""
    import yaml
    return yaml.safe_load(text) or {}


def inputs_of(script: Path, cmd: list[str] | None) -> dict:
    """{"inputs": the hash of every input, "parts": {part: hash of that part's files}, "tools": the
    installed versions}. The parts are functions of the repository's files alone, so
    scripts/provenance.py recomputes them where no tool is installed (`cmd` None: no "inputs" and no
    "tools", which only the script's own interpreter can say)."""
    h = hashlib.sha256()
    parts = {k: hashlib.sha256() for k in PARTS}
    added = set()
    part = "script"

    def feed(data: bytes) -> None:
        h.update(data)
        parts[part].update(data)

    def add(path: Path) -> None:
        added.add(path)
        try:
            name = path.relative_to(ROOT).as_posix()
        except ValueError:          # a module of the repository's own packages (runner/)
            name = "../" + path.relative_to(HERE.parent).as_posix()
        feed(name.encode() + b"\0")
        feed(source_bytes(path) + b"\0")

    add(script)
    part = "helpers"
    if script.suffix == ".py":
        add(HERE / "common.py")
        if "tool_common" in script.read_text():
            add(ORACLES / "tool_common.py")
        if "unit.main(" in script.read_text():
            add(HERE / "unit.py")       # a unit's loop is the shared one (unify.md)
    if script.suffix == ".R":
        add(HERE / "fixture_edges.R")   # how every R script reads a fixture's weights
        for p in r_sources(script):
            if p not in added:
                add(p)                  # the shared loop (unit.R) and the helpers of oracles/r_lib/
    # Driver sources of a system-tool oracle (oracles/system/<tool>/).
    drivers = ORACLES / "system" / script.stem.removesuffix("_oracle")
    for p in sorted(drivers.rglob("*")) if drivers.is_dir() else []:
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
            add(p)
    if script.suffix == ".py" and "system_run" in script.read_text():
        add(ORACLES / "system_run.py")
    if script.suffix == ".py":
        for p in local_modules(script):
            if p not in added:
                add(p)
    left = unread_keys(list(added))
    part = "lock"
    lock = lock_of(script)
    if lock is not None:
        add(lock)
        if lock.name == "oracle_env.sh":
            # the explicit lock it installs on the platform that writes the reference outputs
            add(HERE / "tools" / "locks" / "system-linux-64.conda.lock")
        if lock.name == "r.txt":
            # every package r.txt brings with it, and the system libraries they link
            add(HERE / "tools" / "locks" / "r-packages.txt")
            add(HERE / "tools" / "locks" / "r-system.txt")
    part = "fixtures"
    for d in (HERE / "fixtures", HERE / "derived"):
        for p in sorted(d.rglob("*")):
            # Bytecode caches are written when a script or check imports
            # derived/ (they hold source times), so they never enter the hash.
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                add(p)
    part = "manifest"
    # presets.yaml holds candidate-side convention checks only (no oracle
    # computes them), so it never reruns a script.
    manifests = sorted(p for p in (HERE / "manifest").glob("*.yaml")
                       if p.stem != "presets")
    head = "\n".join(script.read_text().splitlines()[:30])
    entries = ENTRIES_RE.search(head)
    if entries:
        # The script computes only the entries that list its oracle, so only
        # those (call parameters and that oracle's block) enter the hash, and
        # editing other entries does not rerun it. Beside CALL_KEYS every other key of the entry that the
        # script or a helper names enters it too (`object` says which check of an answer some values are),
        # and all of them where manifest_reads.py cannot follow the entry.
        name = entries.group(1)
        asked = _asked_keys(list(added))
        only = set(entries.group(2).split()) if entries.group(2) else None
        for p in manifests:
            if only is not None and p.stem not in only:
                continue
            for key, spec in _parsed(p.read_text()).items():
                if name in spec.get("oracles", {}):
                    call = {k: spec.get(k) for k in CALL_KEYS} | {k: v for k, v in spec.items() if k in asked(spec)}
                    call["oracle"] = _input_block(spec["oracles"][name], left)
                    feed(json.dumps([key, call], sort_keys=True).encode() + b"\0")
    else:
        area = area_of(script, [p.stem for p in manifests])
        for p in manifests:
            if area is None or p.stem == area:
                feed(p.stem.encode() + b"\0")
                for key, spec in _parsed(p.read_text()).items():        # as read: in file order, numbers as they parse
                    feed(repr([key, entry_inputs(spec, left)]).encode() + b"\0")
        if area == "readings":
            # a reading evaluates another entry (`of`) under that entry's parameters
            specs = {k: v for p in manifests for k, v in _parsed(p.read_text()).items()}
            of = {v["params"]["of"] for v in specs.values() if v["params"].get("fn") == "reading"}
            feed(json.dumps([[k, specs[k].get("params")] for k in sorted(of)], sort_keys=True).encode() + b"\0")
    kernel = json.dumps(KERNEL, sort_keys=True).encode()
    parts["lock"].update(kernel)
    out = {"parts": {k: v.hexdigest() for k, v in parts.items()}, "left_out": left}
    if cmd is not None:
        tools = tool_versions(script, cmd)
        h.update(tools.encode())
        h.update(kernel)
        out.update(inputs=h.hexdigest(), tools=tools.split("\n")[:-1])
    return out


R_RUN_RE = re.compile(r"^\s*run_oracle\(\"([A-Za-z0-9_.-]+)\"", re.M)
UNIT_ORACLE_RE = re.compile(r"^ORACLE\s*=\s*[\"']([A-Za-z0-9_.-]+)[\"']", re.M)


def declared_oracles(script: Path) -> list[str] | None:
    """The oracles a script writes by its own text, sorted: ORACLE of a Python unit, the run_oracle
    calls of an R script (harness/unit.py reads them the same way). None when it declares none."""
    text = script.read_text()
    found = R_RUN_RE.findall(text) if script.suffix == ".R" else UNIT_ORACLE_RE.findall(text)
    return sorted(set(found)) or None


def record_text(digest: str, oracles: list[str], detail: dict | None = None) -> str:
    """The bytes of an input record: the same for the same inputs. `detail` (inputs_of) adds the hash
    of each part and the tools' versions, by which scripts/provenance.py holds the record to the tree."""
    rec = {"inputs": digest, "oracles": sorted(set(oracles))}
    if detail:
        rec.update(parts=detail["parts"], tools=detail["tools"])
    return json.dumps(rec, indent=1) + "\n"


def record_path(script: Path) -> Path:
    return HASHES / f"{script.name}.json"


def up_to_date(script: Path, digest: str) -> bool:
    try:
        rec = json.loads(record_path(script).read_text())
    except (OSError, ValueError):
        return False
    return (rec.get("inputs") == digest
            and all((GOLDEN / o / "VERSION").exists() for o in rec.get("oracles", [])))


# The line a loop prints for a cell without a value: failed, refused or declined (harness/unit.py,
# harness/unit.R and the R scripts that carry their own loop), or stopped (r_lib/pair.R). An R loop, which
# may run several tools, names its tool in brackets: the line then speaks for that tool alone.
NO_VALUE = re.compile(r"^(?:\s+(?:error: |(?:refused|declined)(?: \(\w+\)| \[(?P<tool>[\w.-]+)\])?: )?|timing \S+ )"
                      r"(?P<entry>\S+) on (?P<graph>[\w.-]+): (?P<why>.*)$")
STALE = "old reference output left: "


def left_behind(out: str, oracles: list[str], since: float, golden: Path) -> list[str]:
    """The cells a script reported without a value in `out` whose reference output is still there,
    not written since `since`: old bytes that would pass for this run's. A cell the script passes
    over without a word is found by scripts/golden_audit.py unwritten."""
    found = []
    for line in out.splitlines():
        m = NO_VALUE.match(line)
        if m and line.startswith("timing ") and not re.search(r" s \((error|stopped): ", line):
            continue    # a cell that took long and has its value
        for oracle in oracles if m else ():
            if m["tool"] not in (None, oracle):
                continue
            f = golden / oracle / m["graph"] / f"{m['entry']}.csv"
            if f.is_file() and f.stat().st_mtime < since:
                found.append(f"{STALE}{oracle} {m['entry']} on {m['graph']}: {m['why']}")
    return sorted(set(found))


def run(script: Path, force: bool, env: dict[str, str] | None = None,
        record_oracles: list[str] | None = None) -> tuple[str, str, str]:
    """Runs one script; returns (name, status, output). `env` adds to the script's environment (a
    hosted job points NETORACLES_FIXTURES_DIR at its share of the fixtures,
    scripts/oracle_jobs.py). Its input record names the oracles it declares (declared_oracles;
    `record_oracles`, when given, in their place), never the VERSION files that moved while it ran,
    which counted a neighbour's too. A script that declares none fails before it runs."""
    cmd, why = interpreter(script)
    if cmd is None:
        return script.name, "skipped", why
    oracles = sorted(record_oracles) if record_oracles is not None else declared_oracles(script)
    if not oracles:
        return script.name, "FAILED (no oracle declared)", (
            "declares no oracle (ORACLE = \"...\" of a unit, run_oracle(\"...\") of an R script), "
            "so its input record could name none")
    digest = input_hash(script, cmd)
    if not force and up_to_date(script, digest):
        return script.name, "unchanged", ""
    detail = inputs_of(script, cmd)
    t0 = time.monotonic()
    started = time.time() - 1     # a file system may keep whole seconds
    # A script that does not end must not hold its job for hours: after this many
    # minutes it is stopped and reported as FAILED (its outputs stay as they were).
    limit = float(os.environ.get("NETORACLES_SCRIPT_MAX_MINUTES", "150")) * 60
    with tempfile.TemporaryDirectory() as tmp:
        progress = Path(tmp) / "progress"       # harness/unit.py starting(): the cell under way, said by the script itself
        try:
            p = subprocess.run(cmd + [str(script)], cwd=ROOT, capture_output=True, text=True, timeout=limit,
                               env={**os.environ, **SCRIPT_ENV, "NETORACLES_PROGRESS": str(progress), **(env or {})})
        except subprocess.TimeoutExpired as exc:
            secs = time.monotonic() - t0
            got = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", "replace")
            cell = (progress.read_text().splitlines() or [""])[-1] if progress.is_file() else ""
            return script.name, f"FAILED ({secs:.0f}s)", (got or "") + f"\nstopped: no end after {limit / 60:.0f} min" + (
                f", in the cell {cell}" if cell else "")
    secs = time.monotonic() - t0
    out = (p.stdout + p.stderr).rstrip()
    if p.returncode < 0:
        out += f"\n(killed by signal {-p.returncode})"
    if p.returncode == 3:
        # The script's tool is not installed here: nothing was written, and
        # nothing is recorded, so the committed goldens stay and it retries.
        return script.name, "skipped", out
    if p.returncode:
        return script.name, f"FAILED ({secs:.0f}s)", out
    left = left_behind(out, oracles, started, GOLDEN)
    if left:
        # the committed file would pass for this run's: no input record either, so the next update reruns it
        out += "\n" + "\n".join([f"{len(left)} old reference output(s) left in place:", *left])
        return script.name, f"FAILED ({secs:.0f}s)", out
    HASHES.mkdir(parents=True, exist_ok=True)
    record_path(script).write_text(record_text(digest, oracles, detail), newline="")
    return script.name, f"ran ({secs:.0f}s)", out


def rehash(scripts: list[Path]) -> int:
    """Records the current input hash next to the oracles each script declares; runs nothing."""
    counts = {"rehashed": 0, "unchanged": 0, "skipped": 0}
    for script in scripts:
        cmd, why = interpreter(script)
        try:
            old = json.loads(record_path(script).read_text())
        except (OSError, ValueError):
            old = None
        if cmd is None or old is None:
            counts["skipped"] += 1
            print(f"== {script.name}: skipped ({why or 'no record'})")
            continue
        digest = input_hash(script, cmd)
        text = record_text(digest, declared_oracles(script) or old.get("oracles", []), inputs_of(script, cmd))
        if record_path(script).read_text() == text:
            counts["unchanged"] += 1
            continue
        record_path(script).write_text(text, newline="")
        counts["rehashed"] += 1
    print(f"oracle scripts: {counts['rehashed']} rehashed, {counts['unchanged']} unchanged, "
          f"{counts['skipped']} skipped (nothing was run)")
    return 0


def default_jobs() -> int:
    """Scripts run at once: NETORACLES_JOBS when set (a CI job
    can set it to its share of the CPUs), else the CPUs this process may
    run on (its affinity, not the whole machine as os.cpu_count says)."""
    env = os.environ.get("NETORACLES_JOBS", "")
    if env.isdigit() and int(env) > 0:
        return int(env)
    try:
        return len(os.sched_getaffinity(0)) or 2
    except AttributeError:
        return os.cpu_count() or 2


def main(argv: list[str]) -> int:
    python_only = "--python-only" in argv
    force = "--all" in argv
    jobs = default_jobs()
    words = []
    it = iter(argv)
    for a in it:
        if a == "--jobs":
            jobs = int(next(it))
        elif not a.startswith("--"):
            words.append(a)
    scripts = sorted(ORACLES.glob("*_oracle.py"))
    if not python_only:
        scripts += sorted(ORACLES.glob("*.R"))
    if words:
        scripts = [s for s in scripts if any(w in s.name for w in words)]
    if "--rehash" in argv:
        return rehash(scripts)
    # Slowest first (by the size of the script, a rough proxy), so the long
    # ones do not start last.
    scripts.sort(key=lambda s: -s.stat().st_size)
    t0 = time.monotonic()
    failed = []
    counts: dict[str, int] = {}
    with ThreadPoolExecutor(max_workers=max(1, jobs)) as pool:
        # Reported as each script finishes, so a slow or hung one is visible.
        futures = [pool.submit(run, s, force) for s in scripts]
        for fut in as_completed(futures):
            name, status, out = fut.result()
            counts[status.split()[0]] = counts.get(status.split()[0], 0) + 1
            if status == "unchanged":
                continue
            print(f"== {name}: {status}", flush=True)
            if out:
                print("   " + out.replace("\n", "\n   "))
            if status.startswith("FAILED"):
                failed.append(name)
    print(f"oracle scripts: {counts.get('ran', 0)} ran, {counts.get('unchanged', 0)} unchanged, "
          f"{counts.get('skipped', 0)} skipped, {counts.get('FAILED', 0)} failed "
          f"in {time.monotonic() - t0:.0f}s")
    if failed:
        print("Oracle scripts failed: " + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__.strip())
        sys.exit(0)
    sys.exit(main(sys.argv[1:]))
