---
title: "K-factor"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# K-factor {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Covers and dominating sets. Concept id: `k_factor`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(k\)</td><td>degree of the factor, \(k\ge1\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>\(k\)-factor (Meijer et al. 2009)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[F\subseteq E:\ (V,F)\ \text{is }k\text{-regular},\quad |F|=\frac{kn}2\]</div><p class="formula-where">A spanning subgraph in which every node has degree \(k\); a 1-factor is a perfect matching. It exists only if \(kn\) is even and the graph is dense enough; Meijer et al. give an algorithm for simple \(k\)-factors.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#st_kfactor">Kfactor</a></td><td><code>st_kfactor</code></td><td>1</td><td>The number of edges \(kn/2\) of a \(k\)-factor for \(k=1,2,3\), or -1 if none exists.</td></tr><tr><td><a href="#st_kfactor_edges">Kfactor edges</a></td><td><code>st_kfactor_edges</code></td><td>1</td><td>The edges of a \(k\)-factor; when several exist the choice follows the algorithm.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">The empty factor.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">An isolated node has degree 0 and cannot reach degree \(k\ge1\): none.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse).">agrees</span></td></tr><tr><td title="A free parameter (attenuation, damping, decay, exponent, walk length) outside the range for which the series or fixed point is defined or convergent."><strong>Parameter outside its valid range</strong></td><td class="def">\(kn\) odd: no \(k\)-factor exists; \(k&gt;\Delta\) likewise.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(K_n\) has a \(k\)-factor when \(kn\) is even and \(k&lt;n\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir).">agrees</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Many factors may exist; which is returned is not fixed.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty, single_node, two_triangles_isolate, gnp_und_sparse). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parameter outside its valid range</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [meijer2009algorithm](../../references.html#meijer2009algorithm) Meijer, H.; Núñez-Rodríguez, Y.; Rappaport, D. (2009) An Algorithm for Computing Simple k-Factors. *Information Processing Letters*, 109(12), 620–625. doi:10.1016/j.ipl.2009.02.013

## Kfactor {#st_kfactor}

**One source on some networks:** `st_kfactor` on 1 of 40.

Measure id: `st_kfactor`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The number of edges \(kn/2\) of a \(k\)-factor for \(k=1,2,3\), or -1 if none exists.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>k_factor</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>st_kfactor</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_kfactor</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>for k = 1, 2, 3: the number of edges of nx.k_factor(G, k), NA if NetworkX finds none</code></td><td>bea_use71 (71 nodes, 3881 edges), state_migration (52 nodes, 2704 edges): the measure is an exhaustive search (its cost grows exponentially or with a high power of the size), and it did not finish within 90 s in a measured run on these networks, so it is not computed here.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_kfactor</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_kfactor.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Kfactor edges {#st_kfactor_edges}

Measure id: `st_kfactor_edges`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The edges of a \(k\)-factor; when several exist the choice follows the algorithm.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-st_kfactor_edges-networkx">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>st_kfactor_edges</code>, <code>st_kfactor_edges_valid</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-st_kfactor_edges-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on complete5\_dir, complete6, cut\_node\_multi, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense and 9 more, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on complete5\_dir, complete6, cut\_node\_multi, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense and 9 more. On davis\_twomode, empty, florentine, gnp\_und\_sparse, karate, les\_miserables and 15 more it gives no value, as the source it is compared with, which says nothing of the values it gives. It agrees on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, gnp\_dir\_dense, gnp\_dir\_sparse and 12 more, but the reference value is the same number on every network, so agreeing with it says nothing. Of 3 comparisons with the reference value 3 agree and 0 differ.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_kfactor_edges</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, undirected</td><td></td><td>abs 0, rel 0</td><td><code>for k = 1, 2: the edges of nx.k_factor(G, k) sorted, each smaller end first, flat, with their count first (NA if none)</code></td><td>Not uniquely defined on the listed fixtures: NetworkX's answer follows the order in which Python iterates the nodes (set and dict order), which decides its ties and starting points. On each listed fixture NetworkX's own procedure, run on the same graph with its nodes renamed and its answer mapped back, gives another answer, not the same one written in another order (scripts/order_dependence.py names the renaming and says how answers are compared), so several answers fit the procedure and none may stand as the reference. On the fixtures not listed no renaming changed it. What changes is the factor itself (its set of edges). st_kfactor checks the number of edges of each factor, which every answer shares, and st_kfactor_edges_valid the factors themselves.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_kfactor_edges</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_kfactor_edges.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
