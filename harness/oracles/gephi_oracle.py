#!/usr/bin/env python3
# oracle-entries: gephi
"""Golden values from the Gephi toolkit 0.11.3 (Gephi contributors), run as a
black box through a small Java driver (system/gephi/Oracle.java) that reads the
fixture files and writes golden files. The toolkit is GPL-3 / CDDL: only its
published jar and public API are used, never its source. Needs the private
tool prefix (tools/oracle_env.sh: OpenJDK) and the jar pinned by sha256 in
tools/locks/downloads.txt (from Maven Central, cached). Without them the script is skipped and the committed goldens
stay.

    python3 oracles/gephi_oracle.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import common  # noqa: E402
import system_run as sr  # noqa: E402
import unit  # noqa: E402

ORACLE = "gephi"
GEPHI = "0.11.3"
ORACLE_INPUTS = ["fixtures", "oracles/system/gephi",
                 "oracles/system_run.py", "oracles/gephi_oracle.py", "tools/locks/downloads.txt"]


def _java():
    java, javac = sr.which("java"), sr.which("javac")
    if not (java and javac):
        sr.skip("java not found (run tools/oracle_env.sh)")
    return java, javac


def version() -> str:
    jv = sr.java_version(_java()[0])
    return f"Gephi toolkit {GEPHI} ({jv})"


def batch(fixtures: Path, out: Path) -> None:
    java, javac = _java()
    src = sr.ROOT / "oracles" / "system" / "gephi"
    jar, = sr.pinned(f"gephi-toolkit-{GEPHI}-all.jar")
    with sr.built("gephi", lambda d: sr.run([javac, "-d", str(d), "-cp", jar, str(src / "Oracle.java"),
                                             str(src / "Louvain20.java")])) as d:
        # On generated graphs Louvain is left out (a draw no seed fixes, F015, of a search that sometimes
        # does not return, F016), and a measure that does not end is given up after 20 s.
        fuzz = [] if common.FIXTURES == common.HERE / "fixtures" else ["-Dnolouvain=true", "-Dlimit=20"]
        sr.run([java, "-Djava.awt.headless=true", *fuzz, "-cp", sr.classpath(jar, str(d)), "Oracle", str(fixtures),
                str(out)])


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
