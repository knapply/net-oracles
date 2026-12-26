---
title: "Hierarchy"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Hierarchy {#concept-top}

**Not established: one source.** [Hierarchy](#hierarchy): see the first lines there.

Family: [Roles and positions](index.html). Subfamily: Structural holes and brokerage. Concept id: `hierarchy_krackhardt`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(c_{ij}\)</td><td>Burt's constraint of contact \(j\) on \(i\), \((p_{ij}+\sum_q p_{iq}p_{qj})^2\).</td></tr><tr><td>\(N_i\)</td><td>The number of contacts of \(i\).</td></tr><tr><td>\(\bar c_i\)</td><td>The mean of \(c_{ij}\) over the contacts of \(i\).</td></tr><tr><td>\(V_{1},V_{2}\)</td><td>Unordered pairs of nodes of which at least one reaches the other, and of which each reaches the other.</td></tr></tbody></table></div>

## Definition {#concept-definition}

Hierarchy. Entries grouped here: Hierarchy.

*Definition partly written:* Two indices share the name. The entry compared here is Burt's; Krackhardt's is given in the form of one tool's documentation, his 1994 chapter was not read.

<div class="formula-block"><p class="formula-name"><strong>Hierarchy of constraint, Coleman-Theil index (Burt 1992)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[H_i=\frac{\sum_j \frac{c_{ij}}{\bar c_i}\ln\frac{c_{ij}}{\bar c_i}}{N_i\ln N_i}\]</div><p class="formula-where">0 when all contacts constrain the node equally, larger the more the constraint sits in one contact. Defined for two contacts or more: with one, the divisor is 0.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Graph hierarchy (Krackhardt 1994)</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[H=1-\frac{V_2}{V_1}\]</div><p class="formula-where">The share of connected pairs that are connected one way only; not defined when no node reaches another.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#hierarchy">Hierarchy</a></td><td><code>hierarchy</code></td><td>4</td><td>Burt's index per node, on the graph without loops.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">No contacts: 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">The centre's contacts constrain it equally: 0. A leaf has one contact: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A node is no contact of itself: loops are left out.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Star</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details></div>

## Hierarchy {#hierarchy}

**Not established: one source.** No tool returns this value: the tools give parts of it, and a script written here computes the rest (`hierarchy`, `hierarchy_weighted`).

Measure id: `hierarchy`. Original family: Roles and positions.

**Definition.** Hierarchy.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>Different convention (edges of weight 0): Burt's definition does not say whether a neighbour joined only by ties of weight 0 is a contact: NetworkX keeps such a neighbour, the reference value leaves it out. <a href="#why-hierarchy-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-hierarchy-igraph">details</a></td><td><code>hierarchy</code></td><td>API listing</td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-hierarchy-sna">details</a></td><td><code>hierarchy</code></td><td>API listing</td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-hierarchy-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-hierarchy-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Burt's definition does not say whether a neighbour joined only by ties of weight 0 is a contact: NetworkX keeps such a neighbour, the reference value leaves it out. Without those neighbours NetworkX's own function gives the reference value. NetworkX 3.7 was run. Of 2 comparisons with the reference value 0 agree and 2 differ, on real\_small\_bea\_use71 and real\_small\_state\_migration.
- <a id="why-hierarchy-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-hierarchy-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. sna 2.8 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package sna: exported functions and help titles.
- <a id="why-hierarchy-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f083">F083</a></td><td>manynet</td><td>defect</td><td>Hierarchy is taken over the contacts' own constraint, not over their shares of the node's constraint</td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- NetworkX, `hierarchy_weighted`: The measure is defined between distinct nodes, and the script takes the self-loops out before it asks; NetworkX counts them and answers otherwise with them.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
