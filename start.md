---
title: Start here
layout: default
nav_order: 1.5
permalink: /start.html
---

{% raw %}

# Start here

Tools for network analysis, such as igraph and NetworkX, often print different numbers for the same measure on the same network. This site runs 39 tools on the same networks, works out what the published definition gives wherever that can be done directly, and says of each difference whether it is a choice the definition leaves open, a bug, or a value that nothing settles yet. It is unfinished: of 1648 measures listed, 402 have a tool that was run and checked.

It is for three kinds of reader: someone whose two tools disagree, the author of a library who wants it tested, and someone who doubts a number and wants to see where it comes from. Each has [a short path below](#paths).

## One example, from beginning to end {#example}

### 1. A network {#example-network}

<figure class="fd-fig"><svg class="fd-net" viewBox="0 0 400 200" role="img" aria-labelledby="fd-net-t fd-net-d"><title id="fd-net-t">Krackhardt's kite network</title><desc id="fd-net-d">10 nodes numbered 0 to 9 and 18 edges; the edges are listed under the picture.</desc><line x1="40" y1="62" x2="40" y2="138"/><line x1="40" y1="62" x2="112" y2="22"/><line x1="40" y1="62" x2="112" y2="100"/><line x1="40" y1="62" x2="184" y2="62"/><line x1="40" y1="138" x2="112" y2="100"/><line x1="40" y1="138" x2="112" y2="178"/><line x1="40" y1="138" x2="184" y2="138"/><line x1="112" y1="22" x2="112" y2="100"/><line x1="112" y1="22" x2="184" y2="62"/><line x1="112" y1="100" x2="112" y2="178"/><line x1="112" y1="100" x2="184" y2="62"/><line x1="112" y1="100" x2="184" y2="138"/><line x1="112" y1="178" x2="184" y2="138"/><line x1="184" y1="62" x2="184" y2="138"/><line x1="184" y1="62" x2="246" y2="100"/><line x1="184" y1="138" x2="246" y2="100"/><line x1="246" y1="100" x2="304" y2="100"/><line x1="304" y1="100" x2="360" y2="100"/><circle cx="40" cy="62" r="9.4"/><text x="40" y="66">0</text><circle cx="40" cy="138" r="9.4"/><text x="40" y="142">1</text><circle cx="112" cy="22" r="9.0"/><text x="112" y="26">2</text><circle cx="112" cy="100" r="10.8"/><text x="112" y="104">3</text><circle cx="112" cy="178" r="9.0"/><text x="112" y="182">4</text><circle cx="184" cy="62" r="13.2"/><text x="184" y="66">5</text><circle cx="184" cy="138" r="13.2"/><text x="184" y="142">6</text><circle cx="246" cy="100" r="16.0" class="top"/><text x="246" y="104">7</text><circle cx="304" cy="100" r="13.0"/><text x="304" y="104">8</text><circle cx="360" cy="100" r="9.0"/><text x="360" y="104">9</text></svg><figcaption>The kite. A larger circle is a larger betweenness; node 7 has the largest. Edges: 0–1, 0–2, 0–3, 0–5, 1–3, 1–4, 1–6, 2–3, 2–5, 3–4, 3–5, 3–6, 4–6, 5–6, 5–7, 6–7, 7–8, 8–9.</figcaption></figure>

This is Krackhardt's kite network ([krackhardt1990assessing](references.html#krackhardt1990assessing)): 10 nodes and 18 edges, with no direction and no weights. Here it is one of the 41 small networks that everything is compared on. Its file is [`harness/fixtures/kite/edges.csv`](https://github.com/knapply/net-oracles/blob/main/harness/fixtures/kite/edges.csv), and the nodes are numbered as they are there.

### 2. A question {#example-question}

How much does each node lie *between* the others? Take every pair of other nodes and the shortest paths between them. A node's betweenness is the number of pairs whose shortest path runs through it. Where a pair has several shortest paths, the node gets the share of them that it lies on.

<div class="formula">\[C_B(v)=\sum_{\substack{s\ne v\ne t\\ s,t\in V}}\frac{\sigma_{st}(v)}{\sigma_{st}}\]</div>

<p>Here \(\sigma_{st}\) is the number of shortest paths from \(s\) to \(t\), and \(\sigma_{st}(v)\) the number of those that pass through \(v\). Sum over ordered pairs \((s,t)\) with \(\sigma_{st}&gt;0\). For an undirected graph each unordered pair is counted once, so the value is half of this sum. Pairs without a path are not terms of the sum. (<a href="measures/centrality/betweenness.html">The full definition and its sources</a>.)</p>

One value can be seen without a computer. Node 9 has one neighbour, node 8. Every path from node 9 to any of the 8 other nodes passes node 8, and node 8 lies on no other shortest path. So the betweenness of node 8 is 8, and that of node 9 is 0.

### 3. What each tool answers {#example-answers}

13 tools were run on this network. The column in the middle stands for 12 of them, which give the same numbers. Numbers are cut to four decimals here; the files hold 17 digits.

<div class="table-wrapper"><table><thead><tr><th>Node</th><th>The definition</th><th>12 tools</th><th>BCT (Octave)</th></tr></thead><tbody><tr><td>0</td><td>0.8333</td><td>0.8333</td><td>1.6667</td></tr><tr><td>1</td><td>0.8333</td><td>0.8333</td><td>1.6667</td></tr><tr><td>2</td><td>0</td><td>0</td><td>0</td></tr><tr><td>3</td><td>3.6667</td><td>3.6667</td><td>7.3333</td></tr><tr><td>4</td><td>0</td><td>0</td><td>0</td></tr><tr><td>5</td><td>8.3333</td><td>8.3333</td><td>16.6667</td></tr><tr><td>6</td><td>8.3333</td><td>8.3333</td><td>16.6667</td></tr><tr><td>7</td><td>14</td><td>14</td><td>28</td></tr><tr><td>8</td><td>8</td><td>8</td><td>16</td></tr><tr><td>9</td><td>0</td><td>0</td><td>0</td></tr></tbody></table></div>

Read a row like this: for node 7, the definition gives 14, 12 tools give 14, and BCT (Octave) gives 28.

### 4. Where one differs, and why {#example-differs}

BCT (Octave) answers exactly twice as much at every node. In a network without direction, the pair (a, b) and the pair (b, a) are the same pair. The definition counts it once; BCT (Octave) counts it twice. Here that is recorded as a *convention*, not as a bug: a choice that authors make differently. The entry says which choice the tool makes, in these words: "Different convention (normalization, parallel edges and self-loops): BCT counts both orderings of a pair of nodes, so on an undirected network its value is exactly twice the reference value." ([How a convention is told from a bug](findings.html#rule).)

3 of the tools in the middle column (bctpy, netrankr, NetworKit) also count each pair twice by themselves. Our script halves their answer before it is compared, and the table below says so, because a reader who calls the tool directly sees the doubled number.

The same tools are then run on every other small network, and on betweenness with weights and with other options. The last column is the label each tool carries for betweenness as a whole. A tool that agrees on the kite can still differ, or be wrong, elsewhere:

<div class="table-wrapper"><table><thead><tr><th>Tool and version</th><th>On the kite</th><th>Over all networks and options</th></tr></thead><tbody><tr><td>bctpy 0.6.1</td><td>the same after a step: each unordered pair of ends counted twice, so it is halved on undirected networks before it is compared</td><td><a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (normalization and parallel edges): BCT counts both orderings of a pair of nodes, so on an undirected network its value is exactly twice the reference value. <a href="measures/centrality/betweenness.html#why-betweenness-bctpy">details</a></td></tr><tr><td>Boost Graph Library 1.92</td><td>the same</td><td><a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: brandes_betweenness_centrality with a length of 0 depends on which end of the edge is settled first (F451). <a href="measures/centrality/betweenness.html#why-betweenness-boost">details</a></td></tr><tr><td>Gephi toolkit 0.11.3</td><td>the same</td><td><a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td></tr><tr><td>graph-tool 4.6</td><td>the same</td><td><a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Betweenness from pivots is not rescaled with norm = False, so it is no unbiased estimate (F436); Weighted betweenness loses or invents ties between paths whose lengths are fractions (F454). <a href="measures/centrality/betweenness.html#why-betweenness-graphtool">details</a></td></tr><tr><td>igraph (R) 2.3.4</td><td>the same</td><td><a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td></tr><tr><td>JGraphT 1.5.2</td><td>the same</td><td><a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (normalization): JGraphT divides undirected betweenness by (n-1)(n-2) rather than (n-1)(n-2)/2, so its normalized value is exactly half the reference value. <a href="measures/centrality/betweenness.html#why-betweenness-jgrapht">details</a></td></tr><tr><td>netrankr 2.0.0</td><td>the same after a step: the sum over ordered pairs, so it is halved before it is compared</td><td><a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td></tr><tr><td>NetworKit 11.3</td><td>the same after a step: each unordered pair of ends counted twice, so it is halved on undirected networks before it is compared</td><td><a class="st st-t st-ok" href="method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td></tr><tr><td>NetworkX 3.7</td><td>the same</td><td><a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted betweenness compares float path lengths exactly, so ties are lost or found by rounding (F137). <a href="measures/centrality/betweenness.html#why-betweenness-networkx">details</a></td></tr><tr><td>igraph (Python) 1.0.0</td><td>the same</td><td><a class="st st-t st-defect" href="method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Wrong on some inputs: Weighted betweenness exceeds its maximum when edge lengths differ by a factor of 1e10 or more (F100). <a href="measures/centrality/betweenness.html#why-betweenness-pyigraph">details</a></td></tr><tr><td>rustworkx 0.18.1</td><td>the same</td><td><a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (not named): Below three nodes there is no pair of other nodes and the constant (n - 1)(n - 2) is 0: 0 / 0, no value. rustworkx writes 0. <a href="measures/centrality/betweenness.html#why-betweenness-rustworkx">details</a></td></tr><tr><td>sna 2.8</td><td>the same</td><td><a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (parallel edges): sna works on an adjacency matrix, so parallel edges count as one tie; the reference value counts each edge. <a href="measures/centrality/betweenness.html#why-betweenness-sna">details</a></td></tr><tr><td>BCT (Octave) 2019-03-03</td><td>twice as much at every node</td><td><a class="st st-t st-conv" href="method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Different convention (normalization, parallel edges and self-loops): BCT counts both orderings of a pair of nodes, so on an undirected network its value is exactly twice the reference value. <a href="measures/centrality/betweenness.html#why-betweenness-bct">details</a></td></tr></tbody></table></div>

Each label links to what it means, and *details* leads to the full reason on [the page of the measure](measures/centrality/betweenness.html).

### 5. How the right answer is established {#example-right}

No tool is taken as right. Four things stand behind the middle columns:

1. **The definition, worked out directly.** A program written for this survey evaluates the formula above ([`harness/oracles/core_definition_oracle.py`](https://github.com/knapply/net-oracles/blob/main/harness/oracles/core_definition_oracle.py)). It imports none of the tools.
2. **Sources that share no code agree.** Tools built on one library count as one source. For this entry the values of 12 independent sources are compared, and on each of the 41 networks where it is asked at least two of them agree ([`data/corroboration/entries.csv`](https://github.com/knapply/net-oracles/blob/main/data/corroboration/entries.csv)).
3. **A printed table.** The paper that introduced the kite ([krackhardt1990assessing](references.html#krackhardt1990assessing)) prints betweenness divided by the number of pairs, to three decimals. The reference value, divided the same way and rounded to three decimals, is the printed number at every node ([`harness/golden/published/kite/betweenness_normalized.csv`](https://github.com/knapply/net-oracles/blob/main/harness/golden/published/kite/betweenness_normalized.csv)).
4. **The check is tested.** Before any label is written, 13 cases whose outcome is known are planted in the comparison, wrong values among them, and each must come out as planted. In the last judgement all 13 did ([`data/agreement/summary.json`](https://github.com/knapply/net-oracles/blob/main/data/agreement/summary.json)).

Not every measure stands this well. A value that only one source gives is not called established: [Not established](not-established.html) lists 180 such entries, and 1146 of the 1648 listed measures were never run at all ([the counts](./#coverage)).

### 6. What a wrong answer looks like {#example-wrong}

Suppose a library of your own counts each pair twice, as BCT (Octave) does, and says so nowhere. The [guide for authors](https://github.com/knapply/net-oracles/blob/main/runner/JUDGE_YOUR_LIBRARY.md) prints such a library, in three small files. Judged on the kite alone (`python3 -m runner verify --candidate mylib --out mylib-out --fixtures kite`), the runner prints these lines among others:

<pre class="fd-out"><code>WRONG betweenness: 13 of 14 rows, on 1 of 1 graph. All equal 2 times the reference; declare it or change it: declared, such rows may be at most a tenth of those held to a value in a run that passes. 13 of them equal bct too, a reading the manifest knows for this measure (BCT's betweenness_bin counts ordered pairs, so an undirected network's value is exactly twice the definition's (checked on every undirected network with a nonzero value); a BCT call takes a binary adjacency matrix, which cannot carry loops or parallel edges...)
FAIL kite/betweenness/definition: mismatch.value (index 7: 28.0 against 14.0)
verify fails: 13 rows failed; 2 of 3 cells (a measure on a network) held to a value, 1 with a row that failed; of 32 rows (such a cell against one source) 13 failed, 19 agreed with the established answer (not a gate run: --fixtures)</code></pre>

The first line names the measure and what the wrong value turned out to be: twice the reference. The second is one of the failed rows: at node 7 the library said 28.0, the definition says 14.0. The last line is the verdict. A convention that is declared no longer fails. It is not counted as agreement either, and a run that rests on such declarations does not pass. An answer that fits no known convention reads `No reading tried fits`, with the smallest network that shows it.

## How the parts hang together {#parts}

<figure class="fd-fig"><svg class="fd-map" viewBox="0 0 360 426" role="group" aria-labelledby="fd-map-t fd-map-d"><title id="fd-map-t">How the parts hang together</title><desc id="fd-map-d">A question and the networks go to the tools and to the reference; their values are compared; the comparison gives a verdict, which is published and by which a library of your own is judged. The list under the picture says the same.</desc><defs><marker id="fd-ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z"/></marker></defs><path class="ar" d="M92 72 L92 102" marker-end="url(#fd-ah)"/><path class="ar" d="M267 72 L267 102" marker-end="url(#fd-ah)"/><path class="ar" d="M150 72 L210 102" marker-end="url(#fd-ah)"/><path class="ar" d="M210 72 L150 102" marker-end="url(#fd-ah)"/><path class="ar" d="M92 166 L92 196" marker-end="url(#fd-ah)"/><path class="ar" d="M267 166 L267 196" marker-end="url(#fd-ah)"/><path class="ar" d="M180 244 L180 274" marker-end="url(#fd-ah)"/><path class="ar" d="M92 322 L92 352" marker-end="url(#fd-ah)"/><path class="ar" d="M267 322 L267 352" marker-end="url(#fd-ah)"/><g class="b "><a href="measures/"><rect x="10" y="10" width="165" height="62" rx="8"/><text class="h" x="92" y="30">Question</text><text x="92" y="47">a measure,</text><text x="92" y="62">its definition</text></a></g><g class="b "><a href="method.html#fixtures"><rect x="185" y="10" width="165" height="62" rx="8"/><text class="h" x="267" y="30">Networks</text><text x="267" y="47">41 small ones,</text><text x="267" y="62">then larger</text></a></g><g class="b "><a href="tools/"><rect x="10" y="104" width="165" height="62" rx="8"/><text class="h" x="92" y="124">Tools</text><text x="92" y="141">39 tools run,</text><text x="92" y="156">as black boxes</text></a></g><g class="b "><a href="method.html#reference-value"><rect x="185" y="104" width="165" height="62" rx="8"/><text class="h" x="267" y="124">Reference</text><text x="267" y="141">the definition</text><text x="267" y="156">worked out directly</text></a></g><g class="b wide"><a href="method.html#how-values-are-compared"><rect x="10" y="198" width="340" height="46" rx="8"/><text class="h" x="180" y="218">Comparison</text><text x="180" y="235">value by value, within a stated tolerance</text></a></g><g class="b wide"><a href="method.html#states"><rect x="10" y="276" width="340" height="46" rx="8"/><text class="h" x="180" y="296">Verdict</text><text x="180" y="313">agrees · differs by a convention · wrong · not judged</text></a></g><g class="b "><a href="matrix.html"><rect x="10" y="354" width="165" height="62" rx="8"/><text class="h" x="92" y="374">Published</text><text x="92" y="391">the matrix,</text><text x="92" y="406">the findings</text></a></g><g class="b "><a href="https://github.com/knapply/net-oracles/blob/main/runner/JUDGE_YOUR_LIBRARY.md"><rect x="185" y="354" width="165" height="62" rx="8"/><text class="h" x="267" y="374">Your library</text><text x="267" y="391">judged by</text><text x="267" y="406">the same rules</text></a></g></svg></figure>

1. **Question**: one measure with its options, and the published definition written out. [Measures](measures/), [`harness/manifest/`](https://github.com/knapply/net-oracles/tree/main/harness/manifest), [`data/definitions/`](https://github.com/knapply/net-oracles/tree/main/data/definitions).
2. **Networks**: the same networks for everyone, 41 small ones and larger ones, each with its source. [the list](method.html#fixtures), [`harness/fixtures/`](https://github.com/knapply/net-oracles/tree/main/harness/fixtures).
3. **Tools**: 39 tools, each run as it is installed from a lock; what each printed is kept. [Tools](tools/), [`harness/oracles/`](https://github.com/knapply/net-oracles/tree/main/harness/oracles), [`harness/golden/`](https://github.com/knapply/net-oracles/tree/main/harness/golden).
4. **Reference**: the value of the definition, worked out by a program written for it, and the sources that agree with it. [how](method.html#reference-value), [where there is none yet](not-established.html).
5. **Comparison**: each tool's value against the reference, within a stated tolerance. [the rules](method.html#how-values-are-compared), [`scripts/agreement.py`](https://github.com/knapply/net-oracles/blob/main/scripts/agreement.py).
6. **Verdict**: agrees, differs by a documented convention, wrong, or not judged, always with the reason. [what each means](method.html#states).
7. **Published**: every verdict in the matrix, every bug and convention in the findings. [Capability matrix](matrix.html), [Findings](findings.html), [`data/`](https://github.com/knapply/net-oracles/tree/main/data).
8. **Your library**: a library of your own, in any language, judged by the same rules. [Judge your own library](https://github.com/knapply/net-oracles/blob/main/runner/JUDGE_YOUR_LIBRARY.md), [`runner/`](https://github.com/knapply/net-oracles/tree/main/runner).

## Three paths {#paths}

### Why do my two tools disagree? {#path-disagree}

1. Find the measure: type its name in the search box at the top, or look in [Measures](measures/). The names that tools use for it are in [Names and manifest keys](keys.html).
2. On the page of the measure, read *Definition*, then the table *Implementations* under the name of the variant you use (normalized, weighted, ...). It has one row for each tool, with its label and the reason. [Betweenness](measures/centrality/betweenness.html#betweenness) is an example.
3. A label *differs by convention* names the choice the tool makes. A label *defect* links to a finding with a short program that shows the bug: [Findings](findings.html), or the page of [your tool](tools/).
4. To see many measures at once, open the [Capability matrix](matrix.html) and type the name of the measure or the family in the filter box.
5. If the label is *not judged* or *reported in docs*, nothing here settles your question yet. [What each label means](method.html#states).

### Is my library right? {#path-library}

1. Read [Judge your own library](https://github.com/knapply/net-oracles/blob/main/runner/JUDGE_YOUR_LIBRARY.md): three small files and one command, in any language.
2. Look up what each measure is called there, and what to return: [Names and manifest keys](keys.html).
3. Run it and read the answer as in section 6 above. [Section 3 of the guide](https://github.com/knapply/net-oracles/blob/main/runner/JUDGE_YOUR_LIBRARY.md#3-read-the-answer) explains every line.
4. For each wrong row, change the library, or declare the convention you follow ([section 4](https://github.com/knapply/net-oracles/blob/main/runner/JUDGE_YOUR_LIBRARY.md#4-change-it-or-declare-it)). A declared row is not counted as agreement.
5. Rows where the reference has one source are counted apart. [Not established](not-established.html) says which.

### Why should I believe this? {#path-believe}

1. Follow one number to its source. The call that was made for each tool is in [`data/conventions.json`](https://github.com/knapply/net-oracles/blob/main/data/conventions.json), and the answers are files: [`harness/golden/`](https://github.com/knapply/net-oracles/tree/main/harness/golden). The networks are files with their origin: [the list](method.html#fixtures).
2. Read how the reference value is made and what counts as an independent source: [the reference value](method.html#reference-value), and the rule at the head of [`agreement/lineage.toml`](https://github.com/knapply/net-oracles/blob/main/agreement/lineage.toml).
3. Run a bug yourself. Every defect in [Findings](findings.html) carries a complete program and what it prints.
4. See that the checks can fail: cases with a known outcome are planted, and each must come out as planted ([the agreement lane](method.html#agreement-lane)).
5. Read what is not claimed: [Not established](not-established.html), and [what is excused and how much](method.html#excuses).

## Ten words {#words}

These pages use some words in a narrow sense. The sentences are those of [the full list](method.html#words).

- **Measure**: a function of a tool or a published quantity, as `data/measures.json` lists it.
- **Fixture**: one of the networks everything is compared on.
- **Entry**: one line of the manifest, a measure with its parameters, such as normalized or weighted.
- **Reference value**: The reference value is the value of the published definition, worked out by a direct evaluation written for this survey, on every network where such an evaluation exists.
- **Oracle**: a program that supplies a value to compare with: a direct evaluation of the definition, or a surveyed tool.
- **Golden file**: a stored output of an oracle, in `harness/golden/`, with a digest of the script and input it came from.
- **Convention**: a choice the published definition leaves open or that authors make differently, such as whether an undirected self-loop counts once or twice in the degree.
- **Defect**: a result that contradicts the published definition or the tool's own documentation.
- **Established**: a value on which two or more independent sources agree.
- **Planted fault**: a wrong value put in on purpose, to show that a check notices it.
{% endraw %}
