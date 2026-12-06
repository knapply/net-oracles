"""A candidate implementation: a directory outside the runner, passed as --candidate DIR.

    pin.toml         the reference pack the candidate is gated against: tag, commit,
                     refpack_sha256 (and harness_sha256); verify --gate requires it
    candidate.toml   name, protocol = 1, cmd = [...], optional version (a pin the
                     adapter's hello must report), build (an id hello must report
                     as `build`), env (extra variables for the child), threads
    entries.toml     [verify]: manifest entry key -> call spec the adapter understands
                     [known]:  known-answer entry -> call spec
    expect/          facts about this candidate, written by the runner's own modes:
                     pins.tsv       value digests of rows that are not value-checked (--pin)
                     reasons.toml   why a declared-undefined row differs from its golden
                     documented.toml per-cell waivers: {fixture, measure, oracle, reason}
                     rows.toml      per fixture: row count and digest of row ids (--write-expect)
                     known.toml     declarations against the known answers ({graph, measure,
                                    kind = documented | unsupported, reason, and for
                                    documented the candidate's value it is held to})
                     known_rows.toml the known lane's candidate rows: count and digest of
                                    their ids (runner known --write-expect)

`cmd` is started once per (candidate, graph) with a scrubbed environment and speaks the
adapter protocol (hello, load, call, fetch, calib) as JSON lines on stdin and stdout; `{dir}`
in it is the candidate directory and `{python}` the runner's interpreter. The runner never
computes a reference in the candidate's process.

The subject key of a candidate's cells covers its build id and every file of the directory
but expect/, so editing the adapter or the entry map never reuses an old record.
"""
import hashlib
import json
import os
import sys
import tomllib

from runner import schema

PROTOCOL = 1


class CandidateError(ValueError):
    pass


class Candidate:
    def __init__(self, path):
        self.dir = os.path.abspath(path)
        try:
            with open(os.path.join(self.dir, "candidate.toml"), "rb") as f:
                meta = tomllib.load(f)
        except FileNotFoundError:
            raise CandidateError(f"{self.dir}: no candidate.toml")
        if meta.get("protocol") != PROTOCOL:
            raise CandidateError(f"candidate.toml: protocol {meta.get('protocol')!r}, this runner speaks {PROTOCOL}")
        if not meta.get("name") or not meta.get("cmd"):
            raise CandidateError("candidate.toml: needs name and cmd")
        self.name = str(meta["name"])
        self.cmd = [str(a).replace("{dir}", self.dir).replace("{python}", sys.executable) for a in meta["cmd"]]
        self.version = meta.get("version")
        self.build = meta.get("build")
        self.env = {str(k): str(v) for k, v in (meta.get("env") or {}).items()}
        self.threads = meta.get("threads", [1])
        try:
            with open(os.path.join(self.dir, "entries.toml"), "rb") as f:
                ent = tomllib.load(f)
        except FileNotFoundError:
            ent = {}
        self.verify_entries = dict(ent.get("verify", {}))
        self.known_entries = dict(ent.get("known", {}))
        self.expect = os.path.join(self.dir, "expect")
        try:
            with open(os.path.join(self.dir, "pin.toml"), "rb") as f:
                self.pin = tomllib.load(f)
        except FileNotFoundError:
            self.pin = None
        self.subject_key = schema.digest_of(["candidate", self.name, self.build, self._files_digest()])

    def _files_digest(self):
        out = []
        for root, dirs, files in os.walk(self.dir):
            dirs[:] = sorted(d for d in dirs if d not in ("expect", "__pycache__") and not d.startswith("."))
            for name in sorted(files):
                p = os.path.join(root, name)
                with open(p, "rb") as f:
                    out.append([os.path.relpath(p, self.dir), hashlib.sha256(f.read()).hexdigest()])
        return out

    def expect_path(self, name):
        return os.path.join(self.expect, name)

    def tool(self, build=None):
        """The candidate as a plan tool. `build`: an id the adapter's hello must report."""
        t = {"kind": "candidate", "cmd": list(self.cmd), "version": self.version, "env_lock": "candidate",
             "image": "none", "subject_key": self.subject_key, "env": dict(self.env)}
        if build is not None or self.build is not None:
            t["build"] = build if build is not None else self.build
        return t

    def fault_tool(self, fault, build=None):
        """The candidate behind runner.adapters.fault_proxy planting `fault` ({"fault": ...})."""
        t = self.tool(build)
        t["cmd"] = [sys.executable, "-P", "-m", "runner.adapters.fault_proxy", "--fault",
                    json.dumps(fault, sort_keys=True), "--"] + list(self.cmd)
        return t


def load(path):
    return Candidate(path)
