#!/usr/bin/env python3
"""The one sanctioned way to download a GitHub Actions artifact of this repository.

    python3 scripts/artifact.py fetch RUN_ID ARTIFACT_NAME --out DIR [--allow-failed]
                                      (--head-sha SHA | --require-main)

An artifact is data written by a workflow run. This tool takes it only from a run that
this repository's own workflows made on this repository's own commits, checks it
against the digest the uploading job printed, and unpacks it as plain data files into
a fresh quarantine directory. It never executes anything from an artifact; readers of
what it unpacks parse data only.

Before downloading (through `gh api`, REST only), the run must satisfy all of:

    repository        the run's repository and head repository are knapply/net-oracles
                      (a run from a fork is refused)
    event             push, schedule or workflow_dispatch (never pull_request or
                      pull_request_target, or any other event)
    workflow          the run's workflow file is one of ALLOWED_WORKFLOWS
    status            completed
    conclusion        success; with --allow-failed also failure (logged), for example a
                      fuzz pack from a run whose only failing step was triage

and the artifact must be the only unexpired artifact of that name in the run, of that
run and repository, within the total size cap.

Origin. The checks above bind an artifact to a run, and a run can be a dispatch on any
branch, whose copy of the workflows and scripts need not be the reviewed one: the digest
proves the transport, not where the code came from. So every fetch is bound to a commit,
and a fetch that names none is refused (`origin`) before the API is asked anything: the
caller says which commit it trusts, `--head-sha SHA` (40 hex digits; a run of any other
commit is refused) or `--require-main` (a run whose commit is not on main, the commit
itself or one of main's ancestors as the API's compare answers, is refused), or both.
The result names the run's `head_sha` and `head_branch`.

Digest. The step that uploads an artifact prints one line, into its job log (and the
job summary), of the form

    artifact-sha256 NAME HEX

where NAME is the artifact's name and HEX the 64 lowercase hex digits of the sha256 of
the artifact's zip (the `artifact-digest` output of actions/upload-artifact). The tool
reads that line from the run's job logs through the API: exactly one digest must be
printed for the name, it must equal the artifact's own `digest` field where the API
gives one, and the downloaded zip must hash to it.

Jobs without a log. A job that was skipped never ran, so it uploaded and printed
nothing: its log is not read. A job that ran but whose log the API no longer serves
(404, for example a runner lost mid-job) cannot be shown not to have printed a
conflicting digest, so it is accepted only when the API records the artifact's digest
(an artifact name is unique in a run, so that record names the one file) and that
digest equals the one printed by a readable job; each such job is named in a warning
and in the result. Any other error reading a log refuses.

Unpacking. Into DIR, which must not exist and must lie outside any git repository:
regular files and directories only (no symlinks or other types), no absolute paths,
drive letters, backslashes or `..`, no duplicate names, no encrypted entries, at most
MAX_FILES files, MAX_FILE_BYTES per file and MAX_TOTAL_BYTES in all (as declared and as
read), every file written 0644 (no execute bits). Where the archive carries
FILES.sha256 ("HEX  PATH" lines, relative to its own directory), every file under that
directory must be listed and match; a NAME.sha256 file next to NAME must match it. Any
refusal removes DIR and names its reason.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import zipfile
from pathlib import Path, PurePosixPath

REPO = "knapply/net-oracles"
ALLOWED_EVENTS = ("push", "schedule", "workflow_dispatch")
ALLOWED_WORKFLOWS = ("fuzz.yml", "packs.yml", "bench.yml", "runner.yml", "oracles.yml", "agreement.yml",
                     "platforms.yml", "catalogue-evidence.yml")
MAX_FILES = 200_000
MAX_FILE_BYTES = 2 * 1024**3
MAX_TOTAL_BYTES = 8 * 1024**3
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}")
LINE_RE = re.compile(r"^(?:﻿)?(?:\d{4}-\d\d-\d\dT[0-9:.]+Z )?artifact-sha256 (\S+) ([0-9a-f]{64})\s*$")


class Refused(Exception):
    """A named reason not to download or not to keep an artifact."""

    def __init__(self, reason: str, detail: str):
        super().__init__(f"{reason}: {detail}")
        self.reason = reason


# ------------------------------------------------------------------ API

class GhApi:
    """REST through `gh api` (GraphQL is not used)."""

    _escape_flag: list[str] | None = None

    def _flags(self) -> list[str]:
        # Newer gh refuses to print a response holding terminal escape sequences (job logs
        # carry ANSI colour codes) unless told to. The bytes are only parsed here, never
        # shown on a terminal, so the flag is passed where this gh knows it.
        if GhApi._escape_flag is None:
            h = subprocess.run(["gh", "api", "--help"], capture_output=True)
            known = b"--allow-escape-sequences" in h.stdout + h.stderr
            GhApi._escape_flag = ["--allow-escape-sequences"] if known else []
        return GhApi._escape_flag

    def raw(self, path: str) -> bytes:
        r = subprocess.run(["gh", "api", *self._flags(), "-H", "Accept: application/vnd.github+json", path],
                           capture_output=True)
        if r.returncode != 0:
            raise Refused("api", f"gh api {path}: {r.stderr.decode(errors='replace').strip()[:300]}")
        return r.stdout

    def json(self, path: str):
        return json.loads(self.raw(path))


def log(msg: str) -> None:
    print(msg, file=sys.stderr)


# --------------------------------------------------------------- checks

def check_run(run: dict, run_id: int, allow_failed: bool) -> None:
    """Refuse a run that is not this repository's own, made by an allowed event and workflow,
    completed and successful (or failed, with allow_failed)."""
    if run.get("id") != run_id:
        raise Refused("run", f"the API returned run {run.get('id')}, asked for {run_id}")
    repo = (run.get("repository") or {}).get("full_name")
    head = (run.get("head_repository") or {}).get("full_name")
    if repo != REPO:
        raise Refused("repository", f"run of {repo!r}, not {REPO}")
    if head != REPO:
        raise Refused("fork", f"run's head repository is {head!r}, not {REPO}")
    event = run.get("event")
    if event not in ALLOWED_EVENTS:
        raise Refused("event", f"run event {event!r}; only {', '.join(ALLOWED_EVENTS)}")
    path = str(run.get("path") or "").split("@", 1)[0]
    if path not in tuple(f".github/workflows/{w}" for w in ALLOWED_WORKFLOWS):
        raise Refused("workflow", f"workflow {path!r} is not one of {', '.join(ALLOWED_WORKFLOWS)}")
    if run.get("status") != "completed":
        raise Refused("status", f"run status {run.get('status')!r}, not completed")
    conclusion = run.get("conclusion")
    if conclusion != "success":
        if allow_failed and conclusion == "failure":
            log(f"allow-failed: run {run_id} concluded failure; taken under --allow-failed")
        else:
            raise Refused("conclusion", f"run conclusion {conclusion!r}"
                          + ("" if allow_failed else " (--allow-failed takes a failed run)"))


def check_origin(api, run: dict, head_sha: str | None, require_main: bool) -> None:
    """Refuse a run of another commit than `head_sha`, and with `require_main` a run whose commit is
    not on main (compare main...SHA: `identical`, or `behind` for an ancestor of main)."""
    sha = str(run.get("head_sha") or "")
    if head_sha is not None and (not re.fullmatch(r"[0-9a-f]{40}", head_sha) or sha != head_sha):
        raise Refused("head_sha", f"run of commit {sha or '(none)'}, not {head_sha}")
    if require_main:
        if not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise Refused("not_on_main", f"the run names no commit ({sha!r})")
        status = api.json(f"repos/{REPO}/compare/main...{sha}").get("status")
        if status not in ("identical", "behind"):
            raise Refused("not_on_main", f"commit {sha} of the run is not on main (compare status {status!r}; "
                          f"branch {run.get('head_branch')!r})")


def pick_artifact(listing: dict, name: str, run: dict) -> dict:
    found = [a for a in listing.get("artifacts", []) if a.get("name") == name]
    if not found:
        raise Refused("no_artifact", f"run {run['id']} has no artifact {name!r}")
    live = [a for a in found if not a.get("expired")]
    if not live:
        raise Refused("expired", f"artifact {name!r} of run {run['id']} has expired")
    if len(live) > 1:
        raise Refused("ambiguous_artifact", f"run {run['id']} has {len(live)} artifacts named {name!r}")
    a = live[0]
    wr = a.get("workflow_run") or {}
    rid = (run.get("repository") or {}).get("id")
    if wr.get("id") != run["id"] or wr.get("repository_id") != rid or wr.get("head_repository_id") != rid:
        raise Refused("fork", f"artifact {name!r} is not of run {run['id']} on {REPO} itself")
    if int(a.get("size_in_bytes") or 0) > MAX_TOTAL_BYTES:
        raise Refused("too_large", f"artifact {name!r} is {a.get('size_in_bytes')} bytes")
    return a


def printed_digest(api, run_id: int, name: str) -> tuple[str, list[str]]:
    """The one digest the run's readable job logs print for the artifact name, and the
    jobs that ran but whose log the API does not serve (404)."""
    seen: dict[str, list[str]] = {}
    missing: list[str] = []
    page = 1
    while True:
        jobs = api.json(f"repos/{REPO}/actions/runs/{run_id}/jobs?filter=latest&per_page=100&page={page}")
        batch = jobs.get("jobs", [])
        for job in batch:
            label = str(job.get("name", job["id"]))
            if job.get("conclusion") == "skipped":
                continue
            try:
                text = api.raw(f"repos/{REPO}/actions/jobs/{job['id']}/logs").decode("utf-8", errors="replace")
            except Refused as e:
                if job.get("status") == "completed" and is_not_found(e):
                    missing.append(label)
                    continue
                raise
            for line in text.splitlines():
                m = LINE_RE.match(line)
                if m and m.group(1) == name:
                    seen.setdefault(m.group(2), []).append(label)
        if len(batch) < 100:
            break
        page += 1
    if not seen:
        raise Refused("no_digest", f"no job of run {run_id} printed 'artifact-sha256 {name} HEX'")
    if len(seen) > 1:
        raise Refused("ambiguous_digest", f"run {run_id} printed {len(seen)} different digests for {name!r}")
    return next(iter(seen)), missing


def is_not_found(e: "Refused") -> bool:
    text = str(e)
    return "HTTP 404" in text or "Not Found" in text


# -------------------------------------------------------------- unpack

def inside_repository(path: Path) -> Path | None:
    for d in (path, *path.parents):
        if (d / ".git").exists():
            return d
    return None


def safe_member(info: zipfile.ZipInfo) -> PurePosixPath | None:
    """The member's relative path, or None for a directory entry; refuses everything else."""
    name = info.filename
    if "\\" in name or "\0" in name:
        raise Refused("zip_path", f"member {name!r}: backslash or NUL in its name")
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        raise Refused("zip_path", f"member {name!r}: absolute path")
    parts = [p for p in name.split("/") if p not in ("", ".")]
    if not parts or ".." in parts:
        raise Refused("zip_path", f"member {name!r}: empty or escapes the directory")
    mode = info.external_attr >> 16
    kind = stat.S_IFMT(mode)
    if kind == stat.S_IFLNK:
        raise Refused("zip_symlink", f"member {name!r} is a symbolic link")
    if info.is_dir():
        if kind not in (0, stat.S_IFDIR):
            raise Refused("zip_type", f"member {name!r} is not a plain directory")
        return None
    if kind not in (0, stat.S_IFREG):
        raise Refused("zip_type", f"member {name!r} is not a plain file (mode {oct(mode)})")
    if info.flag_bits & 0x1:
        raise Refused("zip_encrypted", f"member {name!r} is encrypted")
    return PurePosixPath(*parts)


def unpack(zip_bytes: bytes, out: Path) -> dict[str, str]:
    """Write the zip's files into `out` (which exists and is empty); {relative path: sha256}."""
    hashes: dict[str, str] = {}
    total = 0
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        infos = z.infolist()
        if len(infos) > MAX_FILES:
            raise Refused("zip_count", f"{len(infos)} members, more than {MAX_FILES}")
        plan = []
        lower = set()
        for info in infos:
            rel = safe_member(info)
            if rel is None:
                continue
            key = str(rel)
            if key in hashes or key.lower() in lower:
                raise Refused("zip_duplicate", f"member {key!r} appears twice")
            lower.add(key.lower())
            hashes[key] = ""
            if info.file_size > MAX_FILE_BYTES:
                raise Refused("zip_size", f"member {key!r} declares {info.file_size} bytes")
            total += info.file_size
            if total > MAX_TOTAL_BYTES:
                raise Refused("zip_size", f"members declare more than {MAX_TOTAL_BYTES} bytes in all")
            plan.append((info, rel))
        files = set(hashes)
        for _info, rel in plan:
            for parent in rel.parents:
                if str(parent) != "." and str(parent) in files:
                    raise Refused("zip_path", f"{parent} is both a file and a directory")
        written = 0
        for info, rel in plan:
            dest = out.joinpath(*rel.parts)
            dest.parent.mkdir(parents=True, exist_ok=True, mode=0o755)
            h = hashlib.sha256()
            fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o644)
            with os.fdopen(fd, "wb") as f, z.open(info) as src:
                n = 0
                while chunk := src.read(1 << 20):
                    n += len(chunk)
                    written += len(chunk)
                    if n > MAX_FILE_BYTES or n > info.file_size or written > MAX_TOTAL_BYTES:
                        raise Refused("zip_size", f"member {rel} is larger than declared or than the caps")
                    h.update(chunk)
                    f.write(chunk)
            os.chmod(dest, 0o644)
            hashes[str(rel)] = h.hexdigest()
    return hashes


def read_listing(out: Path, rel: str) -> str:
    p = out.joinpath(*PurePosixPath(rel).parts)
    if p.stat().st_size > 64 * 1024**2:
        raise Refused("files_sha256", f"{rel} is too large to be a listing")
    return p.read_text(encoding="utf-8", errors="replace")


def check_listings(out: Path, hashes: dict[str, str]) -> int:
    """FILES.sha256 (every file under its directory listed and matching) and NAME.sha256 sidecars."""
    checked = 0
    for listing in sorted(p for p in hashes if PurePosixPath(p).name == "FILES.sha256"):
        base = PurePosixPath(listing).parent
        prefix = "" if str(base) == "." else str(base) + "/"
        raise_if = []
        listed = {}
        for line in read_listing(out, listing).splitlines():
            if not line.strip():
                continue
            m = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
            if not m:
                raise Refused("files_sha256", f"{listing}: malformed line {line[:80]!r}")
            rel = m.group(2)
            parts = rel.split("/")
            if rel.startswith("/") or ".." in parts or "\\" in rel:
                raise Refused("files_sha256", f"{listing}: path {rel!r} escapes its directory")
            listed[prefix + rel] = m.group(1)
        under = {p for p in hashes if p.startswith(prefix) and PurePosixPath(p).name != "FILES.sha256"}
        for p in sorted(under - set(listed)):
            raise_if.append(f"{p} not listed in {listing}")
        for p in sorted(set(listed) - under):
            raise_if.append(f"{p} listed in {listing}, missing")
        for p in sorted(set(listed) & under):
            if hashes[p] != listed[p]:
                raise_if.append(f"{p}: sha256 differs from {listing}")
        if raise_if:
            raise Refused("files_sha256", "; ".join(raise_if[:5]) + (" ..." if len(raise_if) > 5 else ""))
        checked += len(listed)
    for side in sorted(p for p in hashes if p.endswith(".sha256") and PurePosixPath(p).name != "FILES.sha256"):
        target = side[: -len(".sha256")]
        if target in hashes:
            words = read_listing(out, side).split()
            if not words or words[0] != hashes[target]:
                raise Refused("files_sha256", f"{target}: sha256 differs from {side}")
            checked += 1
    return checked


# --------------------------------------------------------------- fetch

def fetch(run_id: int, name: str, out: Path, allow_failed: bool = False, api=None,
          head_sha: str | None = None, require_main: bool = False) -> dict:
    api = api or GhApi()
    if not NAME_RE.fullmatch(name):
        raise Refused("name", f"artifact name {name!r} is not of the form {NAME_RE.pattern}")
    out = Path(os.path.abspath(out))
    if os.path.lexists(out):
        raise Refused("out_exists", f"{out} exists; the quarantine directory must be fresh")
    repo_root = inside_repository(out.parent)
    if repo_root is not None:
        raise Refused("out_in_repository", f"{out} is inside the repository at {repo_root}")
    if head_sha is None and not require_main:
        raise Refused("origin", "the fetch names no commit: --head-sha SHA (the reviewed commit the run must be "
                      "of) or --require-main (a run of a commit on main)")
    run = api.json(f"repos/{REPO}/actions/runs/{run_id}")
    check_run(run, run_id, allow_failed)
    check_origin(api, run, head_sha, require_main)
    art = pick_artifact(api.json(f"repos/{REPO}/actions/runs/{run_id}/artifacts?per_page=100&name={name}"), name, run)
    want, missing = printed_digest(api, run_id, name)
    api_digest = art.get("digest")
    if api_digest and api_digest.split(":", 1)[-1] != want:
        raise Refused("digest_mismatch", f"the run printed {want}, the API records {api_digest}")
    if missing:
        if not api_digest:
            raise Refused("log_missing", f"job(s) {', '.join(missing)} of run {run_id} have no log and the API "
                          "records no digest for the artifact, so a conflicting printed digest cannot be ruled out")
        log(f"warning: job(s) {', '.join(missing)} of run {run_id} have no log; accepted because the API's "
            f"digest for {name} equals the printed one")
    data = api.raw(f"repos/{REPO}/actions/artifacts/{art['id']}/zip")
    have = hashlib.sha256(data).hexdigest()
    if have != want:
        raise Refused("digest_mismatch", f"downloaded zip has sha256 {have}, the run printed {want}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.mkdir(mode=0o700)
    try:
        hashes = unpack(data, out)
        checked = check_listings(out, hashes)
    except (Refused, zipfile.BadZipFile, OSError) as e:
        shutil.rmtree(out, ignore_errors=True)
        if isinstance(e, Refused):
            raise
        raise Refused("zip", f"{type(e).__name__}: {e}")
    return {"run": run_id, "artifact": name, "artifact_id": art["id"], "workflow": run.get("path"),
            "event": run.get("event"), "conclusion": run.get("conclusion"), "head_sha": run.get("head_sha"),
            "head_branch": run.get("head_branch"), "on_main": True if require_main else None,
            "sha256": have, "files": len(hashes), "checked_against_listings": checked, "out": str(out),
            "jobs_without_log": missing}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="download, check and unpack one artifact of one run")
    f.add_argument("run_id", type=int)
    f.add_argument("name")
    f.add_argument("--out", required=True, help="a fresh directory outside any git repository")
    f.add_argument("--allow-failed", action="store_true",
                   help="take an artifact of a run that concluded failure (logged)")
    f.add_argument("--head-sha", help="refuse a run of any other commit (40 hex digits); this or --require-main is required")
    f.add_argument("--require-main", action="store_true",
                   help="refuse a run whose commit is not on main (a dispatch on an unmerged branch); "
                   "this or --head-sha is required")
    a = ap.parse_args(argv)
    try:
        print(json.dumps(fetch(a.run_id, a.name, Path(a.out), a.allow_failed, head_sha=a.head_sha,
                               require_main=a.require_main), indent=1))
    except Refused as e:
        print(f"REFUSED {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
