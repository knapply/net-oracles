---
title: "Gomory-Hu and equivalent-flow trees"
layout: default
parent: "Components and connectivity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Gomory-Hu and equivalent-flow trees {#concept-top}

**Not established: no reference value.** [Gomory hu](#gomory_hu): see the first lines there.

Family: [Components and connectivity](index.html). Subfamily: Flows and flow trees. Concept id: `gomory_hu_tree`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\), \(m=|E|\); every edge has a source and a target (the ends of an undirected edge are interchangeable)</td></tr><tr><td>\(\lambda(s,t)\)</td><td>minimum \(s\)-\(t\) cut value in \(G\) with the edge weights as capacities</td></tr></tbody></table></div>

## Definition {#concept-definition}

The Gomory-Hu tree of an undirected network: each node's parent and the minimum cut value to it (Gusfield).

<div class="formula-block"><p class="formula-name"><strong>Gomory-Hu tree (Gomory and Hu 1961)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[T\ \text{a tree on }V:\ \lambda(s,t)=\min_{e\in T[s,t]}w_T(e)\ \text{and each tree edge}\ e\text{ defines a minimum cut of value }w_T(e)\]</div><p class="formula-where">A weighted tree that encodes the minimum cut value between every pair as the minimum edge weight on the tree path and also the cuts themselves; \(n-1\) maximum flows build it (Gusfield 1990). An equivalent flow tree keeps only the first property. The tree is not unique, the values it encodes are.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#gomory_hu">Gomory hu</a></td><td><code>gomory_hu</code></td><td>3</td><td>The edges of a Gomory-Hu tree with their weights (each node's parent and the minimum cut value to it, Gusfield's method); the tree's shape is not unique.</td></tr><tr><td><a href="#gomory_hu_values">Gomory hu values</a></td><td><code>gomory_hu_values</code></td><td>2</td><td>The pairwise minimum cut values \(\lambda(u,v)\) for \(u&lt;v\) that the tree encodes (unique).</td></tr><tr><td><a href="#cat_equivalent_flow_gusfield_tree">Gusfield Equivalent Flow Tree</a></td><td><code>cat_equivalent_flow_gusfield_tree</code></td><td>1</td><td>Documented for JGraphT as the Gusfield equivalent flow tree: a tree with the pairwise values as minimum edge weights on paths, without the cut property.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/jgrapht.html">JGraphT</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">A tree with one node and no edges.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly two nodes."><strong>Two nodes</strong></td><td class="def">One tree edge with the edge's capacity.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Cut value 0 across components (a forest or zero-weight tree edges).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">Zero-weight attachments.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node, two_triangles_isolate, gnp_und_sparse).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Irrelevant to cuts.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Capacities add.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Capacities are the weights.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (weighted_und, real_weights_und).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several equivalent trees: the shape depends on the procedure; the pairwise values do not.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">All tree edges have weight \(n-1\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">All tree edges have weight 1.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Two nodes</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Isolated nodes</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node, two_triangles_isolate, gnp_und_sparse). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edge weights</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (weighted_und, real_weights_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Star</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [gomory1961multi](../../references.html#gomory1961multi) Gomory, R.E.; Hu, T.C. (1961) Multi-Terminal Network Flows. *Journal of the Society for Industrial and Applied Mathematics*, 9(4), 551–570. doi:10.1137/0109047
- [gusfield1990very](../../references.html#gusfield1990very) Gusfield, D. (1990) Very Simple Methods for All Pairs Network Flow Analysis. *SIAM Journal on Computing*, 19(1), 143–155. doi:10.1137/0219009

## Gomory hu {#gomory_hu}

**Not established: no reference value.** Several answers are right and the tool returns one of them, so only the properties of an answer can be checked (`flow_gomory_hu_tree`).

Measure id: `gomory_hu`. Original family: Components and connectivity.

**Definition.** The Gomory-Hu tree of an undirected network: each node's parent and the minimum cut value to it (Gusfield).

<p><strong>What is computed.</strong> The edges of a Gomory-Hu tree with their weights (each node's parent and the minimum cut value to it, Gusfield's method); the tree's shape is not unique.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>other tools only</td><td>Different convention (not named): Several trees are Gomory-Hu trees of a network, and which one a tool builds follows the order in which it takes the nodes: with the nodes numbered otherwise NetworkX's is another tree on most of these networks. <em>(reason incomplete)</em> <a href="#why-gomory_hu-networkx">details</a></td><td><code>gomory_hu_tree</code></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>other tools only</td><td>Different convention (not named): as for networkx; the two take the nodes in the same order and give the same tree. <em>(reason incomplete)</em> <a href="#why-gomory_hu-pyigraph">details</a></td><td><code>gomory_hu_tree</code></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-gomory_hu-jgrapht">details</a></td><td><code>GusfieldGomoryHuCutTree</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>flow_gomory_hu_tree</code></li>
<li>igraph (Python): <code>flow_gomory_hu_tree</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-gomory_hu-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Several trees are Gomory-Hu trees of a network, and which one a tool builds follows the order in which it takes the nodes: with the nodes numbered otherwise NetworkX's is another tree on most of these networks. So the answer is not compared with this one; it is judged by the property that both tools document: a tree on all nodes, the smallest weight on the path between two nodes being the least capacity of a cut between them. flow\_gomory\_hu\_values holds those values. NetworkX 3.7 was run. Of 22 comparisons with the reference value 0 agree and 22 differ, on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse and 16 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-gomory_hu-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> as for networkx; the two take the nodes in the same order and give the same tree. igraph (Python) 1.0.0 was run. Of 22 comparisons with the reference value 0 agree and 22 differ, on complete6, cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse and 16 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.
- <a id="why-gomory_hu-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>flow_gomory_hu_tree</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected, (no value) negative_weights</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.gomory_hu_tree(G, capacity = 'capacity').edges(data = 'weight'), as (u, v, weight) with u &lt; v</code></td><td>Several trees are Gomory-Hu trees of a network, and which one a tool builds follows the order in which it takes the nodes: with the nodes numbered otherwise NetworkX's is another tree on most of these networks. So the answer is not compared with this one; it is judged by the property that both tools document: a tree on all nodes, the smallest weight on the path between two nodes being the least capacity of a cut between them. flow_gomory_hu_values holds those values.</td></tr><tr><td><code>flow_gomory_hu_tree</code></td><td>igraph (Python)</td><td>undirected</td><td>differs</td><td>undirected, (no value) negative_weights</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>g.gomory_hu_tree(capacity = weight or 1) on the graph without self-loops: its edges (u, v, flow) with u &lt; v</code></td><td>as for networkx; the two take the nodes in the same order and give the same tree</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/flow.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/flow.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/); [harness/golden/pyigraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/pyigraph/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>flow_gomory_hu_tree</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/flow_networkx_oracle.py">flow_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/flow_gomory_hu_tree.csv">karate</a></td></tr><tr><td><code>flow_gomory_hu_tree</code></td><td>igraph (Python)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/flow_pyigraph_oracle.py">flow_pyigraph_oracle.py</a> or <a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/pyigraph_oracle.py">pyigraph_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/pyigraph/karate/flow_gomory_hu_tree.csv">karate</a></td></tr></tbody></table></div>

**References:** [gomory1961multi](../../references.html#gomory1961multi), [gusfield1990very](../../references.html#gusfield1990very)

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht)

## Gomory hu values {#gomory_hu_values}

Measure id: `gomory_hu_values`. Original family: Components and connectivity.

**Definition.** The Gomory-Hu tree of an undirected network: each node's parent and the minimum cut value to it (Gusfield).

<p><strong>What is computed.</strong> The pairwise minimum cut values \(\lambda(u,v)\) for \(u&lt;v\) that the tree encodes (unique).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>flow_gomory_hu_values</code></li>
<li>igraph (Python): <code>flow_gomory_hu_values</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>flow_gomory_hu_values</code></td><td>NetworkX</td><td>undirected</td><td>no-value-on-some-inputs</td><td>(no value) negative_weights</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.minimum_cut_value(G, u, v) for every pair u &lt; v</code></td><td>A capacity cannot be negative: with an edge of capacity -1 (senate_month's votes against; bea_use71's arc of -156) not even the zero flow satisfies 0 &lt;= f &lt;= c, so no maximum flow, minimum cut or Gomory-Hu tree exists. The tools still answer and disagree (maximum flow from 0 to n - 1 on senate_month: NetworkX 10, python-igraph 9; Gomory-Hu values differ on 4,759 of the 8,385 pairs), as bea_use71's minimum-cost flow is declared below. With fewer nodes than terminals (n = 1; n &lt; 4 with two sources and two sinks) a source would be a sink: no flow problem, and no value.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/flow.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/flow.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>flow_gomory_hu_values</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/flow_networkx_oracle.py">flow_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/flow_gomory_hu_values.csv">karate</a></td></tr></tbody></table></div>

**References:** [gomory1961multi](../../references.html#gomory1961multi), [gusfield1990very](../../references.html#gusfield1990very)

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Gusfield Equivalent Flow Tree {#cat_equivalent_flow_gusfield_tree}

Measure id: `cat_equivalent_flow_gusfield_tree`. Original family: Components and connectivity.

<p><strong>Definition.</strong> Documented for JGraphT as the Gusfield equivalent flow tree: a tree with the pairwise values as minimum edge weights on paths, without the cut property.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_equivalent_flow_gusfield_tree-jgrapht">details</a></td><td><code>GusfieldEquivalentFlowTree</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_equivalent_flow_gusfield_tree-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)
{% endraw %}
