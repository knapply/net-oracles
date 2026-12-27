#!/usr/bin/env python3
"""The same answer on every processor: the definitions and the judge run under several of OpenBLAS's kernels.

    python3 scripts/kernels.py [SCRIPT...] [--fixtures DIR] [--entries E,...] [--nodes N] [--seconds S] [--kernels K,...]

An eigensolver's last digits follow the kernels that OpenBLAS takes for the processor it is on. A number may move by them;
what is decided from a number may not: whether an element is zero, which of two level answers is given, whether there is a
value at all. Each SCRIPT (names of harness/oracles/, without `_definition_oracle.py`; default: every definition that
harness/solvers.tsv lists) computes its entries once under each kernel this processor can run (OPENBLAS_CORETYPE, with
numpy's own loops held to the same instructions), and `judge` asks for the freedom of every entry with a `uniqueness`
(runner/not_unique.py). Reported, with status 1: a value under one kernel and none under another, another number of
values, a nan or NA in another place, and a number that moves by more than MOVES of its size and ABSOLUTE.

A processor can have a kernel's instructions and OpenBLAS end on them all the same (a hosted machine, 27 December 2026: a
segmentation fault under Haswell in a bare numpy eigh of 427 nodes). So each kernel is tried first with that alone, in a
process of its own (`fit`); one that a signal ends there is named "cannot run on this machine" and left out. Where fewer than two
remain nothing is compared, and it is said so. A script that a signal ends under a kernel that passed is an error.

A cell that takes longer than --seconds is left out under every kernel. scripts/tests/test_kernels.py runs a small part on
every push, with networks on which these decisions once followed the processor, and shows on the old way of finding a
zero that the difference is seen."""
from __future__ import annotations

import argparse
import contextlib
import functools
import io
import json
import math
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# kernel: (what the processor must have, what numpy's loops are kept from). Prescott runs on every x86-64 processor.
KERNELS = {
    "Prescott": ({"sse3"}, "X86_V3 X86_V4 AVX512_ICL AVX512_SPR"),
    "Sandybridge": ({"avx"}, "X86_V3 X86_V4 AVX512_ICL AVX512_SPR"),
    "Haswell": ({"avx2", "fma"}, "X86_V4 AVX512_ICL AVX512_SPR"),
    "Zen": ({"avx2", "fma"}, "X86_V4 AVX512_ICL AVX512_SPR"),
    "SkylakeX": ({"avx512f", "avx512cd", "avx512bw", "avx512dq", "avx512vl"}, "AVX512_ICL AVX512_SPR"),
}
MOVES, ABSOLUTE = 1e-6, 1e-9
JUDGE = "judge"
LATE = "late"


class Late(BaseException):
    """The cell ran over its time (no Exception, so that no script takes it for a failure of its own)."""


def available() -> list[str]:
    """The kernels this processor can run, none where it is not an x86-64 one."""
    try:
        text = Path("/proc/cpuinfo").read_text()
    except OSError:
        return []
    flags = set(next((x.split(":", 1)[1] for x in text.splitlines() if x.startswith("flags")), "").split())
    flags |= {"sse3"} if "pni" in flags else set()
    return [k for k, (need, _off) in KERNELS.items() if need <= flags]


# A bare eigensolver: a path of few nodes, and the modularity matrix of one of 427, whose blocks the kernels work on.
TRIAL = """
import numpy as np
for n in (6, 427):
    a = np.eye(n, k=1) + np.eye(n, k=-1)
    k = a.sum(0)
    np.linalg.eigh(a - np.outer(k, k) / k.sum())
"""


def environment(kernel: str) -> dict:
    return {**os.environ, "OPENBLAS_CORETYPE": kernel, "NPY_DISABLE_CPU_FEATURES": KERNELS[kernel][1], "OPENBLAS_NUM_THREADS": "1",
            "PYTHONHASHSEED": "0", "PYTHONWARNINGS": "ignore"}


def tried(kernels, trial: str = TRIAL) -> tuple[list[str], dict[str, str]]:
    """(the kernels under which the trial runs to its end, {the others: what ended it}). A trial that fails otherwise than by a
    signal says nothing of the kernel, and is an error."""
    fit, unfit = [], {}
    for k in kernels:
        p = subprocess.run([sys.executable, "-c", trial], env=environment(k), capture_output=True, text=True)
        if p.returncode > 0:
            raise RuntimeError(f"the trial under {k} ends with status {p.returncode}: {p.stderr.strip()[-500:]}")
        if p.returncode:
            unfit[k] = f"{k} cannot run on this machine: a bare numpy eigh ends with signal {-p.returncode}"
        else:
            fit.append(k)
    return fit, unfit


@functools.cache
def fit() -> tuple[list[str], dict[str, str]]:
    """`tried` of the kernels this processor should run, once."""
    return tried(available())


def scripts() -> list[str]:
    rows = [x.split("\t")[0] for x in (ROOT / "harness" / "solvers.tsv").read_text().splitlines() if not x.startswith("#")]
    end = "_definition_oracle.py"
    return [Path(x).name.removesuffix(end) for x in rows if x.endswith(end)] + [JUDGE]


# ---- under one kernel ------------------------------------------------------------------------------------------------

def _late(*_a):
    raise Late


def _timed(seconds: float, ask):
    signal.signal(signal.SIGALRM, _late)              # each time: a script with a limit of its own takes the signal
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            return ask()
    except Late:
        return LATE
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def freedom(found):
    """What the judge decided of a graph: the kind of freedom, its size and where it is, without the numbers of the solver."""
    if found is None:
        return None
    kind = type(found).__name__
    if kind == "Space":
        return [kind, found.basis.shape[1]]
    if kind == "Slots":
        return [kind, [[s.start, s.proved, s.group, s.basis.shape[1]] for s in found.slots]]
    if kind == "Spectrum":
        return [kind, found.cls, found.multiplicity]
    if kind == "Divisions":
        signs = found.signs(frozenset(found.linked))
        return [kind, None if signs is None else [sorted(x) for x in sorted(signs, key=sorted)]]
    return [kind]


def worker(script: str, entries: list[str], nodes: int, seconds: float) -> dict:
    sys.path[:0] = [str(ROOT / "harness"), str(ROOT / "harness" / "oracles"), str(ROOT)]
    import common
    import unit
    from runner import cells, not_unique

    import cell_limit                    # of harness/oracles: a script's own limit, whose end it writes as no value, is late here
    cell_limit._alarm = _late
    manifest = common.load_manifest()
    mod = None if script == JUDGE else unit.load_unit(ROOT / "harness" / "oracles" / f"{script}_definition_oracle.py")
    asked = {k: s for k, s in (manifest if mod is None else unit.manifest_of(mod)).items() if not entries or k in entries}
    out = {}

    def value(entry, spec, fx):
        try:
            rows = mod.cell(entry, spec, fx)
        except (unit.Refused, unit.Declined):
            return None
        return None if rows is None else [cells.format_line(v).split() for v in rows]
    for name in common.fixture_names():
        fx, seen = common.load_fixture(name), set()
        for entry, spec in asked.items():
            if fx.n > nodes or not common.applies(spec, fx):
                continue
            if mod is None:
                what = json.dumps([spec.get("uniqueness"), spec.get("params")], sort_keys=True)
                if not spec.get("uniqueness") or what in seen:
                    continue
                seen.add(what)
                out[f"{entry} {name}"] = _timed(seconds, lambda: freedom(not_unique.find(spec, common.FIXTURES / name)))
            elif "definition" in spec["oracles"] and not unit.declared_undefined(spec["oracles"]["definition"] or {}, fx):
                out[f"{entry} {name}"] = _timed(seconds, lambda: value(entry, spec, fx))
    return out


# ---- over the kernels ------------------------------------------------------------------------------------------------

def run(script: str, kernel: str, fixtures: Path | None = None, entries=(), nodes: int = 60, seconds: float = 2.0) -> dict:
    """{"entry network": the values as lists of cells, None (no value) or LATE} of one script under one kernel."""
    env = environment(kernel)
    if fixtures is not None:
        env["NETORACLES_FIXTURES_DIR"] = str(fixtures)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.json"
        p = subprocess.run([sys.executable, __file__, "--worker", str(out), script, "--entries", ",".join(entries), "--nodes", str(nodes),
                            "--seconds", str(seconds)], env=env, capture_output=True, text=True)
        if p.returncode:
            raise RuntimeError(f"{script} under {kernel} ends with status {p.returncode}: {p.stderr.strip()[-500:]}")
        return json.loads(out.read_text())


def moved(a, b) -> str:
    """What was decided otherwise in b than in a, "" where nothing was."""
    if a == b:
        return ""
    if a is None or b is None:
        return "a value under one alone"
    if len(a) != len(b) or [len(x) for x in a] != [len(x) for x in b]:
        return f"{len(a)} values and {len(b)}"
    for i, (x, y) in enumerate(zip([c for r in a for c in r], [c for r in b for c in r])):
        if x == y:
            continue
        if {"NA", "nan"} & {x, y}:
            return f"number {i}: {x} and {y}"
        u, v = float(x), float(y)
        if math.isinf(u) or math.isinf(v) or abs(u - v) > MOVES * max(abs(u), abs(v)) + ABSOLUTE:
            return f"number {i}: {x} and {y}"
    return ""


def differences(script: str, results: dict[str, dict]) -> list[str]:
    """The cells decided otherwise under some kernel, against the first."""
    first, *others = results
    out = []
    for key, was in results[first].items():
        if any(r.get(key) == LATE for r in results.values()):
            continue
        for k in others:
            now = results[k].get(key)
            why = moved(was, now) if script != JUDGE else "" if was == now else f"{was} and {now}"
            if why:
                out.append(f"{script}: {key}: {first} and {k}: {why[:200]}")
                break
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", nargs="*")
    ap.add_argument("--fixtures", type=Path)
    ap.add_argument("--entries", default="")
    ap.add_argument("--nodes", type=int, default=60)
    ap.add_argument("--seconds", type=float, default=2.0)
    ap.add_argument("--kernels", default="")
    ap.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    a = ap.parse_args()
    entries = [x for x in a.entries.split(",") if x]
    if a.worker:
        a.worker.write_text(json.dumps(worker(a.script[0], entries, a.nodes, a.seconds)))
        return 0
    kernels, unfit = tried([k for k in a.kernels.split(",") if k] or available())
    print(*unfit.values(), sep="\n", end="\n" if unfit else "")
    if len(kernels) < 2:
        print(f"nothing compared: this machine runs {', '.join(kernels) or 'none'} of the kernels")
        return 1
    bad = cells = late = 0
    for script in a.script or scripts():
        results = {k: run(script, k, a.fixtures, entries, a.nodes, a.seconds) for k in kernels}
        found = differences(script, results)
        print(*found, sep="\n", end="\n" if found else "")
        bad += len(found)
        cells += len(results[kernels[0]])
        late += sum(any(r.get(key) == LATE for r in results.values()) for key in results[kernels[0]])
    print(f"{cells} cells under {', '.join(kernels)}: {bad} decided otherwise by the processor, {late} left out over {a.seconds:g} s")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
