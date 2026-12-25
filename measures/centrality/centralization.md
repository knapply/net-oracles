---
title: "Centralization"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Centralization {#concept-top}

Family: [Centrality](index.html). Subfamily: Centralization and tables. Concept id: `centralization`. 6 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(C(v)\)</td><td>centrality score of node \(v\) under the chosen measure (degree, closeness, betweenness or eigenvector centrality)</td></tr><tr><td>\(C^*\)</td><td>largest score, \(\max_v C(v)\)</td></tr><tr><td>\(T_{\max}\)</td><td>largest possible value of \(\sum_v (C^*-C(v))\) over graphs with \(n\) nodes (attained by a star for the measures below)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Freeman centralization of degree, betweenness, closeness or eigenvector centrality.

<div class="formula-block"><p class="formula-name"><strong>Freeman centralization (1978)</strong> <span class="applies">applies to: any, normalized</span></p><div class="formula">\[C_X=\frac{\sum_{v}\bigl(C^*-C(v)\bigr)}{T_{\max}}\]</div><p class="formula-where">Variation of the node scores around the largest, as a share of the largest variation possible; 0 for a graph in which all scores are equal, 1 for a star.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Theoretical maximum, degree (undirected)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[T_{\max}^{\deg}=(n-1)(n-2)\]</div><p class="formula-where">Star with raw degrees: centre \(n-1\), leaves 1.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Theoretical maximum, betweenness (undirected, raw scores)</strong> <span class="applies">applies to: undirected, raw</span></p><div class="formula">\[T_{\max}^{B}=\frac{(n-1)^2(n-2)}{2}\]</div><p class="formula-where">Star: centre \((n-1)(n-2)/2\), leaves 0.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Theoretical maximum, closeness (undirected, normalized scores)</strong> <span class="applies">applies to: undirected, normalized</span></p><div class="formula">\[T_{\max}^{C}=\frac{(n-1)(n-2)}{2n-3}\]</div><p class="formula-where">Star with normalized closeness: centre 1, leaves \((n-1)/(2n-3)\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Theoretical maximum, eigenvector</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[T_{\max}^{E}=n-2\]</div><p class="formula-where">The value recorded for the convention that scales scores to maximum 1; it is 0 for \(n=2\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_centralization">Centralization</a></td><td><code>cat_centralization</code></td><td>1</td><td>The documented table procedure (centralization of the listed measures in the tool's documentation).</td></tr><tr><td><a href="#centralization-betweenness">Centralization / betweenness</a></td><td><code>centralization:betweenness</code></td><td>3</td><td>Centralization of betweenness: the formula with the betweenness maximum above.</td></tr><tr><td><a href="#centralization-closeness">Centralization / closeness</a></td><td><code>centralization:closeness</code></td><td>3</td><td>Centralization of (normalized) closeness with the closeness maximum above.</td></tr><tr><td><a href="#centralization-degree">Centralization / degree</a></td><td><code>centralization:degree</code></td><td>3</td><td>Centralization of degree (in, out or total) with the degree maximum above.</td></tr><tr><td><a href="#centralization_eigenvector">Centralization eigenvector</a></td><td><code>centralization_eigenvector</code></td><td>2</td><td>Centralization of eigenvector centrality with the eigenvector maximum above; the leading eigenvector must be unique.</td></tr><tr><td><a href="#centralization_tmax">Theoretical maximum of centralization</a></td><td><code>centralization_tmax</code></td><td>1</td><td>The theoretical maximum \(T_{\max}\) alone, for a given measure and \(n\).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">\(T_{\max}=0\) for \(n\le 2\) (degree: \((n-1)(n-2)\)), so the quotient is 0/0.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly two nodes."><strong>Two nodes</strong></td><td class="def">\(T_{\max}=0\) and every score is equal: 0/0. The eigenvector maximum \(n-2\) is 0.</td><td><a class="st st-w st-conv" href="#why-centralization_eigenvector-igraph" title="on two nodes the theoretical maximum (n - 2) is 0, so igraph divides by zero (inf) where the reference reports undefined.">differs</a></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (pair).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has fewer nodes than a normalizing constant or a term of the formula needs (for example n &lt; 3 when dividing by (n-1)(n-2)), so a division by zero or an empty sum arises."><strong>Too few nodes for the formula</strong></td><td class="def">The maximum is 0 for \(n\le 2\): 0/0.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (pair, single_node).">agrees</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (pair, single_node).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">All scores equal (degree, betweenness), numerator 0: centralization 0 for \(n\ge 3\). Closeness and eigenvector scores are undefined without edges.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (empty).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Inherits the multi-edge reading of the measure scored; \(T_{\max}\) is stated for simple graphs.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir).">agrees</span></td><td><a class="st st-w st-conv" href="#why-centralization-betweenness-sna" title="sna collapses parallel edges, which changes shortest-path counts.">differs</a></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Inherits the measure's treatment of unreachable pairs; for eigenvector scores the leading eigenvector is not unique when components share the largest eigenvalue.</td><td><a class="st st-w st-conv" href="#why-centralization_eigenvector-igraph" title="On a disconnected graph the leading eigenvalue need not be simple, so the eigenvector (and its centralization) depends on the eigensolver&#x27;s start;">differs</a></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse). It differs as the manifest declares on others (multi_loops_und: centralization_betweenness).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">In- and out-degree centralization use the directed maximum \((n-1)^2\) for a star; undirected uses \((n-1)(n-2)\).</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">Centralization 1 by construction.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (star8).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">Centralization 0: all scores equal.</td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir).">agrees</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir).">agrees</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li><strong>igraph (R)</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>sna</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Two nodes</summary><ul><li><strong>igraph (R)</strong>: differs. on two nodes the theoretical maximum (n - 2) is 0, so igraph divides by zero (inf) where the reference reports undefined. <em>(conventions.json centralization_eigenvector / centralization_eigenvector)</em></li><li><strong>sna</strong>: agrees. No difference from the reference value on the compared inputs of this kind (pair). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Too few nodes for the formula</summary><ul><li><strong>igraph (R)</strong>: agrees. No difference from the reference value on the compared inputs of this kind (pair, single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>sna</strong>: agrees. No difference from the reference value on the compared inputs of this kind (pair, single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>igraph (R)</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>sna</strong>: agrees. No difference from the reference value on the compared inputs of this kind (empty). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>igraph (R)</strong>: agrees. No difference from the reference value on the compared inputs of this kind (multi_loops_und, multi_loops_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>sna</strong>: differs. sna collapses parallel edges, which changes shortest-path counts. <em>(conventions.json centralization:betweenness / centralization_betweenness)</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>igraph (R)</strong>: differs. On a disconnected graph the leading eigenvalue need not be simple, so the eigenvector (and its centralization) depends on the eigensolver's start; <em>(conventions.json centralization_eigenvector / centralization_eigenvector)</em></li><li><strong>sna</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse). It differs as the manifest declares on others (multi_loops_und: centralization_betweenness). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>igraph (R)</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>sna</strong>: agrees. No difference from the reference value on the compared inputs of this kind (karate, gnp_dir_dense). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Star</summary><ul><li><strong>igraph (R)</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>sna</strong>: agrees. No difference from the reference value on the compared inputs of this kind (star8). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Complete graph</summary><ul><li><strong>igraph (R)</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li><li><strong>sna</strong>: agrees. No difference from the reference value on the compared inputs of this kind (complete6, complete5_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details></div>

## References {#concept-references}

- [freeman1978centrality](../../references.html#freeman1978centrality) Freeman, L.C. (1978) Centrality in Social Networks: Conceptual Clarification. *Social Networks*, 1(3), 215–239. doi:10.1016/0378-8733(78)90021-7
- [wasserman1994social](../../references.html#wasserman1994social) Wasserman, S.; Faust, K. (1994) Social Network Analysis: Methods and Applications. doi:10.1017/CBO9780511815478
- [borgatti2006identifying](../../references.html#borgatti2006identifying) Borgatti, S.P. (2006) Identifying Sets of Key Players in a Social Network. *Computational and Mathematical Organization Theory*, 12(1), 21–34. doi:10.1007/s10588-006-7084-x
- [csardi2006igraph](../../references.html#csardi2006igraph) Csardi, G.; Nepusz, T. (2006) The igraph Software Package for Complex Network Research. *InterJournal, Complex Systems*, 1695.

## Centralization {#cat_centralization}

Measure id: `cat_centralization`. Original family: Centrality.

<p><strong>Definition.</strong> The documented table procedure (centralization of the listed measures in the tool's documentation).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-cat_centralization-ucinet">details</a></td><td><code>centralization</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_centralization-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet)

## Centralization / betweenness {#centralization-betweenness}

Measure id: `centralization:betweenness`. Original family: Descriptive statistics.

**Definition.** Freeman centralization of degree, betweenness, closeness or eigenvector centrality.

<p><strong>What is computed.</strong> Centralization of betweenness: the formula with the betweenness maximum above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>centr_betw</code></td><td></td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (parallel edges): sna works on an adjacency matrix, so parallel edges count as one tie; the reference value counts each edge. <a href="#why-centralization-betweenness-sna">details</a></td><td><code>centralization</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-centralization-betweenness-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-centralization-betweenness-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> sna works on an adjacency matrix, so parallel edges count as one tie; the reference value counts each edge. Under the adjacency-matrix reading (parallel edges collapse into one tie, self-loops dropped) the reference value equals the tool's on the networks where that was checked (multi\_loops\_dir and multi\_loops\_und). sna 2.8 was run. Of 37 comparisons with the reference value 35 agree and 2 differ, on multi\_loops\_dir and multi\_loops\_und.
- <a id="why-centralization-betweenness-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>centralization_betweenness</code></td><td>igraph (R)</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-10</td><td><code>igraph::centr_betw(g, directed = TRUE, normalized = TRUE)$centralization</code></td><td></td></tr><tr><td><code>centralization_betweenness</code></td><td>sna</td><td>any</td><td>differs</td><td>multi_edges</td><td>multi_edges</td><td>abs 1e-12, rel 1e-10</td><td><code>sna::centralization(m, sna::betweenness, mode = gmode)</code></td><td>sna collapses parallel edges, which changes shortest-path counts.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/topography.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/topography.yaml); [harness/golden/igraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/igraph/); [harness/golden/sna/](https://github.com/knapply/net-oracles/tree/main/harness/golden/sna/)

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying), [csardi2006igraph](../../references.html#csardi2006igraph), [freeman1978centrality](../../references.html#freeman1978centrality), [wasserman1994social](../../references.html#wasserman1994social)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [csardi2006igraph](../../references.html#csardi2006igraph)

## Centralization / closeness {#centralization-closeness}

Measure id: `centralization:closeness`. Original family: Descriptive statistics.

**Definition.** Freeman centralization of degree, betweenness, closeness or eigenvector centrality.

<p><strong>What is computed.</strong> Centralization of (normalized) closeness with the closeness maximum above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>centr_clo</code></td><td></td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it is documented to differ, and no other source can confirm its value. <a href="#why-centralization-closeness-sna">details</a> Before comparing, our script takes a step (<code>centralization_closeness_ucinet</code>, <code>centralization_closeness_ucinet_zero</code>): Freeman's sum divided by its undirected maximum (n-1)(n-2)/(2n-3). sna itself returns the sum alone, or divided by the maximum for the direction it is asked for.</td><td></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-centralization-closeness-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-centralization-closeness-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> sna 2.8 was run, but no comparison settles whether its value is right. It is documented to differ on empty, gnp\_dir\_sparse, gnp\_und\_sparse, multi\_loops\_dir, multi\_loops\_und, two\_triangles\_isolate and 1 more, and no other source can confirm its value there. Of 60 comparisons with the reference value 60 agree and 0 differ.
- <a id="why-centralization-closeness-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>centralization_closeness</code></td><td>igraph (R)</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-10</td><td><code>igraph::centr_clo(g, mode = 'out', normalized = TRUE)$centralization</code></td><td></td></tr><tr><td><code>centralization_closeness_sna</code></td><td>sna</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-10</td><td><code>sna::centralization(m, sna::closeness, mode = gmode)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/topography.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/topography.yaml); [harness/golden/igraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/igraph/); [harness/golden/sna/](https://github.com/knapply/net-oracles/tree/main/harness/golden/sna/)

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying), [csardi2006igraph](../../references.html#csardi2006igraph), [freeman1978centrality](../../references.html#freeman1978centrality), [wasserman1994social](../../references.html#wasserman1994social)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [csardi2006igraph](../../references.html#csardi2006igraph)

## Centralization / degree {#centralization-degree}

Measure id: `centralization:degree`. Original family: Descriptive statistics.

**Definition.** Freeman centralization of degree, betweenness, closeness or eigenvector centrality.

<p><strong>What is computed.</strong> Centralization of degree (in, out or total) with the degree maximum above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>centr_degree</code></td><td></td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-centralization-degree-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-centralization-degree-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>centralization_degree</code></td><td>igraph (R)</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>igraph::centr_degree(g, mode = 'all', loops = TRUE, normalized = TRUE)$centralization</code></td><td></td></tr><tr><td><code>centralization_degree_in</code></td><td>igraph (R)</td><td>directed</td><td>agrees</td><td></td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>igraph::centr_degree(g, mode = 'in', loops = TRUE, normalized = TRUE)$centralization</code></td><td></td></tr><tr><td><code>centralization_degree_sna</code></td><td>sna</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>sna::centralization(m, sna::degree, mode = gmode, cmode = 'freeman' | 'indegree')</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/topography.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/topography.yaml); [harness/golden/igraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/igraph/); [harness/golden/sna/](https://github.com/knapply/net-oracles/tree/main/harness/golden/sna/)

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying), [csardi2006igraph](../../references.html#csardi2006igraph), [freeman1978centrality](../../references.html#freeman1978centrality), [wasserman1994social](../../references.html#wasserman1994social)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna), [csardi2006igraph](../../references.html#csardi2006igraph)

## Centralization eigenvector {#centralization_eigenvector}

Measure id: `centralization_eigenvector`. Original family: Descriptive statistics.

**Definition.** Freeman centralization of degree, betweenness, closeness or eigenvector centrality.

<p><strong>What is computed.</strong> Centralization of eigenvector centrality with the eigenvector maximum above; the leading eigenvector must be unique.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (several valid answers): The eigenvector is not unique on a network whose largest eigenvalue belongs to more than one component, so the centralization built on it depends on where the solver starts. <a href="#why-centralization_eigenvector-igraph">details</a></td><td><code>centr_eigen</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-centralization_eigenvector-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-centralization_eigenvector-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> The eigenvector is not unique on a network whose largest eigenvalue belongs to more than one component, so the centralization built on it depends on where the solver starts. On two nodes the theoretical maximum is 0 and igraph divides by it. igraph (R) 2.3.4 was run. Of 37 comparisons with the reference value 36 agree and 1 differs, on two\_triangles\_isolate.
- <a id="why-centralization_eigenvector-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>centralization_eigenvector</code></td><td>igraph (R)</td><td>any</td><td>differs</td><td>disconnected, two_nodes</td><td>defaults, normalization</td><td>abs 1e-14, rel 1e-12</td><td><code>igraph::centr_eigen(g, directed = FALSE, scale = TRUE)$centralization</code></td><td>On a disconnected graph the leading eigenvalue need not be simple, so the eigenvector (and its centralization) depends on the eigensolver's start; on two nodes the theoretical maximum (n - 2) is 0, so igraph divides by zero (inf) where the reference reports undefined.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/roles.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/roles.yaml); [harness/golden/igraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/igraph/)

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying), [csardi2006igraph](../../references.html#csardi2006igraph), [freeman1978centrality](../../references.html#freeman1978centrality), [wasserman1994social](../../references.html#wasserman1994social)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [csardi2006igraph](../../references.html#csardi2006igraph)

## Theoretical maximum of centralization {#centralization_tmax}

Measure id: `centralization_tmax`. Original family: Centrality.

<p><strong>Definition.</strong> The theoretical maximum \(T_{\max}\) alone, for a given measure and \(n\).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-centralization_tmax-igraph">details</a></td><td><code>centr_betw_tmax; centr_clo_tmax; centr_degree_tmax; centr_eigen_tmax</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-centralization_tmax-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)
{% endraw %}
