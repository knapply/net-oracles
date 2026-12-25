#!/usr/bin/env python3
"""Sentences and counts that more than one generated page needs, each written once (scripts/build.py prints them).

Standard library only.
"""
from __future__ import annotations

import collections
import re

# Where a reference value comes from. The one sentence for it: every page that says it prints this.
REFERENCE = ("The reference value is the value of the published definition, worked out by a direct evaluation that shares "
             "no code with any tool, on every network where such an evaluation exists; on the others there is none, and "
             "tools are only compared with the tools of other libraries.")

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
        for r in rows:
            k = (r["measure"], r["tool"])
            self.side[k][r["against"]] += 1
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
        if not c["tools"]: return "the definition"
        if not c["definition"]: return "other tools only"
        return "the definition; other tools only for %d of %d entries" % (c["tools"], sum(c.values()))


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
