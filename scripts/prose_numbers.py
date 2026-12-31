#!/usr/bin/env python3
"""Every number of the pages a visitor reads first is read from the tree, or stands in a dated record.

    python3 scripts/prose_numbers.py check
    python3 scripts/prose_numbers.py write     # put the numbers of the tree into the pages and into the table
    python3 scripts/prose_numbers.py list      # every number and its page

README.md, runner/JUDGE_YOUR_LIBRARY.md, bench/README.md and data/method.md (PAGES) are written by hand and read by people alone, so a wrong
number in them was seen by nobody. Each number of their text needs a line of data/prose_numbers.toml:

    [[number]]
    page = "bench/README.md"                     # README.md where the line has no page
    says = "an inline line of at most {1} GiB"   # the words around it, the number between braces
    file = "runner/run.py"                       # where the tree holds it
    pattern = 'MAX_LINE = (\\d+) << 30'           # its one match there; the group is the number (every match, when
                                                  # there are several, says the same)

Or `count = REGEX`: the number is how many matches it has in `file` (a list of files adds up). `times = 100` where the prose says a percentage of what the file holds. A number the tree cannot give is a `record`
instead of `file` and `pattern`: what was measured, when and how, or why it is no fact (a power, an example). The number then stands in two
files, and an edit of one of them fails. A line of a page that is the record of a run that is over, or a formula, is held whole:

    [[passage]]
    page = "bench/README.md"
    starts = "- Run 51388136035"                 # the beginning of the one line it is
    numbers = "51388136035 23 2026"              # every number of that line, in order
    record = "the minutes that the jobs of that run took, read off its page"

Lists' ordinals, the numbers of the page's own headings, code spans, links and the names of formats, versions and
licences inside words are not numbers; `section 4` and `step 4` are none where the page has that heading. In a block of code the
version of a pack and a commit (40 hex digits) are held, so that a printed command names the pack that is pinned. The row of badges is held
whole, against its copy in the table. A line whose words are gone, or whose file no longer holds the number, fails too.
The other pages written by hand are not held here (their numbers are the record of runs that are over, or examples).
Plants: scripts/tests/test_prose_numbers.py, and mistake E9 of scripts/mistakes.py."""
import argparse
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TABLE = "data/prose_numbers.toml"
PAGE = "README.md"
PAGES = ("README.md", "runner/JUDGE_YOUR_LIBRARY.md", "bench/README.md", "data/method.md")
COMMIT = r"\b[0-9a-f]{40}\b"             # held as a number is
PLAIN = r"\d(?:[\d.,]*\d)?"
NUMBER = re.compile(rf"{COMMIT}|(?<![\w.^/-]){PLAIN}(?![\w])")


def prose(text: str) -> str:
    """The text of the page with everything that is no prose blanked, so that positions stay."""
    def blank(m):
        return re.sub(r"[^\n]", "\0", m.group(0))
    text = re.sub(r"^\[!\[.*$", blank, text, flags=re.M)                           # the badges
    text = re.sub(r"^```.*?^```", lambda m: blank(m) if not re.search(TAG, m.group(0)) else re.sub(
        rf"{TAG}|\n|.", lambda x: x.group(0) if len(x.group(0)) > 1 or x.group(0) == "\n" else "\0", m.group(0)), text, flags=re.M | re.S)
    heads = set(re.findall(r"^## (\d+)\. ", text, re.M))
    text = re.sub(r"^## \d+\. ", blank, text, flags=re.M)
    text = re.sub(r"\b(?:section|step) (\d+)\b", lambda m: blank(m) if m.group(1) in heads else m.group(0), text)
    text = re.sub(r"``.*?``|`[^`]*`", blank, text)
    text = re.sub(r"\]\([^)]*\)|https?://\S+|<https?:[^>]*>", blank, text)
    return re.sub(r"^\s*\d+\. ", blank, text, flags=re.M)


TAG = rf"\b20\d\d\.\d\d?\.\d+\b|{COMMIT}"         # of a pack: held in the commands too


def numbers(text: str) -> list[tuple[int, str]]:
    return [(m.start(), m.group(0)) for m in NUMBER.finditer(prose(text))]


def spans(text: str, says: str) -> list[tuple[int, str]]:
    """(position, number) of every place where the words of `says` stand, whatever number is between them."""
    if says.count("{") != 1 or says.count("}") != 1:
        return []
    a, rest = says.split("{")
    b = rest.split("}")[1]
    words = lambda s: r"\s+".join(map(re.escape, re.split(r"\s+", s)))
    rx = re.compile(words(a) + rf"({COMMIT}|{PLAIN})(?![\d])" + words(b))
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
    table = tomllib.loads((root / TABLE).read_text())
    bad, n = [], 0
    text = (root / PAGE).read_text()
    if re.findall(r"^\[!\[.*$", text, re.M) != ([table["badges"]] if "badges" in table else []):
        bad.append(f"{PAGE}: the row of badges is not the one that {TABLE} records")
    pages = [p for p in PAGES if (root / p).exists()]
    for kind, key in (("number", "says"), ("passage", "starts")):
        bad += [f"{TABLE}: {r.get(key, '')[:70]}: {r['page']} is no page of PAGES" for r in table.get(kind, []) if r.get("page", PAGE) not in pages]
    for page in pages:
        of = lambda kind: [r for r in table.get(kind, []) if r.get("page", PAGE) == page]
        got, many = check_page(root, page, of("number"), of("passage"))
        bad, n = bad + got, n + many
    return bad, n


def check_page(root: Path, page: str, rows: list[dict], passages: list[dict]) -> tuple[list[str], int]:
    text = (root / page).read_text()
    bad, covered, all_ = [], {}, numbers(text)
    for r in rows:
        name = f"{TABLE}: {r.get('says', '')[:70]}"
        if ("record" in r) == ("file" in r) or "file" in r and ("pattern" in r) == ("count" in r) or "record" in r and len(r["record"].split()) < 4:
            bad.append(f"{name}: either file and pattern (or count), or a record in words")
            continue
        at = spans(text, r["says"])
        if not at:
            bad.append(f"{name}: {page} does not say this any more")
            continue
        due, why = (said(r["says"]), "") if "record" in r else value(root, r)
        if why:
            bad.append(why)
        for pos, got in at:
            covered[pos] = r
            if due and got.replace(",", "") != due.replace(",", ""):
                where = f"the record in {TABLE}" if "record" in r else r["file"] if isinstance(r["file"], str) else ", ".join(r["file"])
                bad.append(f"{page}:{text.count(chr(10), 0, pos) + 1}: says {got} where {where} has {due}: {r['says'][:80]}")
    for r in passages:
        name, at = f"{TABLE}: {r.get('starts', '')[:70]}", [m.start() for m in re.finditer("^" + re.escape(r.get("starts", "\0")), text, re.M)]
        if len(at) != 1 or len(r.get("record", "").split()) < 4:
            bad.append(f"{name}: {len(at)} lines of {page} start so" if len(at) != 1 else f"{name}: a record in words")
            continue
        end = (text + "\n").index("\n", at[0])
        here = [(p, x) for p, x in all_ if at[0] <= p < end]
        covered.update((p, r) for p, _x in here)
        if " ".join(x for _p, x in here) != r.get("numbers"):
            bad.append(f"{page}:{text.count(chr(10), 0, at[0]) + 1}: the numbers of this line are not those that {TABLE} records: "
                       + " ".join(x for _p, x in here))
    for pos, got in all_:
        if pos not in covered:
            line = text.count("\n", 0, pos) + 1
            bad.append(f"{page}:{line}: {got}: no line of {TABLE} says where this number comes from: "
                       + " ".join(text[max(0, pos - 40):pos + 40].split()))
    return bad, len(all_)


def spelt(due: str, old: str) -> str:
    """`due` as the prose spells `old`: with a comma for the thousands, unless a number of four digits stood there without one."""
    return f"{int(due):,}" if due.isdigit() and ("," in old or len(old) < 4) and len(due) < 40 else due


def write(root: Path = ROOT) -> list[str]:
    """Put what the tree holds into the pages, and into the words of the table around it. Records stay as they are."""
    old = (root / TABLE).read_text()
    rows, new, done = tomllib.loads(old).get("number", []), old, []
    for page in [p for p in PAGES if (root / p).exists()]:
        text, here, change = (root / page).read_text(), [r for r in rows if r.get("page", PAGE) == page], {}
        for r in here:
            due = "" if "record" in r else value(root, r)[0]
            for pos, got in spans(text, r["says"]):
                if due and got.replace(",", "") != due.replace(",", ""):
                    change[pos] = (got, spelt(due, got))
        for r in here:                          # the other numbers in the words of a line change with the page
            for pos, _got in spans(text, r["says"])[:1]:
                before = len(re.findall(PLAIN, r["says"].split("{")[0]))
                all_ = [m.start() for m in re.finditer(PLAIN, text[:pos])]
                first, k = len(all_) - before, iter(range(10 ** 6))
                where = [m.start() for m in re.finditer(PLAIN, text)][first:first + len(re.findall(PLAIN, r["says"]))]
                says = re.sub(PLAIN, lambda m: change.get(where[next(k)], ("", m.group(0)))[1], r["says"])
                q = lambda s: f'says = "{s}"\n'
                if says != r["says"]:
                    new = new.replace(q(r["says"]), q(says))
        for pos in sorted(change, reverse=True):
            got, due = change[pos]
            text = text[:pos] + due + text[pos + len(got):]
            done.append(f"{page}: {got} is now {due}")
        (root / page).write_text(text)
    (root / TABLE).write_text(new)
    return done


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "write", "list"))
    cmd = ap.parse_args(argv).cmd
    if cmd == "list":
        for page in PAGES:
            text = (ROOT / page).read_text()
            for pos, got in numbers(text):
                print(f"{page}:{text.count(chr(10), 0, pos) + 1}\t{got}\t{' '.join(text[max(0, pos - 50):pos + 40].split())}")
        return 0
    if cmd == "write":
        print("\n".join(write()) or "every number is the tree's")
    bad, n = check()
    for b in bad:
        print(f"PROBLEM {b}")
    print(f"{n} numbers of {', '.join(PAGES)}, {len(bad)} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
