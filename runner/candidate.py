"""A candidate implementation: a directory outside the runner, passed as --candidate DIR.

    pin.toml         the reference pack the candidate is gated against: tag, commit,
                     refpack_sha256 (and harness_sha256); verify --gate requires it. Optional
                     [sized.<tier>] tables (tag, commit, sha256) pin the sized assets the gate
                     also judges the candidate on (runner.sized; verify --sized)
    candidate.toml   name, protocol = 1, cmd = [...], optional version (a pin the
                     adapter's hello must report), build (an id hello must report
                     as `build`), env (extra variables for the child; not those that the runner sets
                     itself, runner_variables), threads
    entries.toml     [verify]: manifest entry key -> call spec the adapter understands
                     [known]:  known-answer entry -> call spec
                     [randomized]: manifest entry with a seed sample -> call spec (runner.randomized:
                               the call also carries `seeds`, one answer block per seed)
                     [estimates]: manifest entry -> {draws = N}: the answer is an estimate from N random
                               draws and no exact value (runner.estimates). Without it a value is held to
                               the exact side of the entry at that side's precision
                     [sized]:  optional, the candidate's own budget on the sized tier, a size per
                               cost class of sizes/limits.yaml (linear = n + m, paths = n * m,
                               dense = n); a sized row over it, or of a class it does not name, is
                               planned as size_limited and not run. No table: no limit of its own
    overlay.yaml     optional rows beyond the public manifest, written as manifest entries: each
                     oracle key is `<tool>/<entry>` (the row reads that entry's goldens) with
                     `only_on`, and optionally `lines` or `partial`; each key needs a call in
                     entries.toml [verify] (references.load_overlay names what is refused)
    expect/          facts about this candidate, written by the runner's own modes:
                     pins.tsv       the vectors of rows that are not value-checked (--pin)
                     reasons.toml   a reason of the candidate's own on a declared-undefined row (optional)
                     documented.toml per-cell waivers: {fixture, measure, oracle, reason, reading}; `reading` is the
                     difference in a form the runner tests (verify.load_declared); without it, or with
                     one the manifest does not know, the row is unverified, by its author's word
                     declined.toml  kinds of input the candidate does not take, with a reason
                                    (runner.declined): it must refuse them, and such rows are
                                    counted apart as declined
                     rows.toml      per fixture: row count and digest of row ids (--write-expect)
                     known.toml     declarations against the known answers ({graph, measure,
                                    kind = documented | unsupported, reason, and for
                                    documented the candidate's value it is held to})
                     known_rows.toml the known lane's candidate rows: count and digest of
                                    their ids (runner known --write-expect)
                     budget.toml    the most rows of each class that is not value-checked
                                    ([verify] and [known]) the gate allows; [verify]
                                    size_limited caps the sized rows that are not run

What the gate is held to (pin.toml, entries.toml, overlay.yaml and everything under expect/) can be anchored to
a protected copy (`--base DIR`, see anchor_differences): the runner then reads those files from the
copy and fails, naming each difference, when the candidate's own copies differ. A change to them
goes through `--accept-expect-change`, which prints the diff for a human to review. expect/budget.toml
caps the rows of each waiver class (budget_problems).

`cmd` is started once per (candidate, graph) with a scrubbed environment and speaks the
adapter protocol (hello, load, call, fetch, calib) as JSON lines on stdin and stdout; `{dir}`
in it is the candidate directory, written with forward slashes (cmd_arg: Windows opens a path so
written, and a backslash would be an escape where the path sits inside a JSON or TOML string, such
as the replay candidate's --options) and `{python}` the runner's interpreter. The runner never
computes a reference in the candidate's process. A fetch request carries `file`, a path the runner
offers: the adapter may write the vector there (8 bytes a value, little-endian IEEE doubles, read
back bit for bit) and answer {ok, len, file} with that same path, or answer the values inline
({ok, len, values}); a response line is at most runner.run.MAX_LINE bytes (1 GiB), so a long vector
(the sized tier has vectors of 100,000,000 values, which no line can hold) goes in the file. The file must be a
regular file (a link, a FIFO or a device at the path is refused) of exactly 8 * len bytes; the runner
removes whatever file or link is left at the path after every fetch. Inline values are numbers; an
integer is taken only where a double holds it exactly (a protocol-1 clarification: an exact integer
above 2^53 must be sent as a double, or the cell is garbage).

The subject key of a candidate's cells covers its build id and every file of the directory
but expect/, so editing the adapter or the entry map never reuses an old record.
"""
import contextlib
import difflib
import hashlib
import json
import os
import sys
import tomllib

from runner import config, schema

PROTOCOL = 1



def cmd_arg(arg, cand_dir: str, sep: str = os.sep) -> str:
    """One element of a candidate's cmd with `{dir}` and `{python}` substituted. The directory is
    written with forward slashes: on Windows a native path (C:\\Users\\...\\Temp\\tmpx) put inside a
    JSON option reads as escapes (\\U, \\T), so the adapter could not parse its options and died
    before hello (blocked:missing_tool); Windows opens a path written with forward slashes."""
    d = cand_dir.replace(sep, "/") if sep != "/" else cand_dir
    return str(arg).replace("{dir}", d).replace("{python}", sys.executable)


class CandidateError(ValueError):
    pass


@contextlib.contextmanager
def reading(path, whose=None):
    """What goes wrong while the candidate's file `path` is read is a matter of that file: a CandidateError with its name, never a
    traceback that reads as an error of the runner. A file that is not there is the caller's to judge."""
    try:
        yield
    except (FileNotFoundError, CandidateError):
        raise
    except KeyError as e:
        raise CandidateError(f"{path}: an entry has no {e.args[0]!r}") from None
    except (ValueError, TypeError, AttributeError, LookupError, OSError) as e:
        raise CandidateError(f"{path}: {e}") from None


def not_started(rows):
    """Why the candidate never ran, None where it did: every row of its own ended before the adapter could be asked anything (a module
    that is not installed, a cmd that is no program, another build than the one asked for)."""
    rows = list(rows)
    if rows and all(r.outcome == schema.blocked(schema.Status.missing_tool) for r in rows):
        return rows[0].detail
    return None


NOT_STARTED = "the candidate could not be started, which is a matter of its own files (cmd in candidate.toml, the adapter, what it imports): "


class Candidate:
    def __init__(self, path):
        self.dir = os.path.abspath(path)
        meta = _toml(os.path.join(self.dir, "candidate.toml"))
        if meta is None:
            raise CandidateError(f"{self.dir}: no candidate.toml")
        if meta.get("protocol") != PROTOCOL:
            raise CandidateError(f"candidate.toml: protocol {meta.get('protocol')!r}, this runner speaks {PROTOCOL}")
        if not meta.get("name") or not meta.get("cmd"):
            raise CandidateError("candidate.toml: needs name and cmd")
        self.name = str(meta["name"])
        self.cmd = [cmd_arg(a, self.dir) for a in meta["cmd"]]
        self.version = meta.get("version")
        self.build = meta.get("build")
        self.env = {str(k): str(v) for k, v in (meta.get("env") or {}).items()}
        ours = sorted(k for k in self.env if k.upper() in runner_variables())
        if ours:
            raise CandidateError(f"candidate.toml: env sets {', '.join(ours)}, which the runner sets itself (the number of threads a "
                                 "row asks for, and where its own modules stand)")
        self.threads = meta.get("threads", [1])
        ent = _toml(os.path.join(self.dir, "entries.toml")) or {}
        self._map(ent)
        self.sized_caps = _sized_caps(ent)
        self.expect = os.path.join(self.dir, "expect")
        self.overlay = os.path.join(self.dir, OVERLAY)
        self.pin = _toml(os.path.join(self.dir, "pin.toml"))
        self.subject_key = schema.digest_of(["candidate", self.name, self.build, self._files_digest()])
        self.anchored = None

    def _map(self, ent):
        for name in ("verify", "known", "randomized", "estimates"):
            if not isinstance(ent.get(name, {}), dict):
                raise CandidateError(f"entries.toml: [{name}] is a table of measure = call")
        self.verify_entries, self.known_entries = dict(ent.get("verify", {})), dict(ent.get("known", {}))
        self.randomized_entries, self.estimates = dict(ent.get("randomized", {})), dict(ent.get("estimates", {}))

    def _files_digest(self):
        out = []
        for root, dirs, files in os.walk(self.dir):
            dirs[:] = sorted(d for d in dirs if d not in ("expect", "__pycache__") and not d.startswith("."))
            for name in sorted(files):
                p = os.path.join(root, name)
                with open(p, "rb") as f:
                    out.append([os.path.relpath(p, self.dir).replace(os.sep, "/"),
                                hashlib.sha256(f.read()).hexdigest()])
        return out

    def expect_path(self, name):
        return os.path.join(self.expect, name)

    def anchor(self, base):
        """Read what the gate is held to from the protected copy `base` (its pin.toml, entries.toml,
        overlay.yaml and expect/), not from the candidate directory. The caller has checked that the two agree
        (anchor_differences); reading the copy keeps a candidate process that rewrites its own
        directory during the run from changing what it is judged against."""
        base = os.path.abspath(base)
        self.anchored = base
        ent = _toml(os.path.join(base, "entries.toml")) or {}
        self._map(ent)
        self.sized_caps = _sized_caps(ent)
        self.pin = _toml(os.path.join(base, "pin.toml"))
        self.expect = os.path.join(base, "expect")
        self.overlay = os.path.join(base, OVERLAY)

    def tool(self, build=None):
        """The candidate as a plan tool. `build`: an id the adapter's hello must report; it is part
        of the subject key."""
        b = build if build is not None else self.build
        t = {"kind": "candidate", "cmd": list(self.cmd), "version": self.version, "env_lock": "candidate",
             "image": "none", "subject_key": schema.digest_of([self.subject_key, b]), "env": dict(self.env)}
        if b is not None:
            t["build"] = b
        return t

    def fault_tool(self, fault, build=None):
        """The candidate behind runner.adapters.fault_proxy planting `fault` ({"fault": ...})."""
        t = self.tool(build)
        t["cmd"] = [sys.executable, "-P", "-m", "runner.adapters.fault_proxy", "--fault", json.dumps(fault, sort_keys=True),
                    *(["--env", json.dumps(self.env, sort_keys=True)] if self.env else []), "--"] + list(self.cmd)
        t["env"] = {}                       # the proxy is the runner's own process: the candidate's variables go to its child alone
        return t


def is_planted(tool):
    """Whether a tool of a plan is a candidate behind the fault proxy (Candidate.fault_tool)."""
    return "runner.adapters.fault_proxy" in (tool.get("cmd") or ())


def runner_variables():
    """The variables of a child that the runner answers for: a candidate that set them would run every "N threads" row with
    a number of its own, or put another module in the place of the runner's. LC_ALL is not one of them: the runner's "C" is a
    default, and a library whose files are UTF-8 (R reads them in the locale it runs in) has to name another."""
    c = config.load()["children"]
    return {"PYTHONPATH", *c.get("env", {}), *c.get("env_x86_64", {}), *c["thread_vars"]["names"]} - {"LC_ALL"}


def load(path):
    return Candidate(path)


SIZED_CLASSES = ("linear", "paths", "dense")


def _sized_caps(ent):
    """entries.toml [sized] as {cost class: size}, or None when there is no such table."""
    t = ent.get("sized")
    if t is None:
        return None
    if not isinstance(t, dict):
        raise CandidateError("entries.toml: [sized] is a table of cost class = size")
    out = {}
    for k, v in t.items():
        if k not in SIZED_CLASSES or isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            raise CandidateError(f"entries.toml: [sized] {k} = {v!r}: a size per cost class "
                                 f"({', '.join(SIZED_CLASSES)}), a number at least 0")
        out[k] = v
    return out


def _toml(path):
    try:
        with reading(path), open(path, "rb") as f:
            return tomllib.load(f)
    except FileNotFoundError:
        return None


# ------------------------------------------------------------ the anchor

OVERLAY = "overlay.yaml"
ANCHORED = ("pin.toml", "entries.toml", OVERLAY, "expect")


def anchored_files(d):
    """{relative path: bytes} of what the gate is held to in directory `d`: pin.toml, entries.toml,
    overlay.yaml and every file under expect/ (none skipped: a stray file there is a difference too)."""
    out = {}
    for name in ANCHORED:
        p = os.path.join(d, name)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                out[name] = f.read()
        elif os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs.sort()
                for fn in sorted(files):
                    fp = os.path.join(root, fn)
                    with open(fp, "rb") as f:
                        out[os.path.relpath(fp, d).replace(os.sep, "/")] = f.read()
    return out


def anchor_differences(cand_dir, base_dir):
    """[(path, how)] where the candidate's anchored files differ from the protected copy's: how is
    `added` (only in the candidate), `removed` (only in the copy) or `changed`."""
    if not os.path.isdir(base_dir):
        raise CandidateError(f"--base {base_dir}: not a directory")
    a, b = anchored_files(cand_dir), anchored_files(base_dir)
    out = []
    for p in sorted(set(a) | set(b)):
        if p not in b:
            out.append((p, "added"))
        elif p not in a:
            out.append((p, "removed"))
        elif a[p] != b[p]:
            out.append((p, "changed"))
    return out


def anchor_diff_text(cand_dir, base_dir):
    """A unified diff of the anchored files, protected copy (a/) against the candidate (b/): the
    waivers, pins, reasons, budget, row shapes, entry map, overlay rows and pack pin a human reviews before
    --accept-expect-change."""
    a, b = anchored_files(base_dir), anchored_files(cand_dir)
    out = []
    for p in sorted(set(a) | set(b)):
        if a.get(p) == b.get(p):
            continue
        old = a.get(p, b"").decode("utf-8", "replace").splitlines(keepends=True)
        new = b.get(p, b"").decode("utf-8", "replace").splitlines(keepends=True)
        out += difflib.unified_diff(old, new, "a/" + p if p in a else "/dev/null", "b/" + p if p in b else "/dev/null")
    return "".join(x if x.endswith("\n") else x + "\n" for x in out)


# ------------------------------------------------------------ the waiver budget

BUDGET_FILE = "budget.toml"


# The most rows of a pass that may rest on the candidate's own word or value, and that it may decline, as shares of its
# rows. They stand here and not in a candidate's budget, for `verify --gate` and the known-answer lane alike.
OWN_SHARE, DECLINED_SHARE = 0.10, 0.50


def load_budget(cand):
    """expect/budget.toml as {lane: {class: count}} for the lanes it has a table for, or None when
    there is no file."""
    b = _toml(cand.expect_path(BUDGET_FILE))
    if b is None:
        return None
    with reading(cand.expect_path(BUDGET_FILE)):
        return {lane: {str(k): int(v) for k, v in b[lane].items()} for lane in ("verify", "known") if lane in b}


def budget_problems(budget, lane, counts, required=True):
    """The classes of `counts` ({class: n}) over their cap in expect/budget.toml [lane]; a class the
    budget does not name has a cap of 0. No budget for the lane fails when `required`."""
    if budget is None or lane not in budget:
        return [f"expect/{BUDGET_FILE}: no waiver budget for [{lane}] (the most rows of each class the gate allows)"] \
            if required else []
    caps = budget[lane]
    return [f"expect/{BUDGET_FILE}: [{lane}] {cls} = {n} rows, the budget allows {caps.get(cls, 0)}"
            for cls, n in sorted(counts.items()) if n > caps.get(cls, 0)]


def apply_anchor(cand, base, accept=False, emit=print):
    """Hold `cand` to the protected copy `base`. Returns the anchor problems (each a difference;
    empty when the copies agree, after which the candidate reads the copy's files). With `accept`
    the differences are printed as a diff for review and the candidate's own files are used: the
    explicit, separately reviewed way to change what the gate is held to."""
    diffs = anchor_differences(cand.dir, base)
    if not diffs:
        cand.anchor(base)
        if accept:
            emit("accept-expect-change: the anchored files equal the protected copy; nothing to accept")
        return []
    if accept:
        emit("=" * 72)
        emit(f"ACCEPTING A CHANGE TO WHAT THE GATE IS HELD TO ({len(diffs)} files differ from {base}).")
        emit("A human must review this diff of waivers, pins, reasons, budget, row shapes, entries, overlay and pin:")
        for p, how in diffs:
            emit(f"  {how:<8} {p}")
        emit(anchor_diff_text(cand.dir, base).rstrip("\n"))
        emit("=" * 72)
        return []
    return [f"anchor: {p} {how} against the protected copy ({base}); a change to what the gate is held to "
            "needs --accept-expect-change and a review of its diff" for p, how in diffs]
