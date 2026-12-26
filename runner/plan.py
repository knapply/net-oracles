"""Planner: expand a plan spec into cells with keys.

Pure except for reading the adapter files and git trees that go into keys.

    candidate   = H(git tree of the candidate's source paths, build profile), or the
                  key its loader computed from the candidate directory (runner.candidate)
    tool_key    = H(tool, version, environment lock hash, image digest, options, env)
    adapter_key = H(host file, tool module file, protocol version)
    cell key    = H(v, lane, subject key, adapter_key, graph sha256, entry, settings,
                    work, [bench lane: machine, pool, cpus, threads])

A plan spec is JSON-able:

    {"tools":  {name: {kind, module, version, options, env_lock, image, python, cmd, env, file}},
     "graphs": {id: {path, sha256, n, m, directed, weighted, degree_digest?}},
     "rows":   [{id, lane, judge, tool, graph, entry, settings, work, loops, calls, calib,
                 limits, exclusive, ref, others, baseline, tol, documented, documented_value,
                 allow_unsupported,
                 undefined, canary, expect, flags}]}

`ref`, each of `others` and `baseline` are either {"value": [...]} (an exact
known answer) or a cell override ({"tool": ..., "entry": ..., ...} applied on the
row's own fields) that is planned as a reference cell.
"""
import dataclasses
import hashlib
import importlib.util
import os
import subprocess

from runner import config, schema

HOST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "adapters", "host.py")


class PlanError(ValueError):
    pass


# verify and known compare values, bench times, none plans a records-only cell (never a pass)
JUDGE_KINDS = ("verify", "known", "bench", "none", "randomized")


def H(*parts):
    return schema.digest_of(list(parts))


def _file_digest(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError as e:
        raise PlanError(f"adapter file unreadable: {path}: {e}")


def _git(repo, *args):
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True,
                       env={"PATH": config.env("PATH") or "/usr/bin:/bin", "LC_ALL": "C"})
    return r.returncode, r.stdout


def source_key(repo, paths, profile="release"):
    """Hash of the git trees of a candidate's source paths at HEAD of `repo`, plus
    the build profile. A path with uncommitted changes contributes the hash of its
    diff, so an edited working tree cannot reuse a committed tree's records."""
    parts = []
    for p in paths:
        rc, out = _git(repo, "rev-parse", f"HEAD:{p}")
        tree = out.strip() if rc == 0 else "absent"
        rc, diff = _git(repo, "diff", "HEAD", "--", p)
        rc2, untracked = _git(repo, "ls-files", "--others", "--exclude-standard", "--", p)
        dirty = ""
        if diff.strip() or untracked.strip():
            dirty = hashlib.sha256((diff + "\0" + untracked).encode()).hexdigest()
            for f in untracked.split():
                dirty += _file_digest(os.path.join(repo, f))
        parts.append([p, tree, dirty])
    return H("candidate", parts, profile)


def tool_key(tool):
    return H("tool", tool.get("name"), tool.get("version"), tool.get("env_lock"), tool.get("image"),
             tool.get("options") or {}, tool.get("env") or {})


def tool_files(tool):
    if tool.get("file"):
        return [tool["file"]]
    if tool.get("cmd"):
        return []
    mod = tool.get("module")
    if not mod:
        raise PlanError(f"tool {tool.get('name')}: no module, file or cmd")
    spec = importlib.util.find_spec(mod)
    if spec is None or not spec.origin or not os.path.isfile(spec.origin):
        raise PlanError(f"tool {tool.get('name')}: module {mod} not found")
    return [spec.origin]


def adapter_key(tool):
    files = tool_files(tool)
    cmd = tool.get("cmd")
    return H("adapter", _file_digest(HOST_FILE) if not cmd else None, [_file_digest(f) for f in files],
             cmd, tool.get("options") or {}, schema.PROTOCOL_VERSION)


@dataclasses.dataclass
class Cell:
    id: str
    key: str
    lane: str
    tool: dict
    graph: dict
    entry: str
    settings: dict
    work: dict
    loops: int = 1
    calls: int = 1
    calib: tuple = ()
    limits: dict = dataclasses.field(default_factory=dict)
    exclusive: bool = False
    ref: dict | None = None          # {kind, id, independence, digest} copied into the record
    role: str = "subject"
    subject_key: str = ""
    adapter_key: str = ""

    def spec(self):
        return dataclasses.asdict(self)


@dataclasses.dataclass
class Judgement:
    id: str
    kind: str                         # verify | known | bench | none
    subject: str                      # cell key
    ref: dict | None = None           # {"cell": key} | {"value": [...]} | None
    others: list = dataclasses.field(default_factory=list)
    baseline: str | None = None       # cell key (bench)
    tol: dict = dataclasses.field(default_factory=dict)
    documented: str | None = None
    documented_value: list | None = None  # known lane: the value a documented cell is held to
    allow_unsupported: bool = False
    undefined: bool = False
    canary: bool = False
    expect: str | None = None
    flags: dict = dataclasses.field(default_factory=dict)
    threads: int = 1


@dataclasses.dataclass
class Plan:
    cells: list
    judgements: list

    def cell(self, key):
        for c in self.cells:
            if c.key == key:
                return c
        raise KeyError(key)

    @property
    def required(self):
        return len(self.judgements)


def _need_graph(g, gid):
    for f in (("sha256", "n", "m") if (g.get("path") in (None, "") and g.get("source")) else ("path", "sha256", "n", "m")):
        if g.get(f) in (None, ""):
            raise PlanError(f"graph {gid}: no {f}; a graph without a checksum cannot be planned"
                            if f == "sha256" else f"graph {gid}: no {f}")
    out = {"id": gid, "path": g.get("path"), "sha256": g["sha256"], "n": int(g["n"]), "m": int(g["m"]),
           "directed": bool(g.get("directed", False)), "weighted": bool(g.get("weighted", False)),
           "degree_digest": g.get("degree_digest"), "edge_digest": g.get("edge_digest"), "format": g.get("format")}
    for extra in ("source", "params", "seed", "edges", "type"):   # shapes of the known-answer adapters; the mode of each node
        if g.get(extra) is not None:
            out[extra] = g[extra]
    return out


class _Ctx:
    def __init__(self, spec, host_ctx, candidate=None):
        self.tools = spec.get("tools", {})
        self.graphs = {gid: _need_graph(g, gid) for gid, g in spec.get("graphs", {}).items()}
        self.host = host_ctx or {}
        self._candidate = candidate
        self._akeys = {}

    def subject_key(self, tool):
        if tool.get("kind") == "candidate":
            # a fixed key for the run (tests), else the key the candidate's loader computed
            k = self._candidate or tool.get("subject_key")
            if not k:
                raise PlanError(f"candidate {tool.get('name')}: no subject key")
            return k
        return tool_key(tool)

    def adapter_key(self, tool):
        k = tool["name"]
        if k not in self._akeys:
            self._akeys[k] = adapter_key(tool)
        return self._akeys[k]


def host_context(cfg=None):
    import platform
    cfg = cfg or config.load()
    from runner import portable
    return {"machine": platform.node(), "pool": cfg["pool"]["name"], "cpus": portable.usable_cpus()}


def cell_key(lane, subject_key, akey, graph_sha, entry, settings, work, host=None, threads=None):
    parts = [schema.SCHEMA_VERSION, lane, subject_key, akey, graph_sha, entry, settings, work]
    if lane == "bench":
        host = host or {}
        parts.append([host.get("machine"), host.get("pool"), host.get("cpus"), threads])
    return H("cell", *parts)


def _build_cell(ctx, row, role, ref=None):
    tname = row.get("tool")
    if tname not in ctx.tools:
        raise PlanError(f"row {row.get('id')}: unknown tool {tname!r}")
    tool = dict(ctx.tools[tname], name=tname)
    gid = row.get("graph")
    if gid not in ctx.graphs:
        raise PlanError(f"row {row.get('id')}: unknown graph {gid!r}")
    graph = ctx.graphs[gid]
    settings, work = row.get("settings") or {}, row.get("work") or {}
    lane = row["lane"]
    if lane not in schema.LANES:
        raise PlanError(f"row {row.get('id')}: unknown lane {lane!r}")
    skey, akey = ctx.subject_key(tool), ctx.adapter_key(tool)
    # the edge-list checksum does not cover isolated nodes: n and the flags are part of the graph identity
    key = cell_key(lane, skey, akey, [graph["sha256"], graph["n"], graph["directed"], graph["weighted"]],
                   row["entry"], settings, work, ctx.host,
                   work.get("threads"))
    return Cell(id=row["id"], key=key, lane=lane, tool=tool, graph=graph, entry=row["entry"],
                settings=settings, work=work, loops=int(row.get("loops", 1)), calls=int(row.get("calls", 1)),
                calib=tuple(row.get("calib", ())), limits=dict(row.get("limits") or {}),
                exclusive=bool(row.get("exclusive", False)), ref=ref, role=role,
                subject_key=skey, adapter_key=akey)


def expand(spec, host_ctx=None, candidate=None):
    """Expand a plan spec into a Plan. Cells are unique by key; a cell planned
    both as subject and as reference stays a subject."""
    ctx = _Ctx(spec, host_ctx, candidate)
    cells, judgements, by_key = [], [], {}
    ids = set()

    def add(cell):
        have = by_key.get(cell.key)
        if have is None:
            by_key[cell.key] = cell
            cells.append(cell)
            return cell
        if cell.role == "subject":
            have.role = "subject"
        if cell.ref and not have.ref:
            have.ref = cell.ref
        return have

    def ref_cell(row, desc, role="reference"):
        if "value" in desc:
            return {"value": [float(x) for x in desc["value"]]}, None
        sub = dict(row, **{k: v for k, v in desc.items() if k not in ("independence",)})
        sub["id"] = desc.get("id") or f"{row['id']}~ref:{desc.get('tool', row['tool'])}:{sub['entry']}"
        c = add(_build_cell(ctx, sub, role))
        return {"cell": c.key}, c

    for row in spec.get("rows", []):
        if row.get("id") in ids:
            raise PlanError(f"duplicate row id {row.get('id')!r}")
        ids.add(row.get("id"))
        row = dict(row)
        if row.get("judge") not in JUDGE_KINDS:
            # a row with no comparison would pass on its status alone
            raise PlanError(f"row {row.get('id')!r}: `judge` must be one of {', '.join(JUDGE_KINDS)}, "
                            f"not {row.get('judge')!r}")
        kind = row["judge"]
        ref_info = None
        j_ref, j_others, j_base = None, [], None
        if row.get("ref"):
            d = row["ref"]
            j_ref, rc = ref_cell(row, d)
            ref_info = {"kind": "known" if "value" in d else "cell",
                        "id": d.get("id") or row["id"], "independence": d.get("independence"),
                        "digest": schema.values_digest(d["value"]) if "value" in d else None}
        subject = add(_build_cell(ctx, row, "subject", ref_info))
        for d in row.get("others", []):
            o, _ = ref_cell(row, d)
            j_others.append(o)
        if row.get("baseline"):
            b, bc = ref_cell(row, row["baseline"])
            j_base = b.get("cell")
        judgements.append(Judgement(
            id=row["id"], kind=kind, subject=subject.key, ref=j_ref, others=j_others, baseline=j_base,
            tol=row.get("tol") or {}, documented=row.get("documented"),
            documented_value=row.get("documented_value"),
            allow_unsupported=bool(row.get("allow_unsupported", False)), undefined=bool(row.get("undefined")),
            canary=bool(row.get("canary")), expect=row.get("expect"), flags=row.get("flags") or {},
            threads=int((row.get("work") or {}).get("threads", 1))))
    return Plan(cells, judgements)


def cached_keys(plan, store):
    """Keys of planned cells that the store already holds (valid records only)."""
    return {c.key for c in plan.cells if store.get(c.key) is not None}


def audit_sample(keys, seed, fraction):
    """Seeded sample of cached keys to re-execute: ceil(fraction * n), at least one when n > 0."""
    import math
    import random
    keys = sorted(keys)
    if not keys or fraction <= 0:
        return []
    k = min(len(keys), max(1, math.ceil(fraction * len(keys))))
    return sorted(random.Random(str(seed)).sample(keys, k))
