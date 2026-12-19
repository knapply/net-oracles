"""Shared helper for the system-tool oracle scripts (JGraphT, Boost, nauty,
Octave): bootstrap the private tool prefix and run a driver.

Each oracle script declares its inputs in an `ORACLE_INPUTS` constant (paths
relative to the repository root) so an incremental runner can hash them, and
writes the tool version with write_version(), which is itself part of the
golden directory; goldens are committed and regenerated only when an input
or the tool version changes.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = Path(os.environ.get("ORACLE_ENV", Path.home() / ".cache" / "oracle-env"))


_CHECKED = []


def tool_path() -> str:
    """PATH with the private prefix first. With ORACLE_BOOTSTRAP=1 the prefix is installed from its
    explicit lock when missing (oracle_env.sh), and a prefix already there is held to that lock
    once per process (conda_lock.py installed, run here with this interpreter: from Python, `bash`
    on Windows is the WSL launcher): one that holds anything else is refused."""
    if os.environ.get("ORACLE_BOOTSTRAP") == "1" and not _CHECKED:
        if not (ENV / "conda-meta").exists():
            subprocess.run(["bash", "-c", f"source {ROOT}/tools/oracle_env.sh"], check=True)
        tools = ROOT / "tools"
        sys.path.insert(0, str(tools))
        import conda_lock
        lock = os.environ.get("ORACLE_ENV_LOCK") or str(conda_lock.lock_path(conda_lock.this_subdir()))
        subprocess.run([sys.executable, str(tools / "conda_lock.py"), "installed", lock, str(ENV)], check=True,
                       stdout=sys.stderr)
        _CHECKED.append(True)
    return f"{ENV}/bin:{os.environ['PATH']}"


def which(name: str) -> str | None:
    return shutil.which(name, path=tool_path())


def skip(reason: str) -> None:
    print(f"   skipped: {reason} (committed goldens are kept)")
    sys.exit(3)   # run_oracles.py: skipped, nothing recorded


def run(cmd, **kw) -> subprocess.CompletedProcess:
    env = dict(os.environ, PATH=tool_path(), OCTAVE_HOME=str(ENV))  # conda Octave needs its prefix told
    r = subprocess.run(cmd, text=True, capture_output=True, env=env, **kw)
    if r.returncode:
        sys.stderr.write(r.stdout[-3000:] + r.stderr[-6000:])
        raise subprocess.CalledProcessError(r.returncode, cmd)
    return r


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
