---
title: "Hierarchy"
layout: default
parent: "Roles and positions"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Hierarchy {#concept-top}

Family: [Roles and positions](index.html). Subfamily: Structural holes and brokerage. Concept id: `hierarchy_krackhardt`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(i\)</td><td>the node whose surroundings are described</td></tr><tr><td>\(N\)</td><td>the number of its contacts \(j\)</td></tr><tr><td>\(p_{ij}\)</td><td>share of the ties of \(i\) that goes to \(j\), both directions added</td></tr><tr><td>\(c_{ij}\)</td><td>the constraint that contact \(j\) puts on \(i\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Note:* The name is used for two quantities. The measure of this page is Burt's; the hierarchy among Krackhardt's graph-theoretic dimensions is on the page of those.

<div class="formula-block"><p class="formula-name"><strong>Constraint of one contact (Burt 1992)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[c_{ij}=\Bigl(p_{ij}+\sum_{q\ne i,j}p_{iq}p_{qj}\Bigr)^2\]</div><p class="formula-where">The share of \(i\)'s ties that leads to \(j\), directly or through a shared contact \(q\), squared.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Hierarchy</strong> <span class="applies">applies to: normalized</span></p><div class="formula">\[H_i=\frac{\sum_{j}\dfrac{c_{ij}}{C/N}\ln\dfrac{c_{ij}}{C/N}}{N\ln N},\qquad C=\sum_j c_{ij}\]</div><p class="formula-where">The Coleman-Theil index of disorder of the constraints: 0 when every contact constrains \(i\) equally, near 1 when one contact holds nearly all of it. Needs \(N\ge2\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#hierarchy">Hierarchy</a></td><td><code>hierarchy</code></td><td>4</td><td>\(H_i\) for every node, with \(p_{ij}\) from the numbers of ties or from their weights.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">No contact: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">One contact: \(N\ln N=0\), so 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">The centre has equal constraints from every contact and hierarchy 0; a leaf has one contact, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">The definition does not say whether a neighbour joined only by ties of weight 0 is a contact; counting it changes \(N\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is no contact; it is left out.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">\(p_{ij}\) adds the two directions, so reversing every arc changes nothing.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li>No tool entries.</li></ul></details><details><summary>Star</summary><ul><li>No tool entries.</li></ul></details><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [burt1992structural](../../references.html#burt1992structural) Burt, R.S. (1992) Structural Holes: The Social Structure of Competition. doi:10.4159/9780674029095

## Hierarchy {#hierarchy}

**One source on some networks:** `hierarchy_weighted` on 1 of 13.

Measure id: `hierarchy`. Original family: Roles and positions.

<p><strong>Definition.</strong> \(H_i\) for every node, with \(p_{ij}\) from the numbers of ties or from their weights.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (edges of weight 0): Whether a neighbour joined only by ties of weight 0 is a contact is a choice: NetworkX keeps such a neighbour, the reference value leaves it out. <a href="#why-hierarchy-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-hierarchy-igraph">details</a></td><td><code>hierarchy</code></td><td>API listing</td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-hierarchy-sna">details</a></td><td><code>hierarchy</code></td><td>API listing</td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-hierarchy-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>hierarchy</code>, <code>hierarchy_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-hierarchy-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Whether a neighbour joined only by ties of weight 0 is a contact is a choice: NetworkX keeps such a neighbour, the reference value leaves it out. Without those neighbours NetworkX's own function gives the reference value. NetworkX 3.7 was run. Of 51 comparisons with the reference value 50 agree and 1 differs, on real\_small\_state\_migration.
- <a id="why-hierarchy-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-hierarchy-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. sna 2.8 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package sna: exported functions and help titles.
- <a id="why-hierarchy-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>hierarchy_weighted</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>zero_weights, (no value) negative_weights</td><td></td><td>abs 1e-12, rel 1e-09</td><td><code>as hierarchy with nx.local_constraint(G, i, j, weight = 'weight') on total edge weights</code></td><td>Whether a neighbour joined only by ties of weight 0 is a contact is a choice (its p_ij is 0). The definition leaves it out; the oracle takes NetworkX's neighbours, which keep it (a constraint term of the indirect paths alone). Leaving such neighbours out of NetworkX's own local_constraint reproduces the definition to 5e-16 on bea_use71 and state_migration (118 and 254 arcs of weight 0), and exactly on the fuzz graph s027_power_law of seed 20261214000 (node 2, 0.17927 against 0.33058 with the weight-0 arc 4 -&gt; 2 kept).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/roles.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/roles.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>hierarchy_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/roles_networkx_oracle.py">roles_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/hierarchy_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f083">F083</a></td><td>manynet</td><td>defect</td><td>Hierarchy is taken over the contacts' own constraint, not over their shares of the node's constraint</td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- NetworkX, `hierarchy_weighted`: The measure is defined between distinct nodes, and the script takes the self-loops out before it asks; NetworkX counts them and answers otherwise with them.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
