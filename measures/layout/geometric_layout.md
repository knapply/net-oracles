---
title: "Grid, random, circle and sphere layouts"
layout: default
parent: "Layout"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Grid, random, circle and sphere layouts {#concept-top}

**Not established: no one value answers it.** [Random layout](#layout_random): see the first lines there.

Family: [Layout](index.html). Subfamily: Layout algorithms. Concept id: `geometric_layout`. 4 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(x_v\)</td><td>the position of node \(v\)</td></tr><tr><td>\(a,b\)</td><td>the ends of the box in every coordinate</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Written for the random layout, the one that was run here. The grid, circle and sphere layouts are named in documentation only.

<div class="formula-block"><p class="formula-name"><strong>Random layout</strong> <span class="applies">applies to: any</span></p><div class="formula">\[x_v\sim\mathrm{Uniform}\bigl([a,b)^{2}\bigr)\quad\text{independently for every node}\]</div><p class="formula-where">The edges play no part. No position is right or wrong: what can be checked is that the positions lie in the box and are spread as the formula says.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#layout_random">Random layout</a></td><td><code>layout_random</code></td><td>4</td><td>Positions in a square; tools use the unit square or the square from -1 to 1.</td></tr></tbody></table></div>

## Circle, tree and two-mode (barycenter) layouts {#layout_simple}

Measure id: `layout_simple`. Original family: Layout.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_simple-networkx">details</a></td><td></td><td>documentation</td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_simple-igraph">details</a></td><td><code>layout_as_bipartite; layout_as_star; layout_as_tree; layout_in_circle</code></td><td>documentation</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_simple-pyigraph">details</a></td><td><code>layout_reingold_tilford; layout_reingold_tilford_circular</code></td><td>API listing</td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_simple-rustworkx">details</a></td><td><code>bipartite_layout; circular_layout; digraph_bipartite_layout; digraph_circular_layout; digraph_shell_layout; digraph_spiral_layout; graph_bipartite_layout; graph_circular_layout; graph_shell_layout; graph_spiral_layout; shell_layout; spiral_layout</code></td><td>API listing</td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_simple-boost">details</a></td><td><code>circle_layout</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-layout_simple-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).
- <a id="why-layout_simple-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-layout_simple-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.
- <a id="why-layout_simple-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. rustworkx 0.18.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: rustworkx public functions and generators.
- <a id="why-layout_simple-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. Boost Graph Library 1.92 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: Boost Graph Library 1.90 documentation: table of contents (algorithms and random-graph tools) plus algorithm headers it omits.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [siek2002boost](../../references.html#siek2002boost), [tool_rustworkx](../../references.html#tool_rustworkx)

## Grid layout {#layout_grid}

Measure id: `layout_grid`. Original family: Layout.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_grid-igraph">details</a></td><td><code>layout_on_grid</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-layout_grid-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## Random layout {#layout_random}

**Not established: no one value answers it.** No single value answers this: every right answer has the same properties, and only these are checked (`layout_random_distribution`, `layout_random_properties`).

Measure id: `layout_random`. Original family: Layout.

<p><strong>Definition.</strong> Positions in a square; tools use the unit square or the square from -1 to 1.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it agrees only where the reference value is the same number on every network. <a href="#why-layout_random-networkx">details</a> Before comparing, our script takes a step (<code>layout_random_distribution</code>, <code>layout_random_properties</code>): mapped from the unit square to the box from -1 to 1. NetworkX itself returns positions in the unit square from 0 to 1.</td><td></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_random-igraph">details</a></td><td><code>layout_randomly</code></td><td>API listing</td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it agrees only where the reference value is the same number on every network. <a href="#why-layout_random-rustworkx">details</a> Before comparing, our script takes a step (<code>layout_random_distribution</code>, <code>layout_random_properties</code>): mapped from the unit square to the box from -1 to 1. rustworkx itself returns positions in the unit square from 0 to 1.</td><td><code>digraph_random_layout; graph_random_layout; random_layout</code></td><td></td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: it agrees only where the reference value is the same number on every network. <a href="#why-layout_random-boost">details</a></td><td><code>random_graph_layout</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>Boost Graph Library: <code>layout_random_distribution</code>, <code>layout_random_properties</code></li>
<li>NetworkX: <code>layout_random_distribution</code>, <code>layout_random_properties</code></li>
<li>rustworkx: <code>layout_random_distribution</code>, <code>layout_random_properties</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-layout_random-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It agrees on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the reference value is the same number on every network, so agreeing with it says nothing.
- <a id="why-layout_random-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-layout_random-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> rustworkx 0.18.1 was run, but no comparison settles whether its value is right. It agrees on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the reference value is the same number on every network, so agreeing with it says nothing.
- <a id="why-layout_random-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> Boost Graph Library 1.92 was run, but no comparison settles whether its value is right. It agrees on complete5\_dir, complete6, cut\_node\_multi, cycle7\_dir, davis\_twomode, empty and 35 more, but the reference value is the same number on every network, so agreeing with it says nothing.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [siek2002boost](../../references.html#siek2002boost), [tool_rustworkx](../../references.html#tool_rustworkx)

## Sphere layout {#layout_sphere}

Measure id: `layout_sphere`. Original family: Layout.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-layout_sphere-igraph">details</a></td><td><code>layout_on_sphere</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-layout_sphere-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)
{% endraw %}
