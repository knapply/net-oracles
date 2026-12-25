"""Shared helper for the system-tool oracle scripts (JGraphT, Boost, nauty,
Octave): bootstrap the private tool prefix and run a driver.

Each oracle script declares its inputs in an `ORACLE_INPUTS` constant (paths
relative to the repository root) so an incremental runner can hash them, and
writes the tool version with write_version(), which is itself part of the
golden directory; goldens are committed and regenerated only when an input
or the tool version changes.
"""
from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = Path(os.environ.get("ORACLE_ENV", Path.home() / ".cache" / "oracle-env"))


_CHECKED = []


def tool_path() -> str:
    """PATH with the private prefix first. With ORACLE_BOOTSTRAP=1 the prefix is installed from its
    explicit lock when missing and held to that lock once per process: through oracle_env.sh, which
    waits on its lock file while another script installs the prefix (scripts run in parallel), then
    checks it; on Windows (no flock, and from Python `bash` is the WSL launcher; the workflow
    bootstraps once before the scripts run) with conda_lock.py installed run by this interpreter.
    A prefix that holds anything but its lock is refused."""
    if os.environ.get("ORACLE_BOOTSTRAP") == "1" and not _CHECKED:
        if os.name != "nt":
            subprocess.run(["bash", "-c", f"source {ROOT}/tools/oracle_env.sh"], check=True, stdout=sys.stderr)
            _CHECKED.append(True)
            return os.pathsep.join([str(d) for d in prefix_dirs()] + [os.environ["PATH"]])
        tools = ROOT / "tools"
        sys.path.insert(0, str(tools))
        import conda_lock
        lock = os.environ.get("ORACLE_ENV_LOCK") or str(conda_lock.lock_path(conda_lock.this_subdir()))
        subprocess.run([sys.executable, str(tools / "conda_lock.py"), "installed", lock, str(ENV)], check=True,
                       stdout=sys.stderr)
        _CHECKED.append(True)
    return os.pathsep.join([str(d) for d in prefix_dirs()] + [os.environ["PATH"]])


def prefix_dirs() -> list[Path]:
    """Where the prefix keeps its programs: bin, and the JDK's own bin, which is the only place
    conda-forge's OpenJDK puts java on macOS (its activation script, which conda would run, adds
    it); on Windows Library/bin and Library/lib/jvm/bin. The PATH was once joined with ':' on every
    system and named ENV/bin alone, so macOS and Windows ran the runner's own JDK (21 and 17) in
    place of the prefix's, recorded as a platform difference."""
    if os.name == "nt":
        return [ENV / "Library" / "bin", ENV / "Library" / "lib" / "jvm" / "bin", ENV / "Scripts", ENV]
    return [ENV / "bin", ENV / "lib" / "jvm" / "bin"]


def java_home() -> Path:
    return ENV / ("Library/lib/jvm" if os.name == "nt" else "lib/jvm")


# tools only the prefix may provide: one found elsewhere is the runner's, at a version no lock holds
FROM_PREFIX = {"java", "javac", "octave"}


def which(name: str) -> str | None:
    """The program `name` on the prefix's PATH. A tool of FROM_PREFIX found outside the prefix fails
    the script when the prefix is bootstrapped (ORACLE_BOOTSTRAP=1: the workflows), and is treated
    as missing otherwise."""
    found = shutil.which(name, path=tool_path())
    if found and name in FROM_PREFIX:
        try:
            inside = Path(found).resolve().is_relative_to(ENV.resolve())
        except OSError:
            inside = False
        if not inside:
            if os.environ.get("ORACLE_BOOTSTRAP") == "1":
                raise SystemExit(f"{name} resolves to {found}, outside the pinned prefix {ENV}: refused")
            return None
    return found


def skip(reason: str) -> None:
    print(f"   skipped: {reason} (committed goldens are kept)")
    sys.exit(3)   # run_oracles.py: skipped, nothing recorded


def run(cmd, **kw) -> subprocess.CompletedProcess:
    # conda Octave needs its prefix told; the JVM its home (what the package's activation sets)
    env = dict(os.environ, PATH=tool_path(), OCTAVE_HOME=str(ENV), JAVA_HOME=str(java_home()))
    r = subprocess.run(cmd, text=True, capture_output=True, env=env, **kw)
    if r.returncode:
        sys.stderr.write(r.stdout[-3000:] + r.stderr[-6000:])
        raise subprocess.CalledProcessError(r.returncode, cmd)
    return r


@contextlib.contextmanager
def built(name: str, build):
    """The directory build(directory) compiled a driver into. A temporary one by default; with
    NETORACLES_BUILD_DIR set (the fuzz lane, which starts a script once per graph) the first
    process builds into NETORACLES_BUILD_DIR/name and the others, held back by a lock file until
    it is done, use what it built. The directory belongs to one run of one checkout."""
    keep = os.environ.get("NETORACLES_BUILD_DIR")
    if not keep:
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp))
            yield Path(tmp)
        return
    import fcntl
    final = Path(keep) / name
    Path(keep).mkdir(parents=True, exist_ok=True)
    with open(Path(keep) / f"{name}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not final.exists():
            part = Path(tempfile.mkdtemp(dir=keep))
            build(part)
            part.rename(final)
    yield final


def pinned(*names: str) -> list[str]:
    """The cached paths of pinned downloads (tools/locks/downloads.txt), each checked against its
    sha256 on this use and fetched only when not cached (tools/pinned_fetch.py)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("pinned_fetch", ROOT / "tools" / "pinned_fetch.py")
    pf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pf)
    return [str(pf.fetch(n)) for n in names]


def classpath(*parts: str) -> str:
    return os.pathsep.join(parts)


def java_version(java: str) -> str:
    """The version line of `java -version` (notes the JVM prints about its environment, such as
    "Picked up JAVA_TOOL_OPTIONS", are not the version)."""
    lines = [x for x in run([java, "-version"]).stderr.splitlines() if not x.startswith("Picked up ")]
    return lines[0]


def replace_outputs(out: Path, dst: Path) -> None:
    """Install a driver's golden files from `out` into `dst` (golden/<oracle>)
    without touching files another script wrote there: two scripts may share
    one oracle directory (boost_oracle.py and planarity_boost_oracle.py both
    write golden/boost). Every file in `dst` of a variant the driver wrote
    (same file name, any fixture) is removed first, so a variant that no
    longer applies to a fixture leaves no stale file; other files stay."""
    produced = {p.name for p in out.rglob("*") if p.is_file()}
    if dst.exists():
        for p in dst.rglob("*"):
            if p.is_file() and p.name in produced:
                p.unlink()
    shutil.copytree(out, dst, dirs_exist_ok=True)
