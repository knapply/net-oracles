---
title: "Latapy clustering"
layout: default
parent: "Two-mode and bipartite"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Latapy clustering {#concept-top}

Family: [Two-mode and bipartite](index.html). Subfamily: Bipartite structure. Concept id: `latapy_clustering`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(U,V\)</td><td>the two node classes of a bipartite graph; every edge joins a node of \(U\) to a node of \(V\)</td></tr><tr><td>\(B\)</td><td>biadjacency matrix, \(B_{uv}=1\) if \(u\in U\) and \(v\in V\) are joined, otherwise 0</td></tr><tr><td>\(N(x)\)</td><td>set of neighbours of node \(x\)</td></tr><tr><td>\(k_x\)</td><td>degree of node \(x\), \(|N(x)|\)</td></tr><tr><td>\(m\)</td><td>number of edges</td></tr><tr><td>\(N_2(u)\)</td><td>nodes other than \(u\) that share a neighbour with \(u\) (distance two)</td></tr><tr><td>\(cc_\bullet(u,v)\)</td><td>pairwise clustering of \(u\) and \(v\), \(\bullet\in\{\text{dot},\min,\max\}\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The formulas are those that the documentation of NetworkX's latapy\_clustering states and attributes to Latapy, Magnien and Del Vecchio (2008), with \\(N\_2(u)=N(N(u))\\) taken without \\(u\\) itself, as it says. They were not compared with the text of the paper.

<div class="formula-block"><p class="formula-name"><strong>Pairwise clustering (Latapy, Magnien and Del Vecchio 2008)</strong> <span class="applies">applies to: bipartite, simple</span></p><div class="formula">\[cc_{\mathrm{dot}}(u,v)=\frac{|N(u)\cap N(v)|}{|N(u)\cup N(v)|},\quad cc_{\min}(u,v)=\frac{|N(u)\cap N(v)|}{\min(|N(u)|,|N(v)|)},\quad cc_{\max}(u,v)=\frac{|N(u)\cap N(v)|}{\max(|N(u)|,|N(v)|)}\]</div><p class="formula-where">Three ways to normalize the overlap of the neighbourhoods of two nodes of the same class (Jaccard, overlap relative to the smaller, relative to the larger).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Node clustering</strong> <span class="applies">applies to: bipartite, simple</span></p><div class="formula">\[cc_\bullet(u)=\frac{1}{|N_2(u)|}\sum_{v\in N_2(u)}cc_\bullet(u,v)\]</div><p class="formula-where">Mean pairwise clustering over the nodes at distance two. Defined when \(N_2(u)\ne\emptyset\); a node with no node at distance two has no value from the formula.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#latapy_clustering">Latapy clustering</a></td><td><code>latapy_clustering</code></td><td>1</td><td>Choice of \(\bullet\): dot (Jaccard), min or max overlap; the three modes differ only in the denominator of the pairwise term.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">\(N_2(u)=\emptyset\): the mean has no terms, so the formula gives no value (0/0).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Every node has \(N_2=\emptyset\); not defined by the formula.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The node set splits into two classes with edges only between classes (periodic structure; two-mode data)."><strong>Bipartite or two-mode graph</strong></td><td class="def">The domain of the definition.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (davis_twomode, southern_women, twomode_random).">agrees</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">In \(K_{a,b}\) all neighbourhoods of one class coincide, so \(cc_\bullet(u,v)=1\) in all three modes and \(cc_\bullet(u)=1\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">The three modes agree whenever the two neighbourhoods have equal size.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Bipartite or two-mode graph</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (davis_twomode, southern_women, twomode_random). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [latapy2008basic](../../references.html#latapy2008basic) Latapy, M.; Magnien, C.; Del Vecchio, N. (2008) Basic Notions for the Analysis of Large Two-Mode Networks. *Social Networks*, 30(1), 31–48. doi:10.1016/j.socnet.2007.04.006

## Latapy clustering {#latapy_clustering}

**One source on some networks:** `latapy_clustering_dot` on 2 of 9, `latapy_clustering_max` on 2 of 9, `latapy_clustering_min` on 2 of 9.

Measure id: `latapy_clustering`. Original family: Two-mode and bipartite.

<p><strong>Definition.</strong> Choice of \(\bullet\): dot (Jaccard), min or max overlap; the three modes differ only in the denominator of the pairwise term.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): A node with no node two steps away has no pair to average over (0/0, nan); NetworkX gives it 0. <em>(reason incomplete)</em> <a href="#why-latapy_clustering-networkx">details</a></td><td><code>latapy_clustering</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>latapy_clustering_dot</code>, <code>latapy_clustering_max</code>, <code>latapy_clustering_min</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-latapy_clustering-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> A node with no node two steps away has no pair to average over (0/0, nan); NetworkX gives it 0. NetworkX 3.7 was run. Of 27 comparisons with the reference value 21 agree and 6 differ, on single\_node and star8. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>latapy_clustering_dot</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected, (no value) loops</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.bipartite.latapy_clustering(G, mode = 'dot')</code></td><td>A node with no node two steps away has no pair to average over and the reference value is undefined; NetworkX gives it 0.</td></tr><tr><td><code>latapy_clustering_max</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected, (no value) loops</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.bipartite.latapy_clustering(G, mode = 'max')</code></td><td>A node with no node two steps away has no pair to average over and the reference value is undefined; NetworkX gives it 0.</td></tr><tr><td><code>latapy_clustering_min</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected, (no value) loops</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.bipartite.latapy_clustering(G, mode = 'min')</code></td><td>A node with no node two steps away has no pair to average over and the reference value is undefined; NetworkX gives it 0.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/bipartite_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/bipartite_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>latapy_clustering_dot</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/bipartite_nx_networkx_oracle.py">bipartite_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/davis_twomode/latapy_clustering_dot.csv">davis_twomode</a></td></tr><tr><td><code>latapy_clustering_max</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/bipartite_nx_networkx_oracle.py">bipartite_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/davis_twomode/latapy_clustering_max.csv">davis_twomode</a></td></tr><tr><td><code>latapy_clustering_min</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/bipartite_nx_networkx_oracle.py">bipartite_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/davis_twomode/latapy_clustering_min.csv">davis_twomode</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
