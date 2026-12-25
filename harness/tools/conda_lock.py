#!/usr/bin/env python3
"""The explicit conda locks: those of the native tools' prefix (harness/tools/oracle_env.sh), one per
conda subdir, harness/tools/locks/system-SUBDIR.conda.lock, and graph-tool's (locks/graph-tool.conda.lock,
the oracles workflow's graph-tool group); each line a conda-forge package URL
with its sha256 (`URL#sha256:HEX`). A conda-forge package's bytes cannot change under its name, and
micromamba refuses a package whose sha256 is not the one the line names, so the prefix is the same
bytes on every run: no OpenJDK, Octave, Boost or compiler moves under the outputs between runs (they
did, unpinned: OpenJDK 25.0.1 to 25.0.2, Octave 10.3 to 11.3, Boost before them, December 2026).

    python3 harness/tools/conda_lock.py make [SUBDIR|LOCK ...]  # resolve SPECS or OWN[LOCK] and write the locks
    python3 harness/tools/conda_lock.py check [LOCK ...]        # every lock well formed (default: all)
    python3 harness/tools/conda_lock.py installed LOCK PREFIX   # the prefix holds exactly the lock
    python3 harness/tools/conda_lock.py versions LOCK           # name and version of each package

`make` needs micromamba (MICROMAMBA, default `micromamba`; harness/tools/micromamba.sh installs the
pinned one) and the network; it resolves SPECS[SUBDIR] (or OWN[LOCK], graph-tool's, for linux-64) on conda-forge alone with the virtual
packages of the hosted runners (VIRTUAL) and writes every package of the solution. Changing a lock is
a deliberate change: the system scripts' input hash includes the linux-64 lock
(harness/run_oracles.py), so an update run reruns them and the diff of their outputs is reviewed.

`check` refuses a line that is not an https URL of conda-forge's own SUBDIR or noarch with a sha256
fragment of 64 hex digits, a package named twice, and a lock whose SPECS packages are not in it at
their pinned versions. `installed` (oracle_env.sh, after every install and on every reuse of a
prefix) refuses a prefix whose conda-meta records a package the lock does not name, lacks one it
names, or records another URL or sha256 for it. Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCKS = HERE / "locks"
CHANNEL = "https://conda.anaconda.org/conda-forge/"

# what each subdir's prefix installs, at the versions the committed outputs record
# (harness/golden/{gephi,jgrapht,bct,boost}/VERSION); conda-forge has no Octave for win-64
_COMMON = ["openjdk=25.0.2", "libboost-devel=1.92.0", "nauty=2.9.3", "cmake=4.5.1", "make=4.4.1"]
SPECS = {
    "linux-64": _COMMON + ["octave=11.3.0", "gxx_linux-64=16.2.0"],
    "osx-arm64": _COMMON + ["octave=11.3.0", "cxx-compiler=2.0.0"],
    "win-64": _COMMON + ["cxx-compiler=2.0.0"],
}
# the virtual packages of the hosted runners the locks are solved for (ubuntu-24.04: glibc 2.39; an
# AMD EPYC 7763 or a Xeon, x86-64-v3 at least: the level a package may require, not the machine solving)
VIRTUAL = {"linux-64": {"CONDA_OVERRIDE_GLIBC": "2.39", "CONDA_OVERRIDE_ARCHSPEC": "x86_64_v3"},
           "osx-arm64": {"CONDA_OVERRIDE_OSX": "15.0"},
           "win-64": {"CONDA_OVERRIDE_WIN": "10.0"}}
# locks with specs of their own: graph-tool's environment, on the Python every other isolated environment runs on
OWN = {"graph-tool.conda.lock": ["graph-tool=4.6", "python=3.12.16", "pyyaml=6.0.5", "zstandard=0.26.0"]}
LINE = re.compile(r"^(https://conda\.anaconda\.org/conda-forge/([a-z0-9-]+)/([A-Za-z0-9_.+-]+\.(?:conda|tar\.bz2)))"
                  r"#sha256:([0-9a-f]{64})$")
FN = re.compile(r"^(.+)-([^-]+)-([^-]+)\.(?:conda|tar\.bz2)$")


def this_subdir() -> str:
    """The conda subdir of this system, as oracle_env.sh names it."""
    import platform
    machine = platform.machine().lower()
    if sys.platform.startswith("linux"):
        return "linux-aarch64" if machine in ("aarch64", "arm64") else "linux-64"
    if sys.platform == "darwin":
        return "osx-arm64" if machine == "arm64" else "osx-64"
    if sys.platform == "win32":
        return "win-64"
    return "none"


def lock_path(subdir: str) -> Path:
    return LOCKS / f"system-{subdir}.conda.lock"


def subdir_of(lock: Path) -> str:
    """The subdir a lock is for: its name's (system-SUBDIR.conda.lock), else the one subdir its
    URLs other than noarch name ("" when they name several)."""
    m = re.match(r"^system-(.+)\.conda\.lock$", lock.name)
    if m:
        return m.group(1)
    if lock.name in OWN:
        return "linux-64"
    sds = {g.group(2) for g in (LINE.match(s.strip()) for s in lock.read_text(encoding="utf-8").splitlines())
           if g and g.group(2) != "noarch"}
    return sds.pop() if len(sds) == 1 else ""


def parse(text: str, subdir: str) -> tuple[dict[str, dict], list[str]]:
    """({name: {url, sha256, version, build, fn}}, errors) of a lock's text."""
    pkgs, errors, explicit = {}, [], False
    for n, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s == "@EXPLICIT":
            explicit = True
            continue
        m = LINE.match(s)
        if not m:
            errors.append(f"line {n}: not a conda-forge URL with #sha256:<64 hex>: {s[:120]}")
            continue
        url, sd, fn, sha = m.groups()
        if sd not in (subdir, "noarch"):
            errors.append(f"line {n}: {fn} is of subdir {sd}, the lock is for {subdir}")
        f = FN.match(fn)
        if not f:
            errors.append(f"line {n}: {fn} is not NAME-VERSION-BUILD")
            continue
        name, version, build = f.groups()
        if name in pkgs:
            errors.append(f"line {n}: {name} named twice")
        pkgs[name] = {"url": url, "sha256": sha, "version": version, "build": build, "fn": fn}
    if not explicit:
        errors.append("no @EXPLICIT line")
    if not pkgs:
        errors.append("no package")
    return pkgs, errors


def check(lock: Path) -> list[str]:
    subdir = subdir_of(lock)
    if subdir not in SPECS:
        return [f"{lock.name}: no SPECS for subdir {subdir!r}"]
    pkgs, errors = parse(lock.read_text(encoding="utf-8"), subdir)
    for spec in OWN.get(lock.name, SPECS[subdir]):
        name, version = spec.split("=", 1)
        if name not in pkgs:
            errors.append(f"{name} (SPECS) is not in the lock")
        elif pkgs[name]["version"] != version:
            errors.append(f"{name}: the lock has {pkgs[name]['version']}, SPECS pins {version}")
    return [f"{lock.name}: {e}" for e in errors]


def installed(lock: Path, prefix: Path) -> list[str]:
    """How the prefix's conda-meta differs from the lock, or [] when it holds exactly the lock."""
    pkgs, errors = parse(lock.read_text(encoding="utf-8"), subdir_of(lock))
    if errors:
        return errors
    meta = prefix / "conda-meta"
    if not meta.is_dir():
        return [f"{prefix} has no conda-meta"]
    have = {}
    for p in sorted(meta.glob("*.json")):
        try:
            rec = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            errors.append(f"{p.name}: not JSON")
            continue
        have[rec.get("name", p.stem)] = rec
    for name in sorted(set(have) - set(pkgs)):
        errors.append(f"{name} {have[name].get('version')} is installed, the lock does not name it")
    for name in sorted(set(pkgs) - set(have)):
        errors.append(f"{name} {pkgs[name]['version']} is in the lock, not installed")
    for name in sorted(set(pkgs) & set(have)):
        want, got = pkgs[name], have[name]
        if got.get("url") != want["url"]:
            errors.append(f"{name}: installed from {got.get('url')}, the lock names {want['url']}")
        if got.get("sha256") != want["sha256"]:
            errors.append(f"{name}: installed sha256 {got.get('sha256')}, the lock pins {want['sha256']}")
    return errors


def make(which: str) -> Path:
    own = which in OWN
    subdir, specs = ("linux-64", OWN[which]) if own else (which, SPECS[which])
    mm = os.environ.get("MICROMAMBA", "micromamba")
    env = dict(os.environ, **VIRTUAL[subdir])
    env.setdefault("MAMBA_ROOT_PREFIX", str(Path.home() / ".cache" / "mamba-root"))
    out = subprocess.run([mm, "create", "-y", "--dry-run", "--json", "-p", "/nonexistent/conda-lock-solve",
                          "--platform", subdir, "-c", "conda-forge", "--override-channels", *specs],
                         capture_output=True, text=True, env=env)
    res = json.loads(out.stdout)
    if "actions" not in res:
        raise SystemExit(f"{subdir}: no solution: {out.stdout[-2000:]}")
    link = sorted(res["actions"]["LINK"], key=lambda p: p["name"])
    head = (["# Explicit conda lock of the graph-tool oracle environment. Installed with: micromamba create -n gt -f THIS_FILE",
             f"# Written by `python3 harness/tools/conda_lock.py make {which}` from its OWN specs:"] if own else
            [f"# Explicit conda lock of the native tools' prefix for {subdir} (harness/tools/oracle_env.sh),",
             "# written by `python3 harness/tools/conda_lock.py make` from its SPECS:"])
    lines = [*head, "#   " + " ".join(specs),
             "# solved on conda-forge alone with " + ", ".join(f"{k}={v}" for k, v in VIRTUAL[subdir].items())
             + f"; {len(link)} packages, each pinned by its sha256.",
             "@EXPLICIT"]
    for p in link:
        if not p.get("sha256"):
            raise SystemExit(f"{subdir}: {p['fn']} has no sha256 in the repodata")
        lines.append(f"{p['url']}#sha256:{p['sha256']}")
    path = LOCKS / which if own else lock_path(subdir)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    errs = check(path)
    if errs:
        raise SystemExit("\n".join(errs))
    return path


def main(argv: list[str]) -> int:
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if cmd == "make":
        for sd in args or list(SPECS):
            print(f"wrote {make(sd).relative_to(HERE.parent.parent)}")
        return 0
    if cmd == "check":
        locks = [Path(a) for a in args] or [lock_path(sd) for sd in SPECS] + [LOCKS / n for n in OWN]
        errors = [f"{p.name}: missing" for p in locks if not p.is_file()]
        errors += [e for p in locks if p.is_file() for e in check(p)]
        for e in errors:
            print(f"::error title=conda lock::{e}", file=sys.stderr)
        if not errors:
            print(f"{len(locks)} conda locks well formed, every package pinned by sha256")
        return 1 if errors else 0
    if cmd == "installed" and len(args) == 2:
        errors = installed(Path(args[0]), Path(args[1]))
        for e in errors:
            print(f"::error title=conda lock::{args[1]}: {e}; refused ({Path(args[0]).name})", file=sys.stderr)
        if not errors:
            print(f"{args[1]}: every package as pinned in {Path(args[0]).name}")
        return 1 if errors else 0
    if cmd == "versions" and len(args) == 1:
        lock = Path(args[0])
        pkgs, errors = parse(lock.read_text(encoding="utf-8"), subdir_of(lock))
        for name, p in sorted(pkgs.items()):
            print(f"{name}\t{p['version']}\t{p['build']}")
        return 1 if errors else 0
    print(__doc__.strip())
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
