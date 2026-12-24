"""pynauty's calls held to a time limit on the graphs of a fuzz run.

nauty's search tree can grow exponentially, and pynauty does not come back from its C code for a
signal: on a directed tree of 199 nodes `autgrp` had not returned after 10 minutes, where every
other graph of that run took at most 36 seconds and all but two of them under 0.1. A call on a
generated graph therefore runs in a forked child that is ended at LIMIT seconds of processor time,
and the input is refused. The committed corpus is computed without a limit (its hard networks are declared).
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

import pynauty

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import common  # noqa: E402
import unit  # noqa: E402

LIMIT = 10     # seconds of processor time per call
_STOPPED: set = set()


def _child(end, name, graph):
    resource.setrlimit(resource.RLIMIT_CPU, (LIMIT, LIMIT))    # ends the child, whatever the load
    end.send(getattr(pynauty, name)(graph))
    end.close()


def call(name: str, graph, key):
    """pynauty.NAME(graph). `key` names the graph and its colours: once a call on it has run into
    the limit, every later one is refused at once."""
    if common.FIXTURES == common.HERE / "fixtures" or not hasattr(os, "fork"):
        return getattr(pynauty, name)(graph)
    if key not in _STOPPED:
        ctx = multiprocessing.get_context("fork")
        mine, theirs = ctx.Pipe(duplex=False)
        p = ctx.Process(target=_child, args=(theirs, name, graph))
        p.start()
        theirs.close()
        try:
            return mine.recv()
        except EOFError:
            _STOPPED.add(key)
        finally:
            p.join()
    raise unit.Refused(f"pynauty.{name} did not return within {LIMIT} s of processor time")
