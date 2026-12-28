#!/usr/bin/env python3
"""GAP Benchmark Suite reference implementation (https://github.com/sbeamer/gapbs), C++ with OpenMP.

The adapter converts the graph to the suite's serialized format once (--prepare, not measured), then
runs the suite's own kernel binary and reads the per-trial times it prints (the suite times only the
kernel). The binaries are built from the commit in bench/gapbs.pin into $GAPBS_DIR (default
~/.cache/net-oracles-bench/gapbs). Memory is the peak of the whole process tree, taken by the runner.

The kernels keep no result, so the proof of equal work is a run of its own, outside the clock (`proof`,
at fetch): the same binary on the same file, source and threads, one trial, with the suite's analysis
(-a) and its verifier (-v). The digest holds the count the analysis prints, and only when the verifier
printed PASS; anything else gives no digest, which bench/verdict.py flags `work-unproven`.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:] = [p for p in sys.path if os.path.abspath(p or ".") != HERE]
sys.path.insert(0, os.path.join(HERE, ".."))
import common  # noqa: E402

KERNELS = {"bfs": "bfs", "components": "cc", "pagerank": "pr", "betweenness": "bc", "triangles": "tc"}
REPO = "https://github.com/sbeamer/gapbs.git"
DIR = os.environ.get("GAPBS_DIR", os.path.expanduser("~/.cache/net-oracles-bench/gapbs"))


def pin():
    with open(os.path.join(HERE, "..", "gapbs.pin")) as f:
        return f.read().split()[0]


def build():
    if os.path.exists(os.path.join(DIR, "converter")) and os.path.exists(os.path.join(DIR, ".pin-" + pin())):
        return
    if not os.path.exists(os.path.join(DIR, "Makefile")):
        os.makedirs(os.path.dirname(DIR), exist_ok=True)
        subprocess.run(["git", "clone", "-q", REPO, DIR], check=True)
    subprocess.run(["git", "-C", DIR, "checkout", "-q", pin()], check=True)
    subprocess.run(["make", "-C", DIR, "-j", str(os.cpu_count() or 2), "converter", *KERNELS.values()],
                   check=True, stdout=subprocess.DEVNULL)
    open(os.path.join(DIR, ".pin-" + pin()), "w").close()


def all_nodes(sg, n):
    """Give the serialized graph `sg` its n nodes. The suite's converter takes the largest id that has an edge for
    the last node, so nodes without an edge at the end are lost: kron14 had one component too few. The file is a
    direction byte, the number of arcs and of nodes (64 bits each), then per direction the node offsets (64 bits,
    one more than nodes) and the arc heads (32 bits)."""
    with open(sg, "rb") as f:
        data = f.read()
    directed, arcs, has = data[0], int.from_bytes(data[1:9], "little"), int.from_bytes(data[9:17], "little")
    index, heads, sides = 8 * (has + 1), 4 * arcs, 2 if directed else 1
    if directed > 1 or has > n or len(data) != 17 + sides * (index + heads):
        raise ValueError(f"{sg}: not the serialized graph this adapter knows")
    if has == n:
        return
    with open(sg + ".part", "wb") as f:
        f.write(data[:9] + n.to_bytes(8, "little"))
        for side in range(sides):
            at = 17 + side * (index + heads)
            f.write(data[at:at + index] + data[at + index - 8:at + index] * (n - has) + data[at + index:at + index + heads])
    os.replace(sg + ".part", sg)


def prepare(path):
    import numpy as np
    build()
    n, directed, edges = common.read_edges(path)
    el = path + ".el"
    with open(el, "w") as f:
        for i in range(0, len(edges), 1 << 20):
            np.savetxt(f, edges[i:i + (1 << 20)], fmt="%d")
    del edges
    outs = [(path + ".sg", [] if directed else ["-s"])]
    if directed:
        outs.append((path + ".sym.sg", ["-s"]))
    for out, flags in outs:
        subprocess.run([os.path.join(DIR, "converter"), "-f", el, *flags, "-b", out], check=True, stdout=subprocess.DEVNULL)
        all_nodes(out, n)
    os.remove(el)


OUTSIDE = "the suite reads its serialized graph in every call; its own timer covers the kernel only"


RESOLUTION = 1e-5  # the suite prints each trial time with five decimals


# measure -> (digest key, what the analysis (-a) prints); the counts do not depend on the run.
# Seen in runs of the pinned commit on kron10 and dkron8 (24 December 2026). A pattern that does not match
# gives no digest, so the cell is flagged `work-unproven` and the smoke test fails: it cannot give a
# wrong proof.
#
# The triangle kernel returns one total, a work class of its own (measures.yaml): it is never compared
# with tools that return the triangles at every node.
#
# No entry: PageRank, the only subject of its work class, with nothing to be compared with; and
# betweenness, which cannot be put on the shared work (measures.yaml `no_proof`). `bc` runs a stated
# number of iterations, each from a source: the suite's own draw, or with -r the same one every time, so
# never the 16 shared sources in one run. It keeps no scores, and divides them by the largest one
# before it prints a few, so the sum over the nodes, which is known exactly (bench/reference.py),
# cannot be recovered from its output, and its scores are in single precision.
PROOF = {"bfs": ("reached", r"BFS Tree has (\d+) nodes"), "components": ("components", r"There are (\d+) components"),
         "triangles": ("triangles", r"^\s*(\d+) triangles")}
PROOF_S = 300  # the verifier is a plain serial search: past this many seconds there is no proof


def command(graph, measure, reps):
    """The kernel's command line, the same for a timed call and for its proof."""
    n, directed = common.read_header(graph)
    src = common.pick_sources(None, n, os.path.basename(graph), graph_path=graph)  # needs PATH.sources
    k = KERNELS[measure]
    sg = graph + (".sym.sg" if (k in ("cc", "tc") and directed) else ".sg")
    cmd = [os.path.join(DIR, k), "-f", sg, "-n", str(reps)]
    if k == "bfs":
        cmd += ["-r", str(src[0])]
    elif k == "bc":
        cmd += ["-i", str(len(src))]
    return cmd


def digest_from(measure, text):
    """The digest a proof run's output gives: {} unless the verifier passed and the count is there."""
    if measure not in PROOF or re.findall(r"^Verification:\s+(\S+)", text, re.M) != ["PASS"]:
        return {}
    key, pattern = PROOF[measure]
    found = re.findall(pattern, text, re.M)
    return {key: int(found[0])} if len(found) == 1 else {}


def answer_digest(measure, verified, seen):
    """The digest of a request: the count of its own answer, where the verifier has passed on this graph."""
    return {PROOF[measure][0]: seen[0]} if verified and len(seen) == 1 else {}


def proof(graph, measure, threads):
    """The digest of one untimed run of the kernel with the suite's analysis and verifier on."""
    if measure not in PROOF:
        return {}
    try:
        p = subprocess.run(command(graph, measure, 1) + ["-a", "-v"], capture_output=True, text=True, timeout=PROOF_S,
                           env=dict(os.environ, OMP_NUM_THREADS=str(threads)))
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return digest_from(measure, p.stdout) if p.returncode == 0 else {}


def counts(measure, text):
    """What the suite's analysis (-a) counted: it runs after the last trial. [] for a kernel without a PROOF."""
    return [int(x) for x in re.findall(PROOF[measure][1], text, re.M)] if measure in PROOF else []


def kernel(graph, measure, threads, reps):
    """(trial seconds, the counts of its answer, error note) of one run of the suite's kernel binary.
    The analysis runs after the suite has stopped its clock."""
    cmd = command(graph, measure, reps) + (["-a"] if measure in PROOF else [])
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, env=dict(os.environ, OMP_NUM_THREADS=str(threads)))
    except OSError as e:
        return [], [], str(e)[:200]
    times = [float(x) for x in re.findall(r"Trial Time:\s+([0-9.eE+-]+)", p.stdout)]
    return times, counts(measure, p.stdout), ((p.stderr or p.stdout)[-200:] if p.returncode or not times else "")


def session():
    """Protocol 1 (bench/PROTOCOL.md): the kernel binary runs once per call."""
    graph, threads, kept, proved = None, 1, None, {}
    for line in sys.stdin:
        if not line.strip():
            continue
        req = json.loads(line)
        op = req.get("op")
        resp = {"op": op, "ok": True}
        if op == "hello":
            resp |= {"name": "gapbs", "version": pin()[:12], "protocol": 1, "entries": sorted(KERNELS), "work": {}, "outside_clock": OUTSIDE,
                     "clock_resolution": RESOLUTION, "kernel": "child"}  # each kernel is a process of its own
        elif op == "load":
            graph = req["path"]
            proved.clear()
            threads = int(req.get("threads") or 0) or len(os.sched_getaffinity(0))
            try:
                if not os.path.exists(graph + ".sg"):
                    prepare(graph)
                n, directed, edges = common.read_edges(graph)
                resp |= {"threads": threads, "seconds": []} | common.degree_proof(edges, n, directed)
            except Exception as e:
                resp |= {"ok": False, "status": "error", "note": f"{type(e).__name__}: {str(e)[:200]}"}
        elif op == "call":
            if req["entry"] not in KERNELS:
                resp |= {"status": "unsupported", "seconds": []}
            else:
                reps = max(int(req.get("repeats") or 1), 1)
                times, seen, err = kernel(graph, req["entry"], threads, reps)
                resp |= {"status": "error" if err else "ok", "seconds": times, "threads": threads, "note": err}
                if req.get("keep"):
                    resp["handle"], kept = "0", (req["entry"], seen)
        elif op == "fetch":
            # the verifier, a serial search, runs once per graph, in a run of its own; the answer of every request
            # must then have the count that it passed
            measure, seen = kept
            if measure not in proved:
                proved[measure] = proof(graph, measure, threads)
            resp["digest"] = answer_digest(measure, proved[measure], seen)
        elif op == "calib":
            resp["seconds"] = [0.0]
        elif op == "quit":
            print(json.dumps(resp), flush=True)
            return
        print(json.dumps(resp), flush=True)


def main():
    args = common.parser().parse_args()
    if args.session:
        return session()
    if args.list:
        print(json.dumps(sorted(KERNELS)))
        return
    if args.prepare:
        return prepare(args.graph)
    row = {"tool": "gapbs", "tool_version": pin()[:12], "measure": args.measure, "graph": os.path.basename(args.graph),
           "threads": args.threads, "seconds": [], "peak_megabytes": None, "status": "ok", "digest": {}, "note": ""}
    if args.measure not in KERNELS:
        row["status"] = "unsupported"
        return print(json.dumps(row))
    threads = args.threads or len(os.sched_getaffinity(0))
    row["threads"] = threads
    row["note"] = "kernel time as printed by the suite; its default parameters (its default PageRank parameters)"
    row["seconds"], seen, err = kernel(args.graph, args.measure, threads, args.reps)
    if err:
        row["status"], row["note"] = "error", err
    else:
        row["digest"] = answer_digest(args.measure, proof(args.graph, args.measure, threads), seen)
    print(json.dumps(row))


if __name__ == "__main__":
    main()
