#!/usr/bin/env python3
"""Whether the last nightly fuzz is green, or failed for a recorded reason.

    python3 scripts/nightly.py check [--branch NAME] [--now ISO-TIME]

The nightly (fuzz.yml, event schedule) runs on main and compares every tool on graphs nobody has seen:
an unknown disagreement there is a finding, and a red nightly that nobody reads is no finding at all.
`check` asks GitHub for the scheduled runs of fuzz.yml and fails unless

    the last one that ended is a success, or its run id has a line in fuzz/nightly.tsv with a reason;
    the last one that ended began within MAX_AGE_DAYS (a night that never runs reports nothing);
    every line of fuzz/nightly.tsv names a run that is among the listed ones and did not succeed, or
        is older than all of them (a line cannot excuse a run that has not happened).

fuzz/nightly.tsv (run, night, reason): one line per red night that has been read. A reason says what the
run found and what became of it (the key added, the fix, the issue); a cancelled night needs one too.

On main a problem fails the job (checks.yml, job nightly: on every push it checks, and when a nightly on
main ends). On another branch it is printed as a warning: a branch does not answer for main's night.
scripts/release_gate.py refuses a release on the same rule. REST through `gh api` only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import artifact  # noqa: E402  (GhApi, REPO)

LIST = ROOT / "fuzz" / "nightly.tsv"
HEADER = "run\tnight\treason"
MAX_AGE_DAYS = 4        # GitHub starts a scheduled run hours late when its queue is long; one night may be lost


def reasons(text: str) -> dict[int, str]:
    """{run id: reason} of fuzz/nightly.tsv; ValueError on a malformed line."""
    out: dict[int, str] = {}
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
    if not lines or lines[0] != HEADER:
        raise ValueError(f"the first line is not {HEADER!r}")
    for ln in lines[1:]:
        f = ln.split("\t")
        if len(f) != 3 or not re.fullmatch(r"\d+", f[0]) or not re.fullmatch(r"\d{4}-\d\d-\d\d", f[1]):
            raise ValueError(f"not `run<TAB>YYYY-MM-DD<TAB>reason`: {ln[:120]!r}")
        if len(f[2].split()) < 4:
            raise ValueError(f"run {f[0]}: no reason (what the night found and what became of it)")
        if int(f[0]) in out:
            raise ValueError(f"run {f[0]} is listed twice")
        out[int(f[0])] = f[2]
    return out


def scheduled(api) -> list[dict]:
    """The scheduled runs of fuzz.yml on main, latest first."""
    got = api.json(f"repos/{artifact.REPO}/actions/workflows/fuzz.yml/runs?event=schedule&branch=main&per_page=50")
    runs = [r for r in got.get("workflow_runs", []) if r.get("event") == "schedule" and r.get("head_branch") == "main"]
    return sorted(runs, key=lambda r: r["created_at"], reverse=True)


def check(runs: list[dict], listed: dict[int, str], now: dt.datetime) -> tuple[list[str], str]:
    """(problems, the line that says what the last night was)."""
    done = [r for r in runs if r.get("status") == "completed"]
    if not done:
        return ["no scheduled run of fuzz.yml on main has ended"], ""
    last, problems = done[0], []
    began = dt.datetime.fromisoformat(last["created_at"].replace("Z", "+00:00"))
    line = f"last nightly fuzz: run {last['id']} of {began:%Y-%m-%d}, {last.get('conclusion')}"
    if last.get("conclusion") != "success":
        why = listed.get(last["id"])
        if why is None:
            problems.append(f"run {last['id']} ({began:%Y-%m-%d}) ended in {last.get('conclusion')} and "
                            f"{LIST.relative_to(ROOT)} records no reason: triage it, then add its line")
        else:
            line += f"; recorded reason: {why}"
    if now - began > dt.timedelta(days=MAX_AGE_DAYS):
        problems.append(f"the last nightly that ended (run {last['id']}) began {began:%Y-%m-%d}, more than "
                        f"{MAX_AGE_DAYS} days ago: the fuzz has not run since")
    by_id, oldest = {r["id"]: r for r in done}, min(r["id"] for r in runs)
    for run in sorted(listed):
        if run in by_id and by_id[run].get("conclusion") == "success":
            problems.append(f"{LIST.relative_to(ROOT)}: run {run} succeeded; remove its line")
        elif run not in by_id and run > oldest:
            problems.append(f"{LIST.relative_to(ROOT)}: run {run} is no scheduled fuzz run on main that ended")
    return problems, line


def state(api, now: dt.datetime | None = None, path: Path = LIST) -> tuple[list[str], str]:
    try:
        listed = reasons(path.read_text())
    except (OSError, ValueError) as e:
        return [f"{path.name}: {e}"], ""
    return check(scheduled(api), listed, now or dt.datetime.now(dt.timezone.utc))


def main(argv=None, api=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("cmd", choices=["check"])
    ap.add_argument("--branch", default="main", help="the branch checked: only on main a problem fails")
    ap.add_argument("--now", default=None)
    a = ap.parse_args(argv)
    now = dt.datetime.fromisoformat(a.now) if a.now else None
    try:
        problems, line = state(api or artifact.GhApi(), now)
    except artifact.Refused as e:
        problems, line = [str(e)], ""
    if line:
        print(line)
    main_ = a.branch == "main"
    for p in problems:
        print(f"::{'error' if main_ else 'warning'} title=nightly fuzz::{p}")
    return 1 if problems and main_ else 0


if __name__ == "__main__":
    sys.exit(main())
