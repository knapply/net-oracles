#!/usr/bin/env python3
"""Known oracle bugs of the fuzz lane against the manifest.

    python3 scripts/known_bugs.py check    # fail on an oracle-bug key the manifest does not carry, unless listed
    python3 scripts/known_bugs.py list     # the lines of the list, from the tree

A key of class `oracle_bug` in fuzz/known/oracle_bugs.toml says that a tool, or the script that
feeds it, gives a wrong value for a measure on some inputs. Where that tool is an oracle of that
measure, its reference outputs are planned and judged from the manifest, which must say so too: the
oracle's block declares where it differs or has no answer (`differs_when`, `differs_on`,
`undefined_when`, `undefined_on`) or that the row waits for the finding (`pending_on`). Otherwise a
new fixture that meets the input is planned against a value known to be wrong, and nothing says so.

The keys whose oracle block declares nothing are listed in fuzz/known/undeclared_in_manifest.tsv
(entry, tool, why), which may only shrink: `check` fails on a key that is not declared and not
listed, on a listed key that is declared by now (or gone), and on a line without a reason.

Scope. Every key of fuzz/known/*.toml, of any class, has to say what it excuses: `when` (graph
tags), `against` (the sides it is known to disagree with) or `within` (the size of the
disagreement). A key with none of them excuses every disagreement of the tool on the measure, at
any size, and is refused, here and where the keys are read (fuzz/triage.py load_known,
scripts/agreement.py load_known); no list excuses one. A key for every side (`tool = "*"`) needs
`when` or `within`, since `against` names sides other than the tool. A key of class `harness`
whose `what` gives rounding as the cause (the words of ROUNDING) carries `within`: the bound
derived from that cause, so a disagreement that outgrows it is no longer known.
"""
from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ROOT / "fuzz" / "known" / "oracle_bugs.toml"
LIST = ROOT / "fuzz" / "known" / "undeclared_in_manifest.tsv"
HEADER = "entry\ttool\tgap\twhy"
DECLARES = ("differs_when", "differs_on", "undefined_when", "undefined_on", "pending_on")


ROUNDING = re.compile(r"\bround(?:s|ed|ing)?\b|floating[- ]point|cancellation", re.I)
SCOPES = ("when", "against", "within")


def scope_problem(k: dict) -> str:
    """Why a known key says too little about what it excuses, or ''. Read by every loader of
    the keys, so an unscoped key cannot be used."""
    if not any(k.get(s) for s in SCOPES):
        return "no when, against or within: it would excuse every disagreement of the tool on the measure"
    if k.get("tool") == "*" and not (k.get("when") or k.get("within")):
        return "a key for every side needs when or within (against names sides other than the tool)"
    return ""


def scope_problems(keys: list[dict]) -> list[str]:
    out = []
    for k in keys:
        q = f"{k.get('entry')} / {k.get('tool')} ({k.get('group', '-')})"
        why = scope_problem(k)
        if why:
            out.append(f"{q}: {why}")
        elif k.get("class") == "harness" and not k.get("within") and ROUNDING.search(k.get("what", "")):
            out.append(f"{q}: a harness key that gives rounding as the cause needs within, the bound that cause "
                       "allows")
    return out


def gaps(keys: list[dict], entries: dict) -> set[tuple[str, str, str]]:
    """(entry, tool, `undeclared`) for every oracle-bug key whose tool is an oracle of the entry
    with a block that declares nothing."""
    out = set()
    for k in keys:
        if k.get("class") != "oracle_bug":
            continue
        block = ((entries.get(k["entry"]) or {}).get("oracles") or {}).get(k["tool"])
        if isinstance(block, dict) and not any(block.get(d) for d in DECLARES):
            out.add((k["entry"], k["tool"], "undeclared"))
    return out


def load_list(path: Path) -> dict[tuple[str, str, str], str]:
    out = {}
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip() and not line.startswith("#") and line != HEADER:
                e, t, g, why = (line.split("\t") + ["", "", ""])[:4]
                out[(e, t, g)] = why
    return out


def check(keys: list[dict], entries: dict, listed: dict) -> list[str]:
    found = gaps(keys, entries)
    say = {"undeclared": "the manifest block of the tool declares nothing for it (differs_when, differs_on, "
                         "undefined_when, undefined_on or pending_on)"}
    problems = [f"{e} / {t}: known oracle bug, and {say[g]}; not in {LIST.name}"
                for e, t, g in sorted(found) if (e, t, g) not in listed]
    problems += [f"{LIST.name}: {e} / {t} / {g} no longer applies; remove the line"
                 for e, t, g in sorted(listed) if (e, t, g) not in found]
    problems += [f"{LIST.name}: {e} / {t} / {g} has no reason" for (e, t, g), why in sorted(listed.items())
                 if not why.strip()]
    return problems


def all_keys(kdir: Path = KEYS.parent) -> list[dict]:
    out = []
    for p in sorted(kdir.glob("*.toml")):
        out += tomllib.loads(p.read_text()).get("key", [])
    return out


def _live() -> tuple[list[dict], dict]:
    sys.path.insert(0, str(ROOT / "scripts"))
    import oracle_jobs
    with open(KEYS, "rb") as f:
        return tomllib.load(f).get("key", []), oracle_jobs.entries()


def main(argv: list[str]) -> int:
    keys, entries = _live()
    if not entries:
        print("no manifest entries (PyYAML missing?)", file=sys.stderr)
        return 2
    if argv[:1] == ["list"]:
        what = {k["entry"] + "\t" + k["tool"]: k.get("what", "") for k in keys}
        print(HEADER)
        for e, t, g in sorted(gaps(keys, entries)):
            print(f"{e}\t{t}\t{g}\tnot yet carried by the manifest: {what.get(e + chr(9) + t, '')}")
        return 0
    if argv[:1] == ["check"]:
        listed = load_list(LIST)
        every = all_keys()
        bad = check(keys, entries, listed) + scope_problems(every)
        planted = scope_problems([{"entry": "plant", "tool": "x", "class": "convention", "group": "P", "what": "planted"},
                                  {"entry": "plant", "tool": "*", "class": "convention", "group": "P",
                                   "against": ["definition"], "what": "planted"},
                                  {"entry": "plant", "tool": "x", "class": "harness", "group": "P",
                                   "against": ["definition"], "what": "planted: floating-point rounding"}])
        if len(planted) != 3:
            bad.append(f"plants 3, flagged {len(planted)}: an unscoped key was not refused")
        for b in bad:
            print(b)
        print(f"{sum(1 for k in keys if k.get('class') == 'oracle_bug')} oracle-bug keys, {len(listed)} listed gaps, "
              f"{len(every)} keys scoped, plants 3, flagged {len(planted)}, {len(bad)} problems")
        return 1 if bad else 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
