"""Python adapter host: serves the adapter protocol for a tool module.

    python -m runner.adapters.host --tool MODULE [--options JSON] [--file PATH] [--offline]

A tool module supplies:
    NAME                                  tool name (optional; default module name)
    version() -> str                      reported version, compared with the pin
    prepare(graph) -> handle              graph = {path, n, directed, weighted}, and on a
                                          network of two modes `type`, 0 or 1 a node
    measure(entry, settings, handle)      the timed call; returns the native result
and may supply:
    configure(options)                    called once, before prepare
    load_report(handle) -> {loaded_n, loaded_m, degree_digest, edge_digest}
                                          the load proof, from the tool's own graph object
                                          (runner.graphio.edge_digest binds which edges,
                                          direction and weights)
    describe(handle) -> {n, edges[, degrees]}
                                          what the tool's own graph object holds; the host
                                          derives both digests. edges: (u, v[, weight]) as held.
                                      A module with neither is refused at load: a proof the host
                                      computed from the fixture file would prove nothing about
                                      what the tool loaded.
    to_values(result) -> flat numbers     conversion, outside the clock; NaN, inf and -inf as floats,
                                          no value (reference token NA) as None. Without it the host
                                          converts: a number, a list of numbers (for a partition any
                                          labels) or a list of lists (runner.references.as_answer)
    golden(entry, result, handle) -> str  the body of the golden file for the cell (a `value`
                                          header, one line per row); answered when a fetch offers
                                          `golden`, which is how a reference value is written
    report_inner(entry, inner_s) -> list  test hook (the planted-fault stub only)

Protocol: JSON lines on stdin and stdout; stderr is the log. fd 1 is moved to
stderr at start so a stray print cannot corrupt the protocol; responses go to a
private copy of the original stdout. The host exits 0 when stdin closes.
"""
import argparse
import importlib
import importlib.util
import json
import os
import struct
import sys
import time
import traceback

from runner import cells, graphio, portable

_proto_fd = None
INLINE_VALUES = 10000      # a fetched vector longer than this goes in the side file the runner offers


class Unsupported(Exception):
    """Raised by a tool module when it cannot compute a cell."""


def raw_write(data: bytes):
    """Write bytes straight to the protocol channel (used by the fault stub)."""
    os.write(_proto_fd, data)


def _send(obj):
    os.write(_proto_fd, (json.dumps(obj) + "\n").encode())


def _rss_kb():
    """Resident memory of this process in kB (/proc on Linux; runner/portable.py elsewhere), 0
    where it cannot be read."""
    return portable.self_rss_kb() or 0


def _block_network():
    import socket
    real = socket.socket.connect

    def connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            raise OSError("offline: network access is an error")
        return real(self, address)
    socket.socket.connect = connect


def _load_module(name, file):
    if file:
        spec = importlib.util.spec_from_file_location("measure_tool_" + str(abs(hash(file))), file)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    return importlib.import_module(name)


def _calib(kind):
    t0 = time.perf_counter()
    extra = {}
    if kind == "noop":
        pass
    elif kind == "sleep_200ms":
        time.sleep(0.2)
    elif kind == "spin":
        x = 1.0
        for _ in range(2_000_000):
            x = x * 1.0000001 + 1e-9
    elif kind == "alloc_64mb":
        before = _rss_kb()
        buf = bytearray(64 << 20)
        for i in range(0, len(buf), 4096):
            buf[i] = 1
        after = _rss_kb()
        # unreadable (0 on either side) is reported as unavailable, never as a difference of zero
        extra["rss_delta_kb"] = after - before if before and after else None
        del buf
    else:
        raise ValueError(f"unknown calib kind {kind!r}")
    return time.perf_counter() - t0, extra


def _default_values(result, mode=None):
    """The answer of a module without `values` or `to_values`: with a comparison mode (settings.mode,
    the verify lane) in the form the judge compares, so the module returns what it has."""
    if mode is not None:
        from runner import references
        return references.as_answer(result, mode)
    if isinstance(result, (int, float)):
        return [float(result)]
    return [cells.NA if v is None else float(v) for v in result]


def serve(mod, options, name):
    results, modes, counter = {}, {}, [0]
    handle = [None]
    for line in sys.stdin.buffer:
        try:
            req = json.loads(line)
            op = req["op"]
        except (ValueError, KeyError, TypeError):
            _send({"ok": False, "error": "bad request"})
            continue
        try:
            if op == "hello":
                build = packages = None
                if hasattr(mod, "hello"):
                    h = mod.hello()
                    tool, version, build = h.get("tool", name), h["version"], h.get("build")
                    packages = h.get("packages")           # {name: version} the values depend on
                else:
                    tool, version = getattr(mod, "NAME", name), mod.version()
                _send({"ok": True, "tool": str(tool), "version": str(version),
                       "pid": os.getpid(), "threads": portable.usable_cpus(),
                       **({"build": str(build)} if build is not None else {}),
                       **({"packages": {str(k): str(v) for k, v in packages.items()}} if packages else {})})
            elif op == "load":
                graph = {k: v for k, v in req.items() if k != "op"}
                graph.setdefault("directed", False)
                graph.setdefault("weighted", False)
                t0 = time.perf_counter()
                handle[0] = mod.prepare(graph)
                dt = time.perf_counter() - t0
                if hasattr(mod, "load_report"):
                    d = mod.load_report(handle[0])
                    _send({"ok": True, "loaded_n": int(d["loaded_n"]), "loaded_m": int(d["loaded_m"]),
                           "degree_digest": str(d["degree_digest"]), "edge_digest": str(d["edge_digest"]),
                           "seconds": dt, "peak_kb": portable.self_peak_kb()})
                    continue
                if not hasattr(mod, "describe"):
                    _send({"ok": False, "error": "the tool module has neither load_report nor describe: "
                                                 "it cannot prove what it loaded"})
                    continue
                d = mod.describe(handle[0])
                n, edges = d["n"], d["edges"]
                degs = d["degrees"] if d.get("degrees") is not None else \
                    graphio.degree_sequence(n, edges, graph["directed"])
                _send({"ok": True, "loaded_n": n, "loaded_m": len(edges),
                       "degree_digest": graphio.degree_digest(degs),
                       "edge_digest": graphio.edge_digest(edges, graph["directed"], graph["weighted"]),
                       "seconds": dt, "peak_kb": portable.self_peak_kb()})
            elif op == "call":
                entry, settings, loops = req["entry"], req.get("settings") or {}, int(req.get("loops", 1))
                inner, result = [], None
                for _ in range(max(1, loops)):
                    t0 = time.perf_counter()
                    result = mod.measure(entry, settings, handle[0])
                    inner.append(time.perf_counter() - t0)
                if hasattr(mod, "report_inner"):
                    inner = mod.report_inner(entry, inner)
                counter[0] += 1
                token = f"t{counter[0]}"
                results.clear()
                modes.clear()
                results[token] = (entry, result)
                modes[token] = settings.get("mode")
                _send({"ok": True, "inner_s": inner, "token": token, "fn": entry})
            elif op == "fetch":
                entry, result = results[req["token"]]
                if req.get("golden") and hasattr(mod, "golden"):
                    # the reference form: the body of the golden file for this cell, which the
                    # driver parses with the one golden parser and stores as it is
                    text = str(mod.golden(entry, result, handle[0]))
                    _send({"ok": True, "len": max(0, text.count("\n") - 1), "golden": text})
                    continue
                if hasattr(mod, "values"):
                    values = mod.values(entry, result, handle[0])
                elif hasattr(mod, "to_values"):
                    values = mod.to_values(result)
                else:
                    values = _default_values(result, modes.get(req["token"]))
                # None is no value: NA (runner/cells.py), sent as its bits in a side file and as
                # null inline, so it never reads as NaN
                values = [cells.NA if v is None else float(v) for v in values]
                if req.get("file") and len(values) > INLINE_VALUES:
                    with open(req["file"], "wb") as f:
                        f.write(struct.pack(f"<{len(values)}d", *values))
                    _send({"ok": True, "len": len(values), "file": req["file"]})
                else:
                    _send({"ok": True, "len": len(values), "values": [cells.to_json(v) for v in values]})
            elif op == "calib":
                dt, extra = _calib(req["kind"])
                counter[0] += 1
                token = f"c{counter[0]}"
                results.clear()
                results[token] = ("calib", [0.0])
                _send(dict({"ok": True, "inner_s": [dt], "token": token}, **extra))
            else:
                _send({"ok": False, "error": f"unknown op {op!r}"})
        except Exception as e:
            if type(e).__name__ != "Unsupported":      # the host's own class or an adapter's own
                traceback.print_exc()
                _send({"ok": False, "error": f"{type(e).__name__}: {e}"[:250],
                       **({"oom": True} if isinstance(e, MemoryError) else {})})
            else:
                _send({"ok": False, "unsupported": str(e) or "unsupported"})


def main(argv=None):
    global _proto_fd
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True)
    ap.add_argument("--options", default="{}")
    ap.add_argument("--file", default=None)
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args(argv)
    _proto_fd = os.dup(1)
    os.dup2(2, 1)
    if __name__ == "__main__":                      # tool modules import this module by name
        sys.modules["runner.adapters.host"] = sys.modules["__main__"]
    if args.offline:
        _block_network()
    options = json.loads(args.options)
    try:
        mod = _load_module(args.tool, args.file)
        if hasattr(mod, "configure"):
            mod.configure(options)
    except BaseException as e:                       # the tool cannot start
        msg = f"{type(e).__name__}: {e}"[:250]
        traceback.print_exc()
        for line in sys.stdin.buffer:
            _send({"ok": False, "missing_tool": msg})
        return 0
    serve(mod, options, args.tool)
    return 0


if __name__ == "__main__":
    sys.exit(main())
