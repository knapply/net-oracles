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

Steiner tree. Entries grouped here: Steiner tree.

<div class="formula-block"><p class="formula-name"><strong>Steiner tree</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[T^{*}=\arg\min_{T\ \text{tree},\ K\subseteq V(T)}\sum_{e\in T}w(e)\]</div><p class="formula-where">A least-weight tree that contains all terminals and may contain other nodes; NP-hard, so tools return approximations: Kou, Markowsky and Berman (1981) compute a minimum spanning tree of the metric closure on \(K\) and expand it (factor 2); Mehlhorn (1988) computes the same bound faster.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#steiner_tree">Steiner tree</a></td><td><code>steiner_tree</code></td><td>3</td><td>A Steiner tree (an approximation in general) for a terminal set.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/rustworkx.html">rustworkx</a></th><th><a href="../../tools/jgrapht.html">JGraphT</a></th></tr></thead><tbody><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">With \(|K|\le 1\) the tree is a single node (or empty); \(K=V\) gives the minimum spanning tree.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Terminals in different components cannot be connected: not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">Zero-weight edges can be added freely.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with a negative weight."><strong>Negative weights</strong></td><td class="def">With negative weights adding a negative edge lowers the cost, so the definition needs non-negative weights (otherwise it is a different problem).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Negative weights</summary><ul><li>No tool entries.</li></ul></details></div>

## Steiner tree {#steiner_tree}

**Not established for every form.** `steiner_bounds_kou`, `steiner_bounds_kou_weighted`, `steiner_bounds_mehlhorn`, `steiner_bounds_mehlhorn_weighted`: only a limit is compared, not a value.

**One source on some networks:** `steiner_kou` on 8 of 17, `steiner_kou_weighted` on 2 of 6, `steiner_mehlhorn` on 11 of 17, `steiner_mehlhorn_weighted` on 3 of 6.

Measure id: `steiner_tree`. Original family: Traversal, trees and DAGs.

**Definition.** Steiner tree.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td><code>steiner_tree</code></td><td></td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>Differs by a documented convention on davis_twomode, florentine, gnp_und_dense and 8 more. <em>(reason incomplete)</em> <a href="#why-steiner_tree-rustworkx">details</a></td><td><code>steiner_tree</code></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-steiner_tree-jgrapht">details</a></td><td><code>KouMarkowskyBermanAlgorithm</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-steiner_tree-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> rustworkx 0.18.1 was run and its value differs from the reference value on davis\_twomode, florentine, gnp\_und\_dense, karate, les\_miserables, real\_small\_activsg200 and 5 more, where the manifest documents the difference (reference pack 2026.12.6). Mehlhorn's construction is fixed only up to ties in the Voronoi regions, the shortest paths and the spanning trees; the candidate follows NetworkX's tie rules and rustworkx breaks them its own way, so on these networks its tree is another tree of the construction (of equal weight, except on les\_miserables, rustworkx's 32 edges against NetworkX's 30, and uniform\_weights, 17 against 18). On activsg200 (unit weights here) both trees have 112 edges. Mehlhorn's construction is fixed only up to ties in the Voronoi regions, the shortest paths and the spanning trees; the candidate follows NetworkX's tie rules and rustworkx breaks them its own way, so on these networks its tree is another tree of the construction (weights: rustworkx's 45 against NetworkX's 44 on les\_miserables, 42.5 against 45 on uniform\_weights, 38 against 38 on weighted\_und). 14 comparisons differ and 9 agree. **Reason incomplete:** the sources do not name the convention class of the difference.
- <a id="why-steiner_tree-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. JGraphT 1.5.2 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*)); API names: KouMarkowskyBermanAlgorithm.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [tool_rustworkx](../../references.html#tool_rustworkx)
{% endraw %}
