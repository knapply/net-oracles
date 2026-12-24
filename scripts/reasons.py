#!/usr/bin/env python3
"""The text of data/reasons.json, written from its fields.

A person (or the agreement lane) writes why a tool differs: `why`, `convention`, `relation`, `mapping`,
`documentation`. The version tested, the numbers of comparisons and the sentences around them are written here
from data/tools.json and data/capabilities.csv, so none of them is typed and none can go stale: `reason`,
`short`, `tool_version` and `comparisons` always equal what restate() gives. scripts/defects.py write puts
them into the file, and scripts/build.py --check fails when the file reads otherwise, or when a `why` holds
one of the numbers this module writes (typed_facts).

Standard library only.
"""
from __future__ import annotations

import re

STATE = {"convention": "checked-convention", "docs": "reported-in-docs", "none": "not-judged"}
NOT_WIRED, DOCUMENTED, CLOSED = "not-yet-wired", "documented-only-tool", "commercial-closed-source"
COUNTS = re.compile(r"\b\d+ (?:comparisons?|units?)\b|\b\d+ (?:agree|differ)\b")
SHORT = 240


def words(xs) -> str:
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def version_of(tool: dict) -> str:
    """The version whose outputs were compared: the pinned pack's (pack_version) where it was built from
    another version than the locked one, version_tested otherwise."""
    return str(tool.get("pack_version") or tool.get("version_tested") or "")


def label(tool: dict, version: str | None = None) -> str:
    """The tool with a version: the version alone where it names its packages ("manynet 2.5.0 (netrics 1.2.0)")."""
    v = version_of(tool) if version is None else version
    return v if re.match(r"[A-Za-z]", v) else f"{tool['name']} {v}".strip()


def networks(names: list[str], k: int = 6) -> str:
    xs = sorted(names)
    return words(xs[:k] + ([f"{len(xs) - k} more"] if len(xs) > k else []))


def first_sentence(text: str) -> str:
    s = re.split(r"(?<=[a-z0-9)\]'\"])\.\s+(?=[A-Z0-9\[(])", text, maxsplit=1)[0].rstrip(".")
    if len(s) > SHORT and "; " in s[:SHORT]:
        s = s[:s.index("; ")]
    if len(s) > SHORT:
        s = s[:SHORT].rsplit(" ", 1)[0].rstrip(",;:") + "..."
    return s


def counted(agree: int, differ: int, what: str) -> str:
    n = agree + differ
    return f"Of {n} comparison{'s' if n != 1 else ''} with the reference value {agree} agree{'s' if agree == 1 else ''} " \
           f"and {differ} differ{'s' if differ == 1 else ''}{what}."


def sentence(s: str) -> str:
    return s if s.endswith((".", "?", "!")) else s + "."


def short_convention(r: dict) -> str:
    dims = r.get("convention") or []
    if any(x.startswith("defect") for x in dims):
        return "Differs: " + sentence(first_sentence(r["why"]))
    return f"Different convention ({words(dims) if dims else 'not named'}): {sentence(first_sentence(r['why']))}"


def converted(mapping: list[dict]) -> list[tuple[str, list[str]]]:
    """[(the convention the reference value was computed under, the variants it was done for)]."""
    out: dict[str, list[str]] = {}
    for m in mapping:
        s = re.sub(r"^the tool's convention \(([^()]*)\)", r"the tool's convention, \1,", m["description"])
        out.setdefault(s, []).extend(m["variants"])
    return list(out.items())


def convention_text(r: dict, tool: dict, agree: int, differ: int) -> tuple[str, str]:
    bits = [sentence(r["why"])]
    if r.get("relation"):
        bits.append("Relation to the reference value: " + sentence(r["relation"]))
    if r.get("mapping"):
        differ_in = {v["variant"] for v in r["variants"] if v["outcome"] == "differs"}
        on = {v["variant"]: v["mapping"]["inputs"] for v in r["variants"] if v.get("mapping")}
        for what, vs in converted(r["mapping"]):
            some = "" if differ_in <= set(vs) else f", for {words(vs)}"
            where = networks({g for v in vs for g in on.get(v, [])})
            bits.append(f"Under {what} the reference value equals the tool's on the networks where that was checked"
                        f"{some} ({where}).")
    named = r["inputs"]["differs"]["named"]
    bits.append(f"{label(tool)} was run. " + counted(agree, differ, f", on {networks(named)}" if named else ""))
    return " ".join(bits), short_convention(r)


def docs_text(r: dict, tool: dict) -> tuple[str, str]:
    source = sentence("Listed in: " + r["documentation"])
    if r["why_not_run"] == CLOSED:
        return (f"Never run here: {tool['name']} is commercial, closed-source software for Windows. {source}",
                f"Not compared: {tool['name']} is commercial software for Windows and was never run here.")
    if r["why_not_run"] == DOCUMENTED:
        v = tool.get("version_documented")
        return (f"Never run here: only the documentation of {tool['name']}{' ' + v if v else ''} was read. {source}",
                f"Not compared: {tool['name']} was never run here; only its documentation was read.")
    return (f"Not compared yet. {label(tool)} was run here for other measures, but its values for this one have not "
            f"been compared with the reference value. {source}",
            "Not compared yet: the tool lists the measure, and its values have not been compared.")


def restate(rows: list[dict], reasons: list[dict], tools: dict[str, dict]) -> list[dict]:
    """The records with everything this module writes; `rows` are those of capabilities.csv, by the
    comparisons alone (before scripts/defects.py applies the defects)."""
    caps = {(c["measure"], c["tool"]): c for c in rows}
    out = []
    for r in reasons:
        r, c, t = dict(r), caps[(r["measure"], r["tool"])], tools[r["tool"]]
        agree, differ = int(c["comparisons_agreeing"] or 0), int(c["comparisons_differing"] or 0)
        if r["state"] == STATE["docs"]:
            r["reason"], r["short"] = docs_text(r, t)
        else:
            r["tool_version"] = version_of(t)
            r["comparisons"] = {"agreeing": agree, "differing": differ}
            if r["state"] == STATE["convention"]:
                r["reason"], r["short"] = convention_text(r, t, agree, differ)
            elif r.get("why"):
                r["reason"] = f"{label(t)} was run, but no comparison settles whether its value is right. " + \
                    sentence(r["why"]) + (f" {counted(agree, differ, '')}" if agree + differ else "")
        out.append(r)
    return out


def typed_facts(r: dict, tool: dict) -> list[str]:
    """What a person typed into `why` or `relation` although this module writes it: a number of comparisons,
    or the version of the tool."""
    v = re.escape(re.search(r"\d[\w.\-]*", version_of(tool) or "0").group(0))
    names = "|".join(map(re.escape, {tool["name"], tool["name"].split(" (")[0], tool["id"]}))
    out = []
    if r.get("why_from") == "manifest":              # copied by the agreement lane, which refreshes it
        return out
    for k in ("why", "relation"):
        s = r.get(k) or ""
        out += [f"{k} types a count: {m.group(0)!r}" for m in COUNTS.finditer(s)]
        out += [f"{k} types the tool's version: {m.group(0)!r}"
                for m in re.finditer(rf"(?:{names})(?:'s)? (?:{v}|\d+\.\d[\w.\-]*)(?!\w)", s)]
    return out


def problems(reasons: list[dict], tools: dict[str, dict]) -> list[str]:
    out = []
    for r in reasons:
        k, b = f"reasons {r['measure']}/{r['tool']}", r.get("beside") or r
        out += [f"{k}: {p}" for p in typed_facts(b, tools[r["tool"]])]
        if b["state"] == STATE["docs"]:
            ran = bool(version_of(tools[r["tool"]]))
            if ran != (b["why_not_run"] == NOT_WIRED):
                out.append(f"{k}: why_not_run {b['why_not_run']}, but the tool was {'run' if ran else 'never run'} here")
        elif b["state"] != "checked-defect" and not b.get("why"):
            out.append(f"{k}: no `why`")
    return out
