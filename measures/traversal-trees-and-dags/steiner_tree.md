---
title: "Steiner tree"
layout: default
parent: "Traversal, trees and DAGs"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Steiner tree {#concept-top}

Family: [Traversal, trees and DAGs](index.html). Subfamily: Spanning trees and branchings. Concept id: `steiner_tree`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(K\subseteq V\)</td><td>terminal set</td></tr><tr><td>\(w(e)\)</td><td>edge weight</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Steiner tree</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[T^{*}=\arg\min_{T\ \text{tree},\ K\subseteq V(T)}\sum_{e\in T}w(e)\]</div><p class="formula-where">A least-weight tree that contains all terminals and may contain other nodes; NP-hard, so tools return approximations: Kou, Markowsky and Berman (1981) compute a minimum spanning tree of the metric closure on \(K\) and expand it (factor 2); Mehlhorn (1988) computes the same bound faster.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#steiner_tree">Steiner tree</a></td><td><code>steiner_tree</code></td><td>3</td><td>A Steiner tree (an approximation in general) for a terminal set.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/rustworkx.html">rustworkx</a></th><th><a href="../../tools/jgrapht.html">JGraphT</a></th></tr></thead><tbody><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">With \(|K|\le 1\) the tree is a single node (or empty); \(K=V\) gives the minimum spanning tree.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Terminals in different components cannot be connected: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">Zero-weight edges can be added freely.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with a negative weight."><strong>Negative weights</strong></td><td class="def">With negative weights adding a negative edge lowers the cost, so the definition needs non-negative weights (otherwise it is a different problem).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Negative weights</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [kou1981fast](../../references.html#kou1981fast) Kou, L.; Markowsky, G.; Berman, L. (1981) A Fast Algorithm for Steiner Trees. *Acta Informatica*, 15(2), 141–145. doi:10.1007/BF00288961
- [mehlhorn1988faster](../../references.html#mehlhorn1988faster) Mehlhorn, K. (1988) A Faster Approximation Algorithm for the Steiner Problem in Graphs. *Information Processing Letters*, 27(3), 125–128. doi:10.1016/0020-0190(88)90066-X

## Steiner tree {#steiner_tree}

**Not established for every form.** `steiner_bounds_kou`, `steiner_bounds_kou_weighted`, `steiner_bounds_mehlhorn`, `steiner_bounds_mehlhorn_weighted`: only a limit is compared, not a value.

**One source on some networks:** `steiner_mehlhorn` on 12 of 18, `steiner_mehlhorn_weighted` on 3 of 6.

Measure id: `steiner_tree`. Original family: Traversal, trees and DAGs.

<p><strong>Definition.</strong> A Steiner tree (an approximation in general) for a terminal set.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition (2 of 4 entries); other tools only (2 of 4 entries)</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-steiner_tree-networkx">details</a></td><td><code>steiner_tree</code></td><td></td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>other tools only</td><td>Different convention (several valid answers): Mehlhorn's construction of a Steiner tree leaves open which of several equally short paths and equally light trees is taken; rustworkx and NetworkX, whose rule the reference value follows, choose differently. <a href="#why-steiner_tree-rustworkx">details</a></td><td><code>steiner_tree</code></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-steiner_tree-jgrapht">details</a></td><td><code>KouMarkowskyBermanAlgorithm</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>steiner_kou</code>, <code>steiner_kou_weighted</code>, <code>steiner_mehlhorn</code>, <code>steiner_mehlhorn_weighted</code></li>
<li>rustworkx: <code>steiner_mehlhorn</code>, <code>steiner_mehlhorn_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-steiner_tree-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It is documented to differ on davis\_twomode, real\_small\_activsg200, real\_small\_senate\_month, real\_weights\_und, southern\_women, two\_cliques and 4 more, and no other source can confirm its value there. No other tool, and no independent evaluation of the definition, has a value on davis\_twomode, real\_small\_activsg200, real\_small\_senate\_month, real\_weights\_und, southern\_women, two\_cliques and 4 more. On davis\_twomode, florentine, gnp\_und\_dense, karate, les\_miserables, real\_small\_activsg200 and 6 more it differs only from tools that are documented to differ or known to be wrong there. Of 22 comparisons with the reference value 22 agree and 0 differ.
- <a id="why-steiner_tree-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> Mehlhorn's construction of a Steiner tree leaves open which of several equally short paths and equally light trees is taken; rustworkx and NetworkX, whose rule the reference value follows, choose differently. The two trees can also differ in weight, since the construction is an approximation. rustworkx 0.18.1 was run. Of 24 comparisons with the reference value 9 agree and 15 differ, on davis\_twomode, florentine, gnp\_und\_dense, karate, les\_miserables, real\_small\_activsg200 and 6 more.
- <a id="why-steiner_tree-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>steiner_kou</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>(no value) disconnected, (no value) multi_edges</td><td></td><td>abs 0, rel 0</td><td><code>nx.algorithms.approximation.steiner_tree(G, terminals, weight = 'weight', method = 'kou'), edge positions</code></td><td>one of the trees Kou's construction can end at (see the definition), so no reference; any answer is checked as a tree of its bound</td></tr><tr><td><code>steiner_kou_weighted</code></td><td>NetworkX</td><td>undirected</td><td>differs</td><td>(no value) disconnected, (no value) multi_edges, (no value) negative_weights</td><td></td><td>abs 0, rel 0</td><td><code>as steiner_kou with the edge weights</code></td><td>one of the trees Kou's construction can end at (see the definition), so no reference; any answer is checked as a tree of its bound</td></tr><tr><td><code>steiner_mehlhorn</code></td><td>rustworkx</td><td>undirected</td><td>differs</td><td>(no value) disconnected, (no value) multi_edges</td><td></td><td>abs 0, rel 0</td><td><code>rx.steiner_tree(G, terminals, weight_fn = float) (Mehlhorn's algorithm), edge positions</code></td><td>Mehlhorn's construction is fixed only up to ties in the Voronoi regions, the shortest paths and the spanning trees; the entry follows NetworkX's tie rules and rustworkx breaks them its own way, so on these networks its tree is another tree of the construction (of equal weight, except on les_miserables, rustworkx's 32 edges against NetworkX's 30, and uniform_weights, 17 against 18). On activsg200 (unit weights here) both trees have 112 edges.</td></tr><tr><td><code>steiner_mehlhorn_weighted</code></td><td>rustworkx</td><td>undirected</td><td>differs</td><td>(no value) disconnected, (no value) multi_edges, (no value) negative_weights</td><td></td><td>abs 0, rel 0</td><td><code>as steiner_mehlhorn's rustworkx side with the edge weights</code></td><td>Mehlhorn's construction is fixed only up to ties in the Voronoi regions, the shortest paths and the spanning trees; the entry follows NetworkX's tie rules and rustworkx breaks them its own way, so on these networks its tree is another tree of the construction (weights: rustworkx's 45 against NetworkX's 44 on les_miserables, 42.5 against 45 on uniform_weights, 38 against 38 on weighted_und).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/steiner.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/steiner.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/); [harness/golden/rustworkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/rustworkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>steiner_kou</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/steiner_networkx_oracle.py">steiner_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/steiner_kou.csv">karate</a></td></tr><tr><td><code>steiner_kou_weighted</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/steiner_networkx_oracle.py">steiner_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/les_miserables/steiner_kou_weighted.csv">les_miserables</a></td></tr><tr><td><code>steiner_mehlhorn</code></td><td>rustworkx</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/rustworkx_oracle.py">rustworkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/rustworkx/karate/steiner_mehlhorn.csv">karate</a></td></tr><tr><td><code>steiner_mehlhorn_weighted</code></td><td>rustworkx</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/rustworkx_oracle.py">rustworkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/rustworkx/les_miserables/steiner_mehlhorn_weighted.csv">les_miserables</a></td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [tool_rustworkx](../../references.html#tool_rustworkx)
{% endraw %}
