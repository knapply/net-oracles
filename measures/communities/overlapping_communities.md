---
title: "Overlapping communities"
layout: default
parent: "Communities"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Overlapping communities {#concept-top}

Family: [Communities](index.html). Subfamily: Other detection algorithms. Concept id: `overlapping_communities`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(m\)</td><td>number of edges of the simple undirected graph</td></tr><tr><td>\(k_v\)</td><td>degree of node \(v\)</td></tr><tr><td>\(O_v\)</td><td>number of communities that hold node \(v\), at least 1</td></tr><tr><td>\(\mathcal C\)</td><td>the cover: a list of communities that may share nodes</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Extended modularity (Shen, Cheng, Cai and Hu 2009)</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[EQ=\frac{1}{2m}\sum_{C\in\mathcal C}\ \sum_{v,w\in C}\frac{1}{O_vO_w}\Bigl(a_{vw}-\frac{k_vk_w}{2m}\Bigr)\]</div><p class="formula-where">Over ordered pairs \(v,w\) of one community, \(v=w\) included. A node in several communities counts in each with weight \(1/O_v\). For communities that share no node it is the modularity.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cnx_overlapping">Overlapping</a></td><td><code>cnx_overlapping</code></td><td>1</td><td>The value of a given cover; no communities are searched for.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(m=0\): 0/0, not defined; the reference value is written 0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">Every node must be in a community, or \(1/O_v\) is not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">The graph is read as simple: loops are left out.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">The graph is read as simple: parallel edges count once.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [shen2009detect](../../references.html#shen2009detect) Shen, H.; Cheng, X.; Cai, K.; Hu, M.B. (2009) Detect Overlapping and Hierarchical Community Structure in Networks. *Physica A: Statistical Mechanics and its Applications*, 388(8), 1706–1712. doi:10.1016/j.physa.2008.12.021

## Overlapping {#cnx_overlapping}

**One source on some networks:** `nx_overlapping_modularity` on 2 of 41.

Measure id: `cnx_overlapping`. Original family: Communities.

<p><strong>Definition.</strong> The value of a given cover; no communities are searched for.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): Without an edge between two nodes every share is 0/0 and the modularity undefined; NetworkX gives 0. <em>(reason incomplete)</em> <a href="#why-cnx_overlapping-networkx">details</a></td><td><code>overlapping_modularity</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>nx_overlapping_modularity</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cnx_overlapping-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Without an edge between two nodes every share is 0/0 and the modularity undefined; NetworkX gives 0. NetworkX 3.7 was run. Of 41 comparisons with the reference value 39 agree and 2 differ, on empty and single\_node. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>nx_overlapping_modularity</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>edgeless, loops</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.community.overlapping_modularity(G_simple_undirected, cover)</code></td><td>Without edges the modularity is 0/0 and the reference value undefined; NetworkX gives 0.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/community_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/community_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>nx_overlapping_modularity</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/community_nx_networkx_oracle.py">community_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nx_overlapping_modularity.csv">karate</a></td></tr></tbody></table></div>

**Left out of the network before the tool was asked**

- NetworkX, `nx_overlapping_modularity`: The measure is defined between distinct nodes, and the script takes the self-loops out before it asks; NetworkX counts them and answers otherwise with them.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
