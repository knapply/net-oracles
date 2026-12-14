#!/usr/bin/env python3
"""Runs one Python oracle script restricted to the (entry, oracle) pairs of
a sized fixture that sizes/limits.yaml admits.

    oracle_driver.py SCRIPT            # env: SIZES_ADMIT = JSON file

SIZES_ADMIT holds {oracle: [entry, ...]}. The manifest loaders of
common.py are narrowed to those pairs (an entry stays only with
its admitted oracle blocks), so the script, unchanged, computes only what
the sized tier compares. The fixture directory and the golden directory
come from NETORACLES_FIXTURES_DIR and NETORACLES_GOLDEN_DIR.
This file imports only the standard library and common.py (PyYAML),
so it runs in every oracle environment.

The first time common.applies says yes the driver prints STARTED to stderr,
so run_sized.py can tell a script that failed before computing anything (a
script error) from a tool that failed on an entry.

SIZES_TIMES = FILE (run_sized.py --times): also time
every value the script computes and append one JSON line per value to FILE:
{"oracle", "entry", "fixture", "seconds"}. Every oracle script asks
common.applies(entry, fixture) just before it computes an entry and calls
common.write_values just after, so the time between the two is the tool's
call, with the script's conversion of the fixture into the tool's graph
included and writing the golden file excluded. A script that computes
several entries in one call and writes them one by one charges the whole
call to the first entry written.
"""

from __future__ import annotations

import json
import os
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent
sys.path.insert(0, str(HARNESS))

import common  # noqa: E402


def _time_calls(out: Path) -> None:
    """Patch common.applies and common.write_values (before the script
    imports them) to time each computed value; rows are appended at exit."""
    import atexit
    import time

    rows: list[dict] = []
    started: list[float | None] = [None]
    applies, write_values = common.applies, common.write_values

    def timed_applies(variant, fx):
        ok = applies(variant, fx)
        started[0] = time.perf_counter() if ok else None
        return ok

    def timed_write(oracle, fixture, variant, values):
        if started[0] is not None:
            rows.append({"oracle": oracle, "entry": variant, "fixture": fixture,
                         "seconds": round(time.perf_counter() - started[0], 6)})
            started[0] = None
        return write_values(oracle, fixture, variant, values)

    def flush() -> None:
        if rows:
            with out.open("a") as f:
                f.write("".join(json.dumps(r) + "\n" for r in rows))

    common.applies, common.write_values = timed_applies, timed_write
    atexit.register(flush)


STARTED = "netoracles-sized: entry started"     # run_sized.STARTED


def _mark_start() -> None:
    """Patch common.applies to print STARTED to stderr the first time it says yes: a
    failure before that line is the script's own (run_sized.py records a script error
    and fails the group), one after it is the tool's."""
    applies = common.applies
    said = [False]

    def marking_applies(variant, fx):
        ok = applies(variant, fx)
        if ok and not said[0]:
            said[0] = True
            print(STARTED, file=sys.stderr, flush=True)
        return ok

    common.applies = marking_applies


def main() -> int:
    script = Path(sys.argv[1]).resolve()
    admit = json.loads(Path(os.environ["SIZES_ADMIT"]).read_text())

    def narrowed(entries: dict) -> dict:
        out = {}
        for key, spec in entries.items():
            keep = {o: block for o, block in spec["oracles"].items()
                    if key in admit.get(o.split("/")[0], ())}
            if keep:
                out[key] = dict(spec, oracles=keep)
        return out

    common._only = narrowed
    _mark_start()
    times = os.environ.get("SIZES_TIMES")
    if times:
        _time_calls(Path(times))
    sys.path.insert(0, str(script.parent))
    sys.argv = [str(script)]
    runpy.run_path(str(script), run_name="__main__")
    return 0


if __name__ == "__main__":
    sys.exit(main())
