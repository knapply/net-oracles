---
title: "Triangle listing"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Triangle listing {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Triangles and local counts. Concept id: `triangle_list`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(\mathcal T\)</td><td>set of triangles</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Triangle listing (Latapy 2008; Ortmann and Brandes 2014)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[\mathcal T=\{(a,b,c):\ a&lt;b&lt;c,\ ab,bc,ac\in E\}\]</div><p class="formula-where">Each triangle once, as an ordered triple, on the simple graph underlying the input; \(|\mathcal T|\) is the number of triangles. Listing algorithms (edge iteration, node iteration, forward) all produce the same set.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#nxs_triangle_list">Triangle list</a></td><td><code>nxs_triangle_list</code></td><td>1</td><td>The triples \(a&lt;b&lt;c\) of mutually adjacent nodes, sorted (the order a tool yields them depends on its set iteration).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">None.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">None.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">Fewer than three nodes: none.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">\(\binom n3\) triangles.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6).">agrees</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">None: leaves are not adjacent.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Loops are ignored in the simple graph.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und).">agrees</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel edges collapse: a triangle is listed once.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directions are ignored.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Star</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Self-loops</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [latapy2008triangles](../../references.html#latapy2008triangles) Latapy, M. (2008) Main-Memory Triangle Computations for Very Large (Sparse (Power-Law)) Graphs. *Theoretical Computer Science*, 407(1–3), 458–473. doi:10.1016/j.tcs.2008.07.017
- [ortmann2014triangle](../../references.html#ortmann2014triangle) Ortmann, M.; Brandes, U. (2014) Triangle Listing Algorithms: Back from the Diversion. *Proceedings of the Sixteenth Workshop on Algorithm Engineering and Experiments (ALENEX)*, 1–8. doi:10.1137/1.9781611973198.1

## Triangle list {#nxs_triangle_list}

Measure id: `nxs_triangle_list`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The triples \(a&lt;b&lt;c\) of mutually adjacent nodes, sorted (the order a tool yields them depends on its set iteration).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>nxs_triangle_list</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>nxs_triangle_list</code></td><td>NetworkX</td><td>undirected</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>sorted(nx.all_triangles(G)) (NetworkX's order follows Python set order and is not compared)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/nx_shims.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/nx_shims.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>nxs_triangle_list</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_shims_networkx_oracle.py">nx_shims_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nxs_triangle_list.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
