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

## Definition {#concept-definition}

Hierarchy. Entries grouped here: Hierarchy.

*Definition not yet written.* Documented only (igraph, sna, UCINET), never run. The sources give the name 'hierarchy', which is used both for Krackhardt's graph-theoretic hierarchy and for Burt's Coleman-Theil hierarchy index of the constraint terms; which definition each tool implements is not recorded.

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

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
