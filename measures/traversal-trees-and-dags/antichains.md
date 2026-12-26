---
title: "Antichains and antichain width"
layout: default
parent: "Traversal, trees and DAGs"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Antichains and antichain width {#concept-top}

Family: [Traversal, trees and DAGs](index.html). Subfamily: DAGs and topological order. Concept id: `antichains`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(\preceq\)</td><td>reachability order: \(u\preceq v\) iff \(u=v\) or \(u\leadsto v\)</td></tr><tr><td>\(w(G)\)</td><td>width: size of a largest antichain, a set of pairwise unreachable nodes</td></tr><tr><td>\(M\)</td><td>maximum matching of the bipartite graph with an edge \(u^{+}v^{-}\) for each \(u\leadsto v\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Sets of nodes of a directed network without cycles none of which reaches another; the width is the size of the largest (Dilworth).

*Definition partly written:* The documented entry cat\_antichains is known by name only: whether it enumerates antichains or returns their width is not recorded.

<div class="formula-block"><p class="formula-name"><strong>Width of a DAG (Dilworth 1950)</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[w(G)=\max\{|X|:\ X\subseteq V,\ \text{no }u\leadsto v\text{ for }u,v\in X\}=n-|M|\]</div><p class="formula-where">Dilworth's theorem: the largest antichain equals the least number of chains covering the nodes, which is \(n\) minus a maximum matching on the reachability pairs (Hopcroft and Karp 1973).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#gb_antichain_width">Antichain width</a></td><td><code>gb_antichain_width</code></td><td>2</td><td>The width: the size of a largest antichain.</td></tr><tr><td><a href="#cat_antichains">Antichains</a></td><td><code>cat_antichains</code></td><td>1</td><td>Antichains of a partial order as listed by a documented tool; the object scored is not recorded.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">\(n=0\): width 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">All nodes are pairwise unreachable: width \(n\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Width 1.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">A transitive tournament (a total order) has width 1.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete5_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">Pairs with neither \(u\leadsto v\) nor \(v\leadsto u\) are the incomparable ones that antichains consist of.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Defined for acyclic digraphs; a directed cycle makes its nodes mutually reachable, so the reachability order is not antisymmetric.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (gnp_dir_dense).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (gnp_dir_sparse, weighted_dir, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [dilworth1950decomposition](../../references.html#dilworth1950decomposition) Dilworth, R.P. (1950) A Decomposition Theorem for Partially Ordered Sets. *Annals of Mathematics*, 51(1), 161–166. doi:10.2307/1969503
- [hopcroft1973n52](../../references.html#hopcroft1973n52) Hopcroft, J.E.; Karp, R.M. (1973) An n^(5/2) Algorithm for Maximum Matchings in Bipartite Graphs. *SIAM Journal on Computing*, 2(4), 225–231. doi:10.1137/0202019

## Antichain width {#gb_antichain_width}

Measure id: `gb_antichain_width`. Original family: Traversal, trees and DAGs.

**Definition.** The width of a DAG: the size of a largest antichain (Dilworth), by a maximum matching on the reachability pairs.

<p><strong>What is computed.</strong> The width: the size of a largest antichain.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>gb_antichain_width</code></li>
<li>igraph (Python): <code>gb_antichain_width</code></li>
</ul>
</details>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>gb_antichain_width</code></td><td>NetworkX</td><td>directed</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.algorithms.dag.antichain_width(M)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/traversal_b.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/traversal_b.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>gb_antichain_width</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/traversal_b_networkx_oracle.py">traversal_b_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/complete5_dir/gb_antichain_width.csv">complete5_dir</a></td></tr></tbody></table></div>

**References:** [dilworth1950decomposition](../../references.html#dilworth1950decomposition), [hopcroft1973n52](../../references.html#hopcroft1973n52)

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Antichains {#cat_antichains}

Measure id: `cat_antichains`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Antichains of a partial order as listed by a documented tool; the object scored is not recorded.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_antichains-networkx">details</a></td><td><code>antichains</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_antichains-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
