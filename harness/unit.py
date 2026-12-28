"""Units: one tool's way to compute one cell, said once (unify.md).

A unit is an oracle script without a loop of its own. It names its tool and
the manifest files it reads and defines the value of one (entry, fixture):

    ORACLE = "networkx"            # the tool: golden/<ORACLE>/
    AREA = "paths"                 # manifest file(s): a name, a tuple of names, or None for all

    def version() -> str           # the line written to golden/<ORACLE>/VERSION
    def cell(variant, spec, fx)    # the rows of one (entry, fixture), as write_values takes
                                   # them, or None when the tool has no value there

    if __name__ == "__main__":
        import unit
        sys.exit(unit.main(__name__))

`cell` may raise unit.Refused(reason) for an input the tool rejects: nothing is
written and the refusal is reported, as `declared` where the manifest says the
tool has no answer on that input (undefined_on, undefined_when, only_on) and as
`undeclared` otherwise. An undeclared refusal is either a fact about the tool
that the manifest does not record yet or an error of the script that looks like
one (a wrong parameter name, a changed signature); with NETORACLES_UNDECLARED=fail
in the environment (the hosted oracle jobs: scripts/oracle_jobs.py run --no-skips)
it fails the run after every cell was tried. It may raise unit.Declined(reason) where it would return
None, to say why the script itself has no value there (a size limit, an input outside the definition):
nothing is written, the reason is printed, and the run does not fail. Any other exception is an error of that cell alone:
it is printed (`error: ENTRY on FIXTURE: ...`, the traceback on stderr), the other cells run, and
the run fails at its end; the hard limit (TimeoutError) ends it at once. A unit must not depend on which cells ran before it. TIME_LIMIT (seconds), when the
unit names one, is a hard limit on the whole loop.

A tool that is a batch program (a compiled or JVM driver that reads fixture
directories and writes the golden files itself) defines, in place of `cell`:

    def batch(fixtures: Path, out: Path) -> None
                                   # runs the driver over every fixture directory under
                                   # `fixtures`; it writes out/<fixture>/<entry>.csv

Its files are installed as the driver wrote them (the tool's own number
format). Over the protocol the driver runs on the one fixture loaded, and a
cell's golden text is its file.

Two readers share `cell`: `main` here (the one loop, in process: what
run_oracles.py, the sized driver and the fuzz lane run) and unit_adapter.py
(the same cells over the adapter protocol, where the tool is judged, timed
and written from like any candidate).

    python3 unit.py list               # every unit and its tool
    python3 unit.py check              # fail when an oracle script is not a unit
    python3 unit.py candidate TOOL DIR # a candidate directory for a tracked tool
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import signal
import sys
import tempfile
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

ORACLES_DIR = HERE / "oracles"
UNIT_RE = re.compile(r"^\s*sys\.exit\(unit\.main\(__name__\)\)", re.M)
ORACLE_RE = re.compile(r"^ORACLE\s*=\s*[\"']([A-Za-z0-9_.-]+)[\"']", re.M)


class Refused(Exception):
    """The tool rejects this input: no value, and the reason why."""


class Declined(Exception):
    """The script has no value on this input, and says why: as `return None`, with its reason."""


def nothing(why: str) -> None:
    """The None of a function that has no value to give, with its reason. Where the cell then has none either, `answer`
    declines it for the last reason given: so a helper says why, and those that call it need not."""
    WHY.append(why)


WHY: list[str] = []


def within(n: int, limit: int, what: str = "nodes") -> None:
    """Declines an input of more than `limit` nodes. Every script says its size limits by this one
    sentence, which fuzz/known/stops.tsv lists with the number."""
    if n > limit:
        raise Declined(f"more than {limit} {what}")


def manifest_of(mod) -> dict:
    """The manifest entries a unit reads, in file order."""
    area = getattr(mod, "AREA", None)
    if area is None:
        return common.load_manifest()
    if isinstance(area, str):
        return common.load_area(area)
    out: dict = {}
    for a in area:
        out.update(common.load_area(a))
    return out


def declared_undefined(ospec: dict, fx) -> bool:
    """Whether the manifest declares that the oracle has no answer on this fixture."""
    tags = set(fx.tags) | {"directed" if fx.directed else "undirected"}
    return (fx.name in ospec.get("undefined_on", []) or bool(tags & set(ospec.get("undefined_when", [])))
            or common.elsewhere(ospec, fx))


def sample_params(spec: dict, fx) -> dict:
    """The params of a seed-sample entry as its oracle draws them on this fixture: `seeds` is the
    number of lines to write. On a fixture of the committed corpus that is the entry's reference
    sample (seeds 0..seeds-1) followed by `randomized.screen_blocks` further blocks of as many
    seeds each: fresh draws no verdict is read from, on which every pair of reference tools is
    screened before it is admitted as one law (harness/randomized.md, "The screen"). A generated
    graph (the fuzz lane) or a sized one has no screen: the reference sample only."""
    e = dict(spec["params"])
    extra = int((spec.get("randomized") or {}).get("screen_blocks", 0))
    if extra and (HERE / "fixtures" / fx.name / "meta.json").exists():
        e["seeds"] = int(e["seeds"]) * (1 + extra)
    return e


def golden_text(rows) -> str:
    """The body of the golden file write_values writes for these rows (the one codec)."""
    keep = common.GOLDEN
    with tempfile.TemporaryDirectory() as d:
        common.GOLDEN = Path(d)
        try:
            common.write_values("o", "f", "v", rows)
            with open(Path(d) / "o" / "f" / "v.csv", newline="") as fh:
                return fh.read()
        finally:
            common.GOLDEN = keep


CELL_ERROR = re.compile(r"^  error: (\S+) on (\S+): (.*)$")
CELL_ERRORS = "cell(s) ended in an error"
# A cell without a value whose reason the script gives (fuzz/run.py reads these lines). The R scripts, which
# run several tools, name the tool in brackets (oracles/r_lib/declared.R refused_line).
CELL_DECLINED = re.compile(r"^  (declined|refused)(?: \((?:un)?declared\)| \[(\S+)\])?: (\S+) on (\S+): (.*)$")


def skip_cells() -> set[str]:
    """`ORACLE ENTRY FIXTURE` of the cells this run leaves out: the lines of the file NETORACLES_SKIP_CELLS
    names. fuzz/run.py starts a script again without the cell that ran into its time limit."""
    p = os.environ.get("NETORACLES_SKIP_CELLS")
    return set(Path(p).read_text().splitlines()) if p else set()


def starting(cell: str) -> None:
    """The cell is appended to the file NETORACLES_PROGRESS names before it runs, so that whoever stops
    the script knows at which cell it was."""
    p = os.environ.get("NETORACLES_PROGRESS")
    if p:
        with open(p, "a") as f:
            f.write(cell + "\n")


def error_line(variant: str, name: str, exc: BaseException) -> str:
    """The line of a cell that raised, as CELL_ERROR reads it."""
    said = " ".join(str(exc).split())
    if len(said) > 300:         # both ends: a tool may print its whole input before it says what is wrong
        said = said[:195] + " ... " + said[-100:]
    return f"  error: {variant} on {name}: {type(exc).__name__}: {said}"


def answer(mod, variant: str, spec: dict, fx):
    """mod.cell(variant, spec, fx). A definition may step from node to node by calling itself, as deep as the longest path
    of the network, which Python stops at 1000 calls: it gets room for the network at hand. A tool runs under Python's own
    limit, as it does for its users. A cell that has nothing is declined for the reason given (nothing), and on
    the network without nodes for that: there a definition may also ask for a least element, a mean or a node that is not there."""
    WHY.clear()
    before = sys.getrecursionlimit()
    if mod.ORACLE == "definition":
        sys.setrecursionlimit(max(before, CALLS + CALLS_PER_NODE * fx.n))
    try:
        rows = mod.cell(variant, spec, fx)
    except (ArithmeticError, IndexError, TypeError, ValueError):
        if fx.n or mod.ORACLE != "definition":
            raise
        rows = None
    finally:
        sys.setrecursionlimit(before)
    if rows is None and (fx.n == 0 or WHY):
        raise Declined(WHY[-1] if fx.n else "no nodes")
    return rows


CALLS, CALLS_PER_NODE = 10_000, 10


def _alarm(signum, frame):
    raise TimeoutError("the unit ran over its hard limit (TIME_LIMIT seconds)")


def emit(mod) -> int:
    """The one loop: every (fixture, entry) the manifest lists for the unit's tool, in fixture then
    manifest order. common.applies is asked just before a cell and common.write_values called just
    after it, which is what the sized driver times. A cell the manifest declares undefined on one of
    the real small networks is not run (common.declared_skip: there the computation can fail or not
    end, and the declaration carries the reason); on the older fixtures every cell runs. With
    NETORACLES_SKIP_DECLARED in the environment (the fuzz lane, whose triage reads no value there) no
    declared cell runs on any graph."""
    oracle = mod.ORACLE
    limit = getattr(mod, "TIME_LIMIT", None)
    if limit and hasattr(signal, "SIGALRM"):
        signal.signal(signal.SIGALRM, _alarm)
        signal.alarm(int(limit))
    manifest = manifest_of(mod)
    skip_all = bool(os.environ.get("NETORACLES_SKIP_DECLARED"))
    wrote, declined, skipped, refused, errors, why_not = 0, 0, 0, [], 0, []
    left_out = skip_cells()
    for name in common.fixture_names():
        fx = common.load_fixture(name)
        for variant, spec in manifest.items():
            if oracle not in spec["oracles"] or not common.applies(spec, fx):
                continue
            if common.declared_skip(spec, oracle, fx) or skip_all and declared_undefined(spec["oracles"][oracle] or {}, fx):
                skipped += 1
                continue
            if f"{oracle} {variant} {name}" in left_out:
                continue
            starting(f"{oracle} {variant} {name}")
            try:
                rows = answer(mod, variant, spec, fx)
            except Refused as exc:
                how = "declared" if declared_undefined(spec["oracles"][oracle], fx) else "undeclared"
                refused.append((variant, name, how, str(exc)[:200]))
                continue
            except Declined as exc:
                declined += 1
                why_not.append((variant, name, " ".join(str(exc).split())[:200]))
                continue
            except TimeoutError:
                raise
            except Exception as exc:      # noqa: BLE001 (whatever the tool or the script raised)
                errors += 1
                traceback.print_exc()
                print(error_line(variant, name, exc), flush=True)
                continue
            if rows is None:
                declined += 1
                continue
            common.write_values(oracle, name, variant, rows)
            wrote += 1
    starting("")            # past the last cell
    version = mod.version()
    common.write_version(oracle, version)
    label = getattr(mod, "AREA", None)
    label = "" if label is None else f" ({label if isinstance(label, str) else ', '.join(label)})"
    print(f"{version}{label}: wrote {wrote} golden files, {declined} cells without a value, "
          f"{len(refused)} refused, {skipped} declared undefined "
          f"{'here' if skip_all else 'on the real small networks'} (not run)")
    for variant, name, how, why in refused:
        print(f"  refused ({how}): {variant} on {name}: {why}")
    for variant, name, why in why_not:
        print(f"  declined: {variant} on {name}: {why}")
    if hasattr(mod, "finish"):
        mod.finish()
    if errors:
        print(f"{oracle}: {errors} {CELL_ERRORS}")
        return 1
    undeclared = sum(1 for r in refused if r[2] == "undeclared")
    if undeclared and os.environ.get("NETORACLES_UNDECLARED") == "fail":
        print(f"{oracle}: {undeclared} refusal(s) the manifest does not declare (undefined_on, undefined_when "
              "or only_on of the tool's block): declare each with its reason, or fix the script",
              file=sys.stderr)
        return 1
    return 0


def drop_declared(oracle: str, out: Path) -> int:
    """A batch driver runs every pair it knows: its files of pairs the manifest declares undefined
    on the real small networks (common.declared_skip) are removed before they are installed, as
    `emit` does not run them, so the committed file of such a pair goes too (replace_outputs).
    Returns the number removed."""
    manifest = common.load_manifest()
    gone = 0
    for d in sorted(p for p in out.iterdir() if p.is_dir()) if out.exists() else []:
        if not d.name.startswith("real_small_"):
            continue
        fx = common.load_fixture(d.name)
        for f in sorted(d.glob("*.csv")):
            spec = manifest.get(f.stem)
            if spec is not None and common.declared_skip(spec, oracle, fx):
                f.unlink()
                gone += 1
    return gone


def emit_batch(mod) -> int:
    """A batch unit's loop: the driver once over the fixtures, its files installed under
    golden/<tool> (files of entries the driver wrote replace the committed ones on every fixture,
    files of other scripts of the tool stay: system_run.replace_outputs)."""
    if str(ORACLES_DIR) not in sys.path:
        sys.path.insert(0, str(ORACLES_DIR))
    import system_run
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "golden"
        mod.batch(common.FIXTURES, out)
        drop_declared(mod.ORACLE, out)
        wrote = sum(1 for p in out.rglob("*.csv"))
        system_run.replace_outputs(out, common.GOLDEN / mod.ORACLE)
    version = mod.version()     # after the run: a driver that prints its version has run by now
    common.write_version(mod.ORACLE, version)
    print(f"{version}: wrote {wrote} golden files (batch)")
    return 0


def refused_arguments(doc: str | None, args: list[str]) -> int | None:
    """An oracle script takes no arguments (its settings are environment variables) and writes reference
    outputs as soon as it runs. So an argument stops it before it writes: `-h` and `--help` print what the script is, any
    other is refused with status 2. None when there is none. oracles/r_lib/declared.R does the same for the R scripts."""
    if not args:
        return None
    if args in (["-h"], ["--help"]):
        print((doc or "").strip() + "\n\nRun without arguments, it writes its reference outputs.")
        return 0
    print(f"unknown argument {' '.join(args)}: an oracle script takes none; run without, it writes its reference outputs. "
          "Nothing was written.", file=sys.stderr)
    return 2


def main(name: str) -> int:
    mod = sys.modules[name]
    stop = refused_arguments(mod.__doc__, sys.argv[1:])
    if stop is not None:
        return stop
    return emit_batch(mod) if hasattr(mod, "batch") else emit(mod)


# ------------------------------------------------------------ discovery

def unit_files(oracles_dir: Path = ORACLES_DIR) -> dict[str, list[Path]]:
    """{tool: [unit files]} of oracles/, read from the files' text (nothing is imported)."""
    out: dict[str, list[Path]] = {}
    for p in sorted(oracles_dir.glob("*_oracle.py")):
        text = p.read_text()
        m = ORACLE_RE.search(text)
        if m and UNIT_RE.search(text):
            out.setdefault(m.group(1), []).append(p)
    return out


R_HOOK = "unit_register(oracle, version, compute)"
R_SHARED = 'source(file.path(root, "unit.R"))'      # the shared loop, which has the hook
R_RUN_RE = re.compile(r"^\s*run_oracle\(\"([A-Za-z0-9_.-]+)\"", re.M)


def r_unit_files(oracles_dir: Path = ORACLES_DIR) -> dict[str, list[Path]]:
    """{tool: [R scripts]} whose loop registers with runner/adapters/host.R (the hook line in
    run_oracle) and that call run_oracle("TOOL", ...) at the top level."""
    out: dict[str, list[Path]] = {}
    for p in sorted(oracles_dir.glob("*.R")):
        text = p.read_text()
        if R_HOOK in text or R_SHARED in text:
            for tool in R_RUN_RE.findall(text):
                out.setdefault(tool, []).append(p)
    return out


def not_units(oracles_dir: Path = ORACLES_DIR) -> list[str]:
    """The oracle scripts of oracles/ (`*_oracle.py`, `*.R`) that are not units: a script with a loop
    of its own is not served over the protocol and escapes what the units are held to."""
    found = {p.name for files in [*unit_files(oracles_dir).values(), *r_unit_files(oracles_dir).values()]
             for p in files}
    return sorted(p.name for pattern in ("*_oracle.py", "*.R") for p in oracles_dir.glob(pattern)
                  if p.name not in found)


def load_unit(path: Path):
    """The unit's module. Its directory goes on the path first, as when the script runs on its own
    (the scripts import their shared helpers by name)."""
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location("unit_" + path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def entries_of(tool: str) -> list[str]:
    """Manifest entries that list the tool itself (not `<tool>/<entry>` keys, which read
    another entry's goldens)."""
    return [k for k, spec in common.load_manifest().items() if tool in spec.get("oracles", {})]


ENV_RE = re.compile(r"^#\s*oracle-env:\s*([A-Za-z0-9_.-]+)\s*$", re.M)


def interpreter_of(tool: str) -> str:
    """The interpreter the tool's units run under: the one of their `# oracle-env: NAME` line
    ($NETORACLES_ORACLE_ENVS/NAME/bin/python, as run_oracles.py runs them), or the runner's own
    ("{python}") for units without the line. Units of one tool that name different
    environments cannot be served by one process."""
    names = set()
    for p in unit_files()[tool]:
        m = ENV_RE.search("\n".join(p.read_text().splitlines()[:10]))
        names.add(m.group(1) if m else None)
    if len(names) != 1:
        raise SystemExit(f"{tool}: its units name different environments ({sorted(map(str, names))})")
    name = names.pop()
    if name is None:
        return "{python}"
    envs = Path(os.environ.get("NETORACLES_ORACLE_ENVS", Path.home() / "oracle-envs"))
    py = envs / name / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        raise SystemExit(f"{tool}: the environment {name} is not built ({py} is missing; "
                         "harness/tools/oracle_envs.sh)")
    return py.as_posix()


def write_candidate(tool: str, dest: Path) -> None:
    """A candidate directory for a tracked tool: the host serving its units, and every manifest
    entry that lists it. `oracle` names the manifest tool the candidate is."""
    env = {}
    if tool in unit_files():
        adapter = (HERE / "unit_adapter.py").as_posix()
        cmd = [interpreter_of(tool), "-P", "-m", "runner.adapters.host", "--tool", tool, "--file", adapter,
               "--options", json.dumps({"tool": tool})]
        if any("system_run" in p.read_text() for p in unit_files()[tool]):
            # a native tool's driver finds its private prefix and its caches through these,
            # which the runner's scrubbed environment drops
            env = {k: os.environ[k] for k in ("HOME", "ORACLE_ENV", "ORACLE_BOOTSTRAP") if os.environ.get(k)}
    elif tool in r_unit_files():
        cmd = ["Rscript", (HERE.parent / "runner" / "adapters" / "host.R").as_posix(),
               *(p.as_posix() for p in r_unit_files()[tool]), tool]
        # the R library the lock was installed into, which the runner's scrubbed environment drops
        env = {k: os.environ[k] for k in ("R_LIBS_USER", "R_LIBS", "R_LIBS_SITE", "HOME") if os.environ.get(k)}
        # the manifests are UTF-8, and the scripts read them in the locale they run in
        env["LC_ALL"] = os.environ.get("LC_ALL") or os.environ.get("LANG") or "C.UTF-8"
    else:
        tools = sorted(set(unit_files()) | set(r_unit_files()))
        raise SystemExit(f"no unit of {tool!r}; tools with units: {', '.join(tools) or 'none'}")
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "candidate.toml").write_text(
        f"# Generated by harness/unit.py candidate {tool}: the tracked tool behind the candidate interface.\n"
        f"name = {json.dumps(tool)}\nprotocol = 1\noracle = {json.dumps(tool)}\n"
        f"cmd = {json.dumps(cmd)}\nthreads = [1]\n"
        + ("[env]\n" + "".join(f"{k} = {json.dumps(v)}\n" for k, v in env.items()) if env else ""))
    lines = ["# Generated: every manifest entry that lists the tool; the unit reads the entry's params.\n",
             "[verify]\n"]
    lines += [f"{json.dumps(k)} = {{}}\n" for k in entries_of(tool)]
    (dest / "entries.toml").write_text("".join(lines))


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["list"]:
        for tool, files in sorted({**unit_files(), **r_unit_files()}.items()):
            print(tool, " ".join(p.name for p in files))
    elif args[:1] == ["check"]:
        bad = not_units(Path(args[1]) if len(args) > 1 else ORACLES_DIR)
        for name in bad:
            print(f"not a unit: {name} (it has a loop of its own; see the head of unit.py)")
        print(f"{len(bad)} oracle scripts are not units")
        sys.exit(1 if bad else 0)
    elif args[:1] == ["candidate"] and len(args) == 3:
        write_candidate(args[1], Path(args[2]))
    else:
        print(__doc__.strip())
        sys.exit(2)
