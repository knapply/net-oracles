"""A call into a tool's compiled code held to a time limit on the graphs of a fuzz run.

Exact searches (nauty's tree, igraph's integer programs) can grow exponentially with the graph, and
the C code does not come back for a signal. On a generated graph such a call runs in a forked child
that is ended after `seconds` of processor time (whatever the load of the machine), and the input is
refused. The committed corpus is computed without a limit (its hard networks are declared).
"""
from __future__ import annotations

import multiprocessing
import os
import sys
from pathlib import Path

try:
    import resource
except ImportError:     # Windows, which has no fork either
    resource = None

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import common  # noqa: E402
import unit  # noqa: E402

_STOPPED: set = set()


def _child(end, seconds, f):
    resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
    end.send(f())
    end.close()


def held(f, what: str, key, seconds: int = 10):
    """f(), whose value a pipe can carry. `what` names the call in the refusal; `key` the input: once
    a call on it has run into the limit, every later one is refused at once."""
    if common.FIXTURES == common.HERE / "fixtures" or not hasattr(os, "fork"):
        return f()
    if (what, key) not in _STOPPED:
        ctx = multiprocessing.get_context("fork")
        mine, theirs = ctx.Pipe(duplex=False)
        p = ctx.Process(target=_child, args=(theirs, seconds, f))
        p.start()
        theirs.close()
        try:
            return mine.recv()
        except EOFError:
            _STOPPED.add((what, key))
        finally:
            p.join()
    raise unit.Refused(f"{what} did not return within {seconds} s of processor time")
