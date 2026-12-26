---
title: "Krackhardt graph-theoretic dimensions"
layout: default
parent: "Descriptive statistics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Krackhardt graph-theoretic dimensions {#concept-top}

Family: [Descriptive statistics](index.html). Subfamily: Efficiency, compactness and hierarchy. Concept id: `krackhardt_dimensions`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(n\)</td><td>number of nodes</td></tr><tr><td>\(W\)</td><td>a weakly connected component, with \(n_W\) nodes and \(m_W\) arcs</td></tr><tr><td>\(i\to^{*}j\)</td><td>there is a directed path from \(i\) to \(j\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The formulas are those of the documentation of sna, which gives them for Krackhardt's chapter of 1994. The chapter itself was not read, so the values are held to sna's documentation and have no established answer. UCINET's version is documented only and was not run.

<div class="formula-block"><p class="formula-name"><strong>Connectedness</strong> <span class="applies">applies to: directed, normalized</span></p><div class="formula">\[\frac{\sum_W\binom{n_W}{2}}{\binom n2}\]</div><p class="formula-where">The share of the pairs of nodes that lie in one weak component.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Hierarchy</strong> <span class="applies">applies to: directed, normalized</span></p><div class="formula">\[1-\frac{|\{\{i,j\}: i\to^{*}j\text{ and }j\to^{*}i\}|}{|\{\{i,j\}: i\to^{*}j\text{ or }j\to^{*}i\}|}\]</div><p class="formula-where">One minus the share, among the pairs joined by a path, of those joined in both directions. Not defined without arcs.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Efficiency</strong> <span class="applies">applies to: directed, normalized</span></p><div class="formula">\[1-\frac{\sum_W\bigl(m_W-(n_W-1)\bigr)}{\sum_W\bigl(n_W(n_W-1)-(n_W-1)\bigr)}\]</div><p class="formula-where">One minus the arcs beyond those a tree of each component needs, over the most there can be. An undirected edge is two arcs.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Least upper boundedness</strong> <span class="applies">applies to: directed, normalized</span></p><div class="formula">\[1-\frac{V}{\sum_W(n_W-1)(n_W-2)/2}\]</div><p class="formula-where">\(V\) counts the pairs of one component without a least upper bound. An upper bound of \(i\) and \(j\) reaches both (a node reaches itself); it is the least one when every other upper bound reaches it.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#krackhardt_dimensions">Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness)</a></td><td><code>krackhardt_dimensions</code></td><td>3</td><td>The four numbers of the network.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Connectedness 0; the other three are 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">No pairs: 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is left out.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel arcs count once.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">A star with its arcs pointing away from the centre is an out-tree: all four are 1.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Star</summary><ul><li>No tool entries.</li></ul></details></div>

## Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness) {#krackhardt_dimensions}

**Not established for every form.** `krackhardt_dimensions`: the reading or the scale is sna's own, which the reference restates.

Measure id: `krackhardt_dimensions`. Original family: Descriptive statistics.

<p><strong>Definition.</strong> The four numbers of the network.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: lubness counts pairs that have a least upper bound by its own help page as violations (F260). <a href="#why-krackhardt_dimensions-sna">details</a></td><td><code>connectedness; lubness</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-krackhardt_dimensions-ucinet">details</a></td><td><code>Fragmentation, Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness)</code></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-krackhardt_dimensions-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> sna gives a wrong result on some inputs. lubness counts pairs that have a least upper bound by its own help page as violations (F260). Each finding has a program that shows it, with what it prints and the versions it was run on. sna 2.8 was run for the comparisons. Of 74 comparisons with the reference value 57 agree and 17 differ. Findings: [F260](../../findings.html#f260). **State by the comparisons alone** (checked, differs by convention): Connectedness of one node, where there is no pair to be connected: sna gives 1, the reference value NaN. sna reads a weighted network as ties and no ties, so an edge of weight 0 disappears. Its least upper bounds follow another rule than its help page states (F260). sna 2.8 was run. Of 74 comparisons with the reference value 57 agree and 17 differ, on empty, gnp\_dir\_sparse, gnp\_und\_sparse, multi\_loops\_dir, multi\_loops\_und, real\_small\_bea\_use71 and 7 more.
- <a id="why-krackhardt_dimensions-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f260">F260</a></td><td>sna</td><td>defect</td><td>lubness counts pairs that have a least upper bound by its own help page as violations</td></tr></tbody></table></div>

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
