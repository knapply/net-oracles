#!/usr/bin/env python3
"""The page "Start here" (start.md): one example carried through, a map of the parts, three paths and ten words.

    python3 scripts/start_here.py check            # the recorded verdict is what the runner prints today
    python3 scripts/start_here.py verdict          # run the guide's library again and write the record

No number of the page is typed. scripts/build.py calls `page`, which reads
  the network          harness/fixtures/kite/edges.csv
  each source's answer harness/golden/TOOL/kite/betweenness.csv
  the printed table    harness/golden/published/kite/betweenness_normalized.csv
  versions, steps, states, reasons, tolerance, counts: data/ (tools.json, entries.csv, capabilities.csv, reasons.json,
                       conventions.json, corroboration/entries.csv, agreement/summary.json, definitions/centrality.json)
  the ten words        data/method.md, the first sentence of each (WORDS), so that the two pages cannot say two things
  the verdict          data/start_here/verdict.txt: what `python3 -m runner verify` printed for the library that
                       runner/JUDGE_YOUR_LIBRARY.md prints, on the kite; `check` and scripts/tests/test_start_here.py run it again
and refuses to write a page whose sentences the files do not bear out (`Unheld`): BCT's answer is not twice the reference at every
node, a source that is said to agree does not, the printed table is not the reference value rounded, the
hanging node no longer hangs. Only the positions of the picture's nodes are chosen here (LAYOUT); they are no fact.
Standard library only, as scripts/build.py is; `verdict` and `check` need what the runner needs."""
import csv
import html
import json
import os
import re
import sys
from fractions import Fraction

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = "https://github.com/knapply/net-oracles/blob/main/"
TREE = "https://github.com/knapply/net-oracles/tree/main/"
NETWORK, ENTRY, NORMALIZED, MEASURE, DIFFERENT = "kite", "betweenness", "betweenness_normalized", "betweenness", "bct"
RECORD = "data/start_here/verdict.txt"
GUIDE = "runner/JUDGE_YOUR_LIBRARY.md"
COMMAND = "python3 -m runner verify --candidate mylib --out mylib-out --fixtures kite"
# where each node of the picture stands; the edges are read from the file
LAYOUT = {0: (40, 62), 1: (40, 138), 2: (112, 22), 3: (112, 100), 4: (112, 178), 5: (184, 62), 6: (184, 138), 7: (246, 100), 8: (304, 100), 9: (360, 100)}
# the ten words, as data/method.md heads them, in the order a newcomer meets them
WORDS = ("Measure", "Fixture", "Entry", "Reference value", "Oracle", "Golden file", "Convention", "Defect", "Established", "Planted fault")


class Unheld(Exception):
    """A sentence of the page that the files do not bear out."""


def hold(ok, said):
    if not ok: raise Unheld("start.md would say what the files do not hold: " + said)


def read(fp):
    with open(fp, encoding="utf-8") as f: return f.read()


def edges(root=ROOT):
    with open(os.path.join(root, "harness", "fixtures", NETWORK, "edges.csv"), newline="", encoding="utf-8") as f:
        return [(int(r["from"]), int(r["to"])) for r in csv.DictReader(f)]


def golden(tool, entry=ENTRY, root=ROOT):
    """The numbers of one reference output, as exact fractions of what is printed; None where there is no such file."""
    fp = os.path.join(root, "harness", "golden", tool, NETWORK, entry + ".csv")
    if not os.path.exists(fp): return None
    lines = read(fp).split("\n")
    hold(lines[0].strip() == "value", "%s begins with the header `value`" % fp)
    return [Fraction(x.strip()) for x in lines[1:] if x.strip()]


def sides(root=ROOT):
    """Every source with an answer for the entry on the network, by the name of its folder."""
    base = os.path.join(root, "harness", "golden")
    return {t: golden(t, root=root) for t in sorted(os.listdir(base)) if os.path.exists(os.path.join(base, t, NETWORK, ENTRY + ".csv"))}


def near(a, b, tol):
    """Equal as two sides are compared: each within its tolerance of the value, so the pair at the sum of the two."""
    return all(abs(x - y) <= 2 * max(Fraction(tol["abs"]), Fraction(tol["rel"]) * max(abs(x), abs(y))) for x, y in zip(a, b)) and len(a) == len(b)


def num(x, digits=4):
    """A number as the page prints it: whole where it is whole, else rounded to four decimals."""
    return str(int(x)) if x == int(x) else ("%.*f" % (digits, float(x)))


def picture(es, ref):
    """The network as an inline SVG: a node's circle grows with its reference value."""
    top = max(ref)
    out = ['<figure class="fd-fig"><svg class="fd-net" viewBox="0 0 400 200" role="img" aria-labelledby="fd-net-t fd-net-d">'
           '<title id="fd-net-t">Krackhardt\'s kite network</title>'
           '<desc id="fd-net-d">%d nodes numbered 0 to %d and %d edges; the edges are listed under the picture.</desc>' % (len(LAYOUT), len(LAYOUT) - 1, len(es))]
    out += ['<line x1="%d" y1="%d" x2="%d" y2="%d"/>' % (*LAYOUT[a], *LAYOUT[b]) for a, b in es]
    for v, (x, y) in LAYOUT.items():
        out.append('<circle cx="%d" cy="%d" r="%.1f"%s/><text x="%d" y="%d">%d</text>' % (
            x, y, 9 + 7 * float(ref[v] / top), ' class="top"' if ref[v] == top else "", x, y + 4, v))
    out.append('</svg><figcaption>The kite. A larger circle is a larger betweenness; node %d has the largest. Edges: %s.</figcaption></figure>' % (
        ref.index(top), ", ".join("%d–%d" % e for e in es)))
    return "".join(out)


def box(x, y, w, h, href, head, lines, cls=""):
    t = '<a href="%s"><rect x="%d" y="%d" width="%d" height="%d" rx="8"/><text class="h" x="%d" y="%d">%s</text>' % (href, x, y, w, h, x + w // 2, y + 20, head)
    t += "".join('<text x="%d" y="%d">%s</text>' % (x + w // 2, y + 37 + 15 * i, s) for i, s in enumerate(lines))
    return '<g class="b %s">%s</a></g>' % (cls, t)


def arrow(x1, y1, x2, y2):
    return '<path class="ar" d="M%d %d L%d %d" marker-end="url(#fd-ah)"/>' % (x1, y1, x2, y2)


def parts_map(n_small, n_run):
    """How question, networks, tools, reference and verdict hang together: an inline SVG whose boxes are links, and the same as a list."""
    steps = [
        ("Question", "measures/", ["a measure,", "its definition"], "one measure with its options, and the published definition written out",
         [("measures/", "Measures"), (TREE + "harness/manifest", "`harness/manifest/`"), (TREE + "data/definitions", "`data/definitions/`")]),
        ("Networks", "method.html#fixtures", ["%d small ones," % n_small, "then larger"], "the same networks for everyone, %d small ones and larger ones, each with its source" % n_small,
         [("method.html#fixtures", "the list"), (TREE + "harness/fixtures", "`harness/fixtures/`")]),
        ("Tools", "tools/", ["%d tools run," % n_run, "as black boxes"], "%d tools, each run as it is installed from a lock; what each printed is kept" % n_run,
         [("tools/", "Tools"), (TREE + "harness/oracles", "`harness/oracles/`"), (TREE + "harness/golden", "`harness/golden/`")]),
        ("Reference", "method.html#reference-value", ["the definition", "worked out directly"], "the value of the definition, worked out by a program written for it, and the sources that agree with it",
         [("method.html#reference-value", "how"), ("not-established.html", "where there is none yet")]),
        ("Comparison", "method.html#how-values-are-compared", ["value by value, within a stated tolerance"], "each tool's value against the reference, within a stated tolerance",
         [("method.html#how-values-are-compared", "the rules"), (REPO + "scripts/agreement.py", "`scripts/agreement.py`")]),
        ("Verdict", "method.html#states", ["agrees · differs by a convention · wrong · not judged"], "agrees, differs by a documented convention, wrong, or not judged, always with the reason",
         [("method.html#states", "what each means")]),
        ("Published", "matrix.html", ["the matrix,", "the findings"], "every verdict in the matrix, every bug and convention in the findings",
         [("matrix.html", "Capability matrix"), ("findings.html", "Findings"), (TREE + "data", "`data/`")]),
        ("Your library", REPO + GUIDE, ["judged by", "the same rules"], "a library of your own, in any language, judged by the same rules",
         [(REPO + GUIDE, "Judge your own library"), (TREE + "runner", "`runner/`")]),
    ]
    geo = [(10, 10, 165, 62), (185, 10, 165, 62), (10, 104, 165, 62), (185, 104, 165, 62), (10, 198, 340, 46), (10, 276, 340, 46), (10, 354, 165, 62), (185, 354, 165, 62)]
    svg = ['<figure class="fd-fig"><svg class="fd-map" viewBox="0 0 360 426" role="group" aria-labelledby="fd-map-t fd-map-d">'
           '<title id="fd-map-t">How the parts hang together</title>'
           '<desc id="fd-map-d">A question and the networks go to the tools and to the reference; their values are compared; the comparison gives a verdict, '
           'which is published and by which a library of your own is judged. The list under the picture says the same.</desc>'
           '<defs><marker id="fd-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z"/></marker></defs>']
    svg += [arrow(92, 72, 92, 102), arrow(267, 72, 267, 102), arrow(150, 72, 210, 102), arrow(210, 72, 150, 102),
            arrow(92, 166, 92, 196), arrow(267, 166, 267, 196), arrow(180, 244, 180, 274), arrow(92, 322, 92, 352), arrow(267, 322, 267, 352)]
    svg += [box(*g, s[1], s[0], s[2], "wide" if g[2] > 200 else "") for g, s in zip(geo, steps)]
    svg.append("</svg></figure>")
    listed = "\n".join("%d. **%s**: %s. %s." % (i + 1, s[0], s[3], ", ".join("[%s](%s)" % (t, h) for h, t in s[4])) for i, s in enumerate(steps))
    return "".join(svg) + "\n\n" + listed


def words(method_text):
    """The ten words with the first sentence that data/method.md gives each."""
    out = []
    for w in WORDS:
        m = re.search(r"^- \*\*%s\*\*(?: \([^)]*\))?: (.*)$" % re.escape(w), method_text, re.M)
        hold(m, "data/method.md has the word %s in its list" % w)
        first = re.match(r"(.*?[.:])(?= [A-Z(\[]|$)", m.group(1))
        out.append("- **%s**: %s" % (w, (first.group(1) if first else m.group(1)).rstrip(":") .rstrip(".") + "."))
    return "\n".join(out)


def record(root=ROOT):
    """The lines of the recorded verdict: WRONG, one FAIL, and the last line."""
    lines = [x for x in read(os.path.join(root, RECORD)).split("\n") if x and not x.startswith("#")]
    hold(len(lines) == 3 and lines[0].startswith("WRONG ") and lines[1].startswith("FAIL ") and lines[2].startswith("verify "),
         RECORD + " holds a WRONG line, a FAIL line and the last line of the run")
    return lines


def page(d, h, method_text, root=ROOT):
    """The body of start.md. `d` is build.load_all(); `h` the helpers of build.py (table, esc, code, state_tag, cite, n_run)."""
    table, esc, code = h["table"], h["esc"], h["code"]
    tool = {t["id"]: t for t in d["tools"]}
    es = edges(root)
    fx = next(x for x in d["fixtures"] if x["name"] == NETWORK)
    n = fx["nodes"]
    hold(n == len(LAYOUT) == 1 + max(max(e) for e in es) and fx["edges"] == len(es), "the picture has every node and edge of the network")
    by = sides(root)
    ref = by["definition"]
    tol = next(c["tolerance"] for c in d["conventions"] if c["measure"] == MEASURE and c["variant"] == ENTRY)
    same = [t for t in by if t != "definition" and near(by[t], ref, tol)]
    other = [t for t in by if t != "definition" and t not in same]
    hold(other == [DIFFERENT], "of the sources on the kite, %s alone differs from the definition (those that differ: %s)" % (DIFFERENT, ", ".join(other)))
    twice = by[DIFFERENT]
    hold(all(abs(t - 2 * r) <= Fraction(1, 10**9) for t, r in zip(twice, ref)) and any(ref), "BCT's value is twice the reference value at every node")
    # the node that hangs on one neighbour: every path from it to the others passes that neighbour
    deg = {v: [b if a == v else a for a, b in es if v in (a, b)] for v in range(n)}
    leaf = [v for v in deg if len(deg[v]) == 1]
    hold(len(leaf) == 1, "one node of the kite has one neighbour")
    leaf, gate = leaf[0], deg[leaf[0]][0]
    hold(ref[gate] == n - 2 and ref[leaf] == 0, "the neighbour of the hanging node lies between it and the %d others, and on no other shortest path" % (n - 2))
    top = ref.index(max(ref))
    formula = next(f for f in d["definitions"]["centrality.json"]["concepts"][MEASURE]["formulas"] if "raw" in f["applies_to"])
    ents = {r["tool"]: r for r in d["entries"] if r["entry"] == ENTRY and r["measure"] == MEASURE}
    state = {r["tool"]: r["state"] for r in d["capabilities"] if r["measure"] == MEASURE}
    why = {r["tool"]: r for r in d["reasons"] if r["measure"] == MEASURE}
    stepped = [t for t in same if ents[t]["step"]]
    hold(stepped and all("twice the reference value" in ents[t]["tool_returns"] for t in stepped) and not ents[DIFFERENT]["step"],
         "the tools whose answer is halved first return twice the reference value, and BCT's is taken as it is")
    name = lambda t: esc(tool[t]["name"])
    mlink = "measures/centrality/betweenness.html"

    values = table(["Node", "The definition", "%d tools" % len(same), name(DIFFERENT)],
                   [[str(v), num(ref[v]), num(by[same[0]][v]), num(twice[v])] for v in range(n)])
    rows = []
    for t in same + other:
        on_kite = ("%s: %s, so it is %s before it is compared" % ("the same after a step", esc(ents[t]["tool_returns"].split(":")[0]), esc(ents[t]["step"])) if ents[t]["step"]
                   else "the same" if t in same else "twice as much at every node")
        rows.append(["%s %s" % (name(t), esc(tool[t]["version_tested"])), on_kite,
                     h["state_tag"](state[t]) + (" " + esc(why[t]["short"]) + " [details](%s#why-%s-%s)" % (mlink, MEASURE, t) if t in why else "")])
    cor = next(r for r in d["corroboration"] if r["entry"] == ENTRY)
    lineages = cor["agreeing_lineages"].split(";")
    hold(cor["status"] == "corroborated" and cor["rows"] == cor["corroborated_rows"], "betweenness is established on every network where it is asked")
    printed, normal = golden("published", NORMALIZED, root), golden("definition", NORMALIZED, root)
    hold(len(printed) == n and all(round(a, 3) == round(b, 3) for a, b in zip(printed, normal)) and any(printed),
         "every printed number is the reference value rounded to three decimals")
    summary = json.loads(read(os.path.join(root, "data", "agreement", "summary.json")))
    plants = summary["canaries"]
    hold(plants and all(p["ok"] for p in plants), "every planted fault of the last judgement came out as planted")
    wrong, fail, last = record(root)
    m = re.search(r"index (\d+): (\S+) against (\S+)\)", fail)
    hold(m and int(m[1]) == top and Fraction(m[3]) == ref[top] and Fraction(m[2]) == twice[top], "the recorded verdict names the node and the two values of the table above")
    cov = h["coverage"]
    n_open = len(d["open"])

    return f"""# Start here

Tools for network analysis, such as igraph and NetworkX, often print different numbers for the same measure on the same network. This site runs {h['n_run']} tools on the same networks, works out what the published definition gives wherever that can be done directly, and says of each difference whether it is a choice the definition leaves open, a bug, or a value that nothing settles yet. It is unfinished: of {cov['measures']} measures listed, {cov['checked']} have a tool that was run and checked.

It is for three kinds of reader: someone whose two tools disagree, the author of a library who wants it tested, and someone who doubts a number and wants to see where it comes from. Each has [a short path below](#paths).

## One example, from beginning to end {{#example}}

### 1. A network {{#example-network}}

{picture(es, ref)}

This is {esc(fx['description'])} ({h['cite'](fx['references'][0])}): {n} nodes and {len(es)} edges, with no direction and no weights. Here it is one of the {h['n_small']} small networks that everything is compared on. Its file is [`harness/fixtures/{NETWORK}/edges.csv`]({REPO}harness/fixtures/{NETWORK}/edges.csv), and the nodes are numbered as they are there.

### 2. A question {{#example-question}}

How much does each node lie *between* the others? Take every pair of other nodes and the shortest paths between them. A node's betweenness is the number of pairs whose shortest path runs through it. Where a pair has several shortest paths, the node gets the share of them that it lies on.

<div class="formula">\\[{formula['latex']}\\]</div>

<p>Here \\(\\sigma_{{st}}\\) is the number of shortest paths from \\(s\\) to \\(t\\), and \\(\\sigma_{{st}}(v)\\) the number of those that pass through \\(v\\). {html.escape(formula['where'], quote=False)} (<a href="{mlink}">The full definition and its sources</a>.)</p>

One value can be seen without a computer. Node {leaf} has one neighbour, node {gate}. Every path from node {leaf} to any of the {n - 2} other nodes passes node {gate}, and node {gate} lies on no other shortest path. So the betweenness of node {gate} is {num(ref[gate])}, and that of node {leaf} is {num(ref[leaf])}.

### 3. What each tool answers {{#example-answers}}

{len(by) - 1} tools were run on this network. The column in the middle stands for {len(same)} of them, which give the same numbers. Numbers are cut to four decimals here; the files hold 17 digits.

{values}

Read a row like this: for node {top}, the definition gives {num(ref[top])}, {len(same)} tools give {num(by[same[0]][top])}, and {name(DIFFERENT)} gives {num(twice[top])}.

### 4. Where one differs, and why {{#example-differs}}

{name(DIFFERENT)} answers exactly twice as much at every node. In a network without direction, the pair (a, b) and the pair (b, a) are the same pair. The definition counts it once; {name(DIFFERENT)} counts it twice. Here that is recorded as a *convention*, not as a bug: a choice that authors make differently. The entry says which choice the tool makes, in these words: "{esc(why[DIFFERENT]['short'])}" ([How a convention is told from a bug](findings.html#rule).)

{len(stepped)} of the tools in the middle column ({", ".join(name(t) for t in stepped)}) also count each pair twice by themselves. Our script halves their answer before it is compared, and the table below says so, because a reader who calls the tool directly sees the doubled number.

The same tools are then run on every other small network, and on betweenness with weights and with other options. The last column is the label each tool carries for betweenness as a whole. A tool that agrees on the kite can still differ, or be wrong, elsewhere:

{table(["Tool and version", "On the kite", "Over all networks and options"], rows)}

Each label links to what it means, and *details* leads to the full reason on [the page of the measure]({mlink}).

### 5. How the right answer is established {{#example-right}}

No tool is taken as right. Four things stand behind the middle columns:

1. **The definition, worked out directly.** A program written for this survey evaluates the formula above ([`harness/oracles/core_definition_oracle.py`]({REPO}harness/oracles/core_definition_oracle.py)). It imports none of the tools.
2. **Sources that share no code agree.** Tools built on one library count as one source. For this entry the values of {len(lineages)} independent sources are compared, and on each of the {cor['rows']} networks where it is asked at least two of them agree ([`data/corroboration/entries.csv`]({REPO}data/corroboration/entries.csv)).
3. **A printed table.** The paper that introduced the kite ({h['cite'](fx['references'][0])}) prints betweenness divided by the number of pairs, to three decimals. The reference value, divided the same way and rounded to three decimals, is the printed number at every node ([`harness/golden/published/{NETWORK}/{NORMALIZED}.csv`]({REPO}harness/golden/published/{NETWORK}/{NORMALIZED}.csv)).
4. **The check is tested.** Before any label is written, {len(plants)} cases whose outcome is known are planted in the comparison, wrong values among them, and each must come out as planted. In the last judgement all {sum(p['ok'] for p in plants)} did ([`data/agreement/summary.json`]({REPO}data/agreement/summary.json)).

Not every measure stands this well. A value that only one source gives is not called established: [Not established](not-established.html) lists {n_open} such entries, and {cov['listed']} of the {cov['measures']} listed measures were never run at all ([the counts](./#coverage)).

### 6. What a wrong answer looks like {{#example-wrong}}

Suppose a library of your own counts each pair twice, as {name(DIFFERENT)} does, and says so nowhere. The [guide for authors]({REPO}{GUIDE}) prints such a library, in three small files. Judged on the kite alone (`{COMMAND}`), the runner prints these lines among others:

<pre class="fd-out"><code>{html.escape(wrong, quote=False)}
{html.escape(fail, quote=False)}
{html.escape(last, quote=False)}</code></pre>

The first line names the measure and what the wrong value turned out to be: twice the reference. The second is one of the failed rows: at node {m[1]} the library said {m[2]}, the definition says {m[3]}. The last line is the verdict. A convention that is declared no longer fails. It is not counted as agreement either, and a run that rests on such declarations does not pass. An answer that fits no known convention reads `No reading tried fits`, with the smallest network that shows it.

## How the parts hang together {{#parts}}

{parts_map(h['n_small'], h['n_run'])}

## Three paths {{#paths}}

### Why do my two tools disagree? {{#path-disagree}}

1. Find the measure: type its name in the search box at the top, or look in [Measures](measures/). The names that tools use for it are in [Names and manifest keys](keys.html).
2. On the page of the measure, read *Definition*, then the table *Implementations* under the name of the variant you use (normalized, weighted, ...). It has one row for each tool, with its label and the reason. [Betweenness]({mlink}#betweenness) is an example.
3. A label *differs by convention* names the choice the tool makes. A label *defect* links to a finding with a short program that shows the bug: [Findings](findings.html), or the page of [your tool](tools/).
4. To see many measures at once, open the [Capability matrix](matrix.html) and type the name of the measure or the family in the filter box.
5. If the label is *not judged* or *reported in docs*, nothing here settles your question yet. [What each label means](method.html#states).

### Is my library right? {{#path-library}}

1. Read [Judge your own library]({REPO}{GUIDE}): three small files and one command, in any language.
2. Look up what each measure is called there, and what to return: [Names and manifest keys](keys.html).
3. Run it and read the answer as in section 6 above. [Section 3 of the guide]({REPO}{GUIDE}#3-read-the-answer) explains every line.
4. For each wrong row, change the library, or declare the convention you follow ([section 4]({REPO}{GUIDE}#4-change-it-or-declare-it)). A declared row is not counted as agreement.
5. Rows where the reference has one source are counted apart. [Not established](not-established.html) says which.

### Why should I believe this? {{#path-believe}}

1. Follow one number to its source. The call that was made for each tool is in [`data/conventions.json`]({REPO}data/conventions.json), and the answers are files: [`harness/golden/`]({TREE}harness/golden). The networks are files with their origin: [the list](method.html#fixtures).
2. Read how the reference value is made and what counts as an independent source: [the reference value](method.html#reference-value), and the rule at the head of [`agreement/lineage.toml`]({REPO}agreement/lineage.toml).
3. Run a bug yourself. Every defect in [Findings](findings.html) carries a complete program and what it prints.
4. See that the checks can fail: cases with a known outcome are planted, and each must come out as planted ([the agreement lane](method.html#agreement-lane)).
5. Read what is not claimed: [Not established](not-established.html), and [what is excused and how much](method.html#excuses).

## Ten words {{#words}}

These pages use some words in a narrow sense. The sentences are those of [the full list](method.html#words).

{words(method_text)}
"""


# ---------------------------------------------------------------- the links
def anchors(text):
    """The places of a page that a link can name: {#id} of a heading, id="..." of an element, and the theme's id of a plain heading."""
    out = set(re.findall(r"\{#([^}]+)\}", text)) | set(re.findall(r'\bid="([^"]+)"', text))
    for head in re.findall(r"^#{1,6} (.*?)(?:\s*\{#[^}]*\})?\s*$", text, re.M):
        out.add(re.sub(r"[^a-z0-9 -]", "", re.sub(r"[`*\\]", "", head).lower()).strip().replace(" ", "-"))
    return out


def broken_links(pages, files, root=ROOT):
    """The links of the pages `pages` (start.md, index.md) that lead nowhere: a page of the site that is not generated, an
    anchor that its page does not hold, a file or folder of the repository that is not in the tree, a section that the guide
    does not have. Links to other sites are not followed."""
    errs = []
    for page_ in pages:
        text = files[page_]
        for href in sorted(set(re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'href="([^"]+)"', text))):
            target, _, frag = href.partition("#")
            if target.startswith((REPO, TREE)):
                rel = target[len(REPO if target.startswith(REPO) else TREE):]
                fp = os.path.join(root, rel)
                if not os.path.exists(fp): errs.append("%s links to %s, which is not in the tree" % (page_, rel))
                elif frag and frag not in anchors(read(fp)): errs.append("%s links to #%s of %s, which has no such heading" % (page_, frag, rel))
                continue
            if re.match(r"[a-z]+:", target): continue
            md = (page_ if target in ("", "./") and page_ == "index.md" else "index.md" if target == "./" else page_ if not target
                  else target + "index.md" if target.endswith("/") else re.sub(r"\.html$", ".md", target))
            held = files[md] if md in files else read(os.path.join(root, md)) if os.path.isfile(os.path.join(root, md)) else None
            if held is None:
                errs.append("%s links to %s, which is no page of the site" % (page_, target))
            elif frag and frag not in anchors(held):
                errs.append("%s links to #%s of %s, which has no such place" % (page_, frag, md))
    return errs


# ---------------------------------------------------------------- the recorded verdict
def printed_library(to, root=ROOT):
    """The files that the guide prints, written into the directory `to`."""
    text = read(os.path.join(root, GUIDE))
    names = []
    for _lang, body in re.findall(r"^```(\w+)\n(.*?)^```$", text, re.M | re.S):
        m = re.match(r"# file: (\S+)\n", body)
        if m:
            names.append(m[1])
            with open(os.path.join(to, m[1]), "w", encoding="utf-8") as f: f.write(body)
    return names


def run(root=ROOT):
    """What the runner prints for the guide's library on the kite: (WRONG lines, FAIL lines, last line)."""
    import contextlib, io, tempfile
    sys.path.insert(0, root)
    from runner import verify
    with tempfile.TemporaryDirectory() as tmp:
        lib, out = os.path.join(tmp, "mylib"), os.path.join(tmp, "mylib-out")
        os.makedirs(lib)
        printed_library(lib, root)
        text = io.StringIO()
        with contextlib.redirect_stdout(text), contextlib.redirect_stderr(io.StringIO()):
            verify.main(["--candidate", lib, "--out", out, "--fixtures", NETWORK, "--max-print", "1000"])
    lines = text.getvalue().split("\n")
    return ([x for x in lines if x.startswith("WRONG ")], [x for x in lines if x.startswith("FAIL ")],
            next((x for x in reversed(lines) if x.startswith("verify ")), ""))


def stale(root=ROOT, ran=None):
    """Why the record is not what the runner prints today; nothing when it is."""
    wrong, fail, last = record(root)
    wrongs, fails, end = ran or run(root)
    out = []
    if wrongs != [wrong]: out.append("the runner's WRONG lines are %r, the record has %r" % (wrongs, wrong))
    if fail not in fails: out.append("no FAIL line of the runner is the recorded %r" % fail)
    if end != last: out.append("the runner ends with %r, the record with %r" % (end, last))
    return out


HEAD = """# What `%s` prints, among other lines, for the library that
# %s prints (its three files, as they stand there): the line of the measure, the failed row against the
# definition, and the last line. Written by `python3 scripts/start_here.py verdict`; start.md quotes it, and
# scripts/tests/test_start_here.py runs the library again and fails when the runner prints anything else.
"""


def main(argv):
    if argv[:1] == ["verdict"]:
        wrongs, fails, end = run()
        fail = [x for x in fails if x.startswith("FAIL %s/%s/definition:" % (NETWORK, ENTRY))]
        if len(wrongs) != 1 or len(fail) != 1 or not end:
            print("the run did not give one WRONG line, one failed row against the definition and a last line")
            return 1
        os.makedirs(os.path.dirname(os.path.join(ROOT, RECORD)), exist_ok=True)
        with open(os.path.join(ROOT, RECORD), "w", encoding="utf-8") as f: f.write(HEAD % (COMMAND, GUIDE) + "\n".join([wrongs[0], fail[0], end]) + "\n")
        print("wrote " + RECORD)
        return 0
    if argv[:1] == ["check"]:
        errs = stale()
        for e in errs: print("PROBLEM " + e)
        print("%s: %s" % (RECORD, "%d problems; python3 scripts/start_here.py verdict writes it again" % len(errs) if errs else "what the runner prints"))
        return 1 if errs else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
