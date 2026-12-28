"""The workflows' own shape: every command that decides something is there, runs, and can fail the run.

A check proves something only while a workflow runs it and its failure is seen. A `|| true`, a pipe whose first
program fails unseen, an `if:` that never holds, a step that was cut out: the run stays green and nobody is told.
    python3 scripts/workflow_shape.py check    # .github/required.tsv against the workflows, and the rules below
    python3 scripts/workflow_shape.py write    # list what the workflows run now (kept reasons stay)

.github/required.tsv holds, for every job, each command that calls a program of this repository, the events on
which it runs, and each cron. The events are worked out from the `if:` of the job and of the step, so a condition
that never holds is a command that does not run. A command that is gone, changed or run on fewer events differs
from the list; relisting it is then a loosening that scripts/loosening.py wants a reason for. Always refused:
- a `run:` without pipefail (`defaults: run: shell: bash` at the top of each workflow gives -eo pipefail);
- a failure thrown away (`|| true`, `; true`, `set +e` whose status nobody reads, `continue-on-error` on a step
  whose outcome no later failing step reads) unless the list gives a reason;
- a job or a step that runs on no event;
- a job that publishes although one it needs is red or was cut off by its time limit (GitHub calls that cancelled)
  unless the list gives a reason;
- a check that a red one before it in the same job would hide: from the second check of a job on, the step says
  `if: ${{ !cancelled() }}` or always(); a step that publishes never does.
Plants: scripts/tests/test_workflow_shape.py, and scripts/mistakes.py on the whole tree."""
import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
LIST = ".github/required.tsv"
LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
# a command that calls a program of this repository, or a test runner
OURS = re.compile(r"\b(?:python3?|bash|Rscript|sh)\s+(?:-\w+\s+)*(?:[\w./-]+/)?[\w.-]+(?:\.py|\.sh|\.R)\b"
                  r"|\bpython3?\s+-m\s+(?:unittest|runner|compileall)\b")
# a command that judges: its failure is a finding, not a broken set-up
CHECK = re.compile(r"-m unittest|--check\b|\bselftest\b|golden_audit\.py|schema\.py|\.py (?:sized )?(?:check|trace)\b|mutation_campaign\.py|scripts/parts\.py (?:run|all)"
                   r"|-m runner (?!--)|-m runner\.(?!replay (?:prepare|fixtures))\w+")
PUBLISH = re.compile(r"\bgh release (?:create|upload)\b|\bgit push\b")
SETUP = re.compile(r"pip_lock\.py install|micromamba\.sh|install\.sh|oracle_envs\.sh")
SWALLOW = re.compile(r"(?:\|\|\s*(?:true|:|exit 0|echo\b[^|&;]*)|;\s*(?:true|:|exit 0))\s*(?:;;|\)|$)")
SHELLS = {"bash", "bash -eo pipefail {0}", "python", "python3 {0}"}
MIN_WORDS = 5


# ------------------------------------------------------------------ conditions

class Unknown:
    """A value the file does not tell."""
    def __repr__(self):
        return "?"


U = Unknown()
TOKEN = re.compile(r"\s*(?:(&&|\|\||==|!=|<=|>=|[!()<>,\[\]])|'((?:[^']|'')*)'|(-?\d+(?:\.\d+)?)|([A-Za-z_][\w.*-]*))")


def evaluate(cond, known: dict):
    """The value of an `if:`: True, False or U. `known` gives {name: value or set of possible values}."""
    if isinstance(cond, bool):
        return cond
    text = str(cond).strip()
    text = re.sub(r"^\$\{\{(.*)\}\}$", r"\1", text, flags=re.S)
    toks, at = [], 0
    while text[at:].strip():
        m = TOKEN.match(text, at)
        if not m:
            raise ValueError(f"cannot read the condition {text!r} at {text[at:]!r}")
        toks.append(("op", m[1]) if m[1] else ("lit", m[2].replace("''", "'")) if m[2] is not None
                    else ("lit", float(m[3])) if m[3] else ("name", m[4]))
        at = m.end()
    pos = 0

    def peek(op):
        return pos < len(toks) and toks[pos] == ("op", op)

    def take():
        nonlocal pos
        pos += 1
        return toks[pos - 1]

    def truth(v):
        return U if v is U or isinstance(v, set) else bool(v)

    def either():
        v = both()
        while peek("||"):
            take()
            w, t = both(), truth(v)
            v = v if t is True else w if t is False else (True if truth(w) is True else U)
        return v

    def both():
        v = compare()
        while peek("&&"):
            take()
            w, t = compare(), truth(v)
            v = w if t is True else v if t is False else (False if truth(w) is False else U)
        return v

    def compare():
        v = unary()
        for op in ("==", "!="):
            if peek(op):
                take()
                w = unary()
                if U in (v, w):
                    return U
                a, b = (x if isinstance(x, set) else {x} for x in (v, w))
                plain = lambda xs: {f"{x:g}" if isinstance(x, float) else str(x).lower() for x in xs}
                same = False if not plain(a) & plain(b) else True if len(a) == len(b) == 1 else U
                return same if op == "==" or same is U else not same
        return v

    def unary():
        if peek("!"):
            take()
            t = truth(unary())
            return U if t is U else not t
        if peek("("):
            take()
            v = either()
            take()
            return v
        kind, x = take()
        if kind == "op":
            raise ValueError(f"cannot read the condition {text!r}")
        if kind == "lit":
            return x
        if peek("("):
            take()
            args = []
            while not peek(")"):
                args.append(either())
                if peek(","):
                    take()
            take()
            return {"always": True, "success": True, "cancelled": False}.get(x, U)
        return {"true": True, "false": False}.get(x, known.get(x, U))

    v = truth(either())
    if pos != len(toks):
        raise ValueError(f"cannot read the condition {text!r}")
    return v


def triggers(d: dict) -> dict:
    on = d.get("on", d.get(True)) or {}
    return on if isinstance(on, dict) else {k: None for k in ([on] if isinstance(on, str) else on)}


def events_of(cond, events, matrix) -> list[str]:
    out = []
    for ev in events:
        known = {"github.event_name": ev, **matrix}
        if evaluate(cond, known) is not False:
            out.append(ev)
    return out


def matrix_of(job: dict) -> dict:
    m = (job.get("strategy") or {}).get("matrix")
    if not isinstance(m, dict):
        return {}
    more = {k for x in m.get("include") or [] if isinstance(x, dict) for k in x} if isinstance(m.get("include"), list) else set()
    return {f"matrix.{k}": {str(x) for x in v} for k, v in m.items()
            if k not in ("include", "exclude") and k not in more and isinstance(v, list) and all(isinstance(x, (str, int)) for x in v)}


# ------------------------------------------------------------------ commands

def lines(run: str) -> list[str]:
    """The lines of a script that run: continued ones joined, comments and here-documents out."""
    out, end = [], None
    for ln in re.sub(r"\\\n\s*", "", run).splitlines():
        s = " ".join(ln.split())
        if end:
            end = None if s == end else end
            continue
        s = re.sub(r"\s#\s.*$", "", s).strip()
        if s and not s.startswith("#"):
            out.append(s)
            m = re.search(r"<<-?\s*['\"]?(\w+)", s)
            end = m and m[1]
    return out


def dead(ls: list[str]) -> list[str]:
    """Lines that follow `exit 0` at the outer level or stand under `if false`."""
    out, depth, off = [], 0, False
    for s in ls:
        if re.match(r"(if|while) (false|\[ 0 = 1 \])\b", s):
            out.append(s)
        if off:
            out.append(s)
        depth += len(re.findall(r"(?:^|; )(?:if|for|while|case)\b", s)) - len(re.findall(r"(?:^|; |\s)(?:fi|done|esac)\b", s))
        off |= depth <= 0 and bool(re.fullmatch(r"exit(?: 0)?", s))
    return out


def read_by_failure(steps: list, i: int) -> bool:
    """A later step of the job reads the outcome of step i and can fail on it."""
    sid = steps[i].get("id")
    if not sid:
        return False
    want = re.compile(rf"steps\.{re.escape(sid)}\.outcome")
    return any(want.search(str(s.get("if", "")) + str(s.get("env", "")) + str(s.get("run", ""))) and
               re.search(r"\bexit [1-9]|\bexit \"?\$|sys\.exit", str(s.get("run", ""))) and not s.get("continue-on-error")
               for s in steps[i + 1:])


def needs_of(job) -> list[str]:
    return [job["needs"]] if isinstance(job.get("needs"), str) else list(job.get("needs") or [])


def runs_after(job, results: dict[str, str]) -> bool:
    """Whether the job may start after the jobs of `results` ended so. Without always() or cancelled() in its
    condition GitHub starts it only when every job it needs succeeded."""
    if not re.search(r"always\(\)|cancelled\(\)", str(job.get("if", ""))):
        return not set(needs_of(job)) & set(results)
    return evaluate(job["if"], {f"needs.{j}.result": r for j, r in results.items()}) is not False


def ended(jobs: dict, need: str, end: str) -> dict[str, str]:
    """What the end of one job makes of the others: those that cannot start after it are skipped."""
    out, more = {need: end}, True
    while more:
        new = {j: "skipped" for j, job in jobs.items() if j not in out and set(needs_of(job)) & set(out) and not runs_after(job, out)}
        out, more = {**out, **new}, bool(new)
    return out


# ------------------------------------------------------------------ one workflow

def shape(name: str, text: str) -> tuple[list[tuple], list[tuple]]:
    """(rows of the list [(workflow, job, events, command)], faults [(key or None, sentence)]).
    A fault with a key may stand in the list with a reason."""
    d = yaml.load(text, Loader=LOADER)
    on = triggers(d)
    rows = [(name, "-", "schedule", f"cron {c['cron']}") for c in on.get("schedule") or []]
    faults = []

    def shell_of(x):
        return ((x.get("defaults") or {}).get("run") or {}).get("shell")

    for j, job in (d.get("jobs") or {}).items():
        where = f"{name}: job {j}"
        matrix = matrix_of(job)
        events = events_of(job.get("if", True), on, matrix)
        if not events:
            faults.append((None, f"{where} runs on no event: if: {job['if']}"))
        if any(PUBLISH.search(x) for s in job.get("steps") or [] for x in lines(s.get("run", ""))):
            for need in needs_of(job):
                for end in ("cancelled", "failure"):            # GitHub calls a job cut off by its limit cancelled
                    if runs_after(job, ended(d["jobs"], need, end)):
                        faults.append(((name, j, f"{need} {end}"), f"{where} publishes although the job {need} it needs ended in {end}"))
        if job.get("continue-on-error"):
            faults.append(((name, j, "continue-on-error"), f"{where}: continue-on-error, a red job leaves the run green"))
        steps, before = job.get("steps") or [], None
        for i, s in enumerate(steps):
            label = s.get("name") or s.get("id") or (s.get("uses") or "").split("@")[0] or lines(s.get("run", ""))[0]
            here = f"{where}, step {label!r}"
            on_step = events_of(s.get("if", True), events, matrix)
            if events and not on_step:
                faults.append((None, f"{here} runs on no event: if: {s['if']}"))
            soft = bool(s.get("continue-on-error"))
            if soft and not read_by_failure(steps, i):
                faults.append(((name, j, f"continue-on-error: {label}"), f"{here}: continue-on-error, and no later step fails on its outcome"))
            if "run" not in s:
                continue
            shell = s.get("shell") or shell_of(job) or shell_of(d)
            if shell not in SHELLS:
                faults.append((None, f"{here} runs without pipefail (shell: {shell or 'none given'}): the first program of a pipe fails unseen"))
            ls = lines(s["run"])
            for x in ls:
                if SWALLOW.search(x) or OURS.search(x) and re.search(r";\s*echo\b", x):
                    faults.append(((name, j, x), f"{here}: a failure is thrown away: {x}"))
                if re.search(r"set \+o pipefail", x):
                    faults.append((None, f"{here} turns pipefail off"))
            for k, x in enumerate(ls):
                if re.match(r"set \+e\b", x) and not any(re.search(r"\$\?|PIPESTATUS", y) for y in ls[k:]):
                    faults.append((None, f"{here}: `set +e`, and no line reads a status after it"))
            for x in dead(ls):
                faults.append((None, f"{here}: a line that never runs: {x}"))
            ours = [x for x in ls if OURS.search(x)]
            rows += [(name, j, ",".join(sorted(on_step)), x) for x in ours]
            if any(PUBLISH.search(x) for x in ls):
                if re.search(r"always\(\)|cancelled\(\)", str(s.get("if", ""))):
                    faults.append((None, f"{here} publishes although a step before it is red"))
            elif any(CHECK.search(x) and not SETUP.search(x) for x in ours):
                if before and not re.search(r"always\(\)|!\s*cancelled\(\)", str(s.get("if", ""))):
                    faults.append((None, f"{here} does not run when {before!r} before it is red: if: ${{{{ !cancelled() }}}}"))
                before = before or label
    return rows, faults


def read_list(root: Path) -> list[list[str]]:
    p = root / LIST
    return [(ln + "\t\t\t\t").split("\t")[:5] for ln in p.read_text().splitlines()[1:] if ln and ln[0] != "#"] if p.exists() else []


def survey(root: Path):
    rows, faults = [], []
    for p in sorted((root / ".github" / "workflows").glob("*.yml")):
        r, f = shape(p.name, p.read_text())
        rows += r
        faults += f
    return sorted(set(rows)), faults


def problems(root: Path) -> list[str]:
    rows, faults = survey(root)
    listed = read_list(root)
    excused = {(w, j, c): why for w, j, ev, c, why in listed if ev == "may fail"}
    out = [f"{s}{'' if k is None else ' (the list has no reason for it)'}" for k, s in faults
           if k is None or len(excused.get(k, "").split()) < MIN_WORDS]
    have, want = set(rows), {(w, j, ev, c) for w, j, ev, c, _ in listed if ev != "may fail"}
    out += [f"{w}: job {j} no longer runs on {ev}: {c}" for w, j, ev, c in sorted(want - have)]
    out += [f"{w}: job {j} runs on {ev or 'no event'} and is not listed: {c}" for w, j, ev, c in sorted(have - want)]
    keys = {k for k, _ in faults if k}
    out += [f"{LIST}: a reason for what no workflow holds: {w}, {j}: {c}" for w, j, c in sorted(set(excused) - keys)]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "write"))
    a = ap.parse_args(argv)
    if a.cmd == "write":
        rows, faults = survey(ROOT)
        why = {(w, j, c): y for w, j, ev, c, y in read_list(ROOT) if ev == "may fail"}
        soft = sorted({k for k, _ in faults if k})
        text = "workflow\tjob\ton\tcommand\twhy it may fail unseen\n"
        text += "".join("\t".join(r) + "\n" for r in rows)
        text += "".join(f"{w}\t{j}\tmay fail\t{c}\t{why.get((w, j, c), '')}\n" for w, j, c in soft)
        (ROOT / LIST).write_text(text)
        print(f"{LIST}: {len(rows)} commands and crons, {len(soft)} that may fail")
        return 0
    bad = problems(ROOT)
    for b in bad:
        print("PROBLEM " + b)
    print(f"{len(read_list(ROOT))} rows of {LIST}, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
