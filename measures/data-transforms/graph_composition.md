---
title: "Graph composition"
layout: default
parent: "Data transforms"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Graph composition {#concept-top}

Family: [Data transforms](index.html). Subfamily: Graph operators. Concept id: `graph_composition`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(H=(V_H,E_H)\)</td><td>second graph, with the same edge conventions as \(G\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Tools use the word 'compose' for at least two different operations (relational composition of edge sets, and the lexicographic product also called composition); the sources do not say which operation each documented entry performs, and a third reading (union with attribute override) is not defined in the sources checked. The relational form is given without a cited source.

<div class="formula-block"><p class="formula-name"><strong>Composition (lexicographic product) G[H] (Harary 1969)</strong> <span class="applies">applies to: simple</span></p><div class="formula">\[V(G[H])=V\times V_H,\qquad (u,x)(v,y)\in E\iff uv\in E\ \text{or}\ (u=v\ \text{and}\ xy\in E_H)\]</div><p class="formula-where">Replace every node of \(G\) by a copy of \(H\); all edges between the copies of adjacent nodes of \(G\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Relational composition of edge sets</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[E(G\circ H)=\{(u,w):\ \exists v,\ (u,v)\in E,\ (v,w)\in E_H\}\]</div><p class="formula-where">Path of length 2 whose first edge is in \(G\) and second in \(H\), on a common node set; the order of the operands matters.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#op_compose">Composition of graphs</a></td><td><code>op_compose</code></td><td>2</td><td>The relational composition above: the arcs from \(u\) to \(w\) for which some \(v\) has an arc from \(u\) in the first network and one to \(w\) in the second.</td></tr></tbody></table></div>

## References {#concept-references}

- [harary1969graph](../../references.html#harary1969graph) Harary, F. (1969) Graph Theory.

## Composition of graphs {#op_compose}

Measure id: `op_compose`. Original family: Data transforms.

<p><strong>Definition.</strong> The relational composition above: the arcs from \(u\) to \(w\) for which some \(v\) has an arc from \(u\) in the first network and one to \(w\) in the second.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-op_compose-networkx">details</a></td><td><code>compose; compose_all</code></td><td>API listing</td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-op_compose-igraph">details</a></td><td><code>compose</code></td><td>API listing</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>compose</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (Python): <code>construct_compose</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-op_compose-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).
- <a id="why-op_compose-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
