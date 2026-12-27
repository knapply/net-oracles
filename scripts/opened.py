"""A workflow that starts on a list of paths starts on every file its checks read. The list of what they read is
not written by hand: scripts/trace_opens records every file of the repository that a Python program of the job
opens, and the last step of the job holds the workflow's `paths:` to the record. A file that was read and does
not start the workflow fails the job, with its name: a change to it alone would have been judged by nobody.
    python3 scripts/opened.py check WORKFLOW.yml [--record DIR]     # the last step; DIR defaults to $OPENED
    python3 scripts/opened.py write WORKFLOW.yml [--record DIR]     # adds the files that are missing to its `paths:`
What a program other than Python opens is not seen (git's own reading of the tree is not a check's input). A file
that a job reads and that cannot alter its outcome is listed in NOT_INPUT with the reason.
Plants: scripts/tests/test_opened.py."""
import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# {pattern: why a change to it alone does not start the workflow}
NOT_INPUT = {
    "harness/tools/pip_lock.py": "installs the locked packages, whose lock is a path of its own",
    "scripts/opened.py": "this check; scripts/tests/test_opened.py runs on every push",
    "scripts/trace_opens/*": "the record of this check; scripts/tests/test_opened.py runs on every push",
}


def matches(path: str, pattern: str) -> bool:
    """As GitHub reads a path filter: `*` stays in one directory, `**` does not."""
    rx = re.escape(pattern).replace(r"\*\*/", "(?:.*/)?").replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
    return re.fullmatch(rx, path) is not None


def starts(path: str, paths: list[str]) -> bool:
    on = False
    for p in paths:                      # the last pattern that matches decides, `!` takes away
        if matches(path, p.removeprefix("!")):
            on = not p.startswith("!")
    return on


def push_paths(text: str) -> list[str] | None:
    """The path filter of a push, None when every push starts the workflow, [] when none does. Read line by line:
    some jobs have no YAML reader (scripts/tests/test_opened.py holds this to one)."""
    started, at, out = False, [], None                   # the keys above the line, as (indent, key)
    for ln in text.splitlines():
        s = re.sub(r"(^|\s)#.*$", "", ln).rstrip()
        if not s.strip():
            continue
        indent = len(s) - len(s.lstrip())
        at = [(i, k) for i, k in at if i < indent]
        keys = [k for _, k in at]
        if s.strip().startswith("- "):
            if keys == ["on", "push", "paths"]:
                out = (out or []) + [s.strip()[2:].strip().strip("\"'")]
            continue
        key, _, rest = s.strip().partition(":")
        if [*keys, key] == ["on", "push", "paths"] and rest.strip():
            out = [x.strip().strip("\"'") for x in rest.strip(" []").split(",")]
        if [*keys, key] == ["on", "push"]:
            started = True
        at.append((indent, key))
    return out if started else []


def unstarted(read: set[str], paths: list[str] | None) -> list[str]:
    if paths is None:
        return []
    return sorted(f for f in read if not starts(f, paths) and not any(matches(f, p) for p in NOT_INPUT))


def with_paths(text: str, more: list[str]) -> str:
    """The workflow with `more` at the end of the list of its push filter, in the list's own form (one path a line)."""
    lines = text.splitlines(keepends=True)
    at = [i for i, ln in enumerate(lines) if ln.lstrip().startswith("- ")
          and push_paths("".join(lines[:i + 1])) != push_paths("".join(lines[:i]))]
    if not at:
        raise ValueError("no list of paths, one on each line, to add to")
    indent = re.match(r"\s*", lines[at[-1]]).group()
    return "".join(lines[:at[-1] + 1] + [f'{indent}- "{p}"\n' for p in more] + lines[at[-1] + 1:])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "write"))
    ap.add_argument("workflow")
    ap.add_argument("--record", type=Path, default=Path(os.environ.get("OPENED") or "opened"))
    a = ap.parse_args(argv)
    tracked = set(subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.splitlines())
    read = {ln for f in a.record.glob("*.txt") for ln in f.read_text().splitlines()} & tracked
    if not read:
        print(f"PROBLEM no file of the repository on the record {a.record}: the trace did not run")
        return 1
    flow = ROOT / ".github" / "workflows" / a.workflow
    bad = unstarted(read, push_paths(flow.read_text()))
    if a.cmd == "write" and bad:
        flow.write_text(with_paths(flow.read_text(), bad))
        print(f"{a.workflow}: added {', '.join(bad)}")
        return 0
    for f in bad:
        print(f"PROBLEM {a.workflow} reads {f}, and a change to it does not start it (`paths:`)")
    print(f"{a.workflow}: {len(read)} files of the repository read, {len(bad)} that do not start it")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
