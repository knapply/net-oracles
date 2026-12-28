#!/usr/bin/env python3
"""Whether a commit may be released as a reference pack: it is on main, and a run of the `oracles`
workflow reproduced its reference outputs.

    python3 scripts/release_gate.py COMMIT [--allow-unverified REASON]

A pack is cut from the tree of one commit (scripts/refpack.py), and nothing in the build asks
whether that tree's reference outputs were ever reproduced: a file edited by hand, or left stale by
a script that stopped writing it, is packed as it is. The gate holds a release to:

    on main      COMMIT is main's head or one of its ancestors;
    verified     a completed, successful run of oracles.yml on COMMIT (push, schedule or
                 workflow_dispatch) in which every group of the small corpus
                 (scripts/oracle_jobs.py matrix, without the sized ones) and the audit of
                 reference outputs no script wrote (`unwritten`) each concluded success;
    nightly      the last nightly fuzz on main, and the last run of every other schedule, ended green
                 and is not too old, or fuzz/nightly.tsv records the reason of its failure (scripts/nightly.py).

It prints the runs, for the release notes. With `--allow-unverified REASON` a
commit on main without such a run passes, and the line says so with the reason: the release then
states that its reference outputs were not reproduced on that commit. A commit that is not on main
never passes, nor does one after a red nightly, or a red run of another schedule, that nobody has read. REST through `gh api` only.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import artifact  # noqa: E402  (GhApi, REPO)
import nightly  # noqa: E402  (the last nightly fuzz)
import oracle_jobs  # noqa: E402  (the groups)

EVENTS = ("push", "schedule", "workflow_dispatch")
AUDIT = "unwritten"


def small_groups() -> list[str]:
    """The jobs of the small corpus (oracle_jobs.py matrix: the hosted jobs, without the sized ones)."""
    return [g for g in oracle_jobs.jobs() if not g.startswith("sized-")]


def on_main(api, commit: str) -> bool:
    return api.json(f"repos/{artifact.REPO}/compare/main...{commit}").get("status") in ("identical", "behind")


def run_problems(run: dict, jobs: list[dict], groups: list[str]) -> list[str]:
    """Why a run of oracles.yml does not verify its commit (empty when it does)."""
    out = []
    if run.get("event") not in EVENTS:
        out.append(f"event {run.get('event')!r}")
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        out.append(f"status {run.get('status')!r}, conclusion {run.get('conclusion')!r}")
    done = {j.get("name"): j.get("conclusion") for j in jobs}
    for name in [*groups, AUDIT]:
        if done.get(name) != "success":
            out.append(f"job {name}: {done.get(name) or 'not run'}")
    return out


def verifying_run(api, commit: str, groups: list[str]) -> tuple[dict | None, list[str]]:
    """(the first run of oracles.yml that verifies `commit`, why each other run does not)."""
    listing = api.json(f"repos/{artifact.REPO}/actions/workflows/oracles.yml/runs?head_sha={commit}&per_page=100")
    notes = []
    for run in listing.get("workflow_runs", []):
        if run.get("head_sha") != commit:
            continue
        jobs = api.json(f"repos/{artifact.REPO}/actions/runs/{run['id']}/jobs?per_page=100").get("jobs", [])
        bad = run_problems(run, jobs, groups)
        if not bad:
            return run, notes
        notes.append(f"run {run['id']}: " + "; ".join(bad[:4]) + (" ..." if len(bad) > 4 else ""))
    return None, notes or [f"no run of oracles.yml on {commit}"]


def gate(api, commit: str, groups: list[str], unverified: str | None) -> tuple[bool, str]:
    """(pass, the line for the release notes or the refusal)."""
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        return False, f"{commit!r} is not a full commit id"
    if not on_main(api, commit):
        return False, f"{commit} is not on main: a pack is released only from main's history"
    red, night = nightly.state(api)
    if red:
        return False, "scheduled runs: " + "; ".join(red)
    run, notes = verifying_run(api, commit, groups)
    if run is not None:
        return True, (f"{night}\n" f"Reference outputs reproduced on this commit by oracles run {run['id']} "
                      f"({run.get('event')}; every small-corpus group and the unwritten audit succeeded).")
    if unverified and unverified.strip():
        return True, (f"{night}\n" "NOT VERIFIED: no oracles run reproduced the reference outputs on this commit "
                      f"({'; '.join(notes[:3])}). Released all the same: {unverified.strip()}")
    return False, (f"no oracles run verifies {commit}: " + "; ".join(notes[:6])
                   + ". Dispatch oracles (mode verify, every group) on it, or pass --allow-unverified REASON.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("commit")
    ap.add_argument("--allow-unverified", metavar="REASON")
    a = ap.parse_args(argv)
    try:
        ok, line = gate(artifact.GhApi(), a.commit, small_groups(), a.allow_unverified)
    except artifact.Refused as e:
        print(f"REFUSED {e}", file=sys.stderr)
        return 2
    print(line, file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
