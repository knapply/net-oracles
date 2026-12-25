"""One check in a process of its own, with a limit on its time and memory, so that no answer can end or stall
the run that judges it: whatever happens inside gives a verdict on that answer alone.
"""
import os
import pickle
import select
import signal
import sys
import time
import warnings

CPU_SECONDS = 180                # processor time of one check; its searches stop themselves long before
WALL_SECONDS = 1800              # the clock, for a machine that is loaded
EXTRA_BYTES = 4 << 30            # address space beyond what the run itself holds

OK, FAILED, STOPPED = "ok", "failed", "stopped"


def _held():
    """The address space this process holds, in bytes (0 where the system does not say)."""
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[0]) * os.sysconf("SC_PAGE_SIZE")
    except OSError:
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


def call(fn, *args, known=(), cpu=CPU_SECONDS, wall=WALL_SECONDS, extra=EXTRA_BYTES):
    """(OK, what fn(*args) returns), (the exception's class name, its text) for an exception of a class in
    `known`, (FAILED, what was raised) for any other, or (STOPPED, which limit) when a limit was met."""
    if not hasattr(os, "fork"):
        return _tried(fn, args, known)
    sys.stdout.flush()
    sys.stderr.flush()
    r, w = os.pipe()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)     # a fork beside idle threads: the child runs no other code
        pid = os.fork()
    if not pid:
        status = 1
        try:
            os.close(r)
            _limit(cpu, extra)
            data = pickle.dumps(_tried(fn, args, known))
            with os.fdopen(w, "wb") as f:
                f.write(data)
            status = 0
        finally:
            os._exit(status)
    os.close(w)
    data, end = [], time.monotonic() + wall
    try:
        while True:
            left = end - time.monotonic()
            if left <= 0 or not select.select([r], [], [], left)[0]:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)
                return STOPPED, f"more than {wall} s"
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


def _tried(fn, args, known):
    try:
        return OK, fn(*args)
    except tuple(known) as e:
        return type(e).__name__, str(e)
    except MemoryError:
        return STOPPED, "more memory than a check is given"
    except Exception as e:                   # noqa: BLE001 (any fault of a check is a verdict on one row)
        return FAILED, f"{type(e).__name__}: {str(e)[:200]}"
