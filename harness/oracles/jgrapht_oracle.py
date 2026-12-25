#!/usr/bin/env python3
# oracle-entries: jgrapht
"""Golden values from JGraphT 1.5.2 (Naveh and contributors), run as a black
box through a small Java driver (system/jgrapht/Oracle.java) that reads the
fixture files and writes golden files. Needs the private tool prefix
(tools/oracle_env.sh: OpenJDK) and the jars pinned by sha256 in
tools/locks/downloads.txt (from Maven Central, cached). Without them the script is skipped and the committed goldens stay.

    python3 oracles/jgrapht_oracle.py
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import system_run as sr  # noqa: E402
import unit  # noqa: E402

ORACLE = "jgrapht"
JGRAPHT = "1.5.2"
ORACLE_INPUTS = ["fixtures", "oracles/system/jgrapht",
                 "oracles/system_run.py", "oracles/jgrapht_oracle.py", "tools/locks/downloads.txt"]


def _java():
    java, javac = sr.which("java"), sr.which("javac")
    if not (java and javac):
        sr.skip("java not found (run tools/oracle_env.sh)")
    return java, javac


def version() -> str:
    jv = sr.java_version(_java()[0])
    return f"JGraphT {JGRAPHT} ({jv})"


def batch(fixtures: Path, out: Path) -> None:
    java, javac = _java()
    src = sr.ROOT / "oracles" / "system" / "jgrapht"
    cp = sr.classpath(*sr.pinned("jgrapht-core-1.5.2.jar", "jheaps-0.14.jar", "apfloat-1.10.1.jar"))
    with sr.built("jgrapht", lambda d: sr.run([javac, "-d", str(d), "-cp", cp, str(src / "Oracle.java")])) as d:
        sr.run([java, "-cp", sr.classpath(cp, str(d)), "Oracle", str(fixtures), str(out)])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
