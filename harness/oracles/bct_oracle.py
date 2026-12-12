#!/usr/bin/env python3
"""Golden values from the Brain Connectivity Toolbox (Rubinov and Sporns
2010; release 2019-03-03) run under GNU Octave through a small driver
(system/bct/oracle.m). The toolbox is downloaded at run time from its
author's page (it carries no redistributable license, so it is never
committed; only the numbers it returns are). Inputs are binary adjacency
matrices without loops or parallel edges, which is all a BCT call can carry.
Without Octave the script is skipped and the committed goldens stay.

    python3 oracles/bct_oracle.py
"""
from __future__ import annotations

import os
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import system_run as sr  # noqa: E402
import unit  # noqa: E402

ORACLE = "bct"
RELEASE = "2019_03_03"
ARCHIVE = f"BCT_{RELEASE}.zip"   # pinned by sha256 in tools/locks/downloads.txt


_VERSION = []       # the line the driver prints, once it has run


def version() -> str:
    """The driver prints its version; before any run, it is run on no fixture."""
    if not _VERSION:
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "fixtures").mkdir()
            batch(Path(tmp) / "fixtures", Path(tmp) / "golden")
    return _VERSION[0]


def batch(fixtures: Path, out: Path) -> None:
    octave = sr.which("octave")
    if not octave:
        sr.skip("octave not found (run tools/oracle_env.sh)")
    zpath = Path(sr.pinned(ARCHIVE)[0])   # its sha256 checked on this use
    print(f"   BCT archive {zpath.name}", file=sys.stderr)
    src = sr.ROOT / "oracles" / "system" / "bct" / "oracle.m"
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zpath) as z:
            z.extractall(tmp)
        env = dict(os.environ, FIXTURES=str(fixtures), OUT=str(out), BCT=tmp, BCT_RELEASE=RELEASE)
        os.environ.update(env)
        res = sr.run([octave, "--no-gui", "--quiet", str(src)])
        _VERSION[:] = [res.stdout.strip().splitlines()[-1]]
    out.mkdir(parents=True, exist_ok=True)


if __name__ == "__main__":
    sys.exit(unit.main(__name__))
