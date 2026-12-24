#!/usr/bin/env python3
"""Every tool version a reference output records is the version its lock installs (finding B11).

    python3 scripts/version_lock.py check     # fails on a recorded version that differs from its lock

data/tools.json is held to the same locks: `version_tested` of a tool with reference outputs is the
version its lock installs (the lock that produced harness/golden/<tool>/VERSION), and where the
pinned reference pack (agreement/pin.toml, whose [tool_versions] holds the pack's PACK.json
tool_versions, checked by scripts/agreement.py when it opens the pack) was built from another
version, `pack_version` records that version; it is absent where the pack's version is the locked
one. A tool whose role is `checked` must have reference outputs and be named by a manifest entry; one
that was only read about (`documented-only`) carries `version_documented`, never `version_tested`.

A reference output names the tool that computed it in harness/golden/<tool>/VERSION, and each sized
pack (harness/golden-sized/<tool>/*.json.gz) in its `version` field. The workflows install every tool
from a lock: harness/tools/locks/main.txt (the main interpreter), harness/oracles/envs/<env>.txt (each
isolated Python environment), harness/tools/locks/r.txt (R and its packages), the explicit conda lock
of graph-tool and of the native tools (system-linux-64.conda.lock: OpenJDK, Octave, Boost), and
harness/tools/locks/downloads.txt (the jars and the BCT archive). A rerun's VERSION
that differs from the committed one already fails `oracle_jobs.py compare`; this check closes the
other side: a committed VERSION or pack that names a version no lock installs (a tool that reports a
stale version string, a lock bumped without regenerating, a pack carried over from an older run).

CLAIMS says, for each tool directory, which name in its VERSION text is held to which lock entry.
A tool directory missing from CLAIMS fails, as does a claimed name the VERSION text does not hold.
UNLOCKED lists the components a VERSION names that no lock pins (system or conda-forge packages
installed unpinned), each with the reason, so a reader sees what is recorded but not held.

The R packages' system libraries come from the Linux distribution, not from the R snapshot:
harness/tools/locks/r-system.txt names the runner image and the libraries (GEOS) as the outputs
record them. A VERSION is held to it like any lock, and every workflow job that installs R
(.github/actions/r-lock, tools/r_install.R) must run its Linux on that image: on 21 December 2026
the platforms workflow ran on ubuntu-latest, by then Ubuntu 26.04, and sf linked GEOS 3.14.1 there
against the 3.12.1 of the outputs (ubuntu-24.04), with every check green.
Sized packs whose recorded version differs are listed in harness/version_stale.tsv (pack, recorded,
locked): such a pack's values were computed by another version and need the sized groups to be
regenerated; the list may only shrink, and a stale pack not listed fails.
Standard library only.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HARNESS = ROOT / "harness"
LOCKS = HARNESS / "tools" / "locks"
STALE = HARNESS / "version_stale.tsv"
TOOLS = ROOT / "data" / "tools.json"
PIN = ROOT / "agreement" / "pin.toml"

# tool directory -> [(name as the VERSION text writes it, lock, package in that lock)]
# lock: "main", "env:NAME", "r", "conda:graph-tool", "conda:system" (the native tools' explicit lock
# of linux-64, harness/tools/locks/system-linux-64.conda.lock, the platform that writes the outputs),
# "download", "r-system" (harness/tools/locks/r-system.txt: the system libraries of the R packages)
CLAIMS: dict[str, list[tuple[str, str, str]]] = {
    "backbone": [("backbone", "r", "backbone")],
    "bct": [("BCT", "download", "BCT"), ("Octave", "conda:system", "octave")],
    "bctpy": [("bctpy", "env:bctpy", "bctpy")],
    "blockmodeling": [("blockmodeling", "r", "blockmodeling")],
    "boost": [("boost", "conda:system", "libboost-devel")],
    "cdindex": [("cdindex", "env:cdindex", "cdindex")],
    "cdlib": [("cdlib", "env:cdlib", "cdlib")],
    "centiserve": [("centiserve", "r", "centiserve")],
    "concorr": [("concorR", "r", "concorR")],
    "cpnet": [("cpnet", "env:cpnet", "cpnet")],
    "definition": [],
    "egor": [("egor", "r", "egor")],
    "eon": [("EoN", "env:eon", "EoN")],
    "ergm": [("ergm", "r", "ergm"), ("network", "r", "network")],
    "gephi": [("Gephi toolkit", "download", "gephi-toolkit"), ("openjdk version", "conda:system", "openjdk")],
    "graphblas": [("graphblas-algorithms", "env:graphblas", "graphblas-algorithms"),
                  ("python-graphblas", "env:graphblas", "python-graphblas"),
                  ("SuiteSparse:GraphBLAS", "env:graphblas", "suitesparse-graphblas")],
    "graphtool": [("graph-tool", "conda:graph-tool", "graph-tool")],
    "graspologic": [("graspologic", "env:graspologic", "graspologic"),
                    ("graspologic-native", "env:graspologic", "graspologic-native")],
    "homophily": [("homophily", "r", "homophily")],
    "igraph": [("igraph", "r", "igraph")],
    "influencer": [("influenceR", "r", "influenceR")],
    "infomap": [("infomap", "env:infomap", "infomap")],
    "jgrapht": [("JGraphT", "download", "jgrapht-core"), ("openjdk version", "conda:system", "openjdk")],
    "keyplayer": [("keyplayer", "r", "keyplayer")],
    "latentnet": [("latentnet", "r", "latentnet")],
    "leidenalg": [("leidenalg", "env:leidenalg", "leidenalg")],
    "manynet": [("netrics", "r", "netrics"), ("manynet", "r", "manynet")],
    "nauty": [("pynauty", "env:pynauty", "pynauty")],
    "netrankr": [("netrankr", "r", "netrankr")],
    "networkit": [("networkit", "env:networkit", "networkit")],
    "networkx": [("networkx", "main", "networkx")],
    "pathpy": [("pathpy", "env:pathpy", "pathpy")],
    "powerlaw": [("powerlaw", "env:powerlaw", "powerlaw")],
    "published": [],
    "pyigraph": [("python-igraph", "env:pyigraph", "igraph")],
    "remstats": [("remstats", "r", "remstats"), ("remstimate", "r", "remstimate"), ("remify", "r", "remify")],
    "reticula": [("reticula", "env:reticula", "reticula")],
    "rsiena": [("RSiena", "r", "RSiena")],
    "rustworkx": [("rustworkx", "env:rustworkx", "rustworkx")],
    "s2": [("s2", "r", "s2")],
    "scipy": [("scipy", "main", "scipy"), ("numpy", "main", "numpy")],
    "sf": [("sf", "r", "sf"), ("GEOS", "r-system", "GEOS")],
    "signnet": [("signnet", "r", "signnet")],
    "sknetwork": [("scikit-network", "env:sknetwork", "scikit-network")],
    "sna": [("sna", "r", "sna")],
    "psych": [("psych", "r", "psych")],
    "stats": [("R", "r", "R")],
    "survival": [("R", "r", "R"), ("remstats", "r", "remstats"), ("remify", "r", "remify")],
    "tnet": [("tnet", "r", "tnet")],
    "tsna": [("tsna", "r", "tsna"), ("networkDynamic", "r", "networkDynamic")],
}

# components a VERSION names that no lock pins: (tool, name) -> why
UNLOCKED = {
    ("nauty", "nauty"): "the nauty release bundled in the pinned pynauty wheel (held through pynauty)",
    ("definition", "definition"): "direct evaluation in the repository's own code: no tool",
    ("survival", "survival"): "the recommended package installed with the R release the lock names (R's own "
                              "binaries carry it), not a line of the lock's snapshot",
    ("published", "published"): "published tables: no tool",
}

# sized packs name their tool by its oracle directory, and the version in their own words
SIZED = {"igraph": ("igraph", "r", "igraph"), "networkit": ("networkit", "env:networkit", "networkit"),
         "networkx": ("networkx", "main", "networkx"), "pyigraph": ("python-igraph", "env:pyigraph", "igraph"),
         "rustworkx": ("rustworkx", "env:rustworkx", "rustworkx"), "sna": ("sna", "r", "sna"),
         "graphtool": ("graph-tool", "conda:graph-tool", "graph-tool")}


def _pip(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        m = re.match(r"^\s*([A-Za-z0-9_.-]+)==(\S+)", line)
        if m:
            out[m.group(1).lower()] = m.group(2)
    return out


def _r(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        f = line.split()
        if len(f) >= 2 and not line.startswith("#") and f[0] != "snapshot":
            out[f[0].lower()] = f[1]
    return out


def _conda(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        m = re.search(r"/([A-Za-z0-9_.-]+?)-(\d[^-]*)-[^-/]+\.(?:conda|tar\.bz2)", line)
        if m:
            out[m.group(1).lower()] = m.group(2)
    return out


def _plain(path: Path) -> dict[str, str]:
    """`NAME VERSION` lines (r-system.txt)."""
    out = {}
    for line in path.read_text().splitlines():
        f = line.split("#", 1)[0].split()
        if len(f) >= 2:
            out[f[0].lower()] = f[1]
    return out


def _downloads(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        name = line.split()[0]
        m = re.match(r"^(.+?)[-_](\d[\w.]*?)(?:-all)?\.(?:jar|zip)$", name)
        if m:
            out[m.group(1).lower()] = m.group(2)
    return out


def locked(lock: str, package: str, root: Path = ROOT) -> str | None:
    locks = root / "harness" / "tools" / "locks"
    if lock == "main":
        table = _pip(locks / "main.txt")
    elif lock.startswith("env:"):
        table = _pip(root / "harness" / "oracles" / "envs" / f"{lock[4:]}.txt")
    elif lock == "r":
        table = _r(locks / "r.txt")
    elif lock == "conda:graph-tool":
        table = _conda(locks / "graph-tool.conda.lock")
    elif lock == "conda:system":
        table = _conda(locks / "system-linux-64.conda.lock")
    elif lock == "download":
        table = _downloads(locks / "downloads.txt")
    elif lock == "r-system":
        table = _plain(locks / "r-system.txt")
    else:
        raise ValueError(f"unknown lock {lock}")
    return table.get(package.lower())


def same_version(recorded: str, lock: str, pinned: str) -> bool:
    """R writes package versions with dots where the lock may keep the CRAN dash (sf 1.1-3 is 1.1.3)."""
    if lock == "r":
        return recorded.replace("-", ".") == pinned.replace("-", ".")
    if lock == "conda:system":
        # Boost writes its version 1_92, the JVM 25.0.2-internal (conda-forge's build of OpenJDK)
        r = re.sub(r"-internal$", "", recorded.replace("_", "."))
        return pinned == r or pinned.startswith(r + ".")
    return recorded == pinned


def recorded_version(text: str, name: str) -> str | None:
    m = re.search(r"(?:^|[\s(,;])" + re.escape(name) + r"[ _]\"?(\d[^\s,;()\"]*)", text)
    return m.group(1) if m else None


def check_golden(root: Path = ROOT, claims: dict | None = None) -> list[str]:
    claims = CLAIMS if claims is None else claims
    errors = []
    golden = root / "harness" / "golden"
    tools = sorted(p.name for p in golden.iterdir() if p.is_dir() and not p.name.startswith("."))
    for tool in tools:
        vf = golden / tool / "VERSION"
        if tool not in claims:
            errors.append(f"{tool}: no entry in CLAIMS of scripts/version_lock.py (which lock holds its VERSION?)")
            continue
        if not vf.is_file():
            errors.append(f"{tool}: no VERSION file")
            continue
        text = vf.read_text().strip()
        for name, lock, package in claims[tool]:
            want = locked(lock, package, root)
            got = recorded_version(text, name)
            if want is None:
                errors.append(f"{tool}: {package} is not pinned in its lock ({lock})")
            elif got is None:
                errors.append(f"{tool}: VERSION ({text!r}) names no version of {name}")
            elif not same_version(got, lock, want):
                errors.append(f"{tool}: VERSION records {name} {got}, the lock ({lock}) installs {want}")
    for tool in claims:
        if tool not in tools:
            errors.append(f"{tool}: in CLAIMS but there is no harness/golden/{tool}")
    return errors


R_INSTALL = ("./.github/actions/r-lock", "r_install.R", "r-lib/actions/setup-r")
JOB_RE = re.compile(r"^  ([A-Za-z0-9_-]+):[ \t]*$", re.M)
RUNS_ON_RE = re.compile(r"^\s*runs-on:\s*(.+?)\s*$", re.M)
MATRIX_OS_RE = re.compile(r"^\s*os:\s*\[(.*?)\]\s*$", re.M)


def r_images(text: str) -> dict[str, list[str]]:
    """{job: the runner images it can run on} for the jobs of a workflow text that install R."""
    head = re.search(r"^jobs:[ \t]*$", text, re.M)
    if not head:
        return {}
    jobs = text[head.end():]
    starts = list(JOB_RE.finditer(jobs))
    out = {}
    for i, m in enumerate(starts):
        block = jobs[m.end():starts[i + 1].start() if i + 1 < len(starts) else len(jobs)]
        if not any(k in block for k in R_INSTALL):
            continue
        images = []
        for r in RUNS_ON_RE.findall(block):
            r = r.strip("'\"")
            if r.replace(" ", "") == "${{matrix.os}}":
                mo = MATRIX_OS_RE.search(block)
                images += [x.strip().strip("'\"") for x in mo.group(1).split(",")] if mo else [r]
            else:
                images.append(r)
        out[m.group(1)] = images
    return out


def check_r_runners(root: Path = ROOT) -> list[str]:
    """Every job that installs R runs its Linux on the image of r-system.txt (macOS and Windows take
    the snapshot's own binaries, which bundle their libraries: platform differences, recorded)."""
    want = locked("r-system", "image", root)
    if want is None:
        return ["harness/tools/locks/r-system.txt names no runner image (`image NAME`)"]
    errors = []
    for wf in sorted((root / ".github" / "workflows").glob("*.yml")):
        for job, images in r_images(wf.read_text()).items():
            for img in images or ["(none)"]:
                if img.startswith(("macos-", "windows-")):
                    continue
                if img != want:
                    errors.append(f"{wf.relative_to(root).as_posix()}: job {job} installs R on {img}, not on {want} "
                                  "(harness/tools/locks/r-system.txt: the snapshot's Linux binaries and their system "
                                  "libraries are those of that image)")
    return errors


def read_stale(path: Path = STALE) -> dict[str, tuple[str, str]]:
    out = {}
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        if not line.strip() or line.startswith("#") or line.startswith("pack\t"):
            continue
        pack, rec, want = line.split("\t")
        out[pack] = (rec, want)
    return out


def check_sized(root: Path = ROOT, stale: dict[str, tuple[str, str]] | None = None,
                sized: dict | None = None) -> tuple[list[str], list[str]]:
    """(errors, notes) of the sized packs' recorded versions against the locks and the stale list."""
    stale = read_stale(root / "harness" / "version_stale.tsv") if stale is None else stale
    sized = SIZED if sized is None else sized
    errors, notes, seen = [], [], set()
    base = root / "harness" / "golden-sized"
    for d in sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []:
        if d.name not in sized:
            errors.append(f"golden-sized/{d.name}: no entry in SIZED of scripts/version_lock.py")
            continue
        name, lock, package = sized[d.name]
        want = locked(lock, package, root)
        for p in sorted(d.glob("*.json.gz")):
            key = f"{d.name}/{p.name}"
            text = str(json.loads(gzip.decompress(p.read_bytes())).get("version", ""))
            got = recorded_version(text, name)
            if got is not None and same_version(got, lock, want or ""):
                if key in stale:
                    errors.append(f"golden-sized/{key}: listed in version_stale.tsv but records {name} {got}, as locked: "
                                  "remove it from the list")
                continue
            if stale.get(key) == (text, f"{name} {want}"):
                seen.add(key)
                continue
            errors.append(f"golden-sized/{key}: records {text!r}, the lock ({lock}) installs {name} {want}")
    for key in sorted(set(stale) - seen):
        if not any(e.startswith(f"golden-sized/{key}:") for e in errors):
            errors.append(f"version_stale.tsv lists {key}, which is not a stale pack")
    if seen:
        notes.append(f"{len(seen)} sized packs record another version than their lock (harness/version_stale.tsv; "
                     "they need the sized groups regenerated)")
    return errors, notes


def _norm(v: str) -> str:
    return v.replace("-", ".").replace("_", ".")


def stated_versions(text: str, claims: list[tuple[str, str, str]]) -> dict[str, str]:
    """{component name: version} a tools.json version string states for the claimed components: a
    bare leading version is the first (primary) component's, `name version` any component's."""
    out = {}
    m = re.match(r"^(\d[^\s,;()]*)", text)
    if m and claims:
        out[claims[0][0]] = m.group(1)
    for name, _lock, _pkg in claims:
        got = recorded_version(text, name)
        if got is not None and name not in out:
            out[name] = got
    return out


def _version_problems(tid: str, field: str, text: str, claims: list, want: dict[str, str],
                      required: set[str]) -> list[str]:
    """Problems of one version string: it states every component of `required`, and every component
    it states has the version of `want` ({name: version})."""
    errs = []
    stated = stated_versions(text, claims)
    kind = {name: lock for name, lock, _pkg in claims}
    for name in sorted(required - set(stated)):
        errs.append(f"tools.json {tid}: {field} {text!r} states no version of {name}"
                    + (f" ({want[name]})" if name in want else ""))
    for name, v in stated.items():
        if name in want and _norm(v) != _norm(want[name]) and not same_version(v, kind[name], want[name]):
            errs.append(f"tools.json {tid}: {field} states {name} {v}, where it should be {want[name]}")
    return errs


def read_pin_versions(root: Path = ROOT) -> dict[str, str]:
    """The pinned pack's tool versions ({tool: PACK.json text}), from agreement/pin.toml."""
    import tomllib
    pin = root / "agreement" / "pin.toml"
    return dict(tomllib.loads(pin.read_text()).get("tool_versions", {})) if pin.exists() else {}


def manifest_oracles(root: Path = ROOT) -> set[str]:
    """The tools the manifest's entries name (a key of six spaces' depth or less under `oracles:`, read
    without a YAML parser: this file needs the standard library only), `tool@variant` as `tool`."""
    out: set[str] = set()
    for p in sorted((root / "harness" / "manifest").glob("*.yaml")):
        inside = False
        for line in p.read_text().splitlines():
            if re.match(r"^  \S", line):
                inside = line.startswith("  oracles:")
                out |= set(re.findall(r"[{,]\s*([A-Za-z][\w-]*)(?:@[\w.-]+)?\s*:\s*\{", line)) if inside else set()
            elif inside:
                m = re.match(r"^    ([A-Za-z][\w-]*)(?:@[\w.-]+)?:", line)
                if m:
                    out.add(m.group(1))
    return out


def check_tools(root: Path = ROOT, claims: dict | None = None, tools: list | None = None,
                pack: dict[str, str] | None = None) -> list[str]:
    """data/tools.json's version_tested against the locks, and pack_version against the pinned pack."""
    claims = CLAIMS if claims is None else claims
    if tools is None:
        path = root / "data" / "tools.json"
        if not path.exists():       # a sparse checkout (the oracles workflow's plan job): checks.yml has it
            return []
        tools = json.loads(path.read_text())
    pack = read_pin_versions(root) if pack is None else pack
    errors = []
    if not pack:
        errors.append("agreement/pin.toml: no [tool_versions] (the pinned pack's PACK.json tool_versions)")
    named = manifest_oracles(root)
    for t in tools:
        tid, text = t["id"], str(t.get("version_tested", ""))
        cl = claims.get(tid, [])
        if named and t.get("role") == "checked" and tid not in named:
            errors.append(f"tools.json {tid}: role checked, but no manifest entry names it: nothing of it is compared")
        if t.get("role") in ("run-not-compared", "documented-only", "benchmarked-only") and tid in named:
            errors.append(f"tools.json {tid}: role {t['role']}, but a manifest entry names it: it is run and compared")
        if t.get("role") == "documented-only" and text:
            errors.append(f"tools.json {tid}: a version_tested for a tool that was not run (version_documented holds it)")
        if tid not in claims:
            if t.get("role") == "checked":
                errors.append(f"tools.json {tid}: role checked, but there is no harness/golden/{tid} "
                              "(no entry in CLAIMS of scripts/version_lock.py)")
            if "pack_version" in t:
                errors.append(f"tools.json {tid}: pack_version for a tool without reference outputs")
            continue
        if not cl:                      # the definition: no tool, no version
            if text or "pack_version" in t:
                errors.append(f"tools.json {tid}: a version for an entry no lock installs")
            continue
        locked_v = {}
        for name, lock, package in cl:
            v = locked(lock, package, root)
            if v is None:
                errors.append(f"tools.json {tid}: {package} is not pinned in its lock ({lock})")
            else:
                locked_v[name] = v
        errors += _version_problems(tid, "version_tested", text, cl, locked_v, {cl[0][0]})
        ptext = pack.get(tid)
        stated = stated_versions(text, cl)
        packed = {n: recorded_version(ptext, n) for n in stated} if ptext else {}
        kind = {name: lock for name, lock, _pkg in cl}
        differs = {n: v for n, v in packed.items() if v is not None and n in locked_v
                   and _norm(v) != _norm(locked_v[n]) and not same_version(v, kind[n], locked_v[n])}
        if differs:
            if "pack_version" not in t:
                errors.append(f"tools.json {tid}: the pinned pack was built from "
                              + ", ".join(f"{n} {v}" for n, v in sorted(differs.items()))
                              + f", not the locked version ({text!r}): record it as pack_version")
            else:
                errors += _version_problems(tid, "pack_version", str(t["pack_version"]), cl,
                                            {n: v for n, v in packed.items() if v is not None}, set(differs))
        elif "pack_version" in t:
            errors.append(f"tools.json {tid}: pack_version {t['pack_version']!r}, but the pinned pack "
                          + ("holds no outputs of the tool" if not ptext else "was built from the locked version")
                          + ": remove it")
    return errors


def main(argv: list[str]) -> int:
    if argv[:1] != ["check"]:
        print(__doc__.strip())
        return 0 if argv[:1] in (["-h"], ["--help"]) else 2
    errors = check_golden()
    e2, notes = check_sized()
    errors += e2 + check_r_runners()
    errors += check_tools()
    if not (ROOT / "data" / "tools.json").exists():
        print("data/tools.json is not in this checkout: its versions are not checked here (the checks workflow does)")
    for n in notes:
        print(n)
    for (tool, name), why in sorted(UNLOCKED.items()):
        print(f"not held to a lock: {tool} {name}: {why}")
    if errors:
        for e in errors:
            print(f"::error title=version lock::{e}", file=sys.stderr)
        print(f"{len(errors)} recorded versions differ from their locks", file=sys.stderr)
        return 1
    print(f"every VERSION of {len(CLAIMS)} tools and every sized pack not listed in harness/version_stale.tsv agree with the locks; "
          "every job that installs R runs on the image of harness/tools/locks/r-system.txt; "
          "data/tools.json's versions agree with the locks and the pinned pack")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
