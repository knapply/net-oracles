---
title: "Graph periphery"
layout: default
parent: "Paths and distances"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Graph periphery {#concept-top}

Family: [Paths and distances](index.html). Subfamily: Distance summaries. Concept id: `graph_periphery`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target</td></tr><tr><td>\(\varepsilon(v)\)</td><td>eccentricity of \(v\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

The nodes of largest eccentricity. On a network that is not connected the distances are infinite, and tools follow different rules.

<div class="formula-block"><p class="formula-name"><strong>Periphery</strong> <span class="applies">applies to: connected</span></p><div class="formula">\[\mathrm{Per}(G)=\{v:\varepsilon(v)=\mathrm{diam}(G)\}\]</div><p class="formula-where">Nodes of largest eccentricity. Defined for connected (strongly connected) graphs.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#dm_periphery">Periphery</a></td><td><code>dm_periphery</code></td><td>3</td><td>The set of nodes whose eccentricity equals the diameter; empty unless the network is (strongly) connected, with a reached-nodes variant.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">No nodes: empty.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">The single node.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Not defined (empty by convention).</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">Not strongly connected: not defined.</td><td><span class="nr" title="No comparison of this tool on this kind of input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">All nodes at the maximum eccentricity.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">All nodes.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">The leaves.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li><strong>NetworkX</strong>: not recorded. No comparison of this tool on this kind of input. <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Star</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [harary1969graph](../../references.html#harary1969graph) Harary, F. (1969) Graph Theory.
- [hage1995eccentricity](../../references.html#hage1995eccentricity) Hage, P.; Harary, F. (1995) Eccentricity and Centrality in Networks. *Social Networks*, 17(1), 57–63. doi:10.1016/0378-8733(94)00248-9

## Periphery {#dm_periphery}

**One source on some networks:** `dm_periphery` on 15 of 41, `dm_periphery_weighted` on 4 of 14.

Measure id: `dm_periphery`. Original family: Paths and distances.

**Definition.** The nodes of largest eccentricity. On a network that is not connected the distances are infinite, and tools follow different rules.

<p><strong>What is computed.</strong> The set of nodes whose eccentricity equals the diameter; empty unless the network is (strongly) connected, with a reached-nodes variant.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-dm_periphery-networkx">details</a></td><td><code>periphery</code></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): Not (strongly) connected: the entry's node set is empty there (every eccentricity is infinite), while graph-tool takes eccentricities over the reachable nodes only (on two disjoint edges gt.center returns all four nodes): its set is that... <em>(reason incomplete)</em> <a href="#why-dm_periphery-graphtool">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 8 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>dm_periphery</code>, <code>dm_periphery_reachable</code>, <code>dm_periphery_reachable_weighted</code>, <code>dm_periphery_weighted</code></li>
<li>NetworkX: <code>dm_periphery</code>, <code>dm_periphery_weighted</code></li>
<li>igraph (Python): <code>dm_periphery_reachable</code>, <code>dm_periphery_reachable_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-dm_periphery-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on real\_small\_activsg200, real\_weights\_dir, real\_weights\_und and uniform\_weights, and no other source can confirm its value there. Of 36 comparisons with the reference value 36 agree and 0 differ.
- <a id="why-dm_periphery-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Not (strongly) connected: the entry's node set is empty there (every eccentricity is infinite), while graph-tool takes eccentricities over the reachable nodes only (on two disjoint edges gt.center returns all four nodes): its set is that of dm\_periphery\_reachable. Not (strongly) connected: the entry's node set is empty there (every eccentricity is infinite), while graph-tool takes eccentricities over the reachable nodes only (on two disjoint edges gt.center returns all four nodes): its set is that of dm\_periphery\_reachable\_weighted. Weights that are not whole numbers: two eccentricities equal in exact arithmetic can differ in the last bit of a sum, and NetworkX compares them as they are; on a 30-node graph of the fuzz lane (seed 20261224, m006\_gnp\_dense) the farthest pair {0, 8} has one distance, which NetworkX's sums from its two ends give one unit in the last place apart: it lists node 8 alone, where graph-tool and the exact distances list both. graph-tool 4.6 was run. Of 108 comparisons with the reference value 90 agree and 18 differ, on empty, gnp\_dir\_sparse, gnp\_und\_sparse, multi\_loops\_dir, multi\_loops\_und, pair and 9 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>dm_periphery</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) disconnected, (no value) not_strongly_connected, (no value) null_graph</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.periphery(G)</code></td><td></td></tr><tr><td><code>dm_periphery_weighted</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>fractional_weights, (no value) disconnected, (no value) not_strongly_connected, (no value) null_graph, (no value) negative_weights</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>nx.periphery(G, weight = 'weight')</code></td><td>Eccentricities are sums of floating-point lengths and are compared exactly: two that are equal in exact arithmetic can differ in the last bit, so NetworkX lists one node where the definition, in exact arithmetic, lists both.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/distance_measures.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/distance_measures.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>dm_periphery</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/distance_measures_networkx_oracle.py">distance_measures_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/dm_periphery.csv">karate</a></td></tr><tr><td><code>dm_periphery_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/distance_measures_networkx_oracle.py">distance_measures_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/dm_periphery_weighted.csv">cut_node_multi</a></td></tr></tbody></table></div>

**References:** [hage1995eccentricity](../../references.html#hage1995eccentricity)

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)
{% endraw %}
