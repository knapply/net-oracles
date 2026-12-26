---
title: "Prominent group"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Prominent group {#concept-top}

Family: [Centrality](index.html). Subfamily: Group centrality. Concept id: `group_prominence`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(k\)</td><td>group size</td></tr><tr><td>\(C_B(S)\)</td><td>group betweenness of \(S\) (see group betweenness)</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Prominent group</strong> <span class="applies">applies to: group</span></p><div class="formula">\[S^*=\arg\max_{|S|=k}C_B(S)\]</div><p class="formula-where">The group of \(k\) nodes with the largest group betweenness. Exact search checks all \(\binom nk\) groups; greedy search adds the node with the largest gain one at a time and is not guaranteed to find the maximum.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#nxo_prominent">Prominent group</a></td><td><code>nxo_prominent</code></td><td>1</td><td>Prominent-group search with exact or greedy strategy and optional options (endpoints, weights).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th></tr></thead><tbody><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">\(k=0\): empty group, value 0. \(k\ge n-1\): fewer than two non-members.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several groups can share the maximum; which one is returned is not fixed.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables).">agrees</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Group betweenness counts only pairs with a path.</td><td><span class="st st-w st-conv" title="the reference searches the value without endpoints; the direct evaluation of the definition checks it.">differs</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Inherits group betweenness.</td><td><span class="st st-w st-nov" title="NetworkX takes the smallest weight of parallel edges; the reference reads the first (the backend leaves multigraphs to NetworkX).">no value</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li><strong>NetworkX</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, kite, les_miserables). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>NetworkX</strong>: differs. the reference searches the value without endpoints; the direct evaluation of the definition checks it. <em>(conventions.json nxo_prominent / nxo_prominent_group)</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>NetworkX</strong>: no value. NetworkX takes the smallest weight of parallel edges; the reference reads the first (the backend leaves multigraphs to NetworkX). <em>(conventions.json nxo_prominent / nxo_prominent_group_options)</em></li></ul></details></div>

## References {#concept-references}

- [everett1999centrality](../../references.html#everett1999centrality) Everett, M.G.; Borgatti, S.P. (1999) The Centrality of Groups and Classes. *Journal of Mathematical Sociology*, 23(3), 181–201. doi:10.1080/0022250X.1999.9990219
- [borgatti2006identifying](../../references.html#borgatti2006identifying) Borgatti, S.P. (2006) Identifying Sets of Key Players in a Social Network. *Computational and Mathematical Organization Theory*, 12(1), 21–34. doi:10.1007/s10588-006-7084-x

## Prominent group {#nxo_prominent}

**Not established for every form.** `nxo_prominent_greedy`: the answer follows NetworkX's own order or tie rule, which the reference restates. `nxo_prominent_group`, `nxo_prominent_group_options`: the answer follows one tool's own search order.

**One source on some networks:** `nxo_prominent_group_members` on 7 of 26, `nxo_prominent_value` on 8 of 39, `nxo_prominent_value_options` on 6 of 10.

Measure id: `nxo_prominent`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Prominent-group search with exact or greedy strategy and optional options (endpoints, weights).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition (4 of 6 entries); nothing else (2 of 6 entries)</td><td>Wrong on some inputs: prominent_group misses the best group on disconnected graphs (F002); prominent_group overstates the best group on directed graphs (F115); prominent_group raises KeyError on directed graphs that are not strongly connected (F290); prominent_group returns a group of no nodes when k is the number of nodes or no node lies on a path (F291). <a href="#why-nxo_prominent-networkx">details</a></td><td><code>prominent_group</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>nxo_prominent_greedy</code>, <code>nxo_prominent_group</code>, <code>nxo_prominent_group_members</code>, <code>nxo_prominent_group_options</code>, <code>nxo_prominent_value</code>, <code>nxo_prominent_value_options</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-nxo_prominent-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. prominent\_group misses the best group on disconnected graphs (F002); prominent\_group overstates the best group on directed graphs (F115); prominent\_group raises KeyError on directed graphs that are not strongly connected (F290); prominent\_group returns a group of no nodes when k is the number of nodes or no node lies on a path (F291). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 58 comparisons with the reference value 54 agree and 4 differ. Findings: [F001](../../findings.html#f001), [F002](../../findings.html#f002), [F115](../../findings.html#f115), [F290](../../findings.html#f290), [F291](../../findings.html#f291). **State by the comparisons alone** (checked, differs by convention): On directed networks NetworkX's search can overstate the best group (F115), and with fractional weights it adds or drops shortest paths because it compares their lengths exactly (F001). With the weights scaled to whole numbers it gives the reference value on the two networks where it differs. NetworkX 3.7 was run. Of 58 comparisons with the reference value 54 agree and 4 differ, on cut\_node\_multi, real\_weights\_dir, real\_weights\_und and twomode\_split.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>nxo_prominent_greedy</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>edgeless</td><td>ties</td><td>abs 0, rel 0</td><td><code>nx.prominent_group(G, 3, greedy = True)</code></td><td>NetworkX raises KeyError on a directed network with a weakly connected part that is not strongly connected (F290), and an error where the network has fewer than 5 nodes. Without edges it returns a group of no nodes (F291). Where two nodes tie for the largest gain the group is not uniquely defined.</td></tr><tr><td><code>nxo_prominent_group</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>directed, undirected</td><td>defaults, direction</td><td>abs 0, rel 0</td><td><code>nx.prominent_group(G, 2), value then group</code></td><td>The reference searches the value without endpoints; the direct evaluation of the definition checks it. NetworkX raises KeyError on a directed network with a weakly connected part that is not strongly connected (F290), and an error where the network has fewer than 4 nodes.</td></tr><tr><td><code>nxo_prominent_group_options</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) multi_edges, (no value) zero_weights</td><td>multi_edges, weights</td><td>abs 0, rel 0</td><td><code>nx.prominent_group(G, 3, weight = 'weight', endpoints = True, normalized = False)</code></td><td>NetworkX takes the smallest weight of parallel edges; the reference reads the first (the backend leaves multigraphs to NetworkX).</td></tr><tr><td><code>nxo_prominent_value</code></td><td>NetworkX</td><td>any</td><td>differs</td><td>disconnected</td><td>defaults, direction</td><td>abs 0, rel 0</td><td><code>nx.prominent_group(G, 2)[0]</code></td><td>The reference searches the value without endpoints; the direct evaluation of the definition checks it. NetworkX raises KeyError on a directed network with a weakly connected part that is not strongly connected (F290), and an error where the network has fewer than 4 nodes.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/nx_order.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/nx_order.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>nxo_prominent_greedy</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_order_networkx_oracle.py">nx_order_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nxo_prominent_greedy.csv">karate</a></td></tr><tr><td><code>nxo_prominent_group</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_order_networkx_oracle.py">nx_order_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nxo_prominent_group.csv">karate</a></td></tr><tr><td><code>nxo_prominent_group_options</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_order_networkx_oracle.py">nx_order_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/cut_node_multi/nxo_prominent_group_options.csv">cut_node_multi</a></td></tr><tr><td><code>nxo_prominent_value</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/nx_order_networkx_oracle.py">nx_order_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/nxo_prominent_value.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f002">F002</a></td><td>NetworkX</td><td>defect</td><td>prominent_group misses the best group on disconnected graphs</td></tr><tr><td><a href="../../findings.html#f115">F115</a></td><td>NetworkX</td><td>defect</td><td>prominent_group overstates the best group on directed graphs</td></tr><tr><td><a href="../../findings.html#f290">F290</a></td><td>NetworkX</td><td>defect</td><td>prominent_group raises KeyError on directed graphs that are not strongly connected</td></tr><tr><td><a href="../../findings.html#f291">F291</a></td><td>NetworkX</td><td>defect</td><td>prominent_group returns a group of no nodes when k is the number of nodes or no node lies on a path</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
