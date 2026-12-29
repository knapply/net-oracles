"""Which cells of graphtool_more_oracle.py do not return here, and where they are when they do not."""
import os, subprocess, sys, time
E = dict(os.environ, PYTHONPATH="harness:harness/oracles", PYTHONUNBUFFERED="1")
ONE = """
import sys, common, graphtool_more_oracle as m, time
m.GIRTH_NO_RETURN = set()
e, n = sys.argv[1:]
fx = common.load_fixture(n); t = time.time()
r = m.compute(e, common.load_manifest()[e], fx)
print('value', str(r)[:80], round(time.time() - t, 2), 's', flush=True)
"""
def stack(p):
    r = subprocess.run(["sample", str(p.pid), "3"], capture_output=True, text=True).stdout.split("\n")
    i = next((k for k, l in enumerate(r) if l.startswith("Call graph")), 0)
    print("\n".join(l[:230] for l in r[i:i + 60]), flush=True)
def one(entry, net, limit=60):
    p = subprocess.Popen([sys.executable, "-c", ONE, entry, net], env=E, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        out = p.communicate(timeout=limit)[0]
        print("ALONE", entry, net, "ends", p.returncode, out.strip()[-300:], flush=True)
    except subprocess.TimeoutExpired:
        print("ALONE", entry, net, "does not return in", limit, "s", flush=True); stack(p); p.kill(); p.wait()
for e, n in (("cyc_girth", "karate"), ("cyc_girth", "les_miserables"), ("dm_center", "les_miserables"), ("transitivity", "les_miserables"), ("cyc_girth", "real_small_activsg200")):
    one(e, n)
open("skip", "w").close()
t0 = time.time()
for turn in range(9):
    open("progress", "w").close()
    env = dict(E, NETORACLES_PROGRESS=os.path.abspath("progress"), NETORACLES_SKIP_CELLS=os.path.abspath("skip"))
    p = subprocess.Popen([sys.executable, "harness/oracles/graphtool_more_oracle.py"], env=env, stdout=open("run.log", "w"), stderr=subprocess.STDOUT)
    seen, since = "", time.time()
    while p.poll() is None and time.time() - since < 150 and time.time() - t0 < 2700:
        time.sleep(2)
        now = open("progress").read()
        if now != seen: seen, since = now, time.time()
    if p.poll() is not None:
        print("TURN", turn, "ends", p.returncode, open("run.log").read()[-700:]); break
    cell = seen.strip().split("\n")[-1]
    print("TURN", turn, "no end of", repr(cell), "after", len(seen.split("\n")) - 1, "cells", flush=True); stack(p); p.kill(); p.wait()
    e, n = cell.split()[1:]; one(e, n)
    open("skip", "a").write(cell + "\n")
print("SKIPPED", open("skip").read())
