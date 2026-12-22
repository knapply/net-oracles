"""A hard time limit on one cell (one entry on one fixture) that works on every platform.

    with cell_limit.limit(300):
        values = compute(fx, params)      # raises cell_limit.TimeLimit after 300 s

Where the platform has SIGALRM (Linux, macOS) this is signal.alarm, as the definition oracles
used before: the handler raises TimeLimit in the main thread at the next bytecode after the
limit. Windows has no SIGALRM (the scripts that called signal.signal(signal.SIGALRM, ...) failed
there with AttributeError); there a timer thread raises TimeLimit asynchronously in the calling
thread (PyThreadState_SetAsyncExc), which Python also delivers at the next bytecode. Neither can
stop a single long call into compiled code: both fire when it returns. A TimeLimit that the timer
had scheduled but Python had not yet raised when the cell ended is withdrawn, so a cell that
finished is never reported as over its limit.

Standard library only; the limit is a whole number of seconds, as signal.alarm takes.
"""
from __future__ import annotations

import contextlib
import ctypes
import signal
import threading


class TimeLimit(Exception):
    """The cell ran over its limit."""


def _alarm(signum, frame):
    raise TimeLimit()


@contextlib.contextmanager
def _with_alarm(seconds: int):
    old = signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)


def _set_async(tid: int, exc) -> int:
    return ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(tid), ctypes.py_object(exc) if exc else None)


@contextlib.contextmanager
def _with_timer(seconds: int):
    tid = threading.get_ident()
    lock = threading.Lock()
    state = {"running": True, "fired": False}
    done = threading.Event()

    def fire():
        if done.wait(seconds):
            return
        with lock:
            if state["running"]:
                _set_async(tid, TimeLimit)
                state["fired"] = True

    timer = threading.Thread(target=fire, name="cell-limit", daemon=True)
    timer.start()
    try:
        yield
    finally:
        with lock:
            state["running"] = False
            if state["fired"]:
                _set_async(tid, None)     # withdraw one not yet raised (no effect once raised)
        done.set()
        timer.join()


def limit(seconds: int, use_alarm: bool | None = None):
    """A context manager raising TimeLimit when its body runs longer than `seconds` (an int).
    use_alarm: None picks SIGALRM where the platform has it; False forces the timer thread (tests)."""
    if use_alarm is None:
        use_alarm = hasattr(signal, "SIGALRM")
    return _with_alarm(int(seconds)) if use_alarm else _with_timer(int(seconds))
