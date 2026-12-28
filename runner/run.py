"""Executor: runs planned cells in child adapter processes (the adapter protocol).

One child per cell (tool, graph), speaking JSON lines on stdin/stdout, stderr
to a log file. The executor owns the pool; every cell gets exactly one record.
It times every exchange, samples /proc for CPU time and resident memory of the
child's process group, and kills the group on the wall limit, the stall rule
(no CPU for stall_s) or the memory limit. Children start with a scrubbed
environment (config.child_env). On macOS and Windows the sampling, the group
and the kill go through runner/portable.py (libproc, a job object), which
lists what those platforms measure differently; every run prints that list.
"""
import concurrent.futures
import copy
import datetime
import hashlib
import json
import os
import queue
import secrets
import select
import shutil
import signal
import stat
import subprocess
import sys
import threading
import time
from array import array

from runner import cells, config, graphio, plan as planmod, portable, schema
from runner.schema import Status

CLK = portable.CLK
# The cache audit never stops: at least this share (and at least one) of the cached records a run
# serves is re-executed and compared, whatever a caller or the configuration asks for.
MIN_AUDIT_FRACTION = 0.02
PAGE_KB = portable.PAGE_KB
# The longest response line read. Written out inline a value takes at most LINE_BYTES_PER_VALUE
# bytes (the 24 characters of the longest shortest-round-trip form of a double, its separator, and
# room for spaces), so a line holds about 33,000,000 values. The longest vector the sized tier
# holds, the Google matrix of its 10,000-node real fixtures, is 100,000,000 values and cannot
# travel inline: any long vector belongs in the fetch side file (8 bytes a value), which the runner
# offers on every fetch and the host uses above INLINE_VALUES (runner/tests/test_large_values.py
# holds this against the packed goldens).
# Memory: a line at the limit costs the runner about 2.5 GiB while it is parsed (the 1 GiB buffer,
# then its 1 GiB decoded text, then about 40,000,000 parsed floats at 32 bytes each, 1.3 GB, beside
# that text; the 8-byte array that is kept after), per cell in flight. The line is not checked
# against its `len` before parsing: JSON allows any whitespace between values and the fields come
# in any order, so no byte length can be refused without reading the line, and a byte count is no
# memory bound either; the limit and the side file are the bounds.
LINE_BYTES_PER_VALUE = 32
MAX_LINE = 1 << 30
READ_CHUNK = 1 << 20
# The longest vector a store-less executor holds in memory between its cell and the judging. A
# longer one is written once to out_dir/held/<digest>.f64 (its 8-byte doubles, as held) and only
# the sha256 of those bytes is kept; blob_getter reads it back bit for bit and serves it only when
# that sha256 matches, so a file changed on disk is a missing blob, never another value. A whole
# plan holds every vector until it is judged, and the large sized tier's (up to 1,000,000 values
# each, about two thousand cells) would otherwise sit in memory together: many gigabytes.
HOLD_VALUES = 1 << 16


_PLATFORM_NOTED = False      # the platform's limitations are printed by the first executor of a process


def check_load(resp, g, want_degrees, want_edges):
    """The load proof: the tool's own report of what it loaded against the fixture. Node and edge
    counts, the digest of the degree sequence, and the digest of the weighted edge list (which
    edges, in which direction, with which weights: graphio.edge_digest). A graph with no edge digest
    to compare cannot be proved, which is a failure, never a pass. Raises CellFail(wrong_input)."""
    facts = []
    if resp["loaded_n"] != g["n"]:
        facts.append(f"nodes {resp['loaded_n']} != {g['n']}")
    if resp["loaded_m"] != g["m"]:
        facts.append(f"edges {resp['loaded_m']} != {g['m']}")
    if want_degrees is not None and resp["degree_digest"] != want_degrees:
        facts.append("degree digest differs")
    if want_edges is None:
        facts.append("the graph has no edge digest to prove the load against")
    elif resp["edge_digest"] != want_edges:
        facts.append("edge digest differs (direction, weights or which edges)")
    if facts:
        raise CellFail(Status.wrong_input, "loaded " + "; ".join(facts))


class CellFail(Exception):
    def __init__(self, status, detail):
        super().__init__(detail)
        self.status = Status(status)
        self.detail = str(detail)


# ------------------------------------------------------------------- /proc

def group_stats(pgid, pids=None, found=None):
    """(cpu_ticks, rss_kb) summed over the live processes of a process group;
    reaped children of those processes are included in the ticks. macOS: libproc (the ticks of
    processes that exited are not included); Windows: `pgid` is the child's job object. Linux finds the group by
    reading every process of the machine: `pids` reads those alone, and the list `found` takes the group's."""
    if not portable.HAS_PROC:
        if hasattr(pgid, "stats"):
            return pgid.stats()
        if portable.OS == "macos":
            return portable.mac_group_stats(pgid)
        return 0, 0
    ticks = rss = 0
    for name in os.listdir("/proc") if pids is None else pids:
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat", "rb") as f:
                data = f.read().decode("latin-1")
            rest = data[data.rfind(")") + 2:].split()
            if int(rest[2]) != pgid:
                continue
            ticks += int(rest[11]) + int(rest[12]) + int(rest[13]) + int(rest[14])
            rss += int(rest[21]) * PAGE_KB
            if found is not None:
                found.append(name)
        except (OSError, IndexError, ValueError):
            continue
    return ticks, rss


def hwm_kb(pid):
    """The kernel's high-water mark of a process's resident memory (Linux VmHWM), 0 where none."""
    if not portable.HAS_PROC:
        return 0
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith("VmHWM:"):
                    return int(line.split()[1])
    except (OSError, ValueError):
        pass
    return 0


def tail(path, n=40):
    try:
        with open(path, "rb") as f:
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return []
    return [ln[:300] for ln in lines[-n:]]


def _signame(rc):
    try:
        return signal.Signals(-rc).name
    except ValueError:
        return f"signal {-rc}"


# ----------------------------------------------------------- response shape

def _is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _nonneg_list(x):
    return isinstance(x, list) and len(x) > 0 and all(_is_num(i) and i >= 0 for i in x)


# What a tool is told of a graph beside its file. Not among them: the catalog's id, its checksums and digests and the
# count of its edges, which say which public graph it is, or what the load proof is to answer.
HANDED = ("path", "n", "directed", "weighted", "format", "type")
# How a graph without a file is made (the known-answer graphs of the plan's own tools)
MADE = ("source", "params", "seed", "edges")


def staged_path(dest):
    """A new path in `dest` that says nothing of the graph it will hold."""
    return os.path.join(dest, secrets.token_hex(12) + ".csv")


def load_request(g, leave=()):
    """The `load` request of a graph."""
    return {"op": "load", **{k: g[k] for k in HANDED + (() if g.get("path") else MADE)
                             if g.get(k) is not None and k not in leave}}


def call_request(cell):
    """The `call` request of a cell. The plan names the fixture in the settings (they are part of a cell's key and of
    its record); a tool is told an id drawn from the path of the file it was handed, which has one form for every
    graph, the renamed ones of the verify lane included, and leads back to none."""
    settings = {k: v for k, v in cell.settings.items() if k != "fixture_meta"}
    if "fixture" in settings:
        settings["fixture"] = "g" + hashlib.sha256(str(cell.graph.get("path")).encode()).hexdigest()[:16]
    return {"op": "call", "entry": cell.entry, "settings": settings, "loops": cell.loops}


SHAPES = {
    "hello": {"tool": lambda x: isinstance(x, str), "version": lambda x: isinstance(x, str),
              "pid": lambda x: isinstance(x, int), "threads": lambda x: isinstance(x, int)},
    "load": {"loaded_n": lambda x: isinstance(x, int) and not isinstance(x, bool),
             "loaded_m": lambda x: isinstance(x, int) and not isinstance(x, bool),
             "degree_digest": lambda x: isinstance(x, str), "edge_digest": lambda x: isinstance(x, str),
             "seconds": _is_num},
    "call": {"inner_s": _nonneg_list, "token": lambda x: isinstance(x, str)},
    "calib": {"inner_s": _nonneg_list, "token": lambda x: isinstance(x, str)},
    "fetch": {"len": lambda x: isinstance(x, int) and not isinstance(x, bool)},
}


def cacheable(cell):
    """Only a tool's cells are cached; a candidate's are executed every time."""
    return cell.tool.get("kind") != "candidate"


def no_core_dumps():
    """Children inherit a core-file limit of zero: a crashing adapter exits at once instead of
    stalling while a system crash handler collects its memory (which reads as `stalled`)."""
    try:
        import resource
        _soft, hard = resource.getrlimit(resource.RLIMIT_CORE)
        resource.setrlimit(resource.RLIMIT_CORE, (0, hard))
    except (ImportError, ValueError, OSError):
        pass


class Child:
    """One adapter process with line framing, sampling and limits."""

    def __init__(self, argv, env, cwd, log_path, limits, cell_t0, track):
        self.limits = limits
        self.t0 = cell_t0
        self.track = track                      # callback(cpu_s) for the progress line
        self.log = open(log_path, "wb")
        try:
            self.proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log,
                                         env=env, cwd=cwd, start_new_session=True, close_fds=True)
        except BaseException:
            self.log.close()
            raise
        self.pgid = self.proc.pid
        self.job = None
        if os.name == "nt":
            # the group of a Windows child is a job object: its accounting and its kill
            try:
                self.job = self.pgid = portable.WinJob(self.proc)
            except OSError:
                self.proc.kill()
                self.proc.wait()
                self.log.close()
                raise
        self.fd = self.proc.stdout.fileno()
        self._chunks = None
        if portable.PIPE_SELECT:
            os.set_blocking(self.fd, False)
        else:
            # select() takes no pipes here: a reader thread hands over what the child writes, in order
            self._chunks = queue.Queue()
            threading.Thread(target=self._reader, daemon=True).start()
        self.buf = bytearray()
        self.peak_kb = 0
        self.cell_peak_kb = 0       # highest sampled resident memory since the caller last reset it
        self.cpu_ticks = 0
        self.members, self.scanned = [], None      # the group's processes at the last scan of the machine, and when
        self.dead = False

    def _reader(self):
        """(No select on pipes.) Every chunk of the child's output in order, then b"" at its end."""
        while True:
            try:
                chunk = os.read(self.fd, READ_CHUNK)
            except OSError:
                chunk = b""
            self._chunks.put(chunk)
            if not chunk:
                return

    def _read_ready(self, timeout):
        """The next chunk of output within `timeout` s: bytes, b"" at the end of the output, or None
        when none came (or none could be read without blocking)."""
        if self._chunks is not None:
            try:
                return self._chunks.get(timeout=timeout)
            except queue.Empty:
                return None
        r, _, _ = select.select([self.fd], [], [], timeout)
        if not r:
            return None
        try:
            return os.read(self.fd, READ_CHUNK)
        except BlockingIOError:
            return None

    # -- sampling and limits
    def stats(self):
        """group_stats of this child. The whole machine is read at most once in `sample_s`: between two such scans
        the group is the processes the last one found. A cell of a few milliseconds asked for four scans, each
        of every process of the machine, and they were half the time of a run of short cells."""
        now = time.monotonic()
        if self.members and now - self.scanned < self.limits["sample_s"]:
            got = group_stats(self.pgid, self.members)
            if got[1]:
                return got
        found = []
        got = group_stats(self.pgid, None, found)
        self.members, self.scanned = found, now
        return got

    def sample(self):
        ticks, rss = self.stats()
        if ticks > self.cpu_ticks or rss:
            self.cpu_ticks = max(self.cpu_ticks, ticks)
        hwm = self.job.peak_kb() if self.job is not None else hwm_kb(self.pid)
        self.peak_kb = max(self.peak_kb, rss, hwm)
        self.cell_peak_kb = max(self.cell_peak_kb, rss)
        self.track(self.cpu_ticks / CLK)
        return ticks, rss

    @property
    def pid(self):
        return self.proc.pid

    def cpu_s(self):
        return self.stats()[0] / CLK

    def kill(self):
        if not self.dead:
            if self.job is not None:
                self.job.kill()
            else:
                try:
                    os.killpg(self.pgid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass
            self.dead = True
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        if self.job is not None:
            self.job.close()
        for f in (self.proc.stdin, self.proc.stdout, self.log):
            try:
                f.close()
            except OSError:
                pass

    def exit_failure(self, before_hello=False):
        """Describe how the child ended after its output closed."""
        try:
            rc = self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.kill()
            rc = self.proc.returncode
        what = f"killed by {_signame(rc)}" if rc is not None and rc < 0 else f"exit code {rc}"
        if before_hello:
            return CellFail(Status.missing_tool, f"adapter died before hello ({what})")
        if rc == 0:
            return CellFail(Status.garbage, "adapter closed its output without a response")
        return CellFail(Status.crash, f"adapter {what}")

    def rpc(self, req, before_hello=False):
        """Send one request, return (response, outer_s, cpu_s). Enforces the limits."""
        lim = self.limits
        data = (json.dumps(req) + "\n").encode()
        try:
            self.proc.stdin.write(data)
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError):
            raise self.exit_failure(before_hello)
        t_req = time.monotonic()
        # outer time on the high-resolution clock: the same CLOCK_MONOTONIC as monotonic() on Linux,
        # but monotonic() ticks in 15.6 ms on Windows (Python 3.12), too coarse for one exchange
        t_req_hr = time.perf_counter()
        cpu0 = self.stats()[0]
        last_ticks, last_progress = cpu0, t_req
        last_sample = t_req
        # the buffer grows in place and only the bytes just read are searched for the newline: a
        # line of hundreds of megabytes is read in time linear in its length. Output is progress
        # for the stall rule (a child blocked writing its answer uses no CPU and is not stalled);
        # /proc is sampled once per sample_s however many reads happen between.
        end = self.buf.find(b"\n")
        while end < 0:
            chunk = self._read_ready(lim["sample_s"])
            now = time.monotonic()
            if chunk is not None:
                if chunk == b"":
                    raise self.exit_failure(before_hello)
                if chunk:
                    start = len(self.buf)
                    self.buf += chunk
                    end = self.buf.find(b"\n", start)
                    if (end if end >= 0 else len(self.buf)) > MAX_LINE:
                        raise CellFail(Status.garbage, f"response line longer than the limit of {MAX_LINE} bytes "
                                                       f"(a long vector goes in the fetch side file)")
                    last_progress = now
                    if end >= 0 or now - last_sample < lim["sample_s"]:
                        continue
            last_sample = now
            ticks, rss = self.sample()
            if ticks > last_ticks:
                last_ticks, last_progress = ticks, now
            if rss > lim["mem_mb"] * 1024:
                raise CellFail(Status.oom, f"resident memory {rss // 1024} MB crossed the limit of {lim['mem_mb']} MB")
            if now - last_progress >= lim["stall_s"]:
                held = f"; {len(self.buf)} bytes of an unfinished response line" if self.buf else ""
                raise CellFail(Status.stalled, f"no CPU time used and no output for {lim['stall_s']:g} s{held}")
            if now - self.t0 >= lim["wall_s"]:
                raise CellFail(Status.timeout, f"wall limit of {lim['wall_s']:g} s reached")
        line, self.buf = self.buf, self.buf[end + 1:]      # the line keeps the buffer; no copy of it
        del line[end:]
        outer = time.perf_counter() - t_req_hr
        ticks, _ = self.sample()
        cpu = max(0.0, (ticks - cpu0) / CLK)
        head = bytes(line[:60])
        try:
            text = line.decode("utf-8", "strict")
            del line                                       # a long line is held once, not twice
            resp = json.loads(text)
        except ValueError:
            raise CellFail(Status.garbage, f"not JSON: {head!r}")
        finally:
            text = None
        if not isinstance(resp, dict) or not isinstance(resp.get("ok"), bool):
            raise CellFail(Status.garbage, f"response is not an object with ok: {head!r}")
        return resp, outer, cpu


def check_shape(op, resp):
    if resp.get("ok") is False:
        return
    for name, pred in SHAPES[op].items():
        if name not in resp or not pred(resp[name]):
            raise CellFail(Status.garbage, f"{op} response: bad or missing field {name!r}")


def failure_of(op, resp):
    """Map an ok:false response to a CellFail."""
    if resp.get("missing_tool"):
        return CellFail(Status.missing_tool, str(resp["missing_tool"])[:250])
    if resp.get("unsupported"):
        return CellFail(Status.unsupported, str(resp["unsupported"])[:250])
    if resp.get("oom"):
        return CellFail(Status.oom, str(resp.get("error", "allocation failure"))[:250])
    return CellFail(Status.error, str(resp.get("error", "tool reported an error"))[:250])


def doubles(values):
    """A value vector as array('d') (8 bytes a value), bit for bit: NaN payloads, -0.0, subnormals
    and infinities kept. An array('d') is taken as it is. A float is held as it is; an int only
    where a double holds it exactly (protocol 1, clarified: an integer value above 2^53 that a double
    does not hold must be sent as a double, or the cell is garbage). None (JSON null) is no value, NA
    (runner/cells.py; reference format 2). Anything else (a bool, a string, an int a double would
    round) is refused by its index, never converted."""
    if isinstance(values, array) and values.typecode == "d":
        return values
    kinds = set(map(type, values))
    if kinds <= {float}:
        return array("d", values)
    if None in values:
        values = [cells.NA if v is None else v for v in values]
    for i, v in enumerate(values):
        if isinstance(v, float):
            continue
        if isinstance(v, int) and not isinstance(v, bool):
            try:
                if int(float(v)) == v:
                    continue
            except OverflowError:
                pass
            raise TypeError(f"value at index {i} is the integer {str(v)[:40]}, which a double does not hold exactly")
        raise TypeError(f"value at index {i} is {type(v).__name__} {str(v)[:40]!r}, not a number")
    return array("d", (float(v) for v in values))


def read_side_file(path, n):
    """The n doubles of a fetch side file, little-endian, bit for bit. Opened without following a
    link and without blocking (a FIFO or a device at the path fails at once instead of hanging the
    runner), and read only when it is a regular file of exactly 8 * n bytes, straight into the array
    (the raw bytes and the array are never held at once)."""
    try:
        fd = portable.open_regular(path)
    except OSError as e:
        raise CellFail(Status.garbage, f"fetch file unreadable: {e.strerror or e} (a link is refused)")
    try:
        st = os.fstat(fd)
        if not stat.S_ISREG(st.st_mode):
            raise CellFail(Status.garbage, "fetch file is not a regular file")
        if st.st_size != 8 * n:
            raise CellFail(Status.garbage, f"fetch file holds {st.st_size} bytes, expected {8 * n}")
        values = array("d", bytes(8)) * n if n else array("d")
        view = memoryview(values).cast("B")
        got = 0
        while got < len(view):
            k = portable.read_into(fd, view[got:])
            if k <= 0:
                raise CellFail(Status.garbage, f"fetch file ended after {got} bytes, expected {8 * n}")
            got += k
        view.release()
    finally:
        os.close(fd)
    if sys.byteorder != "little":
        values.byteswap()
    return values


def clear_offered(path):
    """Remove what an adapter left at an offered side-file path: a regular file or a link (never
    what a link points to). Anything else there is left alone; the path is the runner's own."""
    if not path:
        return
    try:
        st = os.lstat(path)
    except OSError:
        return
    if stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode):
        try:
            os.unlink(path)
        except OSError:
            pass


def summarize(values):
    """min, max, sum and NaN count, in passes over the vector (no copy of a long one)."""
    count = sum(1 for v in values if v == v)
    if not count:
        return {"min": None, "max": None, "sum": 0.0, "nan": len(values)}
    return {"min": min(v for v in values if v == v), "max": max(v for v in values if v == v),
            "sum": float(sum(v for v in values if v == v)), "nan": len(values) - count}


def _jsonable_summary(s):
    for k in ("min", "max", "sum"):
        v = s[k]
        if isinstance(v, float) and (v != v or v in (float("inf"), float("-inf"))):
            s[k] = None          # keeps the record standard JSON; the blob holds the values
    return s


# ----------------------------------------------------------------- executor

def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Executor:
    def __init__(self, cfg=None, store=None, out_dir=None, run_id=None, emit=None, commit=None):
        self.cfg = cfg or config.load()
        no_core_dumps()
        self.store = store
        self.out_dir = out_dir or os.path.join(config.store_path(self.cfg), "runs", "tmp")
        self.run_id = run_id or config.run_id() or "local-" + datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
        self.commit = commit or config.commit()
        self._blobs_written = set()
        self._emit_lock = threading.Lock()
        self._emit = emit or (lambda s: print(s, file=sys.stderr, flush=True))
        self.running = {}                 # cell id -> [start, cpu_s]
        self.hits = {}                    # key -> cached record served
        self.audit_rows = []
        self.mem_blobs = {}               # digest -> array('d') of the values (store-less runs judge from memory)
        self._hold_lock = threading.Lock()  # one _hold at a time: its check, write and record are one step
        self.held = {}                    # digest -> (path, len, sha256 of the bytes): a vector over HOLD_VALUES
        self.host = planmod.host_context(self.cfg)
        self._cond = threading.Condition()
        self._active = 0
        self._excl_active = False
        self._excl_pending = 0
        os.makedirs(os.path.join(self.out_dir, "logs"), exist_ok=True)
        global _PLATFORM_NOTED
        if not _PLATFORM_NOTED:                                  # once per process; [] on Linux
            _PLATFORM_NOTED = True
            for note in portable.limitations():
                self.emit(f"[platform] {portable.OS}: {note}")

    def emit(self, s):
        with self._emit_lock:
            self._emit(s)

    def limits_for(self, cell):
        lim = dict(self.cfg["limits"])
        lim.update(cell.limits or {})
        return lim

    # -- the pool
    def _enter(self, cell):
        with self._cond:
            if cell.exclusive:
                self._excl_pending += 1
            while self._excl_active or (cell.exclusive and self._active > 0) or \
                    (not cell.exclusive and self._excl_pending > 0):
                self._cond.wait()
            if cell.exclusive:
                self._excl_pending -= 1
                self._excl_active = True
            self._active += 1

    def _leave(self, cell):
        with self._cond:
            self._active -= 1
            if cell.exclusive:
                self._excl_active = False
            self._cond.notify_all()

    def run(self, plan, audit_fraction=None, audit_seed=""):
        """Execute a plan: serve valid cached records, run the rest, re-execute a
        seeded sample of the cached ones. Returns one record per planned cell in
        plan order and writes them to out_dir/records.jsonl."""
        cells = plan.cells
        records = {}
        todo = []
        for c in cells:
            # a candidate's cell is never served from (or written to) a store: its key covers the
            # candidate directory and build id, not every library the candidate process loads
            cached = self.store.get(c.key) if self.store is not None and cacheable(c) else None
            if cached is not None:
                rec = copy.deepcopy(cached)
                rec["run"] = dict(rec["run"], cache="hit", origin_run=cached["run"]["id"], id=self.run_id)
                records[c.key] = rec
                self.hits[c.key] = cached
            else:
                todo.append(c)
        total = len(cells)
        self.emit(f"[plan] {total} cells: {len(self.hits)} cached, {len(todo)} to run, jobs={self.cfg['pool']['jobs']}")
        done = [len(self.hits)]
        t_last = time.monotonic()
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, int(self.cfg["pool"]["jobs"]))) as pool:
            futs = {pool.submit(self._worker, c): c for c in todo}
            pending = set(futs)
            every = float(self.cfg["progress"]["heartbeat_s"])
            while pending:
                fin, pending = concurrent.futures.wait(pending, timeout=every,
                                                       return_when=concurrent.futures.FIRST_COMPLETED)
                for f in fin:
                    c = futs[f]
                    rec = f.result()
                    records[c.key] = rec
                    done[0] += 1
                    t_start = self.running.pop(c.id, [time.monotonic()])[0]
                    self.emit(f"[done] {done[0]}/{total} {c.id} {rec['status']} {time.monotonic() - t_start:.1f}s")
                    if self.store is not None and cacheable(c):
                        self.store.put(rec)
                now = time.monotonic()
                if pending and (not fin or now - t_last >= every):
                    t_last = now
                    run = "; ".join(f"{i} {now - v[0]:.0f}s cpu {v[1]:.1f}s" for i, v in list(self.running.items()))
                    self.emit(f"[progress] {done[0]}/{total} done; running: {run or 'none'}")
        if audit_fraction is None:
            audit_fraction = float(self.cfg["cache"]["audit_fraction"])
        audit_fraction = max(float(audit_fraction), MIN_AUDIT_FRACTION)
        self.audit_rows = self._audit(plan, audit_seed, audit_fraction)
        out = [records[c.key] for c in cells]
        self._write_records(out)
        return out

    def _worker(self, cell):
        self._enter(cell)
        try:
            self.running[cell.id] = [time.monotonic(), 0.0]
            self.emit(f"[start] {cell.id}")
            return self.run_cell(cell)
        finally:
            self._leave(cell)

    def _write_records(self, recs):
        path = os.path.join(self.out_dir, "records.jsonl")
        tmp = path + f".{os.getpid()}.tmp"
        with open(tmp, "w") as f:
            for r in recs:
                f.write(schema.record_line(r) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        return path

    # -- cache audit
    def _audit(self, plan, seed, fraction):
        rows = []
        by_key = {c.key: c for c in plan.cells}
        for key in planmod.audit_sample(self.hits.keys(), seed, fraction):
            cell = by_key[key]
            fresh = self.run_cell(cell)
            cached = self.hits[key]
            diff = [name for name, a, b in (
                ("status", cached["status"], fresh["status"]),
                ("subject.version", cached["subject"].get("version"), fresh["subject"].get("version")),
                ("subject.tool", cached["subject"].get("tool"), fresh["subject"].get("tool")),
                ("value.digest", (cached["value"] or {}).get("digest"), (fresh["value"] or {}).get("digest")),
                ("graph.loaded_proof", cached["graph"].get("loaded_proof"), fresh["graph"].get("loaded_proof")),
            ) if a != b]
            self.emit(f"[audit] {cell.id}: " + ("same" if not diff else "DIFFERS in " + ", ".join(diff)))
            if diff:
                rows.append({"key": key, "id": cell.id, "outcome": schema.Outcome.cache_stale, "fields": diff})
        return rows

    # -- one cell
    def run_cell(self, cell):
        t0 = time.monotonic()
        parts = {"tool": {}, "load": {}, "timing": None, "value": None, "calib": {}, "mem": None, "fn": None}
        status, detail = Status.ok, ""
        log_path = os.path.join(self.out_dir, "logs", cell.key[:16] + ".err")
        try:
            self._execute(cell, parts, t0, log_path)
        except CellFail as f:
            status, detail = f.status, f.detail
        except Exception as e:                                      # never lose a cell
            status, detail = Status.crash, f"executor exception: {type(e).__name__}: {e}"
        finally:
            ch = parts.get("child")
            if ch is not None:
                if parts["mem"] is None:
                    parts["mem"] = {"base_kb": None, "peak_kb": ch.peak_kb or None, "method": portable.MEM_METHOD}
                ch.kill()
        return self._record(cell, status, detail, parts, log_path)

    def _spawn(self, cell, log_path, lim, t0, parts):
        tool = cell.tool
        py = tool.get("python") or sys.executable
        if tool.get("cmd"):
            argv = list(tool["cmd"])
        else:
            argv = [py, "-P", "-m", "runner.adapters.host", "--tool", tool["module"],
                    "--options", json.dumps(tool.get("options") or {})]
            if tool.get("file"):
                argv += ["--file", tool["file"]]
            if self.cfg.get("offline", True):
                argv.append("--offline")
        env = config.child_env(self.cfg, cell.work.get("threads"), tool.get("env"))
        cell_id = cell.id

        def track(cpu):
            r = self.running.get(cell_id)
            if r:
                r[1] = cpu
        try:
            child = Child(argv, env, config.REPO, log_path, lim, t0, track)
        except OSError as e:
            raise CellFail(Status.missing_tool, f"cannot start adapter: {e}")
        parts["child"] = child
        return child

    def _execute(self, cell, parts, t0, log_path):
        lim = self.limits_for(cell)
        g = cell.graph
        child = self._spawn(cell, log_path, lim, t0, parts)

        # hello
        resp, _, _ = child.rpc({"op": "hello"}, before_hello=True)
        if resp["ok"] is False:
            raise failure_of("hello", resp) if resp.get("missing_tool") else CellFail(
                Status.missing_tool, str(resp.get("error", "hello failed"))[:250])
        check_shape("hello", resp)
        parts["tool"] = resp
        pin = cell.tool.get("version")
        if pin is not None and resp["version"] != pin:
            raise CellFail(Status.missing_tool, f"version {resp['version']!r} differs from the pin {pin!r}")
        build = cell.tool.get("build")
        if build is not None and str(resp.get("build")) != str(build):
            raise CellFail(Status.missing_tool, f"build {resp.get('build')!r} is not the required {build!r}")

        # input: file present and its checksum equals the catalog's (after hello: missing_tool
        # outranks it). A generated graph (no file) is proven by the load proof alone.
        if g.get("path"):
            try:
                actual = graphio.sha256_file(g["path"])
            except OSError as e:
                raise CellFail(Status.input_unavailable, f"graph file {g['path']}: {e.strerror or e}")
            if actual != g["sha256"]:
                raise CellFail(Status.input_unavailable,
                               f"graph checksum {actual[:12]} differs from catalog {g['sha256'][:12]}")

        # load
        resp, _, _ = child.rpc(load_request(g, leave=("format",)))
        if resp["ok"] is False:
            raise failure_of("load", resp)
        check_shape("load", resp)
        parts["load"] = resp
        want, want_edges = g.get("degree_digest"), g.get("edge_digest")
        if (want is None or want_edges is None) and g.get("format") == "canonical" and g.get("path"):
            edges = graphio.read_canonical(g["path"], g["directed"], g["weighted"])
            d = graphio.describe(g["n"], edges, g["directed"], g["weighted"])
            want, want_edges = want or d["degree_digest"], want_edges or d["edge_digest"]
        check_load(resp, g, want, want_edges)
        _, rss = child.sample()
        base_kb = rss

        # calibration (untimed for the cell, recorded in host.calib)
        for kind in cell.calib:
            resp, outer, _ = child.rpc({"op": "calib", "kind": kind})
            if resp["ok"] is False:
                raise failure_of("calib", resp)
            check_shape("calib", resp)
            parts["calib"][kind] = {"inner_s": sum(resp["inner_s"]), "outer_s": outer,
                                    "rss_delta_kb": resp.get("rss_delta_kb")}

        # calls
        inner, outer_l, cpu_l = [], [], []
        token, fn = None, None
        for _ in range(max(1, cell.calls)):
            resp, outer, cpu = child.rpc(call_request(cell))
            if resp["ok"] is False:
                raise failure_of("call", resp)
            check_shape("call", resp)
            inner.append(float(sum(resp["inner_s"])))
            outer_l.append(outer)
            cpu_l.append(cpu)
            token, fn = resp["token"], resp.get("fn")

        # fetch (outside the clock)
        fdir = os.path.join(self.out_dir, "fetch")
        os.makedirs(fdir, exist_ok=True)
        fpath = os.path.join(fdir, cell.key[:16] + ".bin")
        try:
            resp, fetch_s, _ = child.rpc({"op": "fetch", "token": token, "file": fpath})
            if resp["ok"] is False:
                raise failure_of("fetch", resp)
            check_shape("fetch", resp)
            values = self._values(resp, fpath)
        finally:
            clear_offered(fpath)
        if resp.get("quality") is not None and not isinstance(resp["quality"], dict):
            raise CellFail(Status.garbage, "fetch response: quality is not an object")
        noop = parts["calib"].get("noop", {}).get("inner_s")
        parts["timing"] = {"inner_s": inner, "outer_s": outer_l, "cpu_s": cpu_l, "fetch_s": fetch_s,
                           "loops": cell.loops, "noop_s": noop}
        parts["fn"] = fn
        parts["values"] = values
        parts["mem"] = {"base_kb": base_kb, "peak_kb": child.peak_kb or None, "method": portable.MEM_METHOD}

        # orderly shutdown: the adapter must exit 0 after its input closes
        try:
            child.proc.stdin.close()
            rc = child.proc.wait(timeout=float(lim["shutdown_s"]))
        except subprocess.TimeoutExpired:
            raise CellFail(Status.crash, "adapter did not exit after its input closed")
        child.dead = True
        if rc != 0:
            raise CellFail(Status.crash, f"adapter exit code {rc}" if rc > 0 else f"adapter killed by {_signame(rc)}")
        return child

    def blob_getter(self):
        """name -> values. Values this executor produced (and any registered with keep_blob) are
        served from what it holds: memory, or for a vector over HOLD_VALUES its own file, checked
        against the sha256 of the bytes it wrote. Anything else read from disk is checked against
        its name (a digest of its canonical text) and refused when it differs, so a blob edited
        after it was written is a missing blob, never another value."""
        if self.store is not None:
            return self.store.get_blob

        def get(name):
            if name in self.mem_blobs:
                return self.mem_blobs[name].tolist()          # a fresh list: the readers' own copy
            if name in self.held:
                got = self._read_held(name)
                return None if got is None else got.tolist()
            try:
                with open(os.path.join(self.out_dir, "blobs", name + ".json"), "rb") as f:
                    raw = f.read()
                values = schema.values_from_text(raw)
            except (OSError, ValueError):
                return None
            if not isinstance(values, list) or schema.values_digest(values) != name:
                return None
            return values
        return get

    def keep_blob(self, values):
        """Hold a value vector under its digest (the name blob_getter serves it by): in memory up to
        HOLD_VALUES values, else on disk (_hold). Returns the digest."""
        held = doubles(values)
        digest = schema.values_digest(held)
        self._hold(held, digest)
        return digest

    def _hold(self, held, digest):
        """Keep array('d') `held` under `digest` until the run is judged: in memory up to HOLD_VALUES
        values, else on disk with the sha256 of its bytes in memory (HOLD_VALUES)."""
        with self._hold_lock:
            if len(held) <= HOLD_VALUES:
                self.mem_blobs[digest] = held
                return
            if digest in self.held:
                return
            d = os.path.join(self.out_dir, "held")
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, digest + ".f64")
            self._write_held(path, held)
            self.held[digest] = (path, len(held), hashlib.sha256(memoryview(held)).hexdigest())

    @staticmethod
    def _write_held(path, held):
        """Write `held`'s bytes to `path` through a temporary file created new (O_EXCL, O_NOFOLLOW):
        a file or link already at its name is refused (OSError), never written through."""
        tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
        fd = portable.create_new(tmp, 0o600)
        try:
            with os.fdopen(fd, "wb") as f:
                held.tofile(f)
            portable.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    def drop_held(self):
        """Remove the vectors held on disk (out_dir/held) once nothing reads them: scratch, gigabytes
        on a whole plan, never evidence (the JSON copies under out_dir/blobs are)."""
        self.held.clear()
        shutil.rmtree(os.path.join(self.out_dir, "held"), ignore_errors=True)

    def _read_held(self, name):
        """The array('d') of a vector held on disk, or None when its file is not the regular file of
        the bytes written (size and sha256)."""
        path, n, sha = self.held[name]
        try:
            fd = portable.open_regular(path)
        except OSError:
            return None
        with os.fdopen(fd, "rb") as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_size != 8 * n:
                return None
            got = array("d")
            try:
                got.fromfile(f, n)
            except (EOFError, OSError):
                return None
        if hashlib.sha256(memoryview(got)).hexdigest() != sha:
            return None
        return got

    def _values(self, resp, fpath):
        """The fetched vector as array('d'): from the side file the runner offered (`fpath`; 8 bytes a
        value, little-endian, read bit for bit) or from the response's `values`."""
        n = resp["len"]
        if "file" in resp:
            if not fpath or resp["file"] != fpath:
                raise CellFail(Status.garbage, f"fetch response: file {str(resp['file'])[:120]!r} is not the path "
                                               f"the runner offered")
            values = read_side_file(fpath, n)
        else:
            values = resp.pop("values", None)                  # the response keeps no second copy
            if not isinstance(values, list) or len(values) != n:
                raise CellFail(Status.garbage, "fetch response: values are not a numeric list of the declared length")
            try:
                values = doubles(values)
            except TypeError as e:
                raise CellFail(Status.garbage, f"fetch response: {e}")
        return values

    def _record(self, cell, status, detail, parts, log_path):
        g = cell.graph
        load, tool = parts["load"], parts["tool"]
        values = parts.get("values")
        value = None
        if status == Status.ok and values is not None:
            digest = schema.values_digest(values)
            blob = self.store.put_blob(values) if self.store is not None else self._blob(values, digest)
            value = {"len": len(values), "digest": digest, "summary": _jsonable_summary(summarize(values)),
                     "blob": blob}
        version = (cell.subject_key[:16] if cell.tool.get("kind") == "candidate" else tool.get("version"))
        rec = {
            "v": schema.SCHEMA_VERSION, "key": cell.key, "lane": cell.lane, "status": str(status),
            "detail": detail[:300],
            "subject": {"tool": cell.tool["name"], "version": version, "adapter_rev": cell.adapter_key[:16]},
            "graph": {"id": g["id"], "sha256": g["sha256"], "n": g["n"], "m": g["m"],
                      "loaded_n": load.get("loaded_n"), "loaded_m": load.get("loaded_m"),
                      "loaded_proof": load.get("edge_digest")},
            "measure": {"entry": cell.entry, "fn": parts.get("fn"), "settings": cell.settings,
                        "work": cell.work},
            "value": value, "ref": cell.ref,
            "timing": parts["timing"] if status == Status.ok else None,
            "memory": parts["mem"],
            "host": dict(self.host, calib=self._calib(parts)),
            "run": {"id": self.run_id, "commit": self.commit, "started": _now_iso(), "cache": "miss",
                    "origin_run": None},
        }
        if status != Status.ok:
            rec["log_tail"] = tail(log_path)
        errs = schema.validate_record(rec)
        if errs:                                           # an executor bug must not lose the cell
            rec.update(status="garbage", detail=("record failed schema: " + errs[0])[:300], value=None,
                       timing=None, log_tail=tail(log_path))
        return rec

    def _calib(self, parts):
        c = parts["calib"]
        if not c:
            return None
        return {"sleep_s": c.get("sleep_200ms", {}).get("inner_s"), "spin_s": c.get("spin", {}).get("inner_s"),
                "alloc_kb": c.get("alloc_64mb", {}).get("rss_delta_kb")}

    def _blob(self, values, digest):
        held = doubles(values)
        self._hold(held, digest)
        if digest in self._blobs_written:           # the same values: their file is there
            return digest
        path = os.path.join(self.out_dir, "blobs")
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, digest + ".json"), "w") as f:
            for piece in schema.values_pieces(held):
                f.write(piece)
        self._blobs_written.add(digest)
        return digest
