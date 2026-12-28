#!/usr/bin/env python3
"""Whether the last nightly fuzz, and the last run of every other schedule, is green or red for a recorded reason.

    python3 scripts/nightly.py check [--branch NAME] [--now ISO-TIME]

The nightly (fuzz.yml, event schedule) runs on main and compares every tool on graphs nobody has seen:
an unknown disagreement there is a finding, and a red nightly that nobody reads is no finding at all.
`check` asks GitHub for the scheduled runs of fuzz.yml and fails unless

    the last one that ended is a success, or its run id has a line in fuzz/nightly.tsv with a reason;
    the last one that ended began within MAX_AGE_DAYS (a night that never runs reports nothing);
    every line of fuzz/nightly.tsv names a run that is among the listed ones and did not succeed, or
        is older than all of them (a line cannot excuse a run that has not happened).

Every other workflow with a cron is held to the same: its last scheduled run that ended succeeded or has a line in
fuzz/nightly.tsv, and it began within the days its cron allows (`max_age`; a new schedule is counted from the day
in SINCE). A schedule that stops says nothing by itself, GitHub turns one off after 60 days without a push, and a
job past its time limit ends as `cancelled`, not as `failure`.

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
WORKFLOWS = ROOT / ".github" / "workflows"
MAX_AGE_DAYS = 4        # GitHub starts a scheduled run hours late when its queue is long; one night may be lost
WEEKLY_DAYS = 10        # a week and a day's delay (8 days between two runs in December 2026), with the hours a run takes
# the day a schedule was added: it counts until its first run has ended
SINCE = {"mistakes.yml": "2026-12-25", "runner.yml": "2026-12-25"}
CRON = re.compile(r"""(?m)^\s*-\s*cron:\s*["']([^"']+)["']""")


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


def max_age(crons: list[str]) -> int:
    """The days after which the last run of a schedule is too old; ValueError on a cron that is no daily or weekly one."""
    days = []
    for c in crons:
        f = c.split()
        if len(f) != 5 or f[2:4] != ["*", "*"]:
            raise ValueError(f"cron {c!r}: neither daily nor weekly, give it its days in scripts/nightly.py")
        days.append(MAX_AGE_DAYS if f[4] == "*" else WEEKLY_DAYS)
    return min(days)


def schedules(folder: Path = WORKFLOWS) -> dict[str, int]:
    """{workflow file: the days its last scheduled run may be old}, of every workflow with a cron."""
    crons = {p.name: CRON.findall(p.read_text()) for p in sorted(folder.glob("*.yml"))}
    return {name: max_age(c) for name, c in crons.items() if c}


def others(api, listed: dict[int, str], now: dt.datetime, folder: Path = WORKFLOWS, since: dict[str, str] = SINCE) -> tuple[list[str], set[int]]:
    """(problems, the ids of the runs seen) of every schedule but the fuzz's."""
    problems, seen = [], set()
    every = schedules(folder)
    for name in sorted(set(since) - set(every)):
        problems.append(f"{name} has no schedule any more, and SINCE of scripts/nightly.py names it")
    for name, days in every.items():
        if name == "fuzz.yml":
            continue
        began = dt.datetime.fromisoformat(since[name] + "T00:00:00+00:00") if name in since else None
        try:
            runs = scheduled(api, name)
        except artifact.Refused:
            if began is None or now - began > dt.timedelta(days=days):
                raise
            continue                                    # a workflow that main does not have yet
        seen |= {r["id"] for r in runs}
        done = [r for r in runs if r.get("status") == "completed"]
        if done:
            last = done[0]
            began = dt.datetime.fromisoformat(last["created_at"].replace("Z", "+00:00"))
            if last.get("conclusion") != "success" and last["id"] not in listed:
                problems.append(f"{name}: scheduled run {last['id']} ({began:%Y-%m-%d}) ended in {last.get('conclusion')} and "
                                f"{LIST.relative_to(ROOT)} records no reason")
            problems += [f"{LIST.relative_to(ROOT)}: run {r['id']} succeeded; remove its line"
                         for r in done if r["id"] in listed and r.get("conclusion") == "success"]
        if began is None:
            problems.append(f"{name} has a schedule and no scheduled run on main has ended")
        elif now - began > dt.timedelta(days=days):
            problems.append(f"{name}: its last scheduled run on main that ended began {began:%Y-%m-%d}, more than {days} days ago"
                            if done else f"{name}: scheduled since {began:%Y-%m-%d}, and no run has ended in {days} days")
    return problems, seen


def scheduled(api, workflow: str = "fuzz.yml") -> list[dict]:
    """The scheduled runs of a workflow on main, latest first."""
    got = api.json(f"repos/{artifact.REPO}/actions/workflows/{workflow}/runs?event=schedule&branch=main&per_page=50")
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
    now = now or dt.datetime.now(dt.timezone.utc)
    try:
        listed = reasons(path.read_text())
        problems, seen = others(api, listed, now)
    except (OSError, ValueError) as e:
        return [f"{path.name}: {e}"], ""
    fuzz, line = check(scheduled(api), {k: v for k, v in listed.items() if k not in seen}, now)
    return fuzz + problems, line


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
        print(f"::{'error' if main_ else 'warning'} title=scheduled runs::{p}")
    return 1 if problems and main_ else 0


if __name__ == "__main__":
    sys.exit(main())
