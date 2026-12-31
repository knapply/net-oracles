#!/usr/bin/env python3
"""What each entry computes, in words that settle its values (harness/statements/AREA.toml).

    python3 scripts/statements.py check           # every entry of the manifest, all areas
    python3 scripts/statements.py check AREA ...  # these areas, whether listed as waiting or not

An author who has a library judged stands before the text alone. So every manifest entry has a statement, in the order of
the manifest, one table per entry:

    [entry_name]
    computes = "..."   what the value is, on every network the entry is asked on
    returns = "..."    the shape of the answer, the order of its rows, how nothing is written
    input = "..."      only where the entry is asked on something other than the network itself: how that is made from it

`check` fails on an entry without a statement and on a statement without an entry, on another order than the manifest's, on a
field that is none of the three, on an empty one, on a text that sends the reader elsewhere (another entry, a file, a script, "see",
"as above": nobody reads two entries together), on an entry with an input of its own that does not say how it is made (needs_input), on
one text for two entries whose references differ, and on a `returns` that does not fit the references:

    it begins with one of these forms, and every reference has that form (K a number, n the number of nodes):
        One number
        A list of numbers | of K numbers | of n numbers
        A list of lists   | of K lists   | of n lists, and after it, where every inner list is as long: of K numbers, of n numbers
    it says None where a reference holds no value, NaN and infinity where one holds these, and "empty" where one has
    a line of nothing or, on a network with nodes, no line at all.

`check` fails as well on a text that is silent about a network the entry has no answer on (limit_problems). The manifest is the
truth there, and the source that counts is the definition, or, where there is none, all the sources that give the whole answer:

    every tag of its `undefined_when` is told in the words of LIMITS, in a sentence that says where the entry is asked or that
    there is no answer ("It is asked only where no weight is negative.");
    networks that every source leaves out by name (`undefined_on`, `only_on`) are told by a sentence that says where the entry
    is asked (WHERE), and, where each of them has a negative weight, in the words of negative weights, of size (SIZE) or "only";
    `requires_weights` and `uniqueness` are told in words of weights and of several answers.

An entry that is answered by an object (a colouring, a tour) has the verdicts on the object as its references, and not the object: there the
form is asked for and not compared.

WAITING lists the areas whose statements are not written yet: they are named as a warning and not checked. It may only shrink,
an area leaves it with its file, and it is empty when the work is done."""
from __future__ import annotations

import math
import re
import sys
import tomllib
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "harness")]

import common  # noqa: E402

DIR = ROOT / "harness" / "statements"
FIELDS = ("computes", "returns", "input")
MIN_WORDS = 5

WAITING: set[str] = set()

# Areas every entry of which is asked on something made from the network (or on cases of its own), and, in the other
# areas, the settings (params) that name such a thing. A setting is named with the values that need it, or None for all.
INPUT_AREAS = {"construct", "generators_ext", "implicit", "inference", "io_formats", "nx_shims", "rem", "sbm", "temporal", "latent_space"}
INPUT_PARAMS: dict[str, tuple | None] = {
    "method": ("cn_sh", "ra_sh", "wic"),
    "node_labels": (True,),
    "edge_labels": (True,),
    "labels": ("nodes", "both"),
    "worlds": None,
    "colors": ("parity",),
}
# Entries of INPUT_AREAS that are asked on the network itself
ON_THE_NETWORK: set[str] = {
    "construct_line_graph", "paths_simple_cutoff4",
}

FORM = re.compile(r"(?:(?P<one>One number)|A list of (?:(?P<count>\d+|n) )?(?P<what>numbers|lists)"
                  r"(?: of (?P<inner>\d+|n) numbers)?)(?=[\s.,:;(]|$)")
ELSEWHERE = [
    (re.compile(r"\b[\w./-]*\w\.(?:py|R|toml|ya?ml|csv|tsv|json|md|html)\b"), "names a file"),
    (re.compile(r"\b(?:harness|runner|scripts|oracles|derived|data|fixtures|golden)/", re.I), "names a file"),
    (re.compile(r"\b(?:adapter|script|oracle|manifest|fixture|golden|docstring|definition file)s?\b", re.I), "sends the reader to a program or a file"),
    (re.compile(r"\b(?:see|as) (?:above|below)\b|\bsee (?:the|also|entry)\b|\b(?:other|same|previous|next|sibling|unweighted|weighted) entry\b"
                r"|\bas in the entry\b|\bthe entry\b", re.I), "sends the reader to another entry"),
]
NOTHING = (("NA", "None", re.compile(r"\bNone\b")), ("nan", "NaN", re.compile(r"\bNaN\b")),
           ("inf", "infinity", re.compile(r"(?<!minus )(?<!-)\b(?:infinity|infinite)\b")),
           ("-inf", "minus infinity", re.compile(r"\bminus infinity\b|-infinity\b")))


# The tags of `undefined_when` (common.TAGS) and the words by one of which a text tells that limit. A tag that is not here is
# told by any sentence that says where the entry is asked (WHERE).
LIMITS = {
    "negative_weights": r"negative|below 0|0 or below|above (?:0|zero)|positive",
    "negative_cycle": r"negative|below 0",
    "zero_weights": r"weights? (?:of |is |are )?0\b|\b0 or below|above (?:0|zero)|positive|other than 0|not 0|lengths? (?:of )?0\b|strengths? (?:of )?0\b",
    "null_graph": r"\bno nodes?\b|without (?:a |any )?nodes?\b|fewer than \w+ nodes|\w+ (?:nodes or more|or more nodes)|at least \w+ nodes|\bone node\b",
    "one_node": r"\bone node\b|single node|fewer than \w+ nodes|\w+ (?:nodes or more|or more nodes)|at least \w+ nodes|\bone or two nodes\b",
    "two_nodes": r"\btwo nodes\b|fewer than (?:three|four|five|six|[3-9]) nodes|(?:three|four|five|six|[3-9]) (?:nodes or more|or more nodes)"
                 r"|at least (?:three|four|five|six|[3-9]) nodes",
    "three_nodes": r"\bthree nodes\b|fewer than (?:four|five|six|[4-9]) nodes|(?:four|five|six|[4-9]) (?:nodes or more|or more nodes)"
                   r"|at least (?:four|five|six|[4-9]) nodes",
    "edgeless": r"\bno (?:edge|tie|arc)s?\b|without (?:an? |any )?(?:edge|tie|arc)s?\b|(?:has|have|with) an? (?:edge|tie|arc)\b"
                r"|(?:some|at least one) (?:edge|tie|arc)\b",
    "isolates": r"isolated?s?\b|\bno (?:edge|tie|arc|neighbou?r)s?\b|without (?:an? |any )?(?:edge|tie|arc|neighbou?r)s?\b|degree 0",
    "disconnected": r"connect|\bparts?\b|components?|\breach",
    "not_strongly_connected": r"strongly connected|\breach",
    "loops": r"\bloops?\b",
    "multi_edges": r"parallel|repeated|\bsimple\b|(?:several|more than one|two) (?:edge|tie|arc)s? between",
    "directed": r"directed|directions?\b|\barcs?\b|\bany network\b",
    "undirected": r"directed|directions?\b|\barcs?\b|\bany network\b",
    "onemode": r"\bmodes?\b|bipartite|two sides|two sets",
    "bipartite": r"\bmodes?\b|bipartite|two sides|two sets|odd (?:cycle|length)",
    "fractional_weights": r"whole numbers?|integers?|fraction",
    "integer_weights": r"whole numbers?|integers?|fraction",
    "weighted": r"weights?",
}
MOOT = {"directed": "undirected", "undirected": "directed"}     # a tag that the `applies_to` beside it rules out already
WHERE = re.compile(r"\b(?:[Aa]sked|defined|judged)\b|\bheld to\b|\bno (?:one )?(?:answer|value)\b|\bNone\b|\bNaN\b|\bNot the network\b|\bnot used\b")
SIZE = re.compile(r"\b(?:at most|up to|more than|fewer than) (?:\d+|\w+) (?:nodes|edges|ties|arcs)\b|\btoo (?:large|long|many)\b"
                  r"|does not (?:end|finish)")
WEIGHTS = re.compile(r"weigh|length|strength|capacit|cost|value", re.I)
SEVERAL = re.compile(r"repeated|unique|\bsimple\b|several|more than one|\bequal\b|\bone answer\b", re.I)


def counting(spec: dict) -> list[str]:
    """The sources whose limits the text has to tell: the definition, or, without one, every source that gives the whole answer."""
    sides = spec.get("oracles") or {}
    if "definition" in sides:
        return ["definition"]
    return [s for s, block in sides.items() if not (block or {}).get("partial")] or list(sides)


def limit_tags(spec: dict) -> list[str]:
    """The tags on which every source that counts has no answer, without those that `applies_to` rules out."""
    sides = spec.get("oracles") or {}
    each = [set((sides[s] or {}).get("undefined_when") or []) for s in counting(spec)]
    return sorted(t for t in (set.intersection(*each) if each else set()) if MOOT.get(t) != spec.get("applies_to", "any"))


def left_out(spec: dict, fixtures) -> list:
    """The networks of `fixtures` the entry applies to that every source stating its value leaves out by name, and no tag does."""
    sides = spec.get("oracles") or {}
    stating = {s for s, block in sides.items() if not (block or {}).get("partial")} | set(counting(spec))
    tags = set(limit_tags(spec))
    return [fx for fx in fixtures if stating and common.applies(spec, fx) and not tags & common.all_tags(fx.tags, fx.n, fx.directed)
            and all(fx.name in ((sides[s] or {}).get("undefined_on") or []) or common.elsewhere(sides[s] or {}, fx) for s in stating)]


@lru_cache(maxsize=None)
def catalogue() -> tuple:
    return tuple(common.load_fixture(name) for name in common.fixture_names())


def sentences(text: str) -> list[str]:
    """The sentences of a text: it is cut after a full stop that a capital letter follows, and at a semicolon."""
    return [part for part in re.split(r"(?<=[.;:])\s+(?=[A-Z(])|;\s+", text) if part]


def told(words: str, text: str) -> bool:
    """Whether one sentence of the text both says where the entry is asked (WHERE) and has one of the words."""
    return any(WHERE.search(part) and re.search(words, part, re.I) for part in sentences(text))


def limit_problems(text: str, spec: dict, fixtures=None) -> list[str]:
    """Limits of the manifest that the text (all fields together) does not tell."""
    out = [f"no sentence says that there is no answer on a network tagged {tag} (it would say where the entry is asked, or that there is "
           f"no answer or value, None or NaN, with one of: {LIMITS[tag]})"
           for tag in limit_tags(spec) if tag in LIMITS and not told(LIMITS[tag], text)]
    out += [f"does not say where it is asked, and there is no answer on a network tagged {tag}"
            for tag in limit_tags(spec) if tag not in LIMITS and not WHERE.search(text)]
    left = left_out(spec, catalogue() if fixtures is None else fixtures)
    if left and not WHERE.search(text):
        out.append(f"does not say where it is asked, and no source has an answer on {left[0].name}")
    elif left and all("negative_weights" in fx.tags for fx in left) and not told(LIMITS["negative_weights"], text) \
            and not SIZE.search(text) and not told(r"\bonly\b", text):
        out.append(f"does not say why there is no answer on {left[0].name}: a negative weight, the size, or that it is asked only where ...")
    if spec.get("requires_weights") and not WEIGHTS.search(text):
        out.append("is asked on networks with weights only and does not speak of weights")
    if spec.get("uniqueness") and not SEVERAL.search(text):
        out.append("has no answer where several are right (uniqueness) and does not say so")
    return out


@lru_cache(maxsize=None)
def nodes(network: str) -> int:
    return common.load_fixture(network).n


@lru_cache(maxsize=None)
def networks_of(folder: Path) -> tuple[str, ...]:
    return tuple(sorted(p.name for p in folder.iterdir() if p.is_dir())) if folder.is_dir() else ()


def references(area_entry: str, spec: dict, golden: Path | None = None) -> dict[str, list[list]]:
    """{network: the lines of the reference, each the list of its cells as written}: the definition's, or, where the entry has
    none, those of the first tool that states the entry's own value and has one."""
    golden = golden or common.GOLDEN
    sides = spec.get("oracles") or {}
    plain = [s for s, block in sides.items() if not ({"partial", "differs_on", "differs_when"} & set(block or {}))]
    out: dict[str, list[list]] = {}
    for side in ["definition"] if "definition" in sides else plain or list(sides):
        tool, name = common.golden_source(side, area_entry)
        for network in networks_of(golden / tool):
            path = golden / tool / network / f"{name}.csv"
            if network not in out and path.is_file():
                out[network] = [line.split() for line in path.read_text().split("\n")[1:-1]]
    if spec.get("compare") == "distribution":      # after the sample itself stand the draws it was screened on
        out = {name: lines[:spec["params"]["seeds"]] for name, lines in out.items()}
    return out


def kinds_in(lines) -> set[str]:
    """Which of nan, inf, -inf and NA the lines hold."""
    return {cell for line in lines for cell in line if cell in ("nan", "inf", "-inf", "NA")}


def form_problem(form: re.Match, lines: list[list], n: int) -> str:
    """Why the lines of one reference do not have the form, or ""."""
    if lines == [["NA"]]:            # None alone: there is none here
        return ""
    if form["one"]:
        return "" if len(lines) == 1 and len(lines[0]) == 1 else f"{len(lines)} lines, not one number"
    count = {None: None, "n": n}.get(form["count"], form["count"])
    if count is not None and len(lines) != int(count):
        return f"{len(lines)} lines, not {count}"
    if form["what"] == "numbers":
        wide = next((line for line in lines if len(line) != 1), None)
        return "" if wide is None else f"a line of {len(wide)} numbers, not one"
    if form["inner"]:
        inner = n if form["inner"] == "n" else int(form["inner"])
        other = next((line for line in lines if len(line) != inner and line != ["NA"]), None)
        return "" if other is None else f"a line of {len(other)} numbers, not {inner}"
    return ""


def returns_problems(text: str, spec: dict, refs: dict[str, list[list]], size=None) -> list[str]:
    """Problems of a `returns` beside the references of its entry; `size` tells a network's number of nodes."""
    size = size or nodes
    form = FORM.match(text)
    if not form:
        return ["returns does not begin with the form of the answer (One number, A list of n numbers, A list of lists, ...)"]
    if form["inner"] and form["what"] != "lists":
        return ["returns: only lists have numbers in them"]
    if spec.get("object"):
        return []
    out = []
    for network, lines in sorted(refs.items()):
        why = form_problem(form, lines, size(network))
        if why:
            out.append(f"returns says {form[0]!r}, and the reference on {network} has {why}")
            break
    held = {k: name for name, lines in sorted(refs.items(), reverse=True) for k in kinds_in(lines)}
    for cell, word, said in NOTHING:
        if cell in held and not said.search(text):
            out.append(f"returns does not say when {word} is the answer, as it is on {held[cell]}")
    bare = next((name for name, lines in sorted(refs.items())
                 if any(not line for line in lines) or (not lines and size(name))), None)
    if bare and not re.search(r"\bempty\b", text):
        out.append(f"returns does not say when a list is empty, as one is on {bare}")
    if form["what"] == "lists" and spec.get("compare") not in common.LISTS and refs and \
            all(len(line) == 1 for lines in refs.values() for line in lines) and any(refs.values()):
        out.append("returns says lists, and every line of every reference is one number")
    return out


def elsewhere(text: str, names: set[str]) -> list[str]:
    """How a text sends its reader away: another entry's name (one with an underscore: the others are words), a file, a program."""
    out = [f"names the entry {w}" for w in sorted(set(re.findall(r"\b[A-Za-z]\w*_\w+\b", text)) & names)]
    for pattern, what in ELSEWHERE:
        m = pattern.search(text)
        if m:
            out.append(f"{what}: {m[0]!r}")
    return out


def needs_input(area: str, key: str, spec: dict) -> bool:
    """Whether the entry is asked on something other than the network."""
    if area in INPUT_AREAS:
        return key not in ON_THE_NETWORK
    params = spec.get("params") or {}
    return any(k in params and (values is None or params[k] in values) for k, values in INPUT_PARAMS.items())


# An entry with an `object`: the candidate hands over the object, and the reference holds what the checks of it give
CHECKED = re.compile(r"\b(?:is|are) (?:checked|reduced)\b")


# An entry whose answer is drawn at random, or is held to a bound: a number of its own is no right answer, so the text says what
# the answer is held to
JUDGED = re.compile(r"\b(?:held|judged|compared|checked|must|passes)\b|\b(?:is|are) right\b")


def entry_problems(area: str, key: str, spec: dict, said, names: set[str], refs: dict, size=None, fixtures=None) -> list[str]:
    """Problems of one statement."""
    if not isinstance(said, dict):
        return ["is no table"]
    out = [f"has a field {k!r}, which is none of {', '.join(FIELDS)}" for k in said if k not in FIELDS]
    for k in FIELDS:
        if k not in said:
            if k != "input":
                out.append(f"has no {k}")
            elif needs_input(area, key, spec):
                out.append("is asked on something other than the network and does not say how that is made (input)")
            continue
        text = said[k]
        if not isinstance(text, str) or not text.strip():
            out.append(f"{k} is empty")
            continue
        if k != "returns" and len(text.split()) < MIN_WORDS:
            out.append(f"{k} has fewer than {MIN_WORDS} words")
        if not text.isascii():
            out.append(f"{k} is not plain text: {next(c for c in text if not c.isascii())!r}")
        out += [f"{k} {why}" for why in elsewhere(text, names)]
    if isinstance(said.get("returns"), str) and said["returns"].strip():
        out += returns_problems(said["returns"], spec, refs, size)
        if spec.get("object") and not CHECKED.search(said["returns"]):
            out.append("returns does not say that the answer is checked and what the reference holds: the reference of an "
                       "entry with an object holds the results of the checks, which an author takes for the answer")
    whole = " ".join(v for v in said.values() if isinstance(v, str))
    if (spec.get("randomized") or spec.get("compare") in ("ge", "le", "distribution")) and not JUDGED.search(whole):
        out.append("is drawn at random or held to a bound, and does not say what an answer is held to")
    return out + limit_problems(" ".join(v for v in said.values() if isinstance(v, str)), spec, fixtures)


def as_equal(a: list[list], b: list[list], one: dict, two: dict) -> bool:
    """Whether two references are one answer: the same cells, or numbers within the smaller of the two entries' tolerances. Two runs of one
    script on different machines leave the last digit open (the same estimate, 6e-17 apart)."""
    if a == b:
        return True
    if [len(x) for x in a] != [len(x) for x in b]:
        return False
    tol = [spec.get("tolerance") or {} for spec in (one, two)]
    rel, abs_ = (min(float(t.get(k) or 0) for t in tol) for k in ("rel", "abs"))
    for x, y in ((x, y) for p, q in zip(a, b) for x, y in zip(p, q)):
        if x == y:
            continue
        try:
            u, v = float(x), float(y)
        except ValueError:
            return False
        if not abs(u - v) <= abs_ + rel * max(abs(u), abs(v)) < math.inf:
            return False
    return True


def area_problems(area: str, manifest: dict, stated: dict, names: set[str], refs_of, size=None, fixtures=None) -> list[str]:
    """Problems of one area: `manifest` and `stated` by entry, `refs_of(key, spec)` the references."""
    out = [f"{area}: {k} has no statement" for k in manifest if k not in stated]
    out += [f"{area}: {k} is stated, and the manifest has no such entry" for k in stated if k not in manifest]
    if not out and list(manifest) != list(stated):
        at = next(a for a, b in zip(stated, manifest) if a != b)
        out.append(f"{area}: {at} is not in the manifest's order")
    texts: dict = {}
    for key, spec in manifest.items():
        if key not in stated:
            continue
        refs = refs_of(key, spec)
        out += [f"{area}: {key}: {why}" for why in entry_problems(area, key, spec, stated[key], names, refs, size, fixtures)]
        if isinstance(stated[key], dict):
            texts.setdefault(tuple(str(stated[key].get(f)) for f in FIELDS), []).append((key, refs))
    for same in texts.values():
        first, refs = same[0]
        for key, other in same[1:]:
            apart = next((name for name in sorted(set(refs) & set(other))
                          if not as_equal(refs[name], other[name], manifest[first], manifest[key])), None)
            if apart:
                out.append(f"{area}: {key} has the text of {first}, and their references differ on {apart}")
    return out


def without_input(manifest: dict, stated: dict, asked: set[str]) -> list[str]:
    """Readings (`of` another entry) without an input, though their entry has one: `asked` is the entries that have."""
    return [f"{key}: {spec['params']['of']} is asked on an input of its own, and this reading of it names none"
            for key, spec in manifest.items()
            if (spec.get("params") or {}).get("of") in asked and isinstance(stated.get(key), dict) and "input" not in stated[key]]


def read(area: str, where: Path | None = None) -> dict:
    return tomllib.loads(((where or DIR) / f"{area}.toml").read_text(encoding="utf-8"))


def problems(areas: dict[str, dict], waiting: set[str], where: Path | None = None, only=()) -> list[str]:
    where = where or DIR
    names = {k for entries in areas.values() for k in entries if "_" in k}
    files = {p.stem for p in where.glob("*.toml")} if where.is_dir() else set()
    out = [f"{a}: listed as waiting, and the manifest has no such area" for a in sorted(waiting - set(areas))]
    out += [f"{p}: no area of the manifest" for p in sorted(files - set(areas))]
    out += [f"{a}: has its statements: take it out of WAITING" for a in sorted(waiting & files)]
    texts = {}
    for area in sorted(files & set(areas)):
        try:
            texts[area] = read(area, where)
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            out += [f"{area}: cannot be read: {e}"] if not only or area in only else []
    asked = {k for stated in texts.values() for k, said in stated.items() if isinstance(said, dict) and "input" in said}
    for area, manifest in areas.items():
        if (only and area not in only) or (not only and area in waiting):
            continue
        if area not in files:
            out.append(f"{area}: no statements ({area}.toml is missing)")
            continue
        if area in texts:
            out += area_problems(area, manifest, texts[area], names, references)
            out += [f"{area}: {why}" for why in without_input(manifest, texts[area], asked)]
    return out


def main(argv: list[str]) -> int:
    if not argv or argv[0] != "check":
        raise SystemExit("usage: statements.py check [AREA ...]")
    areas = common.load_manifest_by_area()
    unknown = [a for a in argv[1:] if a not in areas]
    if unknown:
        raise SystemExit(f"no such area: {', '.join(unknown)}")
    found = problems(areas, WAITING, only=argv[1:])
    for line in found:
        print(line)
    left = WAITING & set(areas)
    if left and not argv[1:]:
        print(f"warning: {len(left)} areas with {sum(len(areas[a]) for a in left)} entries have no statements yet: {', '.join(sorted(left))}")
    done = [a for a in areas if a not in left and (not argv[1:] or a in argv[1:])]
    print(f"{len(found)} problems; {sum(len(areas[a]) for a in done)} entries of {len(done)} areas have a statement")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
