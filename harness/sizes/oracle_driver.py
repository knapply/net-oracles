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

A cell the script gives no value for (unit.py: `cell` returned None) is computed once more under a
profile hook that finds where the None came from, and the condition the script tested there is printed as
the reason: "  declined: ENTRY on FIXTURE: networkit_oracle.py cell: if fx.directed" (declined_at).
run_sized.py records it; a cell without a value and without such a line has no reason and fails the group.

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

import ast
import json
import os
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS = HERE.parent
sys.path.insert(0, str(HARNESS))

import common  # noqa: E402
import unit  # noqa: E402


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


def _guard(path: str, line: int) -> tuple[str, bool]:
    """(the condition under which the statement at `line` runs, whether that statement gives None itself):
    the innermost enclosing if (its test, negated for the else branch) or except clause, the statement's own
    text when there is none. A `return f(x)` does not give None itself: its callee did."""
    text = Path(path).read_text()
    parents, at = {}, None
    for node in ast.walk(ast.parse(text)):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
        if isinstance(node, (ast.stmt, ast.Lambda, ast.IfExp)) and node.lineno <= line <= node.end_lineno and \
                (at is None or (node.end_lineno - node.lineno, node.col_offset * -1)
                 <= (at.end_lineno - at.lineno, at.col_offset * -1)):
            at = node

    def src(node) -> str:
        return " ".join((ast.get_source_segment(text, node) or "").split())[:200]
    if at is None:
        return "the script has no case for this entry on this input (the end of the function)", True
    own = not (isinstance(at, ast.Return) and isinstance(at.value, (ast.Call, ast.Name, ast.IfExp)))
    child, node = at, parents.get(at)
    while node is not None and not isinstance(node, (ast.FunctionDef, ast.Lambda)):
        if isinstance(node, ast.If) and child is not node.test:
            return ("if " if child in node.body else "if not ") + src(node.test), own
        if isinstance(node, ast.ExceptHandler):
            return "after " + (src(node.type) if node.type else "an error of the tool"), own
        child, node = node, parents.get(node)
    if own and isinstance(at, ast.Return):
        return "the script has no case for this entry on this input (the return at its end)", own
    return src(at), own


def declined_at(call, *args) -> str:
    """Why `call(*args)` returns None: the script, function and condition of the return that gave it. The hook
    keeps the returns of None that a function of oracles/ hands up without a break, deepest first."""
    chain: list[tuple[int, str, str, int]] = []
    depth = [0]

    def hook(frame, event, arg):
        if event == "call":
            depth[0] += 1
        elif event == "return":
            here = depth[0]
            depth[0] -= 1
            name = frame.f_code.co_filename
            if arg is None and Path(name).parent.name == "oracles":
                while chain and chain[-1][0] != here + 1:
                    chain.pop()
                chain.append((here, name, frame.f_code.co_name, frame.f_lineno))
            elif chain and chain[-1][0] > here:
                chain.clear()
    old = sys.getprofile()
    sys.setprofile(hook)
    try:
        out = call(*args)
    finally:
        sys.setprofile(old)
    if out is not None:
        return "a value at the second call: the script does not give the same answer twice"
    # from the cell down to the return that gave the None itself
    for _d, path, func, line in reversed(chain):
        why, own = _guard(path, line)
        if own:
            break
    else:
        if not chain:
            return ""
    return f"{Path(path).name} {func}: {why}"


def explain(mod):
    """`mod` with a cell that prints the reason when it gives no value."""
    cell = mod.cell

    def asked(variant, spec, fx):
        rows = cell(variant, spec, fx)
        if rows is None:
            why = declined_at(cell, variant, spec, fx)
            if why:
                print(f"  declined: {variant} on {fx.name}: {why}", flush=True)
        return rows
    mod.cell = asked
    return mod


def _explain_declines() -> None:
    """Patch unit.emit, the loop of every script of units."""
    emit = unit.emit
    unit.emit = lambda mod: emit(explain(mod))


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
    _explain_declines()
    times = os.environ.get("SIZES_TIMES")
    if times:
        _time_calls(Path(times))
    sys.path.insert(0, str(script.parent))
    sys.argv = [str(script)]
    runpy.run_path(str(script), run_name="__main__")
    return 0


if __name__ == "__main__":
    sys.exit(main())
