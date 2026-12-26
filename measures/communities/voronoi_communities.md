---
title: "Voronoi communities"
layout: default
parent: "Communities"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Voronoi communities {#concept-top}

Family: [Communities](index.html). Subfamily: Other detection algorithms. Concept id: `voronoi_communities`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\), \(n=|V|\); every edge has a source and a target (the ends of an undirected edge are interchangeable)</td></tr><tr><td>\(g_1..g_k\)</td><td>generator nodes</td></tr><tr><td>\(d(v,g)\)</td><td>distance to a generator (in a possibly transformed length)</td></tr><tr><td>\(r\)</td><td>radius parameter of the length transformation</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* cat\_community\_voronoi (python-igraph) was never run, and its choice of generators is not recorded in the sources. The checked entry's radius selection is described under its variant.

<div class="formula-block"><p class="formula-name"><strong>Voronoi cells (Deritei et al. 2014)</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\mathrm{cell}(g)=\{v: d(v,g)&lt;d(v,g')\ \forall g'\ne g\}\]</div><p class="formula-where">Each node belongs to the nearest generator; nodes equidistant to several generators are ties that need a rule (split among cells or assigned to one). Generators are chosen by local relative density (a strongly dependent heuristic); the radius or length parameter is chosen to maximize modularity.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_community_voronoi">Community voronoi</a></td><td><code>cat_community_voronoi</code></td><td>1</td><td>Documented for python-igraph as Voronoi communities; not recorded in detail.</td></tr><tr><td><a href="#voronoi">Voronoi</a></td><td><code>voronoi</code></td><td>1</td><td>Voronoi communities: generators chosen by local relative density, cells by nearest generator, radius chosen to maximize modularity (the reference tries every distinct distance; a tool may use a local optimizer).</td></tr><tr><td><a href="#cat_cells_voronoi">Voronoi cells</a></td><td><code>cat_cells_voronoi</code></td><td>2</td><td>Voronoi cells of given nodes: the nearest of them for every node, and its distance. No radius is chosen and no modularity enters.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th></tr></thead><tbody><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">One cell.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">Nodes unreachable from any generator belong to no cell.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Equidistant nodes are assigned by a tie rule.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">Distances along arcs may leave nodes unassigned.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Irrelevant to distances.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><a class="st st-w st-nov" href="#why-voronoi-igraph" title="igraph chooses the radius with Brent&#x27;s method, a local search, while the reference tries every distinct distance; where they differ the reference value&#x27;s modularity is the higher. igraph&#x27;s result also depends on the random number generator (the seed is fixed at 1). Listed for inspection, not expected to match igraph requires a simple network, and on cycle7_dir its radius search stops with &quot;optimizer did not converge&quot;">no value</a></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Irrelevant with unit lengths.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><a class="st st-w st-nov" href="#why-voronoi-igraph" title="igraph chooses the radius with Brent&#x27;s method, a local search, while the reference tries every distinct distance; where they differ the reference value&#x27;s modularity is the higher. igraph&#x27;s result also depends on the random number generator (the seed is fixed at 1). Listed for inspection, not expected to match igraph requires a simple network, and on cycle7_dir its radius search stops with &quot;optimizer did not converge&quot;">no value</a></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="How edge weights enter: as lengths (costs) in path measures, as strengths (capacities, tie intensities) in degree, flow and spectral measures, or ignored."><strong>Edge weights</strong></td><td class="def">Lengths replace edge counts.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li><strong>igraph (R)</strong>: no value. igraph chooses the radius with Brent's method, a local search, while the reference tries every distinct distance; where they differ the reference value's modularity is the higher. igraph's result also depends on the random number generator (the seed is fixed at 1). Listed for inspection, not expected to match igraph requires a simple network, and on cycle7_dir its radius search stops with "optimizer did not converge" <em>(conventions.json voronoi / voronoi_modularity)</em></li></ul></details><details><summary>Parallel edges</summary><ul><li><strong>igraph (R)</strong>: no value. igraph chooses the radius with Brent's method, a local search, while the reference tries every distinct distance; where they differ the reference value's modularity is the higher. igraph's result also depends on the random number generator (the seed is fixed at 1). Listed for inspection, not expected to match igraph requires a simple network, and on cycle7_dir its radius search stops with "optimizer did not converge" <em>(conventions.json voronoi / voronoi_modularity)</em></li></ul></details><details><summary>Edge weights</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [deritei2014community](../../references.html#deritei2014community) Deritei, D.; Lázár, Z.I.; Papp, I.; Járai-Szabó, F.; Sumi, R.; Varga, L. et al. (2014) Community Detection by Graph Voronoi Diagrams. *New Journal of Physics*, 16(6), 063007. doi:10.1088/1367-2630/16/6/063007

## Community voronoi {#cat_community_voronoi}

Measure id: `cat_community_voronoi`. Original family: Communities.

<p><strong>Definition.</strong> Documented for python-igraph as Voronoi communities; not recorded in detail.</p>

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_community_voronoi-pyigraph">details</a></td><td><code>community_voronoi</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_community_voronoi-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## Voronoi {#voronoi}

**One source on some networks:** `voronoi_all_radius1` on 10 of 14, `voronoi_membership` on 1 of 7, `voronoi_membership_all` on 2 of 3, `voronoi_modularity` on 1 of 7, `voronoi_radius1` on 8 of 28, `voronoi_weighted` on 2 of 3.

Measure id: `voronoi`. Original family: Communities.

<p><strong>Definition.</strong> Voronoi communities: generators chosen by local relative density, cells by nearest generator, radius chosen to maximize modularity (the reference tries every distinct distance; a tool may use a local optimizer).</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (the search for the radius and random choices): igraph looks for the best radius with a local search, the reference value tries every distance, and where they differ the reference value has the higher modularity. igraph also places a node at equal distance from two centres at random. <a href="#why-voronoi-igraph">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (several valid answers, random choices and direction): igraph places a node at equal distance from two centres at random, the reference value by a fixed rule, so the groups are not unique. igraph also looks for the best radius with a local search, where the reference value tries every... <a href="#why-voronoi-pyigraph">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (R): <code>voronoi_modularity</code></li>
<li>igraph (Python): <code>voronoi_all_radius1</code>, <code>voronoi_membership</code>, <code>voronoi_membership_all</code>, <code>voronoi_radius1</code>, <code>voronoi_weighted</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-voronoi-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> igraph looks for the best radius with a local search, the reference value tries every distance, and where they differ the reference value has the higher modularity. igraph also places a node at equal distance from two centres at random. igraph (R) 2.3.4 was run. Of 30 comparisons with the reference value 11 agree and 19 differ, on davis\_twomode, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense, gnp\_und\_sparse, kite and 13 more.
- <a id="why-voronoi-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> igraph places a node at equal distance from two centres at random, the reference value by a fixed rule, so the groups are not unique. igraph also looks for the best radius with a local search, where the reference value tries every distance, and on directed networks its edge lengths come from the clustering coefficient of the arc and not of the undirected edge. igraph (Python) 1.0.0 was run. Of 76 comparisons with the reference value 39 agree and 37 differ, on complete5\_dir, cycle7\_dir, davis\_twomode, gnp\_dir\_dense, gnp\_dir\_sparse, gnp\_und\_dense and 18 more.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>voronoi_modularity</code></td><td>igraph (R)</td><td>any</td><td>no-value-on-some-inputs</td><td>(no value) loops, (no value) multi_edges</td><td>direction, multi_edges, self_loops, ties</td><td>abs 1e-14, rel 1e-12</td><td><code>set.seed(1); modularity of cluster_voronoi(g, weights = NULL, lengths = NULL, mode = 'out') (igraph 2.3: its internal community_voronoi_impl(g, mode = 'out', radius = -1))</code></td><td>Not unique on the fixtures listed, as for voronoi_membership (igraph's result depends on its random number generator there, and its radius search, Brent's method, is a local one; on cycle7_dir and senate_month it stops with "Optimizer did not converge while maximizing modularity", measured with igraph 2.3). Neither way of breaking the ties gives the higher modularity throughout. Against the rule this entry's definition used before the ties were declared (the smallest index, every radius tried), igraph 2.3 with seed 1 is lower on 13 of the fixtures listed (les_miserables 0.479594 against 0.504968, kite 0.146605 against 0.166667) and higher on six: davis_twomode and southern_women 0.230653 against 0.229011, twomode_random 0.202170 against 0.192308, uniform_weights 0.267601 against 0.256430, glottolog_chibchan 0.242271 against 0.193222 and real_weights_dir 0.194180 against 0.171482; a random draw at a tie reaches partitions the fixed rule never forms, so a search over every radius under one rule is not an upper bound for another rule. The two were equal on florentine, karate, pair, path10, star8 and twomode_weighted, which are listed because a tie is met there too. igraph also requires a simple network.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/communities.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/communities.yaml); [harness/golden/igraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/igraph/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>voronoi_modularity</code></td><td>igraph (R)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_communities.R">r_communities.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/igraph/complete5_dir/voronoi_modularity.csv">complete5_dir</a></td></tr></tbody></table></div>

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## Voronoi cells {#cat_cells_voronoi}

**Not established for every form.** `gt_voronoi_cells`: no tool returns this value: the tools give parts of it, and a script written here computes the rest.

**One source on some networks:** `gt_voronoi_distance` on 1 of 40.

Measure id: `cat_cells_voronoi`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Voronoi cells of given nodes: the nearest of them for every node, and its distance. No radius is chosen and no modularity enters.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-cat_cells_voronoi-networkx">details</a></td><td><code>voronoi_cells</code></td><td>API listing</td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_cells_voronoi-igraph">details</a></td><td><code>voronoi_cells</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>gt_voronoi_cells</code>, <code>gt_voronoi_distance</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_cells_voronoi-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.
- <a id="why-cat_cells_voronoi-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
