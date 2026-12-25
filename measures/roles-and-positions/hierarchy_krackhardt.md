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

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>Differs by a documented convention on real_small_bea_use71 and real_small_state_migration. <em>(reason incomplete)</em> <a href="#why-hierarchy-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-hierarchy-igraph">details</a></td><td><code>hierarchy</code></td><td>API listing</td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-hierarchy-sna">details</a></td><td><code>hierarchy</code></td><td>API listing</td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: UCINET is proprietary Windows software, never run here; listed in its documentation. <a href="#why-hierarchy-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-hierarchy-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> NetworkX 3.7 was run and its value differs from the reference value on real\_small\_bea\_use71 and real\_small\_state\_migration, where the manifest documents the difference (reference pack 2026.12.6). Whether a neighbour joined only by ties of weight 0 is a contact is not fixed by Burt's definition (its p\_ij is 0). The candidate and the definition leave it out; the oracle takes NetworkX's neighbours, which keep it (a constraint term of the indirect paths alone). Leaving such neighbours out of NetworkX's own local\_constraint reproduces the definition to 5e-16 on bea\_use71 and state\_migration (118 and 254 arcs of weight 0), and exactly on the fuzz graph s027\_power\_law of seed 20261214000 (node 2, 0.17927 against 0.33058 with the weight-0 arc 4 -&gt; 2 kept). 2 comparisons differ and 46 agree. **Reason incomplete:** the sources do not name the convention class of the difference.
- <a id="why-hierarchy-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. igraph (R) 2.3.4 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (R package igraph: exported functions and help titles); API names: hierarchy.
- <a id="why-hierarchy-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. sna 2.8 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (R package sna: exported functions and help titles); API names: hierarchy.
- <a id="why-hierarchy-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run. UCINET is proprietary, commercial software for Windows; it was never run in this survey (it cannot be run headless on the Linux test machines), so no value from it is compared with the reference value. Documentation source: published help pages and program documentation.

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f083">F083</a></td><td>manynet</td><td>defect</td><td>hierarchy differs from the definition on all 25 fixtures</td></tr></tbody></table></div>

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
