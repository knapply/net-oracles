#!/usr/bin/env python3
"""data/keys.csv: from the ordinary name of a measure to the key of the manifest that asks for it.

    python3 scripts/keys.py write     # write data/keys.csv
    python3 scripts/keys.py check     # fail when it is not what the manifest, the references and data/ give

Who has a library to judge names a measure by its manifest key (runner/JUDGE_YOUR_LIBRARY.md, section 1). The keys are the
project's own words; this table leads to them from the names people use. The page keys.md is printed from it by
scripts/build.py, which reads no YAML.

One row for each entry of harness/manifest/ but the readings, which restate how one tool reads a measure and are asked of
nobody (data/corroboration/entries.csv, status `reading`). Columns:
    key         the manifest key, the name to write in entries.toml
    area        its file harness/manifest/AREA.yaml; harness/statements/AREA.toml says under the key what it computes and returns
    measure     its measure in data/measures.json (data/entries.csv has the link); empty where it belongs to none
    name        the name of the measure's concept, the measure's own beside it where that is another; for an entry without a
                measure, what agreement/map.toml says the value is, or nothing (these rows stand last)
    names       what the surveyed tools call it: the functions data/capabilities.csv lists for the measure, each once
    params      the parameters, as the manifest gives them
    applies_to  any, directed or undirected
    weights     yes where the entry is asked on networks with weights alone
    asked_by    verify, or randomized for a sample over seeds
    returns     the form of the answer (form()): read off the references of every small network that has one, so it says what
                was seen there; of an object the manifest's own words; of a sample what its answers hold
    network, example   the reference of one small network as an author returns it, decimals cut to 4 digits, and cut short with
                `...` where it is long. runner.references.as_answer turns the uncut list into the reference again (shown())
    sources     the independent sources with a value (data/corroboration/entries.csv, lineages)
    established what the count of the sources says (standing())
"""
from __future__ import annotations

import collections
import csv
import io
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT)]
import refpack  # noqa: E402
from runner import cells, references as refs  # noqa: E402

OUT = "data/keys.csv"
COLUMNS = ["key", "area", "measure", "name", "names", "params", "applies_to", "weights", "asked_by", "returns", "network", "example",
           "sources", "established"]
LONG = 70               # letters of an example
SAMPLE = {"quality_labels": "for a seed, the quality and then the label of each node", "labels": "for a seed, the label of each node",
          "value": "for a seed, the value"}


def table(root: Path, rel: str) -> list[dict]:
    with open(root / rel, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def flat(values) -> bool:
    return not any(isinstance(v, tuple) for v in values)


def widths(text: str) -> list[int] | None:
    """How many values each line of a reference holds; None where it holds "no value" alone."""
    lines = text.split("\n")[1:-1]
    return None if not lines or set(lines) == {"NA"} else [len(x.split(" ")) if x else 0 for x in lines]


def form(cases: list[tuple[int, int, list[int]]], mode: str) -> str:
    """The form of an answer from (nodes, edges, widths) of every network with one: what holds of all of them."""
    if not cases:
        return "no reference holds a value"
    ns, ms = (len({c[i] for c in cases}) > 1 for i in (0, 1))
    per = "node" if ns and all(len(w) == n for n, _m, w in cases) else "edge" if ms and all(len(w) == m for _n, m, w in cases) else ""
    rows, once = {len(w) for _n, _m, w in cases}, " (on the one network with a reference)" if len(cases) == 1 else ""
    lists = not all(set(w) == {1} for _n, _m, w in cases)
    if not lists:
        out = ("a number" if rows == {1} else f"a list, one number per {per}" if per else f"a list of {rows.pop()} numbers{once}" if len(rows) == 1
               else "a list of numbers, how many depends on the network")
    else:
        wide = {x for _n, _m, w in cases for x in w}
        matrix = ns and per == "node" and all(set(w) == {n} for n, _m, w in cases)
        each = f"{wide.pop()} numbers" if len(wide) == 1 else "one number per node" if ns and all(set(w) == {n} for n, _m, w in cases) else "numbers"
        out = ("a list of lists, one per node, each with one number per node" if matrix else f"a list that holds one list of {each}" if rows == {1} else f"a list of lists, one per {per}, each of {each}" if per
               else f"a list of {rows.pop()} lists of {each}{once}" if len(rows) == 1 else f"a list of lists of {each}, how many depends on the network")
    return out + {"partition": "; any label for each group", "sets": "; the order of the lists, and in them, is free",
                  "edges": "; the order of the lists is free, and which of the first two numbers of a list comes first",
                  "cycles": "; the order of the lists is free, and where each is begun; on an undirected network also which way round it goes",
                  "sorted": "; the lists in any order, each as it is" if lists else "; in any order",
                  "ge": "; right where it is not below the reference", "le": "; right where it is not above the reference"}.get(mode, "")


def number(x: float) -> str:
    if x != x:
        return "None" if cells.is_na(x) else "nan"
    return "%d" % x if x in (int(x) if abs(x) < 1e15 else None,) else "%.4g" % x


def shown(values, mode: str) -> list:
    """The reference as nested lists, what `measure` of an adapter returns; as_answer makes the reference of it again."""
    one = lambda x: None if cells.is_na(x) else x                                           # noqa: E731
    out = [one(v) for v in values] if flat(values) else [[one(x) for x in (v if isinstance(v, tuple) else (v,))] for v in values]
    a, b = refs.as_answer(out, mode), refs.mode_values(values, mode)
    assert [cells.format_cell(x) for x in a] == [cells.format_cell(x) for x in b]
    return out


def literal(answer: list, is_number: bool) -> str:
    """`answer` as Python prints it, cut after LONG letters."""
    text = lambda x: ("[" + ", ".join(text(y) for y in x) + "]") if isinstance(x, list) else number(cells.from_json(x))     # noqa: E731
    if is_number:
        return text(answer[0])
    got = text(answer)
    if len(got) <= LONG:
        return got
    out = got[:LONG].rsplit(", ", 1)[0]
    return out + ", ..." + "]" * (out.count("[") - out.count("]"))


def standing(row: dict, state: str) -> str:
    """What data/corroboration/ says of the value, in few words."""
    if row["status"] == "corroborated":
        return "yes"
    if row["status"] == "partial":
        return "on %s of %s networks" % (row["corroborated_rows"], row["rows"])
    return {"one_source": "no: one source", "no_reference": "no: no value to hold to", "covered_elsewhere": "no: one tool's search",
            "no_one_value": "no: several answers are right", "limit_established": "a limit only", "no_work": "no: agreed only where the answer takes no work",
            "nothing_checked": "no: the comparison checks nothing",
            "": "your object is tested"}[state]


def entries(root: Path):
    """[(area, key, spec)] of the manifest, the small networks, and {key: [(network, tool, golden file)]} of the sides that state a value."""
    h = root / "harness"
    files = {p.relative_to(h).as_posix(): p.read_bytes() for d in ("manifest", "fixtures") for p in sorted((h / d).rglob("*")) if p.is_file()}
    sides = collections.defaultdict(list)
    for r in refpack.rows(files, complete=True):
        if r["class"] in ("value", "bound") and "partial" not in r["flags"] and "lines=" not in r["flags"]:
            src, var = refpack.golden_source(r["oracle"], r["entry"])
            sides[r["entry"]].append((r["fixture"], src, h / "golden" / src / r["fixture"] / f"{var}.csv"))
    meta = {g: (m["n"], files[f"fixtures/{g}/edges.csv"].count(b"\n") - 1) for g, m in refpack.fixtures(files).items()}
    return [(rel.split("/")[1][:-5], key, spec) for rel, key, spec in refpack.manifest(files)], meta, sides


def answer(spec: dict, key: str, sides: list, meta: dict, alone: set) -> tuple[str, str, str]:
    """(returns, network, example) of an entry judged value by value. The network is one on which the value is established
    where there is one, whose answer is not one number over and over, and is short; then the smallest."""
    mode, cases, met = spec.get("compare", "values"), [], {}
    for g, tool, path in sorted(sides, key=lambda s: (s[0], s[1] != "definition", s[1])):
        if g not in met and path.exists():
            met[g] = path.read_text()
            if w := widths(met[g]):
                cases.append((*meta[g], w))
    if not met:
        return form(cases, mode), "", ""
    small = {g: t for g, t in met.items() if len(t) < 2000} or dict([min(met.items(), key=lambda x: len(x[1]))])

    def look(g):
        values = refs.parse_golden_text(small[g])
        nums, got = [x for v in values for x in (v if isinstance(v, tuple) else (v,))], shown(values, mode)
        n, m = meta[g]
        return ((not nums or all(x != x for x in nums), (key, g) in alone or (key, "*") in alone,
                 len(set(nums)) < 2 and len(nums) > 1 or set(nums) <= {0.0}, n < 4, m > 20, len(literal(got, False)) >= LONG, n, g), got)
    rank, got = min(map(look, small), key=lambda x: x[0])
    said = form(cases, mode)
    return said, rank[-1], literal(got, said.startswith("a number"))


def rows(root: Path = ROOT) -> list[dict]:
    manifest, meta, sides = entries(root)
    cor = {r["entry"]: r for r in table(root, "data/corroboration/entries.csv")}
    state = {x["entry"]: x["state"] for x in json.loads((root / "data/corroboration/open.json").read_text())}
    measures = {m["id"]: m for m in json.loads((root / "data/measures.json").read_text())}
    concepts = {c["id"]: c for c in json.loads((root / "data/concepts.json").read_text())}
    of = {r["entry"]: r["measure"] for r in table(root, "data/entries.csv")}
    placed = tomllib.loads((root / "agreement/map.toml").read_text())
    said = {x["entry"]: x.get("wanted") or x["why"] for kind in ("skip", "missing") for x in placed.get(kind, [])}
    called = collections.defaultdict(dict)
    for r in table(root, "data/capabilities.csv"):
        for x in filter(None, (y.strip() for y in r["api_names"].split(";"))):
            if " " not in x:                            # a function; the lines of a menu are no names
                called[r["measure"]].setdefault(x.lower(), x)
    alone = set(refs.one_source(str(root / "harness/one_source.tsv")))
    out = []
    for area, key, spec in manifest:
        if cor[key]["status"] == "reading":
            continue
        m = of.get(key, "")
        names = list(dict.fromkeys((concepts[measures[m]["concept"]]["name"], measures[m]["name"]))) if m else [said.get(key, "")]
        sample = spec.get("compare") == "distribution"
        if "object" in spec:
            returns, network, example = "an object: " + " ".join(spec["object"]["lines"].split()), "", ""
        elif sample:
            returns, network, example = SAMPLE[spec["randomized"]["returns"]], "", ""
        else:
            returns, network, example = answer(spec, key, sides[key], meta, alone)
        out.append({"key": key, "area": area, "measure": m, "name": "; ".join(n for i, n in enumerate(names) if not i or n.lower() != names[0].lower()),
                    "names": "; ".join(sorted(called[m].values(), key=str.lower)) if m else "",
                    "params": json.dumps(spec["params"], ensure_ascii=False)[1:-1].replace('"', ""), "applies_to": spec["applies_to"],
                    "weights": "yes" if spec.get("requires_weights") else "", "asked_by": "randomized" if sample else "verify",
                    "returns": returns, "network": network, "example": example,
                    "sources": "" if cor[key]["lineages"] == "-" else cor[key]["lineages"].replace(";", "; "),
                    "established": standing(cor[key], state.get(key, ""))})
    return sorted(out, key=lambda r: (not r["measure"], r["name"].lower(), r["measure"], r["key"]))


def text(rs: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rs)
    return buf.getvalue()


def main(argv: list[str]) -> int:
    if argv not in (["write"], ["check"]):
        print(__doc__)
        return 2
    want, path = text(rows()), ROOT / OUT
    if argv == ["write"]:
        path.write_text(want, encoding="utf-8")
        print(f"wrote {OUT}")
    elif not path.exists() or path.read_text(encoding="utf-8") != want:
        print(f"{OUT} is not what the manifest, the references and data/ give (run: python3 scripts/keys.py write, then scripts/build.py)")
        return 1
    print(f"{OUT}: {want.count(chr(10)) - 1} keys, current")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
