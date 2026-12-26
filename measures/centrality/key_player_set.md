---
title: "Key player set (KPP)"
layout: default
parent: "Centrality"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Key player set (KPP) {#concept-top}

**Not established: one source.** [Best key player set by distance-weighted fragmentation](#kpp_optimum-distance_fragmentation), [Best key player set by distance-weighted reach](#kpp_optimum-distance_reach), [Best key player set by fragmentation](#kpp_optimum-fragmentation), [Best key player set by reach within m steps](#kpp_optimum-m_reach): see the first lines there.

Family: [Centrality](index.html). Subfamily: Key players. Concept id: `key_player_set`. 5 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(k\)</td><td>size of the set</td></tr><tr><td>\(f(S)\)</td><td>one of the criteria of the single-set concept (fragmentation, distance-weighted fragmentation, m-reach, distance-weighted reach)</td></tr></tbody></table></div>

## Definition {#concept-definition}

The set of k key players that best satisfies a key player criterion (Borgatti's greedy swap search or exact enumeration), with its score.

<div class="formula-block"><p class="formula-name"><strong>Optimal key player set (Borgatti 2006)</strong> <span class="applies">applies to: group</span></p><div class="formula">\[S^*=\arg\min_{|S|=k}F(S)\ \ \text{or}\ \ \arg\max_{|S|=k}R(S)\]</div><p class="formula-where">The set of \(k\) nodes that best satisfies the criterion: minimum remaining connectedness for the fragmentation criteria (KPP-1), maximum reach for the reach criteria (KPP-2). Exact enumeration or a greedy swap search; the search is random-start, so different runs can return different local optima.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#kpp_optimum-distance_fragmentation">Best key player set by distance-weighted fragmentation</a></td><td><code>kpp_optimum:distance_fragmentation</code></td><td>2</td><td>Distance-weighted fragmentation criterion.</td></tr><tr><td><a href="#kpp_optimum-distance_reach">Best key player set by distance-weighted reach</a></td><td><code>kpp_optimum:distance_reach</code></td><td>2</td><td>Distance-weighted reach criterion.</td></tr><tr><td><a href="#kpp_optimum-fragmentation">Best key player set by fragmentation</a></td><td><code>kpp_optimum:fragmentation</code></td><td>2</td><td>Fragmentation criterion.</td></tr><tr><td><a href="#kpp_optimum-m_reach">Best key player set by reach within m steps</a></td><td><code>kpp_optimum:m_reach</code></td><td>2</td><td>m-reach criterion.</td></tr><tr><td><a href="#cat_kpset">Kpset</a></td><td><code>cat_kpset</code></td><td>1</td><td>The search procedure of one tool with a choice of criteria (degree, closeness, betweenness, eigenvector, m-reach, fragmentation, diffusion).</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th><th><a href="../../tools/keyplayer.html">keyplayer</a></th></tr></thead><tbody><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">\(k\) larger than \(n\): no set to score; \(k=n\): the whole network.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several sets can share the optimum; the greedy search returns one of them.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">Fewer nodes than the set size: no set.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Pairs without a path are disconnected in fragmentation; reach is within the group's components.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [borgatti2006identifying](../../references.html#borgatti2006identifying) Borgatti, S.P. (2006) Identifying Sets of Key Players in a Social Network. *Computational and Mathematical Organization Theory*, 12(1), 21–34. doi:10.1007/s10588-006-7084-x
- [an2016keyplayer](../../references.html#an2016keyplayer) An, W.; Liu, Y.H. (2016) keyplayer: An R Package for Locating Key Players in Social Networks. *The R Journal*, 8(1), 257–268. doi:10.32614/RJ-2016-018

## Best key player set by distance-weighted fragmentation {#kpp_optimum-distance_fragmentation}

**Not established: one source.** No tool returns this value: the tools give parts of it, and a script written here computes the rest (`kpp_distance_fragmentation_optimum_k2`).

Measure id: `kpp_optimum:distance_fragmentation`. Original family: Centrality.

**Definition.** The set of k key players that best satisfies a key player criterion (Borgatti's greedy swap search or exact enumeration), with its score.

<p><strong>What is computed.</strong> Distance-weighted fragmentation criterion.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-kpp_optimum-distance_fragmentation-pyigraph">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/keyplayer.html">keyplayer</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-kpp_optimum-distance_fragmentation-keyplayer">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>keyplayer: <code>kpp_distance_fragmentation_optimum_k2</code></li>
<li>igraph (Python): <code>kpp_distance_fragmentation_optimum_k2</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-kpp_optimum-distance_fragmentation-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. No other tool, and no independent evaluation of the definition, has a value on gnp\_dir\_sparse, real\_small\_activsg200, real\_small\_bea\_use71, real\_small\_borders\_africa, real\_small\_borders\_europe, real\_small\_glottolog\_chibchan and 6 more. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 19 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-kpp_optimum-distance_fragmentation-keyplayer"></a>**[keyplayer](../../tools/keyplayer.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> keyplayer 1.0.4 was run, but no comparison settles whether its value is right. Its value equals the reference on complete6, davis\_twomode, florentine, gnp\_und\_dense, gnp\_und\_sparse, karate and 12 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>kpp_distance_fragmentation_optimum_k2</code></td><td>keyplayer</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) directed, (no value) edgeless</td><td>direction</td><td>abs 1e-14, rel 1e-12</td><td><code>maximum over every pair S of keyplayer::fragment(adjacency, S, binary = TRUE)</code></td><td>single_node has fewer nodes than the set size, so there is no set to score; keyplayer's fragmentation is not directional, so it is compared on undirected networks only.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/resilience.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/resilience.yaml); [harness/golden/keyplayer/](https://github.com/knapply/net-oracles/tree/main/harness/golden/keyplayer/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>kpp_distance_fragmentation_optimum_k2</code></td><td>keyplayer</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_resilience.R">r_resilience.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/keyplayer/karate/kpp_distance_fragmentation_optimum_k2.csv">karate</a></td></tr></tbody></table></div>

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying)

**Tools cited:** [an2016keyplayer](../../references.html#an2016keyplayer), [csardi2006igraph](../../references.html#csardi2006igraph)

## Best key player set by distance-weighted reach {#kpp_optimum-distance_reach}

**Not established: one source.** No tool returns this value: the tools give parts of it, and a script written here computes the rest (`kpp_distance_reach_optimum_k2`).

Measure id: `kpp_optimum:distance_reach`. Original family: Centrality.

**Definition.** The set of k key players that best satisfies a key player criterion (Borgatti's greedy swap search or exact enumeration), with its score.

<p><strong>What is computed.</strong> Distance-weighted reach criterion.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-kpp_optimum-distance_reach-pyigraph">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/keyplayer.html">keyplayer</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-kpp_optimum-distance_reach-keyplayer">details</a> Before comparing, our script takes a step (<code>kpp_distance_reach_optimum_k2</code>): the group's own nodes added and the sum divided by n. keyplayer itself returns the mean of 1/d over the nodes outside the group, without the group itself.</td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>keyplayer: <code>kpp_distance_reach_optimum_k2</code></li>
<li>igraph (Python): <code>kpp_distance_reach_optimum_k2</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-kpp_optimum-distance_reach-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-kpp_optimum-distance_reach-keyplayer"></a>**[keyplayer](../../tools/keyplayer.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> keyplayer 1.0.4 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, florentine, gnp\_dir\_dense and 23 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>kpp_distance_reach_optimum_k2</code></td><td>keyplayer</td><td>any</td><td>no-value-on-some-inputs, after a step: the group's own nodes added and the sum divided by n</td><td></td><td></td><td>abs 1e-14, rel 1e-12</td><td><code>maximum over every pair S of (|S| + (n - |S|) kpcent(adjacency, S, 'mreach.closeness', M = Inf, method = 'min', binary = TRUE, cmode = 'outdegree')) / n</code></td><td>no set of two nodes leaves anything to reach (single node), and keyplayer::kpcent fails on a two-node network.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/resilience.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/resilience.yaml); [harness/golden/keyplayer/](https://github.com/knapply/net-oracles/tree/main/harness/golden/keyplayer/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>kpp_distance_reach_optimum_k2</code></td><td>keyplayer</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_resilience.R">r_resilience.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/keyplayer/karate/kpp_distance_reach_optimum_k2.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f091">F091</a></td><td>keyplayer</td><td>limitation</td><td>Distance-weighted reach has no value on a network without edges</td></tr></tbody></table></div>

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying)

**Tools cited:** [an2016keyplayer](../../references.html#an2016keyplayer), [csardi2006igraph](../../references.html#csardi2006igraph)

## Best key player set by fragmentation {#kpp_optimum-fragmentation}

**Not established: one source.** No tool returns this value: the tools give parts of it, and a script written here computes the rest (`kpp_fragmentation_optimum_k2`).

Measure id: `kpp_optimum:fragmentation`. Original family: Centrality.

**Definition.** The set of k key players that best satisfies a key player criterion (Borgatti's greedy swap search or exact enumeration), with its score.

<p><strong>What is computed.</strong> Fragmentation criterion.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-kpp_optimum-fragmentation-sna">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-kpp_optimum-fragmentation-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>sna: <code>kpp_fragmentation_optimum_k2</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-kpp_optimum-fragmentation-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> sna 2.8 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 15 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-kpp_optimum-fragmentation-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying)

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna)

## Best key player set by reach within m steps {#kpp_optimum-m_reach}

**Not established: one source.** No tool returns this value: the tools give parts of it, and a script written here computes the rest (`kpp_m_reach_optimum_k3`).

Measure id: `kpp_optimum:m_reach`. Original family: Centrality.

**Definition.** The set of k key players that best satisfies a key player criterion (Borgatti's greedy swap search or exact enumeration), with its score.

<p><strong>What is computed.</strong> m-reach criterion.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-kpp_optimum-m_reach-pyigraph">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/keyplayer.html">keyplayer</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-kpp_optimum-m_reach-keyplayer">details</a></td><td><code>kpcent</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>keyplayer: <code>kpp_m_reach_optimum_k3</code></li>
<li>igraph (Python): <code>kpp_m_reach_optimum_k3</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-kpp_optimum-m_reach-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. No other tool, and no independent evaluation of the definition, has a value on real\_small\_activsg200 and real\_small\_senate\_month. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 29 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-kpp_optimum-m_reach-keyplayer"></a>**[keyplayer](../../tools/keyplayer.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> keyplayer 1.0.4 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 20 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>kpp_m_reach_optimum_k3</code></td><td>keyplayer</td><td>any</td><td>no-value-on-some-inputs</td><td></td><td></td><td>abs 0, rel 0</td><td><code>maximum over every set S of three nodes of keyplayer::kpcent(adjacency, S, 'mreach.degree', M = 1, method = 'min', binary = TRUE, cmode = 'outdegree')</code></td><td>fewer nodes than the set size, so there is no set to score.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/resilience.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/resilience.yaml); [harness/golden/keyplayer/](https://github.com/knapply/net-oracles/tree/main/harness/golden/keyplayer/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>kpp_m_reach_optimum_k3</code></td><td>keyplayer</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_resilience.R">r_resilience.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/keyplayer/karate/kpp_m_reach_optimum_k3.csv">karate</a></td></tr></tbody></table></div>

**References:** [borgatti2006identifying](../../references.html#borgatti2006identifying)

**Tools cited:** [an2016keyplayer](../../references.html#an2016keyplayer), [csardi2006igraph](../../references.html#csardi2006igraph)

## Kpset {#cat_kpset}

Measure id: `cat_kpset`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The search procedure of one tool with a choice of criteria (degree, closeness, betweenness, eigenvector, m-reach, fragmentation, diffusion).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/keyplayer.html">keyplayer</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_kpset-keyplayer">details</a></td><td><code>kpset</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_kpset-keyplayer"></a>**[keyplayer](../../tools/keyplayer.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. keyplayer 1.0.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package keyplayer: exported functions and help titles.

**Tools cited:** [an2016keyplayer](../../references.html#an2016keyplayer)
{% endraw %}
