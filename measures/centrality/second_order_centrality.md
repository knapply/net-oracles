---
title: "Second-order centrality"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Second-order centrality {#concept-top}

Family: [Centrality](index.html). Subfamily: Local and structural scores. Concept id: `second_order_centrality`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(T_v\)</td><td>return time of a random walk that starts at \(v\): the number of steps until it first returns to \(v\)</td></tr><tr><td>\(\pi_v\)</td><td>stationary probability of the walk at \(v\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Second-order centrality of every node: the standard deviation of its return times in a random walk (Kermarrec et al. 2011).

<div class="formula-block"><p class="formula-name"><strong>Second-order centrality (Kermarrec et al. 2009)</strong> <span class="applies">applies to: undirected, connected</span></p><div class="formula">\[C_{\mathrm{SO}}(v)=\sqrt{\mathrm{Var}(T_v)}=\sqrt{\mathbb E[T_v^2]-\mathbb E[T_v]^2}\]</div><p class="formula-where">Standard deviation of the return times of the walk that draws a neighbour \(j\) of its node \(i\) uniformly and goes there with probability \(\min(1,d_i/d_j)\), else stays (a Metropolis-Hastings walk: every node has \(\pi_v=1/n\)); low values mean the walk visits \(v\) regularly. With \(M\) the matrix of mean first-passage times it is \(\sqrt{2\sum_i M(i,v)-n(n+1)}\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cx_second_order">Second order</a></td><td><code>cx_second_order</code></td><td>2</td><td>The formula above. NetworkX's walk goes along each edge with probability \(1/d_{\max}\), and its extension to weights with \(w/s_{\max}\): other return times unless every edge has an end of the largest degree.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Not defined: the walk has no move.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Return times and first-passage times between components are infinite: defined for connected graphs only.</td><td><span class="st st-w st-nov" title="NetworkX defines these measures for connected simple graphs and raises an error otherwise (the reference returns NaN on disconnected networks);">no value</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">The definition is stated for simple graphs: the copies of an edge count once.</td><td><span class="st st-w st-nov" title="NetworkX defines these measures for connected simple graphs and raises an error otherwise (the reference returns NaN on disconnected networks); on a single node NetworkX divides by (n - 1)(n - 2) = 0 or forms a random walk without steps.">no value</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">None in the definition here. NetworkX's extension: each edge with probability \(w/s_{\max}\), \(s_{\max}\) the largest strength.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">The walk cannot leave: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: no value. NetworkX defines these measures for connected simple graphs and raises an error otherwise (the reference returns NaN on disconnected networks); <em>(conventions.json cx_second_order / cx_second_order)</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: no value. NetworkX defines these measures for connected simple graphs and raises an error otherwise (the reference returns NaN on disconnected networks); on a single node NetworkX divides by (n - 1)(n - 2) = 0 or forms a random walk without steps. <em>(conventions.json cx_second_order / cx_second_order)</em></li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [kermarrec2009centralite](../../references.html#kermarrec2009centralite) Kermarrec, A.M.; Le Merrer, E.; Sericola, B.; Trédan, G. (2009) Centralité du second ordre : calcul distribué de l'importance de nœuds. *AlgoTel*. https://hal.inria.fr/inria-00384426
- [kermarrec2011second](../../references.html#kermarrec2011second) Kermarrec, A.M.; Le Merrer, E.; Sericola, B.; Trédan, G. (2011) Second Order Centrality: Distributed Assessment of Nodes Criticity in Complex Networks. *Computer Communications*, 34(5), 619–628. doi:10.1016/j.comcom.2010.06.007
- [levene2002kemeny](../../references.html#levene2002kemeny) Levene, M.; Loizou, G. (2002) Kemeny's Constant and the Random Surfer. *The American Mathematical Monthly*, 109(8), 741–745. doi:10.1080/00029890.2002.11919905

## Second order {#cx_second_order}

**One source on some networks:** `cx_second_order` on 1 of 23, `cx_second_order_weighted` on 1 of 8.

Measure id: `cx_second_order`. Original family: Centrality.

**Definition.** Second-order centrality of every node: the standard deviation of its return times in a random walk (Kermarrec et al. 2011).

<p><strong>What is computed.</strong> The formula above. NetworkX's walk goes along each edge with probability \(1/d_{\max}\), and its extension to weights with \(w/s_{\max}\): other return times unless every edge has an end of the largest degree.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: second_order_centrality still uses the weights when weight=None (F479). <a href="#why-cx_second_order-networkx">details</a></td><td><code>second_order_centrality</code></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>cx_second_order</code>, <code>cx_second_order_weighted</code></li>
<li>NetworkX: <code>cx_second_order</code>, <code>cx_second_order_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cx_second_order-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. second\_order\_centrality still uses the weights when weight=None (F479). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 24 comparisons with the reference value 9 agree and 15 differ. Findings: [F479](../../findings.html#f479). **State by the comparisons alone** (checked, differs by convention): Another walk with the same stationary law: NetworkX adds a loop of weight d\_max - d\_i to every node i and takes a uniform step, so i goes to a neighbour j with probability 1 / d\_max, where the walk of the 2009 paper goes there with probability min(1 / d\_i, 1 / d\_j) = 1 / max(d\_i, d\_j). NetworkX's documentation refers its walk to equation 6 of the authors' article of 2011, so this is a difference from the text of 2009 and not a defect. The two walks, and the values, are the same exactly when every edge has an end of degree d\_max: the values determine the sum of the resistance distances over all pairs (the squares add up to 2 n sum R + 2 n^2 - n^2 (n + 1)), and an edge with both ends below d\_max conducts more in the paper's walk, which lowers that sum (Rayleigh). On the complete graph of 4 nodes with a path of 2 hung on it NetworkX gives 9.055385 (three times), 5.830952, 11.401754 and 17.944358, the paper's walk 8.270429, 5.477226, 11.224972 and 14.899664. On graphs with loops NetworkX also counts them (the reading cx\_second\_order\_as\_networkx). NetworkX 3.7 was run. Of 24 comparisons with the reference value 9 agree and 15 differ, on davis\_twomode, florentine, gnp\_und\_dense, karate, kite, les\_miserables and 9 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>cx_second_order</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>undirected, (no value) disconnected, (no value) multi_edges</td><td>defaults, multi_edges, normalization, ties</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.second_order_centrality(G), G without weights (with weight = None the function still reads them, finding F479)</code></td><td>NetworkX's walk takes each edge with probability 1 / d_max, the walk of Kermarrec et al. (2009) with probability min(1 / d_i, 1 / d_j): the values are the same only where every edge has an end of the largest degree. NetworkX defines these measures for connected simple graphs and raises an error otherwise (the reference returns NaN on disconnected networks); on a single node NetworkX divides by (n - 1)(n - 2) = 0 or forms a random walk without steps.</td></tr><tr><td><code>cx_second_order_weighted</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>loops, (no value) disconnected, (no value) multi_edges, (no value) negative_weights</td><td>defaults, multi_edges, normalization, ties</td><td>abs 1e-14, rel 1e-12</td><td><code>nx.second_order_centrality(G, weight = 'weight')</code></td><td>A self-loop on a node below the largest degree: NetworkX 3.7 replaces the node's loop by the one it adds to even the degrees (weight d_max - d_i, with the loop counted in d_i), so the input's loop is lost, the node's row no longer sums to d_max and its steps to its neighbours are no longer taken with probability 1 / d_max. Star of 5 nodes with a loop on leaf 1 (d_max 4): NetworkX leaves leaf 1 with weights 1 to the centre and 2 to itself (a step to the centre with probability 1/3) and returns 3.082207 for the centre, 11.604597 for leaf 1 and 11.022704 for the other leaves; the walk stated above on the given graph (1/4 to the centre from every leaf) gives 3.464102 and 11.489125 for every leaf.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/centrality_extra.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/centrality_extra.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>cx_second_order</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/cx_second_order.csv">karate</a></td></tr><tr><td><code>cx_second_order_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/centrality_extra_networkx_oracle.py">centrality_extra_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/les_miserables/cx_second_order_weighted.csv">les_miserables</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f479">F479</a></td><td>NetworkX</td><td>defect</td><td>second_order_centrality still uses the weights when weight=None</td></tr></tbody></table></div>

**References:** [kermarrec2011second](../../references.html#kermarrec2011second), [levene2002kemeny](../../references.html#levene2002kemeny)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)
{% endraw %}
