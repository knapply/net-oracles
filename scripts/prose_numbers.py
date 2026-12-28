#!/usr/bin/env python3
"""Every number README.md says is read from the tree, or stands in a dated record.

    python3 scripts/prose_numbers.py check
    python3 scripts/prose_numbers.py list      # every number and the line that covers it

README.md is written by hand and read by people alone, so a wrong number in it was seen by nobody. Each number of its
text needs a line of data/prose_numbers.toml:

    [[number]]
    says = "an inline line of at most {1} GiB"   # the words around it, the number between braces
    file = "runner/run.py"                       # where the tree holds it
    pattern = 'MAX_LINE = (\\d+) << 30'           # its one match there; the group is the number (every match, when
                                                  # there are several, says the same)

Or `count = REGEX`: the number is how many matches it has in `file` (a list of files adds up). `times = 100` where the prose says a percentage of what the file holds. A number the tree cannot give is a `record`
instead of `file` and `pattern`: what was measured, when and how, or why it is no fact (a power, an example). The number then stands in two
files, and an edit of one of them fails. Lists' ordinals, code spans, links and the names of formats, versions and
licences inside words are not numbers; the row of badges is held
whole, against its copy in the table. A line whose words are gone, or whose file no longer holds the number, fails too.
fuzz.md and the judge's own guides are not held here: their numbers are the record of runs that are over.
Plants: scripts/tests/test_prose_numbers.py, and mistake E9 of scripts/mistakes.py."""
import argparse
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = "data/prose_numbers.toml"
PAGE = "README.md"
NUMBER = re.compile(r"(?<![\w.^/-])\d(?:[\d.,]*\d)?(?![\w])")


def prose(text: str) -> str:
    """The text of the page with everything that is no prose blanked, so that positions stay."""
    def blank(m):
        return re.sub(r"[^\n]", "\0", m.group(0))
    text = re.sub(r"^\[!\[.*$", blank, text, flags=re.M)                           # the badges
    text = re.sub(r"^```.*?^```", lambda m: blank(m) if not re.search(TAG, m.group(0)) else re.sub(
        rf"{TAG}|\n|.", lambda x: x.group(0) if len(x.group(0)) > 1 or x.group(0) == "\n" else "\0", m.group(0)), text, flags=re.M | re.S)
    text = re.sub(r"``.*?``|`[^`]*`", blank, text)
    text = re.sub(r"\]\([^)]*\)|https?://\S+|<https?:[^>]*>", blank, text)
    return re.sub(r"^\s*\d+\. ", blank, text, flags=re.M)


TAG = r"\b20\d\d\.\d\d?\.\d+\b"         # of a pack: held in the commands too


def numbers(text: str) -> list[tuple[int, str]]:
    return [(m.start(), m.group(0)) for m in NUMBER.finditer(prose(text))]


def spans(text: str, says: str) -> list[tuple[int, str]]:
    """(position, number) of every place where the words of `says` stand, whatever number is between them."""
    if says.count("{") != 1 or says.count("}") != 1:
        return []
    a, rest = says.split("{")
    b = rest.split("}")[1]
    words = lambda s: r"\s+".join(map(re.escape, re.split(r"\s+", s)))
    rx = re.compile(words(a) + r"(\d(?:[\d.,]*\d)?)(?![\d])" + words(b))
    return [(m.start(1), m.group(1)) for m in rx.finditer(text)]


def said(says: str) -> str:
    return re.search(r"\{(.*?)\}", says).group(1) if "{" in says else ""


def value(root: Path, row: dict) -> tuple[str, str]:
    """(the number of the tree as the prose would spell it, or "", a problem)."""
    if "count" in row:
        files = row["file"] if isinstance(row["file"], list) else [row["file"]]
        n = sum(len(re.findall(row["count"], (root / f).read_text(), re.M)) for f in files if (root / f).exists())
        return (str(n), "") if n else ("", f"{TABLE}: {row['says'][:60]}: nothing to count in {', '.join(files)}")
    f = root / row["file"]
    got = set(re.findall(row["pattern"], f.read_text(), re.M)) if f.exists() else set()
    if len(got) != 1:
        return "", f"{TABLE}: {row['says'][:60]}: `pattern` finds {len(got) or 'no'} number{'s that differ' if got else ''} in {row['file']}"
    x = got.pop().replace("_", "")
    if row.get("times"):
        x = f"{float(x) * row['times']:g}"
    return x, ""


def check(root: Path = ROOT) -> tuple[list[str], int]:
    text = (root / PAGE).read_text()
    table = tomllib.loads((root / TABLE).read_text())
    rows = table.get("number", [])
    bad, covered = [], {}
    if re.findall(r"^\[!\[.*$", text, re.M) != ([table["badges"]] if "badges" in table else []):
        bad.append(f"{PAGE}: the row of badges is not the one that {TABLE} records")
    for r in rows:
        name = f"{TABLE}: {r.get('says', '')[:70]}"
        if ("record" in r) == ("file" in r) or "file" in r and ("pattern" in r) == ("count" in r) or "record" in r and len(r["record"].split()) < 4:
            bad.append(f"{name}: either file and pattern (or count), or a record in words")
            continue
        at = spans(text, r["says"])
        if not at:
            bad.append(f"{name}: {PAGE} does not say this any more")
            continue
        due, why = (said(r["says"]), "") if "record" in r else value(root, r)
        if why:
            bad.append(why)
        for pos, got in at:
            covered[pos] = r
            if due and got.replace(",", "") != due.replace(",", ""):
                where = f"the record in {TABLE}" if "record" in r else r["file"] if isinstance(r["file"], str) else ", ".join(r["file"])
                bad.append(f"{PAGE}:{text.count(chr(10), 0, pos) + 1}: says {got} where {where} has {due}: {r['says'][:80]}")
    all_ = numbers(text)
    for pos, got in all_:
        if pos not in covered:
            line = text.count("\n", 0, pos) + 1
            bad.append(f"{PAGE}:{line}: {got}: no line of {TABLE} says where this number comes from: "
                       + " ".join(text[max(0, pos - 40):pos + 40].split()))
    return bad, len(all_)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "list"))
    if ap.parse_args(argv).cmd == "list":
        text = (ROOT / PAGE).read_text()
        for pos, got in numbers(text):
            print(f"{text.count(chr(10), 0, pos) + 1}\t{got}\t{' '.join(text[max(0, pos - 50):pos + 40].split())}")
        return 0
    bad, n = check()
    for b in bad:
        print(f"PROBLEM {b}")
    print(f"{n} numbers of {PAGE}, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
