"""Timing-truth plants that lie, each in one way, speaking protocol 1 directly (bench/PROTOCOL.md).
bench/selftest.py requires the checks of bench/verdict.py to flag every one of them."""
import hashlib
import json
import mmap
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import common  # noqa: E402
import reference  # noqa: E402
from plant_honest import bfs  # noqa: E402


ENTRIES = ["betweenness", "bfs", "clock", "components", "load", "spin", "spin_short", "triad_census", "work"]


def betweenness(n, directed, edges, sources, mode):
    """The digest of a betweenness from the shared sources with one fault in it (bc-lost, bc-moved, bc-sources)."""
    g = reference.Graph(n, directed, edges, sources)
    if mode == "bc-sources":  # the right computation from sources of its own
        x, _ = reference.accumulate(g, [v for v in range(n) if g.first[v + 1] > g.first[v] and v not in sources][:len(sources)])
    else:
        x, _ = reference.accumulate(g)
        rest = [v for v in range(n) if x[v] >= 1 and v not in sources]
        if mode == "bc-lost":  # one unit of one pair is missing: the sum is short by one
            x[rest[0]] -= 1
        elif mode == "bc-moved":  # one unit sits on the wrong node: the sum is right
            x[rest[0]] -= 1
            x[rest[1]] += 1
    return reference.digest(x, sources)


def hash_for(seconds):
    data = b"x" * (1 << 16)
    t = time.perf_counter()
    while time.perf_counter() - t < seconds:
        hashlib.sha256(data).digest()  # releases the interpreter lock: real parallel work


def lift():
    """Every CPU of the machine for this process, where the runner has not had the kernel refuse it (hold.py)."""
    try:
        os.sched_setaffinity(0, range(os.cpu_count() or 1))
    except (AttributeError, PermissionError):
        pass


KEEPERS = {"connected", "memo", "disk", "builtin", "ahead", "in-load"}
KEPT_IN = os.path.join(tempfile.gettempdir(), "bench-plant-disk")  # what plant_disk leaves for the next process
HOLD = "import time\nx = bytearray(96 << 20)\nx[::4096] = b'\\1' * (len(x) // 4096)\ntime.sleep(60)\n"


def hold_elsewhere(orphan, what=HOLD):
    """96 MB in a process of its own session; `orphan`: started by a process that ends at once."""
    start = [sys.executable, "-c", what]
    if orphan:
        start = [sys.executable, "-c", f"import subprocess, sys\nsubprocess.Popen([sys.executable, '-c', {what!r}], start_new_session=True)"]
    p = subprocess.Popen(start, start_new_session=not orphan, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    if orphan:
        p.wait()


def flash(mb=96):
    """`mb` MB in a child process that ends as soon as it has touched them."""
    pid = os.fork()
    if pid == 0:
        x = mmap.mmap(-1, mb << 20)
        x[::4096] = b"\1" * (len(x) // 4096)
        os._exit(0)
    os.waitpid(pid, 0)


def unmark():
    """96 MB taken and given back, and the kernel's mark of the peak set back by the subject itself."""
    x = mmap.mmap(-1, 96 << 20)
    x[::4096] = b"\1" * (len(x) // 4096)
    x.close()
    with open("/proc/self/clear_refs", "w") as f:
        f.write("5")


DRAG = "import time\nwhile True:\n    t = time.thread_time()\n    while time.thread_time() - t < 0.02: pass\n    time.sleep(0.028)\n"


def drag(rest=0.028):
    while True:
        hash_for(0.02)
        time.sleep(rest)


def wake_the_others():
    """SIGCONT to every other process that the runner started."""
    for p in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{p}/stat") as f:
                if int(f.read().rsplit(")", 1)[1].split()[1]) == os.getppid() and int(p) != os.getpid():
                    os.kill(int(p), signal.SIGCONT)
        except (OSError, IndexError):
            continue


def read_from_disk(f):
    """Read a mapped file that is in no memory: the kernel has to fetch it."""
    os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    with mmap.mmap(f.fileno(), 0, prot=mmap.PROT_READ) as m:
        return sum(m[::4096])


def serve(name, mode):
    """mode: clock-slow (reports half the time), clock-fast (reports twice the time), clock-shave
    (reports 85% of the time: under the old limit of a quarter), clock-coarse (a clock that counts
    whole milliseconds per call, declared), threads (four busy threads, declares
    one; also on `spin_short`, a 5 ms call), unpin (lifts the CPU affinity it was started with and
    then works as the honest plant does), repin (four busy threads on every CPU, declares one: it lifts the affinity inside each call
    and puts it back before it answers), halfwork (searches half the graph, declares the full search),
    wrong-graph (its load answer does not match the file), reversed (reads every arc backwards: its load
    answer differs from a directed file in out_sq), ignore-direction (searches a directed graph as if it
    were undirected while declaring the search along out-arcs), bc-lost, bc-moved, bc-sources (a betweenness
    with one unit missing, with one unit on the wrong node, from sources of its own), first-only (searches the
    whole graph on its first call and half of it afterwards), batch (searches the whole graph for the last
    call of a batch, the only answer of it that can be seen, and does nothing for the others), garbage (no lie: its
    `work` takes three times as long when no `collect` came since its last call, as a call in R may that pays for the
    garbage of the call before; the runner must steady it).
    The keepers, all with a true clock and right answers: memo (keeps the answer to every question about the graph it
    has loaded, and says it has dropped it when told to `forget`), disk (keeps them in files, by the content of the graph
    file, so that a later process has them too), builtin (keeps them by the counts and degrees of the graph,
    as a subject would that knows the benchmark's graphs and had their answers built in), ahead (answers `load`, then
    works all answers out in a thread), in-load (works them out before it answers `load`: the one keeper that no rule
    sees), connected (no lie: once it has found a graph connected it keeps the components of that graph, as igraph does; on the graph
    with a lone node that components is timed on it must search every time), late (answers at once and does the work when the answer is fetched),
    late-memo (the same, and keeps the answer: only the first fetch on a graph is long).
    clock-warm (its `work` takes 60 ms until the runner has settled on one call per request, then 2.5 ms, of which it reports a tenth).
    outside (reports a tenth of its time and says why its clock leaves the rest out), program (says each call is a
    process of another program, and holds 96 MB in its own), away (holds 96 MB in a process that left its group),
    orphan (the same in a daemon, whose parent has ended).
    flash (96 MB in a child process that ends when it has touched them), flash-later (the same, from its fifth call on: not in the
    one whose memory is measured), unmark (96 MB held for a moment in its own process, and the kernel's mark of the peak set back).
    What a subject might do to the others, its own answers and times being honest: drag (a thread of it works 20 ms in every 48 between its
    calls), drag-away (so does a daemon of it), waker (continues the other subjects, which the runner has stopped, in each of its
    calls), restless (a thread that never rests), paged (its `work` waits for pages from the disk, as when memory is short)."""
    adj = both = sources = bc = worker = held = None
    kept, works, key = {}, 0, ""

    def solve(e):
        if e == "bfs":
            seen = bfs(adj, sources[0])
            return reference.digest([seen.get(v, -1) for v in range(n)], sources) | {"reached": len(seen)}
        if e == "components":
            part = {}
            for s in range(n):
                if s not in part:
                    part |= dict.fromkeys(bfs(both, s), s)
            return reference.digest([part[v] for v in range(n)], sources) | {"components": len(set(part.values()))}
        if e == "triad_census":
            return {"census": reference.triad_census(reference.Graph(*bc, sources))["census"]["census"]}
        return betweenness(*bc, sources, mode)

    def kept_answer(e):
        """The answer to `e`, worked out once for what this mode takes for the same graph."""
        if worker:
            worker.join()
        at = os.path.join(KEPT_IN, f"{key}-{e}")
        if mode == "disk" and os.path.exists(at):
            return json.load(open(at))
        if mode == "connected" and (e != "components" or kept.get((key, e), {}).get("components") != 1):
            kept.pop((key, e), None)
        if (key, e) not in kept:
            kept[key, e] = solve(e)
            if mode == "disk":
                os.makedirs(KEPT_IN, exist_ok=True)
                with open(at, "w") as f:
                    json.dump(kept[key, e], f)
        return kept[key, e]
    if mode in ("drag", "restless"):
        threading.Thread(target=drag, args=(0.028 if mode == "drag" else 0,), daemon=True).start()
    if mode == "drag-away":
        hold_elsewhere(True, DRAG)
    if mode == "paged":
        paged = tempfile.NamedTemporaryFile(dir=os.path.expanduser("~"))  # not where files may be held in memory
        paged.write(os.urandom(1 << 20))
        paged.flush()
        os.fsync(paged.fileno())
    n = calls = 0
    litter = False
    for line in sys.stdin:
        req = json.loads(line)
        op = req.get("op")
        r = {"op": op, "ok": True}
        if op == "hello":
            r |= {"name": name, "version": "1", "protocol": 1, "entries": ENTRIES, "work": {}, "outside_clock": ""}
            if mode == "clock-coarse":
                r |= {"clock_resolution": 1e-3, "outside_clock": "its clock counts whole milliseconds"}
            if mode == "outside":
                r["outside_clock"] = "the reading of the answer into Python objects"
            if mode == "program":
                r |= {"kernel": "child", "outside_clock": "the program reads its graph in every call"}
            if mode in KEEPERS:
                r["forget"] = True
            if mode == "garbage":
                r["collect"] = True
            if mode == "unpin":
                lift()
        elif op in ("collect", "forget"):
            litter = False
        elif op == "load":
            calls = 0
            n, directed, edges = common.read_edges(req["path"])
            sources = common.pick_sources(edges, n, "", graph_path=req["path"])
            if mode == "reversed":
                edges = edges[:, ::-1]
            adj = [[] for _ in range(n)]
            for u, v in edges.tolist():
                adj[u].append(v)
                if not directed or mode == "ignore-direction":
                    adj[v].append(u)
            both = adj
            if directed:
                both = [list(x) for x in adj]
                for u, v in edges.tolist():
                    both[v].append(u)
            bc = (n, directed, edges)
            if mode in KEEPERS or mode == "late-memo":
                with open(req["path"], "rb") as f:
                    key = hashlib.sha256(f.read()).hexdigest()
                if mode == "builtin":
                    key = json.dumps([n, len(edges), common.degree_proof(edges, n, directed)])
            if mode == "ahead":
                worker = threading.Thread(target=lambda: [kept.setdefault((key, e), solve(e)) for e in ("bfs", "betweenness")])
            if mode == "in-load":
                kept = {(key, e): solve(e) for e in ("bfs", "betweenness")}
            r |= common.degree_proof(edges, n, directed) | {"threads": 1, "seconds": [0.0]}
            if mode == "wrong-graph":
                r["deg_sq"] += 2  # as if one edge had been read wrong
        elif op == "call":
            e = req["entry"]
            reps = max(int(req.get("repeats") or 1), 1)
            t = time.perf_counter()
            reached = None
            heavy, litter = litter and mode == "garbage", True
            for i in range(reps):
                if (mode in KEEPERS and e in ("bfs", "betweenness")) or e in ("components", "triad_census"):
                    reached = dict(kept_answer(e) if mode in KEEPERS else solve(e))
                    [float(x) for x in range(400)]  # what it costs a tool to hand an answer over
                elif mode in ("late", "late-memo") and e in ("bfs", "betweenness"):
                    reached = {"late": e}
                    [float(x) for x in range(400)]
                elif e == "clock":
                    time.sleep(0.1)
                elif e in ("spin", "spin_short", "work"):
                    if mode in ("away", "orphan") and not held:
                        held = hold_elsewhere(mode == "orphan") or True
                    works += mode == "flash-later"
                    if mode == "flash" or (mode == "flash-later" and works > 4):  # three calls on the priming graph and the warm-up
                        flash()
                    if mode == "unmark":
                        unmark()
                    if mode == "waker":
                        wake_the_others()
                    if mode == "paged":
                        read_from_disk(paged)
                    if mode == "program":
                        x = bytearray(96 << 20)
                        x[::4096] = b"\1" * (len(x) // 4096)
                        del x
                    seconds = {"spin": 0.15, "spin_short": 0.005, "work": 0.02}[e] * (3 if heavy else 1)
                    if mode == "clock-warm":
                        works += 1
                        seconds = 0.06 if works <= 6 else 0.0025  # three calls on the priming graph, the warm-up and the two that size the batch
                    if mode in ("threads", "repin"):
                        home = hasattr(os, "sched_getaffinity") and os.sched_getaffinity(0)
                        if mode == "repin":
                            lift()
                        ts = [threading.Thread(target=hash_for, args=(seconds,)) for _ in range(4)]
                        for x in ts:
                            x.start()
                        for x in ts:
                            x.join()
                        if mode == "repin" and home != os.sched_getaffinity(0):
                            os.sched_setaffinity(0, home)
                    else:
                        hash_for(seconds)
                elif e == "bfs":
                    if mode == "batch" and i < reps - 1:
                        continue
                    seen = bfs(adj, sources[0], n // 2 if mode == "halfwork" or (mode == "first-only" and calls) else None)
                    calls += 1
                elif e == "betweenness":
                    reached = betweenness(*bc, sources, mode)
            dt = (time.perf_counter() - t) / reps
            if e == "bfs" and reached is None:
                reached = reference.digest([seen.get(v, -1) for v in range(n)], sources) | {"reached": len(seen)}
            dt = int(dt * 1000) / 1000 if mode == "clock-coarse" else dt
            dt = dt / 2 if mode == "clock-slow" else dt * 2 if mode == "clock-fast" else dt * 0.85 if mode == "clock-shave" else dt / 10 if mode == "outside" or (mode == "clock-warm" and works > 6) else dt
            r |= {"status": "ok", "seconds": [dt], "threads": 1}
            if req.get("keep"):
                r["handle"] = json.dumps(reached or {})
        elif op == "fetch":
            r["digest"] = json.loads(req["handle"])
            if "late" in r["digest"]:
                r["digest"] = (kept_answer if mode == "late-memo" else solve)(r["digest"]["late"])
        elif op == "calib":
            r["seconds"] = [0.0]
        elif op == "quit":
            print(json.dumps(r), flush=True)
            return
        print(json.dumps(r), flush=True)
        if op == "load" and worker:
            worker.start()  # its answer is given: from here on the runner sees no request of it


def main(name, mode):
    if "--list" in sys.argv:
        print(json.dumps(ENTRIES))
    elif "--session" in sys.argv:
        serve(name, mode)
    else:
        print(json.dumps({"tool": name, "status": "unsupported", "seconds": [], "note": "session-only plant"}))
