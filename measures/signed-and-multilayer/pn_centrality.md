---
title: "Positive-negative centrality"
layout: default
parent: "Signed and multilayer"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Positive-negative centrality {#concept-top}

**Not established for directed networks.** [Positive-negative centrality (signed ties)](#pn_centrality): see the first lines there.

Family: [Signed and multilayer](index.html). Subfamily: Signed networks. Concept id: `pn_centrality`. 1 measure.

## Definition {#concept-definition}

Positive-negative centrality. Entries grouped here: Positive-negative centrality (signed ties).

*Definition not yet written.* The sources name the procedure (positive-negative centrality of signed ties) and list it in the documentation of a documented-only tool, but record no formula and no checkable primary source for it.

## Positive-negative centrality (signed ties) {#pn_centrality}

**Not established for directed networks.** Two readings of the index exist for directed networks: ours solves one system for the ties sent or the ties received, signnet solves a system that couples the two (F162), and neither has been checked against Everett and Borgatti (2014). What would settle it: the definition for directed networks in the paper itself: Everett and Borgatti (2014), Networks containing negative ties, Social Networks 38, 111-120.

**One source on some networks:** `pn_centrality` on 13 of 36, `pn_centrality_signed` on 13 of 36, `pn_centrality_signed_in` on 13 of 16.

Measure id: `pn_centrality`. Original family: Signed and multilayer.

**Definition.** Positive-negative centrality (signed ties).

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-pn_centrality-ucinet">details</a></td><td><code>pncent</code></td><td>published documentation</td></tr><tr><td><a href="../../tools/signnet.html">signnet</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>Different convention (direction): On a directed network signnet solves another system of equations: a node's value for sent ties is built from the values for received ties of the nodes it sends to, and back (F162). <a href="#why-pn_centrality-signnet">details</a></td><td></td><td></td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-pn_centrality-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-pn_centrality-signnet"></a>**[signnet](../../tools/signnet.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> On a directed network signnet solves another system of equations: a node's value for sent ties is built from the values for received ties of the nodes it sends to, and back (F162). The reference value applies equation 3 of Everett and Borgatti (2014) to the directed matrix. signnet's system gives its values on every directed network compared, and undirected networks agree. signnet 1.1.0 was run. Of 88 comparisons with the reference value 49 agree and 39 differ, on cycle7\_dir, gnp\_dir\_dense, gnp\_dir\_sparse, multi\_loops\_dir, pair, real\_small\_bea\_use71 and 8 more. Findings: [F162](../../findings.html#f162).

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f162">F162</a></td><td>signnet</td><td>convention</td><td>pn_index on a directed graph couples sent and received ties</td></tr></tbody></table></div>

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [tool_signnet](../../references.html#tool_signnet)
{% endraw %}
