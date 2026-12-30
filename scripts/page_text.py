#!/usr/bin/env python3
"""Sentences and counts that more than one generated page needs, each written once (scripts/build.py prints them).

Standard library only.
"""
from __future__ import annotations

import collections
import html
import json
import re

import bib

# Where a reference value comes from. The one sentence for it: every page that says it prints this.
# scripts/tests/test_page_text.py holds what it says of the imports to the scripts.
REFERENCE = ("The reference value is the value of the published definition, worked out by a direct evaluation written for this "
             "survey, on every network where such an evaluation exists. These programs compute with NumPy and SciPy (linear algebra, "
             "optimization, one search for shortest paths whose result is proved afterwards), which several of the tools use too. Of the "
             "tools compared they import one, in one place: NetworkX, for the order in which its own random draw numbers the nodes. "
             "On the other networks the values of tools from other libraries stand in for the evaluation, which shows agreement and not correctness.")

AGREES_AFTER = "checked, agrees after a step"


def words(xs) -> str:
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


class Entries:
    """data/entries.csv by measure and tool: the step before the comparison, and what is compared with."""

    def __init__(self, rows, names):
        self.names = names
        self.step = collections.defaultdict(dict)         # (measure, tool) -> {(step, returns): [entries]}
        self.side = collections.defaultdict(collections.Counter)
        self.entry = {}
        self.run = collections.defaultdict(list)          # (measure, tool or source) -> [entries]
        self.fitted = collections.defaultdict(list)       # measure -> [(tool, entry, the entry with the fitted rule)]
        for r in rows:
            k = (r["measure"], r["tool"])
            self.run[k].append(r["entry"])
            self.side[k][r["against"]] += 1
            for x in filter(None, r["fitted"].split("; ")):
                self.fitted[r["measure"]].append((r["tool"], r["entry"], x))
            if r["step"]:
                self.step[k].setdefault((r["step"], r["tool_returns"]), []).append(r["entry"])
                self.entry[(r["entry"], r["tool"])] = r["step"]

    def changed(self, m, t) -> bool:
        return bool(self.step.get((m, t)))

    def state(self, k, m, t, text) -> str:
        """The state in words: an agreement that needed a step says so."""
        return AGREES_AFTER if k == "checked-agrees" and self.changed(m, t) else text

    def sentence(self, m, t) -> str:
        """The step and what the tool itself returns, in plain text; empty without a step."""
        out = []
        for (step, returns), es in self.step.get((m, t), {}).items():
            where = " (%s)" % ", ".join("`%s`" % e for e in es)
            out.append("Before comparing, our script takes a step%s: %s. %s itself returns %s." % (where, step, self.names[t], returns))
        return " ".join(out)

    def against(self, m, t) -> str:
        """What the values of the tool are compared with, for the table of implementations."""
        c = self.side.get((m, t))
        if not c: return ""
        said = [(c[k], w) for k, w in (("definition", "the definition"), ("tools", "other tools only"), ("nothing", "nothing else")) if c[k]]
        if len(said) == 1: return said[0][1]
        return "; ".join("%s (%d of %d entries)" % (w, n, sum(c.values())) for n, w in said)


    def listed(self, m) -> str:
        """Every value computed for the measure, by tool and then by the sources that are no surveyed tool."""
        ks = sorted((k for k in self.run if k[0] == m), key=lambda k: (k[1] not in self.names, k[1]))
        if not ks: return ""
        out = []
        for _, t in ks:
            who = html.escape(self.names[t] if t in self.names else "%s (a second source, not a surveyed tool)" % t)
            out.append("<li>%s: %s</li>" % (who, ", ".join("<code>%s</code>" % e for e in sorted(self.run[(m, t)]))))
        n = sum(len(self.run[k]) for k in ks)
        return ("\n<details><summary>Values computed here for this measure: %d (entries of the manifest, by tool)</summary>\n<ul>\n%s\n</ul>\n</details>\n"
                % (n, "\n".join(out)))


def fitted_line(tool, entry, rule) -> str:
    return "- %s, <code>%s</code>: fitted to the tool's output%s" % (tool, entry, "" if rule == entry else ", <code>%s</code>" % rule)


def fitted(entries, m) -> str:
    """The rules fitted to a tool's own output that its values are held to on the page of measure m."""
    here = entries.fitted.get(m)
    if not here: return ""
    return ("\n**Rules fitted to the tool's output.** Each of these rules was found by running the tool, from its output alone. "
            "That the tool's value equals such a rule shows what the tool did on the networks compared. It is no agreement with a "
            "definition and no second source.\n\n" + "\n".join(fitted_line(html.escape(entries.names.get(t, t), quote=False), e, x) for t, e, x in here) + "\n")


def unfitted(files, entries, page_of) -> list[str]:
    """The values held to a rule fitted to the tool's output whose measure's page does not say so."""
    errs = []
    for m, here in entries.fitted.items():
        concept, anchor = page_of(m)
        body = files[concept].split("{#%s}\n" % anchor, 1)[1].split("\n## ", 1)[0]
        errs += ["page %s: %s of %s does not say that its rule is fitted to the tool's output" % (concept, e, t) for t, e, x in here
                 if fitted_line(html.escape(entries.names.get(t, t), quote=False), e, x) not in body.split("\n")]
    return errs


def without_measure(placed, names, table) -> str:
    """The values of agreement/map.toml that no page of a measure can show, each with its reason."""
    out = []
    for kind, key in (("missing", "wanted"), ("skip", "why")):
        by = collections.OrderedDict()
        for x in placed.get(kind, []): by.setdefault((x[key], x["tool"]), []).append(x["entry"])
        out += [["A measure that the list lacks: " + html.escape(w, quote=False) if kind == "missing" else "No measure: " + html.escape(w, quote=False),
                 html.escape(names.get(t, t), quote=False), ", ".join("<code>%s</code>" % e for e in es)] for (w, t), es in by.items()]
    return table(["What the value is", "Tool", "Entries"], out)


def unshown(files, entries, placed, page_of) -> list[str]:
    """The values that no page shows: each stands on the page of its measure or in the table of those without one."""
    errs = []
    for (m, t), es in entries.run.items():
        concept, anchor = page_of(m)
        body = files[concept].split("{#%s}\n" % anchor, 1)[1].split("\n## ", 1)[0]
        errs += ["page %s: the value %s of %s is not on it" % (concept, e, t) for e in es if "<code>%s</code>" % e not in body]
    for kind in ("missing", "skip"):
        errs += ["page method.md: the value %s of %s is not on it" % (x["entry"], x["tool"]) for x in placed.get(kind, [])
                 if "<code>%s</code>" % x["entry"] not in files["method.md"]]
    return errs


def unsaid(files, entries, states, page_of) -> list[str]:
    """Pages that show a state of an entry whose value was changed first and do not give the step: the concept
    page, the tool's page, the matrix and the findings. `page_of(measure)` is (page, anchor)."""
    errs = []
    for (m, t), st in states.items():
        if not entries.changed(m, t): continue
        first = next(iter(entries.step[(m, t)]))[0]
        concept, anchor = page_of(m)
        body = files[concept].split("{#%s}\n" % anchor, 1)[1].split("\n## ", 1)[0]
        if first not in _plain(body): errs.append("page %s: %s/%s does not give the step before the comparison" % (concept, m, t))
        if st != "checked-agrees": continue
        if AGREES_AFTER not in body: errs.append("page %s: %s/%s says that the tool agrees and not that it does after a step" % (concept, m, t))
        rows = [r for r in files["tools/%s.md" % t].split("<tr>") if "#%s\"" % anchor in r]
        if not any(AGREES_AFTER in r and first in _plain(r) for r in rows):
            errs.append("page tools/%s.md: %s does not give the step before the comparison" % (t, m))
        if not any("#%s\"" % anchor in r and first in _plain(r) for r in files["matrix.md"].split("<tr>")):
            errs.append("page matrix.md: %s/%s does not give the step before the comparison" % (m, t))
    return errs


def _plain(s) -> str:
    return re.sub(r"\s+", " ", s.replace("\\_", "_").replace("\\*", "*").replace("&lt;", "<").replace("&gt;", ">"))


NOT_RUN = re.compile(r"[Dd]ocumented[- ]only|never run|not run|\bDocumented (?:for|as)\b")


def untrue_notes(cid, entry, ran, members, documented) -> list[str]:
    """A definition's status and note against what was run: a concept with an entry that was run has a written
    definition, and a sentence that says "never run" is about measures that were not. `ran` is the set of
    (measure, tool) of the concept that were run, `members` its measures, `documented` the names of the tools
    that are documented only."""
    if not ran: return []
    errs = ["%s: %s was run, with %s, and the text of the variant says %r" % (cid, m, t, NOT_RUN.search(said).group(0))
            for m, t in sorted(ran) for said in [(entry or {}).get("variants", {}).get(m, "")] if NOT_RUN.search(said)]
    if entry is None or entry["status"] == "name_only":
        errs.append("%s: %s was run and judged, and the page has no written definition to judge it by" % (cid, "/".join(sorted(ran)[0])))
    for s in re.split(r"(?<=\.)\s+", (entry or {}).get("note", "")):
        if "never run" not in s: continue
        named = [m for m in members if re.search(r"\W|_", m) and re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(m), s)]
        wrong = sorted(k for k in ran if k[0] in named)
        if wrong: errs.append("%s: the note says that %s was never run, and it was, with %s" % (cid, *wrong[0]))
        elif not named and not re.match(r"The (%s) " % "|".join(map(re.escape, documented)), s) and not re.match(r"(%s)'s " % "|".join(map(re.escape, documented)), s):
            errs.append("%s: the note says 'never run' of the whole concept, and %s was run with %s" % (cid, *sorted(ran)[0]))
    return errs


def _same(a, b) -> bool:
    n = lambda s: re.sub(r"\W+", " ", s).strip().lower()
    return n(a) == n(b)


def name_only(m) -> bool:
    """Whether the definition field of a measure only repeats its name."""
    return _same(m["definition"], m["name"]) or _same(m["definition"], m["variant"])


def opening(c) -> str:
    """The definition of a concept in words, empty where the field only repeats its name before a list of its entries."""
    s = c["definition"]
    if s.startswith(c["name"] + ". Entries grouped here:"): return ""
    return "" if _same(s, c["name"]) else s


def in_words(m, entry) -> str | None:
    """What is computed for a measure: the text of its definition (data/definitions); None where none is written."""
    if entry is None or entry["status"] == "name_only": return None
    return entry.get("variants", {}).get(m["id"])


UNWRITTEN = re.compile(r"^Documented (for|as) |definitions? (is|are) not recorded|give no formula|not recorded in detail")


def defined(m, entry) -> bool:
    """Whether the definition of a measure is written out, and not only that a tool documents it."""
    said = in_words(m, entry)
    return not name_only(m) if said is None else not UNWRITTEN.search(said)


def coverage(measures, concepts, definitions, caps) -> dict:
    """How much of the survey is covered, counted in measures: the numbers of the home page."""
    defs = {}
    for df in definitions.values(): defs.update(df["concepts"])
    cited_by = {c["id"]: bool((defs.get(c["id"]) or {}).get("references")) for c in concepts}
    state = collections.defaultdict(set)
    for r in caps: state[r["measure"]].add(r["state"])
    checked = {m for m, s in state.items() if any(x.startswith("checked-") for x in s)}
    judged_not = {m for m, s in state.items() if "not-judged" in s} - checked
    unknown = {c["id"] for c in concepts if c["subfamily"] == "Unclassified procedures" or c["name"].startswith("Unclassified")}
    return {"measures": len(measures),
            "defined": sum(defined(m, defs.get(m["concept"])) for m in measures),
            "checked": len(checked), "not_judged": len(judged_not),
            "listed": sum(state[m["id"]] <= {"reported-in-docs"} for m in measures),
            "cited": sum(bool(m["references"]) or cited_by[m["concept"]] for m in measures),
            "unknown": sum(m["concept"] in unknown for m in measures)}


def benchmarks(rows) -> str:
    """What the timing rows hold, in one sentence."""
    clean, mem = sum(not r["flag"] for r in rows), sum(bool(r["peak_megabytes"]) for r in rows)
    return ("%d timing rows, of which %s without a flag; the flag of a row says what was wrong with its run, and a flagged time proves nothing. %s"
            % (len(rows), "%d is" % clean if clean == 1 else "%d are" % clean,
               "No row has a memory figure yet." if not mem else "All have a memory figure." if mem == len(rows) else "%d of them hold a memory figure." % mem))


def uncited(concepts, written, entries) -> list[str]:
    """A paper that the text of a page names is in the list of the page, and the list holds what its text rests on."""
    errs, keys = [], bib.find(entries)
    for c in concepts:
        e = written.get(c["id"]) or {}
        listed = set(e.get("references", []))
        if set(c["references"]) != listed:
            errs.append("concepts.json: %s: references differ from those of its definition (data/definitions)" % c["id"])
        text = json.dumps({k: v for k, v in e.items() if k != "references"}, ensure_ascii=False) + " " + c["definition"]
        for authors, year in sorted(set(bib.named(text))):
            found = keys(authors, year)
            if not found: errs.append("definitions: %s: names %s %s, which references.bib does not hold" % (c["id"], authors, year))
            elif not listed & set(found): errs.append("definitions: %s: names %s %s and does not list it (%s)" % (c["id"], authors, year, " or ".join(found)))
    return errs


def example(x, esc) -> str:
    """The worked example of a concept (data/examples.json) as a section of its page."""
    words = x["network"].split()
    links = ", ".join(("%s to %s" % (w[0], w[2]) if ">" in w else "%s with %s" % (w[0], w[1])) if len(w) > 1 else w for w in words)
    kind = "directed edges" if ">" in x["network"] else "edges"
    return "\n## Worked example {#concept-example}\n\nA network with the %s %s.\n\n%s\n\nThe numbers are worked out from the definition, not taken from a tool.\n" % (kind, links, esc(x["text"]))
