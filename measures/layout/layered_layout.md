---
title: "Layered and tree layouts"
layout: default
parent: "Layout"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Layered and tree layouts {#concept-top}

Family: [Layout](index.html). Subfamily: Layout algorithms. Concept id: `layered_layout`. 5 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(L_k\)</td><td>the set of nodes in layer \(k\)</td></tr><tr><td>\(\pi_k(v)\)</td><td>position of node \(v\) within layer \(k\)</td></tr><tr><td>\(N_{k-1}(v)\)</td><td>neighbours of \(v\) in layer \(k-1\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Only the Sugiyama barycenter ordering rule is written. Reingold-Tilford tree drawing and the two-layer bipartite greedy (barycenter, median) functions are named by the sources only; the layer assignment and crossing-reduction steps of the full method are not written.

<div class="formula-block"><p class="formula-name"><strong>Barycenter ordering (Sugiyama, Tagawa and Toda 1981)</strong> <span class="applies">applies to: any, directed</span></p><div class="formula">\[\operatorname{bary}(v)=\frac{1}{|N_{k-1}(v)|}\sum_{u\in N_{k-1}(v)}\pi_{k-1}(u),\qquad \text{sort }L_k\text{ by }\operatorname{bary}\]</div><p class="formula-where">Within a layer, nodes are ordered by the mean position of their neighbours in the previous layer to reduce edge crossings; sweeps run down and up repeatedly. Defined for nodes with at least one neighbour in the adjacent layer; ties and such nodes need a rule not given by the formula.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#layout_sugiyama">Sugiyama layered layout</a></td><td><code>layout_sugiyama</code></td><td>1</td><td>The layered drawing whose crossing-reduction step uses the barycenter rule above (after layer assignment); ordering ties are broken by an unspecified rule.</td></tr></tbody></table></div>

## References {#concept-references}

- [sugiyama1981methods](../../references.html#sugiyama1981methods) Sugiyama, K.; Tagawa, S.; Toda, M. (1981) Methods for Visual Understanding of Hierarchical System Structures. *IEEE Transactions on Systems, Man, and Cybernetics*, 11(2), 109–125. doi:10.1109/TSMC.1981.4308636

## Barycenter Greedy Two Layered Bipartite Layout2 D {#cat_barycenter_bipartite_d_greedy_layered_layout2_two}

Measure id: `cat_barycenter_bipartite_d_greedy_layered_layout2_two`. Original family: Layout.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_barycenter_bipartite_d_greedy_layered_layout2_two-jgrapht">details</a></td><td><code>BarycenterGreedyTwoLayeredBipartiteLayout2D</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_barycenter_bipartite_d_greedy_layered_layout2_two-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## Layout tree unrooted {#cat_layout_tree_unrooted}

Measure id: `cat_layout_tree_unrooted`. Original family: Layout.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphlayouts.html">graphlayouts</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: graphlayouts was never run here; only its documentation was read. <a href="#why-cat_layout_tree_unrooted-graphlayouts">details</a></td><td><code>layout_tree_unrooted</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_layout_tree_unrooted-graphlayouts"></a>**[graphlayouts](../../tools/graphlayouts.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: only the documentation of graphlayouts 1.2.5 was read. Listed in: CRAN reference manual of graphlayouts 1.2.5: help topics.

**Tools cited:** [tool_graphlayouts](../../references.html#tool_graphlayouts)

## Median Greedy Two Layered Bipartite Layout2 D {#cat_bipartite_d_greedy_layered_layout2_median_two}

Measure id: `cat_bipartite_d_greedy_layered_layout2_median_two`. Original family: Layout.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_bipartite_d_greedy_layered_layout2_median_two-jgrapht">details</a></td><td><code>MedianGreedyTwoLayeredBipartiteLayout2D</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_bipartite_d_greedy_layered_layout2_median_two-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## Sugiyama layered layout {#layout_sugiyama}

Measure id: `layout_sugiyama`. Original family: Layout.

<p><strong>Definition.</strong> The layered drawing whose crossing-reduction step uses the barycenter rule above (after layer assignment); ordering ties are broken by an unspecified rule.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_sugiyama-igraph">details</a></td><td><code>layout_with_sugiyama</code></td><td>API listing</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_sugiyama-pyigraph">details</a></td><td><code>layout_sugiyama</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-layout_sugiyama-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-layout_sugiyama-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## Two Layered Bipartite Layout2 D {#cat_bipartite_d_layered_layout2_two}

Measure id: `cat_bipartite_d_layered_layout2_two`. Original family: Layout.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_bipartite_d_layered_layout2_two-jgrapht">details</a></td><td><code>TwoLayeredBipartiteLayout2D</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_bipartite_d_layered_layout2_two-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)
{% endraw %}
