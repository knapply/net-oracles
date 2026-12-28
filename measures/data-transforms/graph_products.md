---
title: "Graph products"
layout: default
parent: "Data transforms"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Graph products {#concept-top}

Family: [Data transforms](index.html). Subfamily: Graph operators. Concept id: `graph_products`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(H=(V_H,E_H)\)</td><td>second graph, with the same edge conventions as \(G\)</td></tr><tr><td>\((u,x)\)</td><td>node of a product, \(u\in V\), \(x\in V_H\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The sources list one collective entry of documented tools; the four products are defined, but which of them each tool computes is not recorded.

<div class="formula-block"><p class="formula-name"><strong>Cartesian product</strong> <span class="applies">applies to: any</span></p><div class="formula">\[(u,x)(v,y)\in E\iff (u=v\ \wedge\ xy\in E_H)\ \vee\ (uv\in E\ \wedge\ x=y)\]</div><p class="formula-where">One factor moves while the other stays.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Tensor (direct, categorical) product</strong> <span class="applies">applies to: any</span></p><div class="formula">\[(u,x)(v,y)\in E\iff uv\in E\ \wedge\ xy\in E_H\]</div><p class="formula-where">Both factors move at once.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Strong product</strong> <span class="applies">applies to: any</span></p><div class="formula">\[E_{\boxtimes}=E_{\square}\cup E_{\times}\]</div><p class="formula-where">The union of the Cartesian and the tensor product edge sets.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Lexicographic product (composition)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[(u,x)(v,y)\in E\iff uv\in E\ \vee\ (u=v\ \wedge\ xy\in E_H)\]</div><p class="formula-where">The first factor decides unless it stays; not commutative.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#op_graph_product">Graph products</a></td><td><code>op_graph_product</code></td><td>2</td><td>Collective entry for the graph products of documented tools: Cartesian, tensor, strong and lexicographic products have the formulas above; which products a tool offers is not recorded.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/rustworkx.html">rustworkx</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">A product with a null graph has no nodes.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">The product of an edgeless factor is edgeless for the tensor product, and a union of copies of the other factor for the Cartesian product.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop in a factor adds edges between a node's copies and others, by the formulas; loop-free input gives a loop-free product except where the formula places loops (the tensor product of two looped nodes).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">For digraphs the pairs are ordered in each coordinate.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [harary1969graph](../../references.html#harary1969graph) Harary, F. (1969) Graph Theory.

## Graph products {#op_graph_product}

Measure id: `op_graph_product`. Original family: Data transforms.

<p><strong>Definition.</strong> Collective entry for the graph products of documented tools: Cartesian, tensor, strong and lexicographic products have the formulas above; which products a tool offers is not recorded.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>cartesian_product; corona_product; lexicographic_product; modular_product; rooted_product; strong_product; tensor_product</code></td><td></td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-op_graph_product-rustworkx">details</a></td><td><code>cartesian_product; digraph_cartesian_product; digraph_tensor_product; graph_cartesian_product; graph_tensor_product; tensor_product</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 4 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>op_product_cartesian</code>, <code>op_product_lexicographic</code>, <code>op_product_strong</code>, <code>op_product_tensor</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-op_graph_product-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. rustworkx 0.18.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: rustworkx public functions and generators.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [tool_rustworkx](../../references.html#tool_rustworkx)
{% endraw %}
