---
title: "Key player single-node scores (KPP)"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Key player single-node scores (KPP) {#concept-top}

**Not established: one source.** [Kpp\_single / fragmentation](#kpp_single-fragmentation): see the first lines there.

Family: [Centrality](index.html). Subfamily: Key players. Concept id: `key_player_single`. 4 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(S\)</td><td>set of nodes whose criterion value is computed</td></tr><tr><td>\(d_{ij}\)</td><td>distance between \(i\) and \(j\)</td></tr><tr><td>\(s_k\)</td><td>size of the \(k\)-th connected component of \(G-S\)</td></tr><tr><td>\(d_{Sj}\)</td><td>\(\min_{i\in S}d_{ij}\), taken as 1 for \(j\in S\)</td></tr><tr><td>\(m\)</td><td>distance limit</td></tr></tbody></table></div>

## Definition {#concept-definition}

Key player criterion (fragmentation, distance-weighted fragmentation, m-reach or distance-weighted reach) of a given set of nodes.

<div class="formula-block"><p class="formula-name"><strong>Fragmentation (Borgatti 2006)</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[F(S)=1-\frac{\sum_k s_k(s_k-1)}{n(n-1)}\]</div><p class="formula-where">Share of ordered pairs of nodes that are disconnected after \(S\) is removed.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Distance-weighted fragmentation</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[D_F(S)=1-\frac{2\sum_{i&lt;j}d_{ij}^{-1}}{n(n-1)}\quad\text{(distances in }G-S\text{)}\]</div><p class="formula-where">Disconnected pairs count 0 and nearby pairs count more.</p></div>

<div class="formula-block"><p class="formula-name"><strong>m-reach</strong> <span class="applies">applies to: any</span></p><div class="formula">\[R_m(S)=\frac{|\{j:\ d_{Sj}\le m\}|}{n}\]</div><p class="formula-where">Share of the nodes within \(m\) steps of \(S\) (members included).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Distance-weighted reach</strong> <span class="applies">applies to: any</span></p><div class="formula">\[D_R(S)=\frac{\sum_j d_{Sj}^{-1}}{n}\]</div><p class="formula-where">Average inverse distance from the group to all nodes.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#kpp_single-distance_fragmentation">Kpp_single / distance_fragmentation</a></td><td><code>kpp_single:distance_fragmentation</code></td><td>2</td><td>Distance-weighted fragmentation of a given set.</td></tr><tr><td><a href="#kpp_single-distance_reach">Kpp_single / distance_reach</a></td><td><code>kpp_single:distance_reach</code></td><td>2</td><td>Distance-weighted reach of a given set.</td></tr><tr><td><a href="#kpp_single-fragmentation">Kpp_single / fragmentation</a></td><td><code>kpp_single:fragmentation</code></td><td>2</td><td>Fragmentation of a given set (documented in the tool; not run).</td></tr><tr><td><a href="#kpp_single-m_reach">Kpp_single / m_reach</a></td><td><code>kpp_single:m_reach</code></td><td>1</td><td>m-reach of a given set.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/keyplayer.html">keyplayer</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">Not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Fragmentation: \(n(n-1)=0\) makes the quotient 0/0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (single_node).">agrees</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Fragmentation 1 (all pairs disconnected); reach values reduce to the group itself.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><a class="st st-w st-nov" href="#why-kpp_single-distance_fragmentation-keyplayer" title="keyplayer&#x27;s fragmentation is not directional, so it is compared on undirected networks only. Its formula divides by the largest inverse distance in the residual network (1 on a binary network with any tie left, which makes it Borgatti&#x27;s DF), so it is undefined when removing a node leaves no ties (the centre of star8) or no pairs (one node).">no value</a></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Pairs without a path count as disconnected in fragmentation and have \(d^{-1}=0\) in the weighted forms.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und).">agrees</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">The paper treats undirected networks; fragmentation is not directional in the tool.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><a class="st st-w st-nov" href="#why-kpp_single-distance_fragmentation-keyplayer" title="keyplayer&#x27;s fragmentation is not directional, so it is compared on undirected networks only.">no value</a></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Distances as lengths for the weighted criteria.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="st st-w st-ok" title="No difference from the reference value on the compared inputs of this kind (weighted_und, weighted_dir, real_weights_und, real_weights_dir).">agrees</span></td></tr><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">\(S\) equal to all nodes leaves no network to fragment.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li><strong>keyplayer</strong>: agrees. No difference from the reference value on the compared inputs of this kind (single_node). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Edgeless graph</summary><ul><li><strong>keyplayer</strong>: no value. keyplayer's fragmentation is not directional, so it is compared on undirected networks only. Its formula divides by the largest inverse distance in the residual network (1 on a binary network with any tie left, which makes it Borgatti's DF), so it is undefined when removing a node leaves no ties (the centre of star8) or no pairs (one node). <em>(conventions.json kpp_single:distance_fragmentation / kpp_distance_fragmentation_single)</em></li></ul></details><details><summary>Disconnected graph</summary><ul><li><strong>keyplayer</strong>: agrees. No difference from the reference value on the compared inputs of this kind (two_triangles_isolate, gnp_und_sparse, multi_loops_und). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Undirected versus directed input</summary><ul><li><strong>keyplayer</strong>: no value. keyplayer's fragmentation is not directional, so it is compared on undirected networks only. <em>(conventions.json kpp_single:distance_fragmentation / kpp_distance_fragmentation_single)</em></li></ul></details><details><summary>Edge weights</summary><ul><li><strong>keyplayer</strong>: agrees. No difference from the reference value on the compared inputs of this kind (weighted_und, weighted_dir, real_weights_und, real_weights_dir). <em>(harness/golden and harness/manifest (the outputs compared))</em></li></ul></details><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

[borgatti2006identifying](../../references.html#borgatti2006identifying), [brandes2008variants](../../references.html#brandes2008variants), [dinic1970algorithm](../../references.html#dinic1970algorithm), [everett1999centrality](../../references.html#everett1999centrality), [everton2012disrupting](../../references.html#everton2012disrupting), [ford1956maximal](../../references.html#ford1956maximal), [freeman1991centrality](../../references.html#freeman1991centrality), [koschutzki2005centrality](../../references.html#koschutzki2005centrality)

## Kpp\_single / distance\_fragmentation {#kpp_single-distance_fragmentation}

**One source on some networks:** `kpp_distance_fragmentation_single` on 18 of 37, `kpp_distance_fragmentation_single_weighted` on 3 of 9.

Measure id: `kpp_single:distance_fragmentation`. Original family: Centrality.

**Definition.** Key player criterion (fragmentation, distance-weighted fragmentation, m-reach or distance-weighted reach) of a given set of nodes.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/keyplayer.html">keyplayer</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>Different convention (normalization and undefined values): keyplayer multiplies every reciprocal distance by the smallest tie value of the network, which keeps its weighted scores between 0 and 1 (F012). <a href="#why-kpp_single-distance_fragmentation-keyplayer">details</a></td><td><code>fragment</code></td><td></td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-kpp_single-distance_fragmentation-keyplayer"></a>**[keyplayer](../../tools/keyplayer.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> keyplayer multiplies every reciprocal distance by the smallest tie value of the network, which keeps its weighted scores between 0 and 1 (F012). Divided by that value they equal the reference value. The measure is undefined in keyplayer when the network left after a node is removed has no ties, and it is compared on undirected networks only. keyplayer 1.0.4 was run. Of 25 comparisons with the reference value 22 agree and 3 differ, on real\_small\_activsg200, real\_weights\_und and uniform\_weights. Findings: [F012](../../findings.html#f012).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>kpp_distance_fragmentation_single</code></td><td>keyplayer</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) directed, (no value) edgeless</td><td>defaults, direction, normalization, ties</td><td>abs 1e-14, rel 1e-12</td><td><code>keyplayer::fragment(adjacency, v, binary = TRUE) for each node v: 1 - sum_{j,k != v} 1/d_jk / (d (n - 1)(n - 2)), d the largest 1/d_jk (An and Liu 2016, eq. 7)</code></td><td>keyplayer's fragmentation is not directional, so it is compared on undirected networks only. Its formula divides by the largest inverse distance in the residual network (1 on a binary network with any tie left, which makes it Borgatti's DF), so it is undefined when removing a node leaves no ties (the centre of star8) or no pairs (one node).</td></tr><tr><td><code>kpp_distance_fragmentation_single_weighted</code></td><td>keyplayer</td><td>any</td><td>differs</td><td>(no value) directed, (no value) edgeless</td><td>defaults, direction, weights</td><td>abs 1e-14, rel 1e-12</td><td><code>1 - (1 - keyplayer::fragment(weighted adjacency, v, binary = FALSE)) / w for each node v (edge values read as distances), w the smallest edge value: keyplayer multiplies every 1/d by w (finding F012)</code></td><td>keyplayer multiplies every reciprocal shortest-path distance by the smallest tie value of the network, which keeps its weighted scores in [0, 1]; dividing by that value gives the reference value (595 of 595 random networks, and every fixture to 2e-15).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/resilience.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/resilience.yaml); [harness/golden/keyplayer/](https://github.com/knapply/net-oracles/tree/main/harness/golden/keyplayer/)

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying), [brandes2008variants](../../references.html#brandes2008variants), [dinic1970algorithm](../../references.html#dinic1970algorithm), [everett1999centrality](../../references.html#everett1999centrality), [everton2012disrupting](../../references.html#everton2012disrupting), [ford1956maximal](../../references.html#ford1956maximal), [freeman1991centrality](../../references.html#freeman1991centrality), [koschutzki2005centrality](../../references.html#koschutzki2005centrality)

**Tools cited:** [an2016keyplayer](../../references.html#an2016keyplayer), [csardi2006igraph](../../references.html#csardi2006igraph)

## Kpp\_single / distance\_reach {#kpp_single-distance_reach}

**One source on some networks:** `kpp_distance_reach_single` on 2 of 37, `kpp_distance_reach_single_in` on 1 of 16, `kpp_distance_reach_single_weighted` on 1 of 10.

Measure id: `kpp_single:distance_reach`. Original family: Centrality.

**Definition.** Key player criterion (fragmentation, distance-weighted fragmentation, m-reach or distance-weighted reach) of a given set of nodes.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/keyplayer.html">keyplayer</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>Different convention (normalization and undefined values): keyplayer multiplies every reciprocal distance by the smallest tie value of the network, which keeps its weighted scores between 0 and 1 (F012). <a href="#why-kpp_single-distance_reach-keyplayer">details</a></td><td></td><td></td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-kpp_single-distance_reach-keyplayer"></a>**[keyplayer](../../tools/keyplayer.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> keyplayer multiplies every reciprocal distance by the smallest tie value of the network, which keeps its weighted scores between 0 and 1 (F012). Divided by that value they equal the reference value. For a network without edges keyplayer returns -1, where Borgatti's measure is defined. keyplayer 1.0.4 was run. Of 60 comparisons with the reference value 55 agree and 5 differ, on real\_small\_activsg200, real\_small\_bea\_use71, real\_weights\_dir, real\_weights\_und and uniform\_weights. Findings: [F012](../../findings.html#f012).

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>kpp_distance_reach_single</code></td><td>keyplayer</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) edgeless</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>(1 + (n - 1) * keyplayer::mreach.closeness(adjacency, v, M = Inf, binary = TRUE, cmode = 'outdegree')) / n; keyplayer divides the sum of 1/d by n - 1, Borgatti's DR by n</code></td><td>keyplayer returns -1 for a network without edges (and for one node), where Borgatti's measures are defined.</td></tr><tr><td><code>kpp_distance_reach_single_in</code></td><td>keyplayer</td><td>directed</td><td>no-value-on-some-inputs</td><td>(no value) edgeless</td><td>defaults</td><td>abs 1e-14, rel 1e-12</td><td><code>as kpp_distance_reach_single with cmode = 'indegree'</code></td><td>keyplayer returns -1 for a network without edges (and for one node), where Borgatti's measures are defined.</td></tr><tr><td><code>kpp_distance_reach_single_weighted</code></td><td>keyplayer</td><td>any</td><td>differs</td><td>(no value) edgeless</td><td>defaults, weights</td><td>abs 1e-14, rel 1e-12</td><td><code>as kpp_distance_reach_single on the weighted adjacency matrix with binary = FALSE (edge values read as distances), the score divided by the smallest edge value, by which keyplayer multiplies every 1/d (finding F012)</code></td><td>keyplayer multiplies every reciprocal shortest-path distance by the smallest tie value of the network, which keeps its weighted scores in [0, 1]; dividing by that value gives the reference value (595 of 595 random networks, and every fixture to 2e-15).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/resilience.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/resilience.yaml); [harness/golden/keyplayer/](https://github.com/knapply/net-oracles/tree/main/harness/golden/keyplayer/)

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f012">F012</a></td><td>keyplayer</td><td>convention</td><td>Weighted scores are taken on distances divided by the smallest tie value</td></tr></tbody></table></div>

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying), [brandes2008variants](../../references.html#brandes2008variants), [dinic1970algorithm](../../references.html#dinic1970algorithm), [everett1999centrality](../../references.html#everett1999centrality), [everton2012disrupting](../../references.html#everton2012disrupting), [ford1956maximal](../../references.html#ford1956maximal), [freeman1991centrality](../../references.html#freeman1991centrality), [koschutzki2005centrality](../../references.html#koschutzki2005centrality)

**Tools cited:** [an2016keyplayer](../../references.html#an2016keyplayer), [csardi2006igraph](../../references.html#csardi2006igraph)

## Kpp\_single / fragmentation {#kpp_single-fragmentation}

**Not established: one source.** No tool returns this value: the tools give parts of it, and a script written here computes the rest (`kpp_fragmentation_single`, `kpp_fragmentation_single_all`).

Measure id: `kpp_single:fragmentation`. Original family: Centrality.

**Definition.** Key player criterion (fragmentation, distance-weighted fragmentation, m-reach or distance-weighted reach) of a given set of nodes.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-kpp_single-fragmentation-sna">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-kpp_single-fragmentation-ucinet">details</a></td><td><code>Key player / group centrality; exhaustivekp</code></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-kpp_single-fragmentation-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> sna 2.8 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-kpp_single-fragmentation-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying), [brandes2008variants](../../references.html#brandes2008variants), [dinic1970algorithm](../../references.html#dinic1970algorithm), [everett1999centrality](../../references.html#everett1999centrality), [everton2012disrupting](../../references.html#everton2012disrupting), [ford1956maximal](../../references.html#ford1956maximal), [freeman1991centrality](../../references.html#freeman1991centrality), [koschutzki2005centrality](../../references.html#koschutzki2005centrality)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna)

## Kpp\_single / m\_reach {#kpp_single-m_reach}

Measure id: `kpp_single:m_reach`. Original family: Centrality.

**Definition.** Key player criterion (fragmentation, distance-weighted fragmentation, m-reach or distance-weighted reach) of a given set of nodes.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/keyplayer.html">keyplayer</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td></td><td></td></tr></tbody></table></div>

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>kpp_m_reach_single</code></td><td>keyplayer</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 0, rel 0</td><td><code>keyplayer::mreach.degree(adjacency, v, M = 2, binary = TRUE, cmode = 'outdegree')</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/resilience.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/resilience.yaml); [harness/golden/keyplayer/](https://github.com/knapply/net-oracles/tree/main/harness/golden/keyplayer/)

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying), [brandes2008variants](../../references.html#brandes2008variants), [dinic1970algorithm](../../references.html#dinic1970algorithm), [everett1999centrality](../../references.html#everett1999centrality), [everton2012disrupting](../../references.html#everton2012disrupting), [ford1956maximal](../../references.html#ford1956maximal), [freeman1991centrality](../../references.html#freeman1991centrality), [koschutzki2005centrality](../../references.html#koschutzki2005centrality)

**Tools cited:** [an2016keyplayer](../../references.html#an2016keyplayer)
{% endraw %}
