"""Probe (branch blas-probe only): do OpenBLAS's kernels crash, and do they give the same digits, on this CPU?

    python scripts/blas_probe.py MAIN_PYTHON GRAPH_TOOL_PYTHON

One line a condition: library, kernel asked, kernel OpenBLAS reports, threads, shape, return codes of the
repeats (each its own process; -11 is a segmentation fault), sha256 of the bytes of the results."""
import json
import os
import platform
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPEATS = 5
CHILD = r'''
import faulthandler, hashlib, json, sys
faulthandler.enable()
import numpy as np
from pathlib import Path
root, what = Path(sys.argv[1]), sys.argv[2]
h = hashlib.sha256()
def put(x): h.update(np.ascontiguousarray(x).tobytes())
def graphs():
    for d in sorted((root / "harness/fixtures").iterdir()):
        if not (d / "meta.json").exists(): continue
        m = json.loads((d / "meta.json").read_text())
        rows = [l.split(",")[:2] for l in (d / "edges.csv").read_text().split("\n")[1:] if l]
        yield d.name, m["n"], bool(m.get("directed")), [(int(a), int(b)) for a, b in rows]
if what == "concor":                    # positions_definition_oracle.pairwise_correlations: o.T @ o
    sys.path[:0] = [str(root / "harness/oracles"), str(root / "harness"), str(root)]
    from positions_definition_oracle import pairwise_correlations
    for name, n, d, e in graphs():
        if n < 2 or n > 250: continue
        a = np.zeros((n, n))
        for x, y in e:
            a[x, y] = 1
            if not d: a[y, x] = 1
        np.fill_diagonal(a, np.nan)
        for _ in range(3):
            m = np.vstack([a, a.T])
            for _k in range(10): m = pairwise_correlations(m)
            put(m)
elif what == "slogdet":                 # spectral_matrices: det(I - u B), B the non-backtracking matrix
    for name, n, d, e in graphs():
        arcs = sorted({p for x, y in e if x != y for p in (((x, y),) if d else ((x, y), (y, x)))})
        if not arcs or len(arcs) > 1600: continue
        s, t = np.array(arcs).T
        b = ((t[:, None] == s[None, :]) & (s[:, None] != t[None, :])).astype(float)
        for u in (0.05, 0.1, 0.2, 0.5):
            for _ in range(1): put(np.array(np.linalg.slogdet(np.eye(len(b)) - u * b), dtype=float))
else:                                   # the eigenvalues of Katz's alpha on a sparse network of mid size
    rng = np.random.default_rng(5)
    for n in (400, 1000, 1600):
        a = np.triu((rng.random((n, n)) < 8 / n).astype(float), 1)
        put(np.sort_complex(np.linalg.eigvals(a + a.T)))
print(h.hexdigest()[:16])
'''


def run(cmd, kernel, threads, extra=None, cwd=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("OPENBLAS", "OMP_", "MKL_"))}
    env.update(extra or {}, OPENBLAS_VERBOSE="2")
    if threads != "default":
        env["OPENBLAS_NUM_THREADS"] = env["OMP_NUM_THREADS"] = threads
    if kernel != "none":
        env["OPENBLAS_CORETYPE"] = kernel
    try:
        r = subprocess.run(cmd, env=env, cwd=cwd, capture_output=True, text=True, timeout=600)
        return r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired:
        return "timeout", "", ""


def main() -> int:
    pythons = {"numpy-wheel": sys.argv[1], "conda": sys.argv[2]}
    cpuinfo = Path("/proc/cpuinfo").read_text()
    cpu = next(line.split(":", 1)[1].strip() for line in cpuinfo.splitlines() if line.startswith("model name"))
    avx512 = "avx512f" in cpuinfo.split()
    print("CPU", cpu, "avx512" if avx512 else "no-avx512", platform.platform(), flush=True)
    kernels = ["none", "Haswell", "Zen", *(["SkylakeX"] if avx512 else []), "Sandybridge", "Nehalem"]

    def report(lib, kernel, threads, what, results, digests):
        core = sorted({line.split(":", 1)[1].strip() for _c, _o, e in results for line in e.splitlines()
                       if line.startswith("Core:")})
        row = {"cpu": cpu, "lib": lib, "asked": kernel, "core": core, "threads": threads, "shape": what,
               "codes": [c for c, _o, _e in results], "digests": digests}
        print("ROW", json.dumps(row), flush=True)
        for c, _o, e in results:
            if c != 0:
                print("  first failure:", e[:1500], flush=True)
                break

    for lib, py in pythons.items():
        for kernel in kernels:
            for threads in ("1", "default"):
                for what in ("concor", "slogdet", "eigvals"):
                    res = [run([py, "-c", CHILD, str(ROOT), what], kernel, threads) for _ in range(REPEATS)]
                    report(lib, kernel, threads, what, res, sorted({o.strip() for c, o, _e in res if c == 0}))
    # the scripts themselves that crashed
    with tempfile.TemporaryDirectory() as tmp:
        fx = Path(tmp) / "fx"
        fx.mkdir()
        for name in ("mid_twomode_2500", "mid_islands_3000"):
            (fx / name).symlink_to(ROOT / "harness/fixtures-sized" / name)
        for kernel in kernels:
            for lib, script, extra, threads in (
                    ("numpy-wheel", "spectral_matrices_networkx_oracle.py", {}, "default"),
                    ("conda", "graphtool_core_oracle.py",
                     {"NETORACLES_FIXTURES_DIR": str(fx), "NETORACLES_MANIFEST_ONLY": "katz"}, "1")):
                res = []
                digests = set()
                for k in range(REPEATS):
                    out = Path(tmp) / f"{kernel}-{lib}-{k}"
                    r = run([pythons[lib], f"oracles/{script}"], kernel, threads,
                            {**extra, "NETORACLES_GOLDEN_DIR": str(out)}, ROOT / "harness")
                    res.append(r)
                    if r[0] == 0:
                        import hashlib
                        h = hashlib.sha256()
                        for p in sorted(out.rglob("*.csv")):
                            h.update(p.relative_to(out).as_posix().encode() + p.read_bytes())
                        digests.add(h.hexdigest()[:16])
                report(lib, kernel, threads, script, res, sorted(digests))
    return 0


if __name__ == "__main__":
    sys.exit(main())
