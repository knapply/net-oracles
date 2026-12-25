---
title: "Bipartite projection"
layout: default
parent: "Two-mode and bipartite"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Bipartite projection {#concept-top}

Family: [Two-mode and bipartite](index.html). Subfamily: Projection. Concept id: `bipartite_projection`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(U,V\)</td><td>the two node classes of a bipartite graph; every edge joins a node of \(U\) to a node of \(V\)</td></tr><tr><td>\(B\)</td><td>biadjacency matrix, \(B_{uv}=1\) if \(u\in U\) and \(v\in V\) are joined, otherwise 0</td></tr><tr><td>\(N(x)\)</td><td>set of neighbours of node \(x\)</td></tr><tr><td>\(k_x\)</td><td>degree of node \(x\), \(|N(x)|\)</td></tr><tr><td>\(m\)</td><td>number of edges</td></tr><tr><td>\(w_{ue}\)</td><td>weight of the edge between \(u\) and \(e\)</td></tr><tr><td>\(P_{uv}\)</td><td>weight of the projected edge between two nodes \(u,v\) of the kept class</td></tr><tr><td>\(e\)</td><td>node of the class that is projected away</td></tr></tbody></table></div>

## Definition {#concept-definition}

One-mode projection of a two-mode network onto either mode, with count, Newman or product weights.

*Definition partly written:* Count, Newman and sum-of-products weights are written from their papers. The overlap, Jaccard, covariance, correlation, Bonacich and cosine weights of the measures projection and projection\_weights are named by the tools but their formulas are not given here; variants are given only for the measure project.

<div class="formula-block"><p class="formula-name"><strong>Shared-neighbour count (Breiger 1974)</strong> <span class="applies">applies to: bipartite, two_mode</span></p><div class="formula">\[P_{uv}=\sum_{e}B_{ue}B_{ve}=(BB^{\top})_{uv}\]</div><p class="formula-where">The number of nodes of the dropped class adjacent to both \(u\) and \(v\). Defined for \(u\ne v\); the diagonal of \(BB^{\top}\) is the degree.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Sum of products</strong> <span class="applies">applies to: bipartite, weighted</span></p><div class="formula">\[P_{uv}=\sum_{e}w_{ue}\,w_{ve}\]</div><p class="formula-where">The weighted form of the count; with unit weights it equals the count.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Newman collaboration weights (Newman 2001)</strong> <span class="applies">applies to: bipartite, two_mode</span></p><div class="formula">\[P_{uv}=\sum_{e:\,k_e\ge2}\frac{B_{ue}B_{ve}}{k_e-1}\]</div><p class="formula-where">Each shared node \(e\) contributes \(1/(k_e-1)\), so a large group dilutes the tie. Nodes with \(k_e=1\) join no pair and are skipped (the term would be 0/0).</p></div>

## Worked example {#concept-example}

A network with the edges a with x, b with x, b with y, c with y.

Projected on a, b and c: a and b share x, b and c share y, and a and c share nothing. The projection is ab, bc, each with weight 1.

The numbers are worked out from the definition, not taken from a tool.

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#project">Project</a></td><td><code>project</code></td><td>5</td><td>One-mode projection onto either class with count, Newman or product weights, as in the three formulas; the projected class is chosen by the call.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/ergm.html">ergm (statnet)</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/tnet.html">tnet</a></th></tr></thead><tbody><tr><td title="The node set splits into two classes with edges only between classes (periodic structure; two-mode data)."><strong>Bipartite or two-mode graph</strong></td><td class="def">The domain: a class assignment must be given; the projection is computed for each class.</td><td><span class="st st-w st-nov" title="one-mode fixture (no node types)">no value</span></td><td><span class="st st-w st-nov" title="one-mode fixture (no node types)">no value</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (davis_twomode, twomode_random).">agrees</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node with no neighbour has \(P_{uv}=0\) with every other node: it stays in the projection without edges.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">A one-node class has no pair of nodes, so its projection has no edges.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Bipartite or two-mode graph</summary><ul><li><strong>NetworkX</strong>: no value. one-mode fixture (no node types) <em>(conventions.json project / project_first)</em></li><li><strong>igraph (R)</strong>: no value. one-mode fixture (no node types) <em>(conventions.json project / project_first)</em></li><li><strong>tnet</strong>: agrees. No difference from the reference value on the compared inputs of this kind (davis_twomode, twomode_random). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [breiger1974duality](../../references.html#breiger1974duality) Breiger, R.L. (1974) The Duality of Persons and Groups. *Social Forces*, 53(2), 181–190. doi:10.2307/2576011
- [newman2001scientific](../../references.html#newman2001scientific) Newman, M.E.J. (2001) Scientific Collaboration Networks. II. Shortest Paths, Weighted Networks, and Centrality. *Physical Review E*, 64(1), 016132. doi:10.1103/PhysRevE.64.016132
- [bonacich1972factoring](../../references.html#bonacich1972factoring) Bonacich, P. (1972) Factoring and Weighting Approaches to Status Scores and Clique Identification. *Journal of Mathematical Sociology*, 2(1), 113–120. doi:10.1080/0022250X.1972.9989806

## Project {#project}

Measure id: `project`. Original family: Two-mode and bipartite.

**Definition.** One-mode projection of a two-mode network onto either mode, with count, Newman or product weights.

<p><strong>What is computed.</strong> One-mode projection onto either class with count, Newman or product weights, as in the three formulas; the projected class is chosen by the call.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>collaboration_weighted_projected_graph; generic_weighted_projected_graph; overlap_weighted_projected_graph; projected_graph; weighted_projected_graph</code></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>bipartite_projection; bipartite_projection_size</code></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-project-pyigraph">details</a></td><td><code>bipartite_projection; bipartite_projection_size</code></td><td>API listing</td></tr><tr><td><a href="../../tools/ergm.html">ergm (statnet)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-project-ergm">details</a></td><td><code>Project</code></td><td>API listing</td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-project-ucinet">details</a></td><td><code>Affiliations (2-mode to 1-mode): co-membership values 0-4; cosine similarity (6.833); old routine "to avoid"; bprod; bxtx; bxxt; xtx; xxt</code></td><td>published documentation</td></tr><tr><td><a href="../../tools/tnet.html">tnet</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-project-tnet">details</a></td><td><code>projecting_tm</code></td><td></td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-project-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.
- <a id="why-project-ergm"></a>**[ergm (statnet)](../../tools/ergm.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. ergm (statnet) 4.12.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: network, ergm and tergm exported functions and help titles; ergm term list from search.ergmTerms().
- <a id="why-project-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-project-tnet"></a>**[tnet](../../tools/tnet.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> tnet 3.0.16 was run, but no comparison settles whether its value is right. It is documented to differ on real\_small\_senate\_month, and no other source can confirm its value there. Of 12 comparisons with the reference value 12 agree and 0 differ.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>project_first</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.bipartite.weighted_projected_graph(G, first_mode_nodes)</code></td><td>one-mode fixture (no node types)</td></tr><tr><td><code>project_first</code></td><td>igraph (R)</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>igraph::bipartite_projection(g, types, multiplicity = TRUE)$proj1</code></td><td>one-mode fixture (no node types)</td></tr><tr><td><code>project_first</code></td><td>tnet</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>tnet::projecting_tm(two-mode list, method = 'sum')</code></td><td></td></tr><tr><td><code>project_first_newman</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 1e-12</td><td><code>nx.bipartite.collaboration_weighted_projected_graph(G, first_mode_nodes)</code></td><td>one-mode fixture (no node types)</td></tr><tr><td><code>project_first_newman</code></td><td>tnet</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 1e-12</td><td><code>tnet::projecting_tm(two-mode list, method = 'Newman')</code></td><td></td></tr><tr><td><code>project_first_product</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 1e-12</td><td><code>nx.bipartite.generic_weighted_projected_graph(G, first_mode_nodes, weight_function): the pairs are NetworkX's, the weight function is ours (sum of w_ue w_ve over the shared partners; parallel edges add)</code></td><td>one-mode fixture (no node types)</td></tr><tr><td><code>project_second</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.bipartite.weighted_projected_graph(G, second_mode_nodes)</code></td><td>one-mode fixture (no node types)</td></tr><tr><td><code>project_second</code></td><td>igraph (R)</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>igraph::bipartite_projection(g, types, multiplicity = TRUE)$proj2</code></td><td>one-mode fixture (no node types)</td></tr><tr><td><code>project_second</code></td><td>tnet</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>tnet::projecting_tm(two-mode list, method = 'sum')</code></td><td></td></tr><tr><td><code>project_second_newman</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 1e-12</td><td><code>nx.bipartite.collaboration_weighted_projected_graph(G, second_mode_nodes)</code></td><td>one-mode fixture (no node types)</td></tr><tr><td><code>project_second_newman</code></td><td>tnet</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 1e-12</td><td><code>tnet::projecting_tm(two-mode list, method = 'Newman')</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/twomode.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/twomode.yaml); [harness/golden/igraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/igraph/); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/); [harness/golden/tnet/](https://github.com/knapply/net-oracles/tree/main/harness/golden/tnet/)

**References:** [bonacich1972factoring](../../references.html#bonacich1972factoring), [breiger1974duality](../../references.html#breiger1974duality)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [hunter2008ergm](../../references.html#hunter2008ergm), [opsahl2010node](../../references.html#opsahl2010node)

## Projection {#projection}

Measure id: `projection`. Original family: Two-mode and bipartite.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-projection-graphtool">details</a></td><td><code>graph_projection</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-projection-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. graph-tool 4.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: graph-tool public classes and functions.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>projection_count</code></td><td>NetworkX</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>nx.bipartite.weighted_projected_graph(G, top)</code></td><td>NetworkX raises when no node lies outside <code>top</code></td></tr><tr><td><code>projection_jaccard</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 1e-15</td><td><code>nx.bipartite.overlap_weighted_projected_graph(G, top)</code></td><td></td></tr><tr><td><code>projection_min</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 1e-15</td><td><code>nx.bipartite.overlap_weighted_projected_graph(G, top, jaccard = False)</code></td><td></td></tr><tr><td><code>projection_newman</code></td><td>NetworkX</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>nx.bipartite.collaboration_weighted_projected_graph(G, top)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/bipartite_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/bipartite_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## Two-mode projection weights (covariance, correlation, Jaccard, Bonacich, cosine) {#projection_weights}

Measure id: `projection_weights`. Original family: Two-mode and bipartite.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-projection_weights-ucinet">details</a></td><td></td><td>published documentation</td></tr><tr><td><a href="../../tools/tnet.html">tnet</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-projection_weights-tnet">details</a></td><td></td><td>documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-projection_weights-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.
- <a id="why-projection_weights-tnet"></a>**[tnet](../../tools/tnet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. tnet 3.0.16 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package tnet: exported functions and help titles.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [opsahl2010node](../../references.html#opsahl2010node)
{% endraw %}
