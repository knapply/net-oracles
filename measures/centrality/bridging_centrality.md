---
title: "Bridging centrality"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Bridging centrality {#concept-top}

**Not established for directed networks.** [Bridging centrality](#bridging_centrality): see the first lines there.

Family: [Centrality](index.html). Subfamily: Local and structural scores. Concept id: `bridging_centrality`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(C_B(v)\)</td><td>betweenness of \(v\)</td></tr><tr><td>\(BC(v)\)</td><td>bridging coefficient of \(v\), below</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Bridging centrality (Hwang et al. 2008)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[C_{\mathrm{Br}}(v)=C_B(v)\cdot BC(v)\]</div><p class="formula-where">Betweenness multiplied by the bridging coefficient, which is high for nodes of low degree whose neighbours have high degree.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#bridging_centrality">Bridging centrality</a></td><td><code>bridging_centrality</code></td><td>2</td><td>The product above.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Betweenness 0 and the coefficient is undefined (no neighbours): the product is 0 or undefined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">The bridging coefficient divides by the sum over an empty neighbour set: undefined; betweenness is 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Defined on simple graphs; degrees and betweenness inherit the reading of multi-edges.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Inherits betweenness per component.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [hwang2008bridging](../../references.html#hwang2008bridging) Hwang, W.; Kim, T.; Ramanathan, M.; Zhang, A. (2008) Bridging centrality: Graph mining from element level to group level. *Proceedings of the 14th ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 336–344. doi:10.1145/1401890.1401934

## Bridging centrality {#bridging_centrality}

**Not established for directed networks.** The coefficient is a ratio of degrees of an undirected network; on a directed one we take every node joined by an arc in either direction as a neighbour, once, while the betweenness beside it follows the arcs, and no tool here has a coefficient of its own to hold that to. What would settle it: a published definition of the bridging coefficient for directed networks that says which degree and which neighbours count, or a second tool that computes it there.

**One source on some networks:** `bridging_centrality` on 33 of 41.

Measure id: `bridging_centrality`. Original family: Roles and positions.

<p><strong>Definition.</strong> The product above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (parallel edges): NetworkX counts two adjacent nodes once, however many parallel edges join them; the reference value counts each parallel edge as a shortest path of its own. <a href="#why-bridging_centrality-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-bridging_centrality-ucinet">details</a></td><td><code>Bridging measures (6.843); bridging</code></td><td>published documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>bridging_centrality</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-bridging_centrality-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> NetworkX counts two adjacent nodes once, however many parallel edges join them; the reference value counts each parallel edge as a shortest path of its own. NetworkX 3.7 was run. Of 4 comparisons with the reference value 0 agree and 4 differ, on cut\_node\_multi, multi\_loops\_dir, multi\_loops\_und and twomode\_split.
- <a id="why-bridging_centrality-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>bridging_centrality</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>multi_edges</td><td></td><td>abs 1e-09, rel 1e-09</td><td><code>nx.betweenness_centrality(simple G, normalized = False) times the NetworkX bridging coefficient</code></td><td>NetworkX counts a pair of adjacent nodes once however many parallel edges join them (its graph here is simple); the definition counts each parallel edge as a distinct shortest path.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/roles.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/roles.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>bridging_centrality</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/roles_networkx_oracle.py">roles_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/bridging_centrality.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
