#!/usr/bin/env python3
"""The tests of scripts/tests in parts that take about the same time, one job each, so that a push is answered soon.

    python3 scripts/test_parts.py run K/N       # the K-th of N parts (checks.yml, job scripts)
    python3 scripts/test_parts.py list N        # the files and the seconds of each part

Every file scripts/tests/test_*.py is in exactly one part, whatever the list of times says: scripts/tests/seconds.tsv
(file, seconds on the hosted machine) only balances the parts, and a file it does not name counts as the middle one of
those it does. The parts are made from the longest file down, each into the part with the least so far, so every job
works out the same division by itself. That the workflow runs all N of them is held by scripts/tests/test_test_parts.py.

A part fails when a test fails, when a file cannot be imported, or when a file holds no test at all."""
import argparse
import statistics
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "scripts" / "tests"
SECONDS = TESTS / "seconds.tsv"
SLOWEST = 15        # tests printed with their time


def times(path: Path = SECONDS) -> dict[str, float]:
    rows = [x.split("\t") for x in path.read_text().splitlines() if x and not x.startswith("#")]
    return {f: float(s) for f, s in rows[1:]}


def parts(files: list[str], seconds: dict[str, float], n: int) -> list[list[str]]:
    usual = statistics.median(seconds.values()) if seconds else 1.0
    out, load = [[] for _ in range(n)], [0.0] * n
    for f in sorted(files, key=lambda f: (-seconds.get(f, usual), f)):
        k = load.index(min(load))
        out[k].append(f)
        load[k] += seconds.get(f, usual)
    return [sorted(p) for p in out]


def files(root: Path = TESTS) -> list[str]:
    return sorted(p.name for p in root.glob("test_*.py"))


def run(names: list[str], root: Path = TESTS, stream=None) -> int:
    """The tests of the files, one result for all; the seconds of each file are printed for the list of times."""
    sys.path.insert(0, str(root))
    result = unittest.TextTestRunner(stream=stream, verbosity=2, durations=SLOWEST)
    suites, empty, spent = [], [], {}
    for name in names:
        suite = unittest.defaultTestLoader.discover(str(root), pattern=name, top_level_dir=str(root))
        if not suite.countTestCases():
            empty.append(name)
        suites.append(Timed(name, suite, spent))
    done = result.run(unittest.TestSuite(suites))
    out = stream or sys.stderr
    print("\nfile\tseconds", *(f"{f}\t{s:.0f}" for f, s in sorted(spent.items(), key=lambda x: -x[1])), sep="\n", file=out)
    for name in empty:
        print(f"{name}: holds no test", file=out)
    return 0 if done.wasSuccessful() and not empty else 1


class Timed(unittest.TestSuite):
    def __init__(self, name, suite, spent):
        super().__init__([suite])
        self.name, self.spent = name, spent

    def run(self, result, debug=False):
        start = time.monotonic()
        super().run(result, debug)
        self.spent[self.name] = time.monotonic() - start
        return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run").add_argument("part", help="K/N")
    sub.add_parser("list").add_argument("n", type=int)
    a = ap.parse_args(argv)
    if a.cmd == "list":
        seconds = times()
        for k, p in enumerate(parts(files(), seconds, a.n), 1):
            print(f"{k}/{a.n}: {sum(seconds.get(f, 0) for f in p):.0f} s: {' '.join(p)}")
        return 0
    k, n = map(int, a.part.split("/"))
    if not 1 <= k <= n:
        ap.error(f"no part {a.part}")
    mine = parts(files(), times(), n)[k - 1]
    print(f"part {k} of {n}: {len(mine)} of {len(files())} files", file=sys.stderr)
    return run(mine)


if __name__ == "__main__":
    sys.exit(main())
