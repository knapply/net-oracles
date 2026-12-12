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
listed, on a listed key that is declared by now (or gone), and on a line without a reason. A key
also has to say where it applies (`when` tags or `against` tools); the keys that excuse every
disagreement of the tool on the measure are listed the same way, with the word `unscoped`.
"""
from __future__ import annotations

import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ROOT / "fuzz" / "known" / "oracle_bugs.toml"
LIST = ROOT / "fuzz" / "known" / "undeclared_in_manifest.tsv"
HEADER = "entry\ttool\tgap\twhy"
DECLARES = ("differs_when", "differs_on", "undefined_when", "undefined_on", "pending_on")


def gaps(keys: list[dict], entries: dict) -> set[tuple[str, str, str]]:
    """(entry, tool, gap) for every oracle-bug key: `undeclared` where the tool is an oracle of the
    entry and its block declares nothing, `unscoped` where the key has neither `when` nor `against`."""
    out = set()
    for k in keys:
        if k.get("class") != "oracle_bug":
            continue
        block = ((entries.get(k["entry"]) or {}).get("oracles") or {}).get(k["tool"])
        if isinstance(block, dict) and not any(block.get(d) for d in DECLARES):
            out.add((k["entry"], k["tool"], "undeclared"))
        if not k.get("when") and not k.get("against"):
            out.add((k["entry"], k["tool"], "unscoped"))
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
                         "undefined_when, undefined_on or pending_on)",
           "unscoped": "the key has neither `when` nor `against`, so it excuses every disagreement of the tool "
                       "on the measure"}
    problems = [f"{e} / {t}: known oracle bug, and {say[g]}; not in {LIST.name}"
                for e, t, g in sorted(found) if (e, t, g) not in listed]
    problems += [f"{LIST.name}: {e} / {t} / {g} no longer applies; remove the line"
                 for e, t, g in sorted(listed) if (e, t, g) not in found]
    problems += [f"{LIST.name}: {e} / {t} / {g} has no reason" for (e, t, g), why in sorted(listed.items())
                 if not why.strip()]
    return problems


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
        bad = check(keys, entries, listed)
        for b in bad:
            print(b)
        print(f"{sum(1 for k in keys if k.get('class') == 'oracle_bug')} oracle-bug keys, {len(listed)} listed gaps, "
              f"{len(bad)} problems")
        return 1 if bad else 0
    print(__doc__.strip(), file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
