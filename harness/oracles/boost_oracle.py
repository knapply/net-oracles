#!/usr/bin/env python3
# oracle-entries: boost
"""Golden values from the Boost Graph Library, run as a black box through a
small C++ driver (system/boost/oracle.cpp) that reads the fixture files and
writes golden files. Needs the private tool prefix (tools/oracle_env.sh:
Boost headers; the system or prefix g++). Without them the script is
skipped and the committed goldens stay.

    python3 oracles/boost_oracle.py
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import system_run as sr  # noqa: E402
import unit  # noqa: E402

ORACLE = "boost"
ORACLE_INPUTS = ["fixtures", "oracles/system/boost",
                 "oracles/system_run.py", "oracles/boost_oracle.py"]


_VERSION = []       # the line the driver prints, once it has run


def version() -> str:
    """The driver prints its version; before any run, it is run on no fixture."""
    if not _VERSION:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "fixtures").mkdir()
            batch(Path(tmp) / "fixtures", Path(tmp) / "golden")
    return _VERSION[0]


def batch(fixtures: Path, out: Path) -> None:
    gxx = sr.which("g++")
    if not gxx or not (sr.ENV / "include" / "boost" / "graph").exists():
        sr.skip("g++ or Boost headers not found (run tools/oracle_env.sh)")
    src = sr.ROOT / "oracles" / "system" / "boost" / "oracle.cpp"
    with sr.built("boost", lambda d: sr.run([gxx, "-std=c++17", "-O1", f"-isystem{sr.ENV}/include", str(src),
                                             "-o", str(d / "oracle")])) as d:
        _VERSION[:] = [sr.run([str(d / "oracle"), str(fixtures), str(out)]).stdout.strip()]
    out.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
