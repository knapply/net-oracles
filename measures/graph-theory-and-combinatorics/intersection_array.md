---
title: "Distance-regular intersection array"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Distance-regular intersection array {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Chordal, perfect and special graph classes. Concept id: `intersection_array`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(d\)</td><td>diameter</td></tr><tr><td>\(D_i(u)\)</td><td>nodes at distance \(i\) from \(u\)</td></tr><tr><td>\(b_i,\ c_i\)</td><td>\(b_i\): neighbours of a node at distance \(i\) that are at distance \(i+1\) from a fixed node; \(c_i\): neighbours at distance \(i-1\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Intersection array (Brouwer, Cohen and Neumaier 1989)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\{b_0,\dots,b_{d-1};\ c_1,\dots,c_d\},\quad b_i=|N(v)\cap D_{i+1}(u)|,\ c_i=|N(v)\cap D_{i-1}(u)|\ \ (v\in D_i(u))\]</div><p class="formula-where">Defined when \(G\) is distance-regular: for every pair \(u,v\) at distance \(i\) the numbers \(b_i,c_i\) are the same. Otherwise the array is not defined.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#st_intersection">Intersection</a></td><td><code>st_intersection</code></td><td>1</td><td>The array of a distance-regular graph; a graph that is not distance-regular has none.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">No nodes: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(d=0\): the array is empty and \(b_0\) is the degree 0.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Distances are infinite between components: not distance-regular, no array.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und).">agrees</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">Distance-regular with \(d=1\): \(\{n-1;\,1\}\), that is \(b_0=n-1\), \(c_1=1\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6).">agrees</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">Not regular: not distance-regular.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Star</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [brouwer1989distance](../../references.html#brouwer1989distance) Brouwer, A.E.; Cohen, A.M.; Neumaier, A. (1989) Distance-Regular Graphs. doi:10.1007/978-3-642-74341-2

## Intersection {#st_intersection}

Measure id: `st_intersection`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The array of a distance-regular graph; a graph that is not distance-regular has none.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: is_distance_regular is False and intersection_array raises for every cycle of 26 or more nodes (F132). <a href="#why-st_intersection-networkx">details</a></td><td><code>intersection_array</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>st_intersection</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-st_intersection-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. is\_distance\_regular is False and intersection\_array raises for every cycle of 26 or more nodes (F132). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 1 comparison with the reference value 1 agrees and 0 differ. Findings: [F132](../../findings.html#f132). **State by the comparisons alone** (not judged): NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on complete6, cut\_node\_multi, davis\_twomode, gnp\_und\_sparse, karate, kite and 11 more, and no other source can confirm its value there. On cut\_node\_multi, davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse, karate and 16 more it gives no value, as the source it is compared with, which says nothing of the values it gives. Of 1 comparison with the reference value 1 agrees and 0 differ.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_intersection</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>symmetric_nodes, loops, multi_edges</td><td></td><td>abs 0, rel 0</td><td><code>nx.intersection_array(G) (NA where it raises)</code></td><td>NetworkX does not recognise a long cycle as distance-regular, though every cycle is: intersection_array stops with "not distance regular" once a distance exceeds 8 log2(n) / 3, and a cycle has diameter floor(n / 2), above that from n = 26 on (networkx 3.7, algorithms/distance_regular.py). It then has no array and the script writes NA. The script hands NetworkX the simple graph, as the definition reads it, so a loop or a parallel edge plays no part in the difference; the tags are those that every such graph carries. A distance-regular graph is regular, so its nodes are symmetric_nodes unless a loop or a parallel edge, which the tag's refinement counts, tells them apart: deep fuzz of seed 20261226505 met m002_cycle (graph seed 20261226507), a 70-cycle with a loop at node 66 and doubled edges and no symmetric nodes, where NetworkX gives none with and without the loop.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_intersection</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_intersection.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f132">F132</a></td><td>NetworkX</td><td>defect</td><td>is_distance_regular is False and intersection_array raises for every cycle of 26 or more nodes</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
