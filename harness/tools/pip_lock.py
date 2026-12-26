#!/usr/bin/env python3
"""The Python locks (harness/tools/locks/main.txt, harness/oracles/envs/*.txt, packs/requirements.txt,
runner/requirements.txt, bench/requirements.txt) with the sha256 of every file the index serves for each pinned version.

A version alone does not fix what is installed: a file can be added to a release after it was
locked, and an index or a mirror can serve other bytes under the same name. Every installation of
the repository passes `--require-hashes`, so pip refuses a file whose sha256 the lock does not hold
and a package the lock does not name.

    python3 tools/pip_lock.py check                      # every package of every lock is pinned and hashed, at one
                                                         # version in all of them but where DIFFER says why
    python3 tools/pip_lock.py install LOCK [PACKAGE...]  # the packages of a lock (all, or these), hashes required
    python3 tools/pip_lock.py fill LOCK...               # writes the hashes of the index into a lock
                                                         # (after a deliberate change of a version)

A lock stays a requirements file: `name==version \\`, then its `--hash=sha256:` lines, for the files
that can be installed here: wheels of CPython 3.12 (from 3.12 on for packs/ and runner/, which run on
later versions too) on Linux with glibc, macOS and Windows, for 64-bit x86 and ARM. Everything is
installed as a wheel except SOURCE_ONLY, which the index serves as source alone: pip would fetch
their build tools unpinned, so the tools come first, from the lock build.txt, and pip builds with those.

One version. The oracles compute values with main.txt and the environments, packs/ and runner/ judge them, and a job may
install two locks one after the other, the second over the first. Until 26 December 2026 packs/ and runner/ held numpy 2.5.4
beside the 2.5.5 of main.txt: a run that installed both computed its values with the one and named the other, and eigh of
the two loses very different numbers of digits (F191). So a package stands at one version in every lock. The one
exception is an environment that runs alone (tools/oracle_envs.sh) and cannot take that version or takes nothing from it: DIFFER.
Standard library only.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

HARNESS = Path(__file__).resolve().parent.parent
ROOT = HARNESS.parent
BUILD = HARNESS / "tools" / "locks" / "build.txt"
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s\\;]+)\s*(\\)?$")
SOURCE_ONLY = ("cdindex", "eon", "python-louvain")
HASH = re.compile(r"^\s+--hash=sha256:([0-9a-f]{64})\s*(\\)?$")


DRAWS = "a drawing library that the tool brings; no value passes through it"
READS = "reads version numbers; no value passes through it"
# {package: {environment: why it stands at another version there than in every other lock}}
DIFFER = {
    "numpy": {"graspologic": "graspologic 3.4.4 needs numpy < 2"},
    "scipy": {"graspologic": "scipy 1.18 needs numpy 2, which graspologic does not take"},
    "pandas": {"graspologic": "pandas 3.1 needs numpy 2, which graspologic does not take"},
    "networkx": {"graphblas": "networkx only dispatches there and no value is its own; the version the outputs of graphblas-algorithms were made with"},
    "mpmath": {e: "main.txt has the last release sympy 1.14.0 takes (mpmath < 1.4), and sympy is not in this environment"
               for e in ("cdlib", "powerlaw")},
    "contourpy": {"graspologic": DRAWS},
    "fonttools": {"cdlib": DRAWS, "graspologic": DRAWS},
    "packaging": {"cdlib": READS, "graspologic": READS},
    "plotly": {"cpnet": DRAWS},
}
INSTALLS = re.compile(r"pip_lock\.py install (?:harness/)?oracles/envs/([\w-]+)\.txt([^&|;#\n]*)")


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def locks(root: Path = ROOT) -> list[Path]:
    h = root / "harness"
    return [h / "tools" / "locks" / "main.txt", h / "tools" / "locks" / "build.txt",
            *sorted((h / "oracles" / "envs").glob("*.txt")),
            root / "packs" / "requirements.txt", root / "runner" / "requirements.txt", root / "bench" / "requirements.txt"]


def parse(text: str) -> tuple[dict[str, tuple[str, str, list[str]]], list[str]]:
    """({normalized name: (name, version, hashes)}, problems) of a lock."""
    out: dict[str, tuple[str, str, list[str]]] = {}
    bad, current, more = [], None, False
    for n, line in enumerate(text.splitlines(), 1):
        if more:
            m = HASH.match(line)
            if not m:
                bad.append(f"line {n}: a --hash=sha256: line is expected after a backslash")
                more = False
                continue
            current[2].append(m.group(1))
            more = bool(m.group(2))
            continue
        if not line.strip() or line.startswith("#"):
            continue
        m = PIN.match(line)
        if not m:
            bad.append(f"line {n}: not a pinned package: {line.strip()}")
            continue
        current = (m.group(1), m.group(2), [])
        if norm(m.group(1)) in out:
            bad.append(f"line {n}: {m.group(1)} is pinned twice")
        out[norm(m.group(1))] = current
        more = bool(m.group(3))
    bad += [f"{name}=={version} has no hash" for name, version, hashes in out.values() if not hashes]
    if not out:
        bad.append("pins nothing")
    return out, bad


def versions(pins: dict[str, dict[str, str]], envs: set[str], differ: dict | None = None) -> list[str]:
    """The packages that stand at two versions. `pins`: {lock: {package: version}}, an environment by its bare name (`envs`)."""
    differ, bad = DIFFER if differ is None else differ, []
    for package in sorted({p for held in pins.values() for p in held} | set(differ)):
        apart = differ.get(package, {})
        at = {lock: held[package] for lock, held in pins.items() if package in held}
        rest = {lock: v for lock, v in at.items() if lock not in apart}
        if len(set(rest.values())) > 1:
            bad.append(f"{package} stands at two versions: " + ", ".join(f"{v} in {lock}" for lock, v in sorted(rest.items()))
                       + "; take one, or say in DIFFER why an environment cannot")
        for lock, why in apart.items():
            if lock not in envs:
                bad.append(f"DIFFER: {package} in {lock}, which is no environment of its own")
            elif lock not in at or at[lock] in rest.values() or not rest:
                bad.append(f"DIFFER: {package} does not differ in {lock}")
            elif not why.strip():
                bad.append(f"DIFFER: {package} in {lock} without a reason")
    return bad


def beside(texts: dict[str, str], pins: dict[str, dict[str, str]], differ: dict | None = None) -> list[str]:
    """The workflow lines that install a package of DIFFER from an environment's lock into the interpreter of the job."""
    differ, bad = DIFFER if differ is None else differ, []
    for name, text in sorted(texts.items()):
        for env, names in INSTALLS.findall(text):
            for package in sorted({norm(x) for x in names.split()} or set(pins.get(env, {}))):
                if env in differ.get(package, {}):
                    bad.append(f"{name}: installs {package} of {env}.txt, which differs from the other locks, beside them")
    return bad


def check(root: Path = ROOT) -> list[str]:
    bad, pins, envs = [], {}, set()
    for p in locks(root):
        held, wrong = parse(p.read_text())
        name = p.stem if p.parent.name == "envs" else str(p.relative_to(root))
        envs |= {name} if p.parent.name == "envs" else set()
        pins[name] = {k: v for k, (_n, v, _h) in held.items()}
        bad += [f"{p.relative_to(root)}: {b}" for b in wrong]
    flows = {p.name: p.read_text() for p in sorted((root / ".github" / "workflows").glob("*.yml"))}
    return bad + versions(pins, envs) + beside(flows, pins)


def subset(text: str, names: list[str]) -> str:
    pins, bad = parse(text)
    missing = [n for n in names if norm(n) not in pins]
    if bad or missing:
        raise SystemExit("\n".join(bad + [f"the lock does not hold {n}" for n in missing]))
    return "".join(f"{name}=={version} \\\n" + " \\\n".join(f"    --hash=sha256:{h}" for h in hashes) + "\n"
                   for name, version, hashes in (pins[norm(n)] for n in names or pins))


def install(lock: Path, names: list[str]) -> int:
    text = lock.read_text()
    chosen = subset(text, names)
    source = sorted(set(SOURCE_ONLY) & set(parse(chosen)[0]))
    pip = [sys.executable, "-m", "pip", "install", "-q", "--no-cache-dir", "--require-hashes", "--only-binary", ":all:"]
    if source:
        code = subprocess.run([*pip, "-r", str(BUILD)]).returncode
        if code:
            return code
        pip += ["--no-build-isolation", *(w for name in source for w in ("--no-binary", name))]
    with tempfile.TemporaryDirectory() as d:
        req = Path(d) / "requirements.txt"
        req.write_text(chosen)
        return subprocess.run([*pip, "-r", str(req)]).returncode


def usable(filename: str, later: bool) -> bool:
    """A wheel that the Pythons and platforms of the workflows can install (see above)."""
    if not filename.endswith(".whl"):
        return False
    python, abi, platform = filename[:-4].split("-")[-3:]
    minors = [int(m) for t in python.split(".") for m in re.findall(r"^cp3(\d+)$", t)]
    if platform != "any" and not re.search(r"manylinux|linux_x86_64|macosx|win_amd64|win_arm64", platform):
        return False
    if re.search(r"i686|ppc|s390x|riscv|armv7|win32", platform):
        return False
    if any(t in ("py3", "py312") for t in python.split(".")):
        return True
    if "abi3" in abi.split("."):
        return any(m <= 12 for m in minors)
    return not abi.endswith("t") and any(m >= 12 if later else m == 12 for m in minors)


def fill(path: Path) -> None:
    out, skip = [], False
    later = path.name == "requirements.txt"
    for line in path.read_text().splitlines():
        if skip:
            skip = line.rstrip().endswith("\\")
            continue
        m = PIN.match(line)
        if not m:
            out.append(line)
            continue
        skip = bool(m.group(3))
        with urllib.request.urlopen(f"https://pypi.org/pypi/{m.group(1)}/{m.group(2)}/json", timeout=60) as r:
            files = json.load(r)["urls"]
        out.append(f"{m.group(1)}=={m.group(2)} \\")
        source = norm(m.group(1)) in SOURCE_ONLY
        hashes = sorted({f["digests"]["sha256"] for f in files
                         if (f["packagetype"] == "sdist" if source else usable(f["filename"], later))})
        if not hashes:
            raise SystemExit(f"{path.name}: the index serves no wheel of {m.group(1)}=={m.group(2)} for these platforms")
        out += [f"    --hash=sha256:{h}" + (" \\" if h != hashes[-1] else "") for h in hashes]
    path.write_text("\n".join(out) + "\n")


def main(argv: list[str]) -> int:
    if argv[:1] == ["check"] and len(argv) == 1:
        bad = check()
        print("\n".join(bad + [f"{len(locks())} Python locks, {len(bad)} problem(s)"]))
        return 1 if bad else 0
    if argv[:1] == ["install"] and len(argv) >= 2:
        return install(Path(argv[1]), argv[2:])
    if argv[:1] == ["fill"] and len(argv) >= 2:
        for a in argv[1:]:
            fill(Path(a))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
