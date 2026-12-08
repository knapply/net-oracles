"""Client side of the session protocol (bench/PROTOCOL.md).

The runner, not the adapter, takes the wall time of every request (`outer`), the CPU time of the
adapter's whole process group over the request (`cpu`, from /proc) and its peak resident memory;
it applies the time limit and kills the process group.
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
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "RAYON_NUM_THREADS", "NUMBA_NUM_THREADS")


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


def proc_status_mb(pid, key):
    try:
        with open(f"/proc/{pid}/status") as f:
            for ln in f:
                if ln.startswith(key):
                    return float(ln.split()[1]) / 1024
    except OSError:
        pass
    return None


class Session:
    """One adapter process speaking protocol 1. `request` returns (answer or None, outer s, cpu s)."""

    def __init__(self, cmd, env=None, cwd=None):
        self.cmd = cmd
        self.err = tempfile.TemporaryFile()
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.err,
                                  start_new_session=True, env=env, cwd=cwd)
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

    def _readline(self, deadline):
        while b"\n" not in self.buf:
            left = deadline - time.perf_counter()
            if left <= 0:
                return None
            if not self.sel.select(left):
                continue
            chunk = os.read(self.p.stdout.fileno(), 1 << 16)
            if not chunk:
                return b""
            self.buf += chunk
        line, self.buf = self.buf.split(b"\n", 1)
        return line

    def request(self, msg, timeout):
        if self.dead:
            return None, 0.0, 0.0
        data = (json.dumps(msg) + "\n").encode()
        c0 = group_cpu(self.p.pid)
        t0 = time.perf_counter()
        try:
            self.p.stdin.write(data)
            self.p.stdin.flush()
        except (BrokenPipeError, OSError):
            self.dead = "exited: " + self.stderr_tail(200)
            return None, 0.0, 0.0
        deadline = t0 + timeout
        while True:
            line = self._readline(deadline)
            outer = time.perf_counter() - t0
            if line is None:
                self.kill("timeout")
                return None, outer, 0.0
            if line == b"":
                self.dead = "exited: " + self.stderr_tail(200)
                return None, outer, 0.0
            if line.strip().startswith(b"{"):
                break  # anything else on the channel is ignored (the protocol is JSON lines only)
        cpu = group_cpu(self.p.pid) - c0
        try:
            return json.loads(line), outer, cpu
        except ValueError:
            return {"ok": False, "status": "error", "note": "unreadable answer"}, outer, cpu

    def peak_mb(self):
        return proc_status_mb(self.p.pid, "VmHWM:")

    def kill(self, why="killed"):
        if self.p.poll() is None:
            try:
                os.killpg(self.p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.p.wait()
        self.dead = self.dead or why

    def close(self, timeout=10):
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
