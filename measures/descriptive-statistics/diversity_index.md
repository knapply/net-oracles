---
title: "Diversity index"
layout: default
parent: "Descriptive statistics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Diversity index {#concept-top}

Family: [Descriptive statistics](index.html). Subfamily: Density and degree distribution. Concept id: `diversity_index`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>network with node set \(V\), \(n=|V|\), and edge set \(E\)</td></tr><tr><td>\(k_v\)</td><td>number of edges at \(v\), loops left out</td></tr><tr><td>\(p_e=w_e/s_v\)</td><td>share of the edge \(e\) in the strength of \(v\); all weights are 1 in an unweighted network</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Social diversity (Eagle, Macy and Claxton 2010)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[D(v)=\frac{-\sum_{e\ni v}p_e\ln p_e}{\ln k_v}\]</div><p class="formula-where">The Shannon entropy of how a node divides its strength over its edges, over the largest it can be: 1 where every edge has the same share.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_diversity">Diversity</a></td><td><code>cat_diversity</code></td><td>1</td><td>The value above for every node, by edge weights or with every weight 1.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th></tr></thead><tbody><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">No value: a node without an edge has no shares.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">A node with one edge has 0 / 0, no value.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Left out.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [eagle2010network](../../references.html#eagle2010network) Eagle, N.; Macy, M.; Claxton, R. (2010) Network Diversity and Economic Development. *Science*, 328(5981), 1029–1031. doi:10.1126/science.1186605

## Diversity {#cat_diversity}

**One source on some networks:** `gt_diversity` on 16 of 24, `gt_diversity_weighted` on 5 of 8.

Measure id: `cat_diversity`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The value above for every node, by edge weights or with every weight 1.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_diversity-igraph">details</a></td><td><code>diversity</code></td><td>API listing</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): The normalized entropy of fewer than two shares is 0 / 0, no value. igraph gives 1 to every node with one edge or none. <em>(reason incomplete)</em> <a href="#why-cat_diversity-pyigraph">details</a></td><td><code>diversity</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (Python): <code>gt_diversity</code>, <code>gt_diversity_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_diversity-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-cat_diversity-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> The normalized entropy of fewer than two shares is 0 / 0, no value. igraph gives 1 to every node with one edge or none. The normalized entropy of fewer than two shares is 0 / 0, no value. igraph gives 0 to a node with one edge. igraph (Python) 1.0.0 was run. Of 27 comparisons with the reference value 11 agree and 16 differ, on florentine, gnp\_und\_sparse, karate, kite, les\_miserables, path10 and 7 more. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>gt_diversity</code></td><td>igraph (Python)</td><td>undirected</td><td>differs</td><td>undirected, (no value) multi_edges, (no value) loops</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>g.diversity(weights=None)</code></td><td>The normalized entropy of fewer than two shares is 0 / 0, no value. igraph gives 1 to every node with one edge or none.</td></tr><tr><td><code>gt_diversity_weighted</code></td><td>igraph (Python)</td><td>undirected</td><td>differs</td><td>undirected, (no value) negative_weights, (no value) multi_edges, (no value) loops</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>g.diversity(weights='weight')</code></td><td>The normalized entropy of fewer than two shares is 0 / 0, no value. igraph gives 0 to a node with one edge.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/graph_theory.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/graph_theory.yaml); [harness/golden/pyigraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/pyigraph/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>gt_diversity</code></td><td>igraph (Python)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/graph_theory_pyigraph_oracle.py">graph_theory_pyigraph_oracle.py</a> or <a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/pyigraph_oracle.py">pyigraph_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/pyigraph/karate/gt_diversity.csv">karate</a></td></tr><tr><td><code>gt_diversity_weighted</code></td><td>igraph (Python)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/graph_theory_pyigraph_oracle.py">graph_theory_pyigraph_oracle.py</a> or <a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/pyigraph_oracle.py">pyigraph_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/pyigraph/les_miserables/gt_diversity_weighted.csv">les_miserables</a></td></tr></tbody></table></div>

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)
{% endraw %}
