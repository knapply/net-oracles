"""Probe, never to be merged: where the runner stops on Windows. Every part runs with a limit of its own, prints each
plant as it is judged, and writes every thread's stack when its time is up."""
import faulthandler
import glob
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def selftest(which, limit):
    faulthandler.dump_traceback_later(limit, exit=True)
    sys.path.insert(0, ROOT)
    from runner import selftest as s
    t0, add = time.monotonic(), s.Result.add

    def told(self, pid, *a, **k):
        add(self, pid, *a, **k)
        print(f"{time.monotonic() - t0:7.1f} s  {self.lines[-1]}", flush=True)
    s.Result.add = told
    for name in [n for n in dir(s) if n.startswith("part_")]:
        def part(*a, _f=getattr(s, name), _n=name, **k):
            print(f"{time.monotonic() - t0:7.1f} s  == {_n}", flush=True)
            return _f(*a, **k)
        setattr(s, name, part)
    only = {"all": None, "rest": [p for p in s.PLANTS if not p.startswith("B")]}.get(which, which.split(","))
    return s.main(only=only)


def tests(shard, of, limit):
    mods = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "runner", "tests", "test_*.py")))
    code = "import faulthandler, sys, unittest\nfaulthandler.dump_traceback_later(int(sys.argv[2]), exit=True)\n" \
           "unittest.main(module=sys.argv[1], argv=['x', '-v'])\n"
    bad = []
    for m in mods[shard::of]:
        t = time.monotonic()
        p = subprocess.run([sys.executable, "-c", code, "runner.tests." + m, str(limit)], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, text=True, errors="replace")
        lines = p.stdout.splitlines()
        print(f"== {m}: exit {p.returncode}, {time.monotonic() - t:.0f} s, {next((x for x in reversed(lines) if x.startswith('Ran ')), 'no end')}, {lines[-1] if lines else ''}", flush=True)
        if p.returncode:
            bad.append(m)
            print("\n".join(lines[-150:]), flush=True)
    print("failed:", bad)
    return bool(bad)


if __name__ == "__main__":
    if sys.argv[1] == "selftest":
        sys.exit(selftest(sys.argv[2], int(sys.argv[3])))
    sys.exit(tests(int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])))
