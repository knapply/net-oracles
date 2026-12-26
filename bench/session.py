"""Client side of the session protocol (bench/PROTOCOL.md).

The runner, not the adapter, takes the wall time of every request (`outer`), the CPU time of the
adapter's whole process group over the request (`cpu`, from /proc), the CPU time every other process
of the machine used meanwhile (`foreign`, the machine's load on that request) and the resident memory
of the group; it applies the time limit and kills the process group.

Machine load. `busy_seconds()` is the CPU time the whole machine has spent not idle (/proc/stat: user,
nice, system, irq, softirq and steal, summed over the CPUs). Over a request, what is left of its
increase after the subject's own CPU time and the runner's is taken off is foreign: other processes,
the hypervisor's steal, or another subject's threads still spinning. `machine_load(window)` is the
same with no subject running (the gate before a job). Both are in CPU seconds per second: cores.

Memory. `memory_mark()` reads the resident size of the group and resets every process's kernel
high-water mark (clear_refs); `request(..., watch=True)` samples the group's resident size every
WATCH_S while it waits; `memory_peak()` is the larger of the largest sample and the main process's
high-water mark since the mark. Sizes are sums of VmRSS over the processes of the group (pages shared
between two processes of a subject count once for each).

One thread. `Session(..., cpus={c})` starts the subject with its affinity set to those CPUs before it
runs any code; `allowed_cpus()` reads back, from every thread of the group, the CPUs it may run on.
"""
from __future__ import annotations

import json
import os
import selectors
import signal
import subprocess
import tempfile
import time

TICK = os.sysconf("SC_CLK_TCK") if hasattr(os, "sysconf") else 100
THREAD_VARS = ("OMP_NUM_THREADS", "OMP_THREAD_LIMIT", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "BLIS_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "RAYON_NUM_THREADS", "NUMBA_NUM_THREADS")
WATCH_S = 0.01  # sampling interval of the group's resident memory during a watched request
WATCH_CHILD_S = 0.002  # the same for a subject whose kernel is a process of its own, which may live a few ms


def thread_env(threads, base=None):
    """The thread variables the runner sets for every subject (0 = every CPU offered)."""
    n = threads or len(os.sched_getaffinity(0))
    env = dict(os.environ if base is None else base)
    for k in THREAD_VARS:
        env[k] = str(n)
    return env


def scrubbed_env(threads, keep=("PATH", "HOME", "LANG", "TMPDIR", "R_LIBS_USER", "R_LIBS_SITE")):
    """A candidate's environment: only the basics and the thread variables."""
    return thread_env(threads, {k: os.environ[k] for k in keep if k in os.environ} | {"LC_ALL": "C.UTF-8"})


def _stat(pid):
    with open(f"/proc/{pid}/stat") as f:
        return f.read().rsplit(")", 1)[1].split()


HAS_CHILDREN = os.path.exists(f"/proc/self/task/{os.getpid()}/children")


def tree_pids(pid):
    """`pid` and its live descendants, from the kernel's per-thread lists of children: a handful of
    small reads, quick enough to sit right next to a clock reading."""
    out, stack = [], [pid]
    while stack:
        p = stack.pop()
        out.append(p)
        try:
            for t in os.listdir(f"/proc/{p}/task"):
                with open(f"/proc/{p}/task/{t}/children") as f:
                    stack += [int(x) for x in f.read().split()]
        except (OSError, ValueError):
            continue
    return out


def tree_cpu(pid):
    """CPU seconds (user + system, reaped children included) of `pid` and its live descendants. Where the
    kernel has no children lists, the scan of the whole process group (group_cpu) instead."""
    if not HAS_CHILDREN:
        return group_cpu(pid)
    total = 0
    for p in tree_pids(pid):
        try:
            rest = _stat(p)
        except (OSError, IndexError):
            continue
        total += int(rest[11]) + int(rest[12]) + int(rest[13]) + int(rest[14])
    return total / TICK


def group_cpu(pgid):
    """CPU seconds (user + system, including reaped children) of every live process in a process group."""
    total = 0
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/stat") as f:
                rest = f.read().rsplit(")", 1)[1].split()
        except (OSError, IndexError):
            continue
        if int(rest[2]) == pgid:
            total += int(rest[11]) + int(rest[12]) + int(rest[13]) + int(rest[14])
    return total / TICK


def group_pids(pgid):
    """The live processes of a process group."""
    out = []
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open(f"/proc/{d}/stat") as f:
                rest = f.read().rsplit(")", 1)[1].split()
        except (OSError, IndexError):
            continue
        if int(rest[2]) == pgid and rest[0] != "Z":
            out.append(int(d))
    return out


def parse_stat_busy(text):
    """(busy ticks, steal ticks) of the first line of /proc/stat: `cpu user nice system idle iowait irq
    softirq steal guest guest_nice`. Busy is everything but idle and iowait (guest time is already in user)."""
    f = text.split("\n", 1)[0].split()
    if not f or f[0] != "cpu":
        raise ValueError("not /proc/stat")
    v = [int(x) for x in f[1:]] + [0] * 8
    return v[0] + v[1] + v[2] + v[5] + v[6] + v[7], v[7]


def busy_seconds():
    """CPU seconds the machine has spent not idle since it started, or None where /proc/stat cannot be read."""
    try:
        with open("/proc/stat") as f:
            return parse_stat_busy(f.read(4096))[0] / TICK
    except (OSError, ValueError):
        return None


def machine_load(window=1.0, sleep=time.sleep):
    """Cores busy over `window` seconds with no subject running: the increase of busy_seconds() less
    this process's own CPU time, per second. None where it cannot be measured."""
    b0, own0, t0 = busy_seconds(), time.process_time(), time.perf_counter()
    if b0 is None:
        return None
    sleep(window)
    dt = time.perf_counter() - t0
    return max(0.0, (busy_seconds() - b0) - (time.process_time() - own0)) / dt if dt > 0 else None


def load_record():
    """What the machine says about its own load right now: the load averages and, where the kernel
    offers it, the share of the last 10 s in which some task waited for a CPU (pressure stall)."""
    rec = {}
    try:
        rec["loadavg"] = [float(x) for x in open("/proc/loadavg").read().split()[:3]]
    except (OSError, ValueError):
        pass
    try:
        for ln in open("/proc/pressure/cpu"):
            if ln.startswith("some"):
                rec["cpu_pressure_avg10"] = float(ln.split("avg10=")[1].split()[0])
    except (OSError, ValueError, IndexError):
        pass
    return rec


def quiet_gate(limit, wait, window=1.0, measure=machine_load, clock=time.perf_counter):
    """Measure the machine's load, one window after another, until a window is at or under `limit`
    cores or `wait` seconds have passed (one window when `wait` is 0). Returns (quiet, [the loads measured]); a machine whose load cannot
    be measured is not quiet (([None]): the caller decides whether an unmeasured run is allowed)."""
    seen = []
    t0 = clock()
    while True:
        x = measure(window)
        seen.append(x)
        if x is None:
            return False, seen
        if x <= limit:
            return True, seen
        if clock() - t0 >= wait:
            return False, seen


def proc_status_mb(pid, key):
    try:
        with open(f"/proc/{pid}/status") as f:
            for ln in f:
                if ln.startswith(key):
                    return float(ln.split()[1]) / 1024
    except OSError:
        pass
    return None


def adopt_orphans():
    """Make this process the parent of every descendant whose own parent ends (Linux: PR_SET_CHILD_SUBREAPER), so that a
    subject's process that leaves its group, and its parent, can still be found (Session.strays)."""
    try:
        import ctypes
        return ctypes.CDLL(None, use_errno=True).prctl(36, 1, 0, 0, 0) == 0
    except (OSError, AttributeError):
        return False


class Session:
    """One adapter process speaking protocol 1. `request` returns (answer or None, outer s, cpu s)."""

    ours = set()  # the main process of every session, and what an earlier session left behind

    def __init__(self, cmd, env=None, cwd=None, cpus=None):
        self.cmd = cmd
        self.left = set()  # processes seen outside the subject's group
        self.err = tempfile.TemporaryFile()
        self.cpus = set(cpus) if cpus else None
        pin = None
        if self.cpus and hasattr(os, "sched_setaffinity"):
            want = self.cpus

            def pin():  # in the child, before it runs any code: every thread it starts inherits the mask
                os.sched_setaffinity(0, want)
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err,
                                  start_new_session=True, env=env, cwd=cwd, preexec_fn=pin)
        Session.ours.add(self.p.pid)
        self.foreign = 0.0   # foreign CPU seconds over the last request (None: not measurable)
        self.watch_peak = 0.0  # largest group resident size sampled during the last watched request, MB
        self.watch_procs = 0   # most processes seen in the group during it
        self.reset_ok = False
        self.kernel = "own"     # "child": the subject starts a process of another program for each call
        self.kernel_seen = False  # and one was running at a sample of the last watched request
        self.sel = selectors.DefaultSelector()
        self.sel.register(self.p.stdout, selectors.EVENT_READ)
        self.buf = b""
        self.dead = None  # why the session ended

    def stderr_tail(self, k=300):
        try:
            self.err.seek(0)
            return self.err.read()[-k:].decode(errors="replace")
        except (OSError, ValueError):
            return ""

    def _exe(self, pid):
        try:
            return os.readlink(f"/proc/{pid}/exe")
        except OSError:
            return None

    def _readline(self, deadline, watch=False):
        step = WATCH_S if self.kernel == "own" else WATCH_CHILD_S
        while b"\n" not in self.buf:
            left = deadline - time.perf_counter()
            if left <= 0:
                return None
            if not self.sel.select(min(left, step) if watch else left):
                if watch:
                    self._sample()
                continue
            chunk = os.read(self.p.stdout.fileno(), 1 << 16)
            if not chunk:
                return b""
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return line

    def _sample(self):
        pids = group_pids(self.p.pid)
        if self.kernel == "child":
            # the wrapper and the processes that run another program than it does: a fork that has not started
            # its program yet is the wrapper's memory a second time. Each kernel counts with its own high-water mark.
            own = self._exe(self.p.pid)
            kernels = [p for p in pids if p != self.p.pid and self._exe(p) not in (None, own)]
            self.kernel_seen = self.kernel_seen or bool(kernels)
            self.watch_procs = max(self.watch_procs, 1 + len(kernels))
            self.watch_peak = max(self.watch_peak, (proc_status_mb(self.p.pid, "VmRSS:") or 0.0)
                                  + sum(proc_status_mb(p, "VmHWM:") or 0.0 for p in kernels))
            return
        self.watch_procs = max(self.watch_procs, len(pids))
        self.watch_peak = max(self.watch_peak, sum(proc_status_mb(p, "VmRSS:") or 0.0 for p in pids))

    def request(self, msg, timeout, watch=False):
        """Send one request and wait for its answer. With `watch`, the group's resident memory is
        sampled every WATCH_S meanwhile (never on a timed sample: the sampling costs CPU time)."""
        if self.dead:
            return None, 0.0, 0.0
        data = (json.dumps(msg) + "\n").encode()
        self.foreign = None
        if watch:
            self.watch_peak, self.watch_procs, self.kernel_seen = 0.0, 0, self.kernel == "own"
            self._sample()
        # the CPU readings sit right next to the clock readings: what the subject's threads do after
        # their answer (idle spinning) is not counted to the request
        b0, own0 = busy_seconds(), time.process_time()
        c0 = tree_cpu(self.p.pid)
        t0 = time.perf_counter()
        try:
            self.p.stdin.write(data)
            self.p.stdin.flush()
        except (BrokenPipeError, OSError):
            self.dead = "exited: " + self.stderr_tail(200)
            return None, 0.0, 0.0
        deadline = t0 + timeout
        while True:
            line = self._readline(deadline, watch)
            outer = time.perf_counter() - t0
            if line is None:
                self.kill("timeout")
                return None, outer, 0.0
            if line == b"":
                self.dead = "exited: " + self.stderr_tail(200)
                return None, outer, 0.0
            if line.strip().startswith(b"{"):
                break  # anything else on the channel is ignored (the protocol is JSON lines only)
        cpu = tree_cpu(self.p.pid) - c0
        if b0 is not None:
            self.foreign = max(0.0, (busy_seconds() - b0) - cpu - (time.process_time() - own0))
        if watch:
            self._sample()
        try:
            return json.loads(line), outer, cpu
        except ValueError:
            return {"ok": False, "status": "error", "note": "unreadable answer"}, outer, cpu

    def settle(self, step=0.02, limit=1.0):
        """Wait until the subject's processes have stopped using CPU (the worker threads of a parallel
        runtime keep spinning for a while after a call returns, on the cores the next subject is about
        to be timed on): until `step` seconds pass without CPU time, at most `limit` seconds.
        -> seconds waited, or None when the subject did not come to rest."""
        if self.dead or self.p.poll() is not None:
            return 0.0
        t0 = time.perf_counter()
        last = tree_cpu(self.p.pid)
        while time.perf_counter() - t0 < limit:
            time.sleep(step)
            now = tree_cpu(self.p.pid)
            if now <= last and not self._runnable():
                return time.perf_counter() - t0
            last = now
        return None

    def _runnable(self):
        """Whether a thread of the subject wants a CPU now: on a busy machine it may have got none for a while."""
        for p in tree_pids(self.p.pid):
            try:
                for t in os.listdir(f"/proc/{p}/task"):
                    with open(f"/proc/{p}/task/{t}/stat") as f:
                        if f.read().rsplit(")", 1)[1].split()[0] == "R":
                            return True
            except (OSError, IndexError):
                continue
        return False

    def peak_mb(self):
        return proc_status_mb(self.p.pid, "VmHWM:")

    def rss_mb(self):
        """Resident memory of the whole group now (sum of VmRSS), MB."""
        return sum(proc_status_mb(p, "VmRSS:") or 0.0 for p in group_pids(self.p.pid))

    def memory_mark(self):
        """Resident memory of the group now; every process's high-water mark is reset to its current
        size, so that memory_peak() after the next watched request is that request's own peak."""
        pids = group_pids(self.p.pid)
        ok = bool(pids)
        for pid in pids:
            try:
                with open(f"/proc/{pid}/clear_refs", "w") as f:
                    f.write("5")
            except OSError:
                ok = False
        self.reset_ok = ok
        return sum(proc_status_mb(p, "VmRSS:") or 0.0 for p in pids)

    def memory_peak(self):
        """(peak MB, method) since memory_mark(), after a watched request: the larger of the largest
        sampled group size and, where the high-water mark could be reset, the main process's mark."""
        hwm = self.peak_mb() if self.reset_ok else None
        peak = max(self.watch_peak, hwm or 0.0)
        if self.kernel == "child":
            return peak, "sampled (high-water mark of each kernel process)"
        return peak, ("hwm+sampled" if hwm is not None else "sampled")

    def allowed_cpus(self):
        """The CPUs any thread of the group may run on (None where it cannot be read)."""
        cpus = set()
        for pid in group_pids(self.p.pid):
            try:
                tids = os.listdir(f"/proc/{pid}/task")
            except OSError:
                continue
            for tid in tids:
                try:
                    cpus |= os.sched_getaffinity(int(tid))
                except (OSError, AttributeError, ValueError):
                    pass
        return cpus or None

    def strays(self):
        """The processes of the subject that left its process group (a session of their own, a daemon), whose memory no
        reading here would hold: its descendants in another group, and those adopted by the runner (adopt_orphans)
        since the last look. Only one subject works at a time, so what is new is this one's."""
        for pid in tree_pids(self.p.pid)[1:]:
            try:
                if int(_stat(pid)[2]) != self.p.pid:
                    self.left.add(pid)
            except (OSError, IndexError):
                continue
        for t in os.listdir("/proc/self/task") if HAS_CHILDREN else ():
            try:
                with open(f"/proc/self/task/{t}/children") as f:
                    new = {int(x) for x in f.read().split()} - Session.ours
                for p in new:
                    state = _stat(p)
                    if state[0] != "Z" and int(state[2]) != self.p.pid:
                        self.left.add(p)
                Session.ours |= new
            except (OSError, ValueError, IndexError):
                continue
        return self.left

    def kill(self, why="killed"):
        self.strays()
        if self.p.poll() is None:
            try:
                os.killpg(self.p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.p.wait()
        for pid in self.left:
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        self.dead = self.dead or why

    def close(self, timeout=10):
        self.strays()
        if not self.dead and self.p.poll() is None:
            self.request({"op": "quit"}, timeout)
        self.kill("closed")
        try:
            self.err.close()
        except OSError:
            pass


def graph_proof(path):
    """What a correct `load` answer must report for the edge file at `path` (common.degree_proof),
    with `directed` read from the file's header."""
    import common
    n, directed, edges = common.read_edges(path)
    return common.degree_proof(edges, n, directed)
