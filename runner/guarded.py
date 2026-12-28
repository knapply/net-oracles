"""One check in a process of its own, with a limit on its time and memory, so that no answer can end or stall
the run that judges it. Where the system can fork (Linux, macOS), that process is a copy of the run, and the kernel ends it at
its limit of processor time. Its memory is limited by its address space on Linux; macOS enforces no such limit, so there the
run reads the resident memory of the check as it goes and ends it. Where it cannot (Windows), it is a
worker that this module starts, hands the check to and keeps for the next one, and ends when a limit is met: no check
ever runs in the run itself, which has no way to stop it, and where no process with limits can be had the check is FAILED. A limit met leaves that answer undecided. A fault of the check, or of the machine that
cannot start it, is FAILED: an error of this runner, never a word against the answer (runner/verify.py check_failed).
"""
import atexit
import os
import pickle
import queue
import select
import signal
import struct
import subprocess
import sys
import threading
import time
import warnings

from runner import portable

CPU_SECONDS = 180                # processor time of one check; its searches stop themselves long before
WALL_SECONDS = 1800              # the clock, for a machine that is loaded
EXTRA_BYTES = 4 << 30            # address space beyond what the run itself holds

START_SECONDS = 300              # the clock, for a worker to say that it is there
POLL_SECONDS = 0.05              # between two looks at what a worker uses
FORK = hasattr(os, "fork")
WATCH = not os.path.exists("/proc/self/statm")      # a forked check whose memory the kernel does not limit

OK, FAILED, STOPPED = "ok", "failed", "stopped"


def _held():
    """The address space this process holds, in bytes (0 where the system does not say)."""
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[0]) * os.sysconf("SC_PAGE_SIZE")
    except OSError:
        return 0


def _resident(pid):
    """The resident memory of a process, in bytes (0 where the system does not say)."""
    if portable.OS == "macos":
        return (portable._mac_taskinfo(pid) or (0, 0))[1] * 1024
    try:
        with open(f"/proc/{pid}/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE")
    except (OSError, IndexError, ValueError):
        return 0


def _limit(cpu, extra):
    import resource
    held = _held()
    used = resource.getrusage(resource.RUSAGE_SELF)
    for which, most in ((resource.RLIMIT_CPU, int(used.ru_utime + used.ru_stime) + cpu),
                        (resource.RLIMIT_AS, held + extra if held else resource.RLIM_INFINITY)):
        hard = resource.getrlimit(which)[1]
        if hard != resource.RLIM_INFINITY:
            most = hard if most == resource.RLIM_INFINITY else min(most, hard)
        resource.setrlimit(which, (most, hard))
    signal.signal(signal.SIGXCPU, signal.SIG_DFL)


def call(fn, *args, known=(), cpu=CPU_SECONDS, wall=WALL_SECONDS, extra=EXTRA_BYTES, first=()):
    """(OK, what fn(*args) returns), (the exception's class name, its text) for an exception of a class in
    `known`, (FAILED, what was raised) for any other or where no process can be started, or (STOPPED, which limit)
    when a limit was met. `first`: functions without arguments that the process of the check calls before it (the
    planted checks of the tests). Without fork, everything handed over must be something pickle can carry."""
    if not FORK:
        return _apart(fn, args, tuple(known), tuple(first), cpu, wall, extra)
    sys.stdout.flush()
    sys.stderr.flush()
    ends = ()
    try:
        ends = r, w = os.pipe()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)     # a fork beside idle threads: the child runs no other code
            pid = os.fork()
    except OSError as e:
        for x in ends:
            os.close(x)
        return FAILED, f"no process for the check: {e}"
    if not pid:
        status = 1
        try:
            os.close(r)
            _limit(cpu, extra)
            for f in first:
                f()
            data = pickle.dumps(_tried(fn, args, known))
            with os.fdopen(w, "wb") as f:
                f.write(data)
            status = 0
        finally:
            os._exit(status)
    os.close(w)
    data, end, held = [], time.monotonic() + wall, _resident(os.getpid()) if WATCH else 0
    try:
        while True:
            left = end - time.monotonic()
            if left <= 0 or not select.select([r], [], [], min(left, POLL_SECONDS) if WATCH else left)[0]:
                over = WATCH and _resident(pid) - held > extra
                if WATCH and not over and time.monotonic() < end:
                    continue
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
                return STOPPED, "more memory than a check is given" if over else f"more than {wall} s"
            part = os.read(r, 1 << 20)
            if not part:
                break
            data.append(part)
    finally:
        os.close(r)
    status = os.waitpid(pid, 0)[1]
    if os.WIFSIGNALED(status) and os.WTERMSIG(status) in (signal.SIGXCPU, signal.SIGKILL):
        return STOPPED, f"more than {cpu} s of processor time" if os.WTERMSIG(status) == signal.SIGXCPU else "killed"
    if status or not data:
        return FAILED, f"the check ended with status {status}"
    return pickle.loads(b"".join(data))


# ------------------------------------------------------------------ without fork

_worker, _turn = None, threading.Lock()


MARK = b"\x00check\x00\x01"       # before every message: anything else in the stream is no message


def _send(f, data):
    f.write(MARK + struct.pack("<Q", len(data)) + data)
    f.flush()


def _receive(f):
    head = f.read(len(MARK) + 8)
    if len(head) < len(MARK) + 8 or not head.startswith(MARK):
        raise EOFError
    size = struct.unpack("<Q", head[len(MARK):])[0]
    data = f.read(size)
    if len(data) < size:
        raise EOFError
    return data


class _Worker:
    """A process that runs one check after another: this side of it."""

    def __init__(self, first):
        code = f"import sys; sys.path[:0] = [p for p in {sys.path!r} if p not in sys.path]; from runner import guarded; guarded._serve()"
        self.first, self.job, self.answers = first, None, queue.Queue()
        self.p = subprocess.Popen([sys.executable, "-P", "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  start_new_session=os.name != "nt")
        try:
            self.job = portable.WinJob(self.p) if os.name == "nt" else None
        except OSError:
            self.end()
            raise
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        try:
            while True:
                self.answers.put(_receive(self.p.stdout))
        except (EOFError, OSError, ValueError):
            self.p.stdout.close()
            self.answers.put(None)

    def _write(self, data):
        try:
            _send(self.p.stdin, data)
        except (OSError, ValueError):       # it ended: the reader says so
            pass

    def uses(self):
        """(seconds of processor time, bytes of resident memory) of the worker."""
        from runner import run
        ticks, kb = self.job.stats() if self.job else run.group_stats(self.p.pid)
        return ticks / portable.CLK, kb * 1024

    def ask(self, data, cpu, wall, extra):
        """The worker's answer to `data`; None when it ended without one; (STOPPED, why) at a limit."""
        cpu0, held = self.uses()
        if self.job and not self.job.limit_memory(extra):
            return FAILED, "no limit can be set on the memory of a check"
        end = time.monotonic() + wall
        threading.Thread(target=self._write, args=(data,), daemon=True).start()     # a long one waits for the reader
        while True:
            try:
                return self.answers.get(timeout=POLL_SECONDS)
            except queue.Empty:
                used, holds = self.uses()
            if used - cpu0 > cpu:
                return STOPPED, f"more than {cpu} s of processor time"
            if holds - held > extra:
                return STOPPED, "more memory than a check is given"
            if time.monotonic() > end:
                return STOPPED, f"more than {wall} s"

    def end(self):
        if self.job:
            self.job.kill()
        elif self.p.poll() is None:
            os.killpg(self.p.pid, signal.SIGKILL)
        self.p.kill()
        self.p.wait()
        try:
            self.p.stdin.close()
        except OSError:                     # what was left to hand over
            pass
        if self.job:
            self.job.close()


def _end_worker():
    global _worker
    if _worker is not None:
        _worker.end()
    _worker = None


atexit.register(_end_worker)


def _apart(fn, args, known, first, cpu, wall, extra):
    """call() by way of the worker."""
    global _worker
    try:
        before, data = pickle.dumps(first), pickle.dumps((first, fn, args, known))
    except Exception as e:                   # noqa: BLE001 (whatever an object that cannot be carried raises)
        return FAILED, f"the check cannot be handed to a process of its own: {type(e).__name__}: {str(e)[:200]}"
    with _turn:
        keep = False
        try:
            if _worker is None or _worker.first != before or _worker.p.poll() is not None:
                _end_worker()
                _worker = _Worker(before)
                hello = _worker.ask(pickle.dumps(None), START_SECONDS, START_SECONDS, EXTRA_BYTES)
                if not isinstance(hello, bytes):
                    return FAILED, f"no process for the check: {hello[1] if hello else 'it ended at once'}"
                if _worker.job and not _worker.job.take(pickle.loads(hello)):
                    return FAILED, "no process for the check: the worker cannot be held to a limit"
            got = _worker.ask(data, cpu, wall, extra)
            if got is None:
                try:
                    return FAILED, f"the check ended with status {_worker.p.wait(timeout=5)}"
                except subprocess.TimeoutExpired:
                    return FAILED, "the process of the check sent something that is no answer"
            if isinstance(got, tuple):
                return got
            got = pickle.loads(got)
            keep = got[0] != STOPPED         # one that ran out of memory is not asked again
            return got
        except OSError as e:
            return FAILED, f"no process for the check: {e}"
        finally:
            if not keep:
                _end_worker()


def _serve():
    """The worker: checks from its standard input, answers to its standard output. Both are moved out of the way first: what a
    check or a program it starts prints goes to standard error, and what it reads is empty."""
    get, put = os.fdopen(os.dup(0), "rb"), os.fdopen(os.dup(1), "wb")
    empty = os.open(os.devnull, os.O_RDONLY)
    os.dup2(empty, 0)
    os.close(empty)
    os.dup2(2, 1)
    sys.stdin, sys.stdout = open(os.devnull), sys.stderr
    from runner import objects, standing     # noqa: F401 (read now, so that no check pays for it)
    done = False
    while True:
        try:
            data = _receive(get)
        except EOFError:
            return
        try:
            asked = pickle.loads(data)
            if asked is None:
                _send(put, pickle.dumps(os.getpid()))
                continue
            first, fn, args, known = asked
            if not done:
                for f in first:
                    f()
                done = True
            answer = pickle.dumps(_tried(fn, args, known))
        except Exception as e:               # noqa: BLE001 (an answer that pickle cannot carry: a fault, as where it is forked)
            answer = pickle.dumps((FAILED, f"{type(e).__name__}: {str(e)[:200]}"))
        _send(put, answer)


def _tried(fn, args, known):
    try:
        return OK, fn(*args)
    except tuple(known) as e:
        return type(e).__name__, str(e)
    except MemoryError:
        return STOPPED, "more memory than a check is given"
    except Exception as e:                   # noqa: BLE001 (a fault of the check, for the caller to report)
        return FAILED, f"{type(e).__name__}: {str(e)[:200]}"
