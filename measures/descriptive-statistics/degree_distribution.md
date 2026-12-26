---
title: "Degree distribution and summary statistics"
layout: default
parent: "Descriptive statistics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Degree distribution and summary statistics {#concept-top}

**Not established: one source.** [Degree distribution and its summary statistics](#degree_distribution): see the first lines there.

Family: [Descriptive statistics](index.html). Subfamily: Density and degree distribution. Concept id: `degree_distribution`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(n\)</td><td>number of nodes</td></tr><tr><td>\(d_v\)</td><td>degree, in-degree or out-degree of node \(v\); an undirected loop adds 2</td></tr><tr><td>\(d_{(1)}\le\dots\le d_{(n)}\)</td><td>the degrees in rising order</td></tr><tr><td>\(\bar d\)</td><td>the mean degree</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Histogram</strong> <span class="applies">applies to: any</span></p><div class="formula">\[N_k=|\{v:d_v=k\}|,\qquad p_k=N_k/n\]</div><p class="formula-where">The number and the share of the nodes of degree \(k\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Mean and variance</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\bar d=\frac1n\sum_v d_v,\qquad s^2=\frac1n\sum_v(d_v-\bar d)^2\]</div><p class="formula-where">The variance of the population, divided by \(n\); a sample variance divides by \(n-1\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Gini coefficient</strong> <span class="applies">applies to: any</span></p><div class="formula">\[G=\frac{2\sum_{r=1}^{n}r\,d_{(r)}}{n\sum_v d_v}-\frac{n+1}{n}\]</div><p class="formula-where">0 when every degree is the same. Not defined when every degree is 0.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#degree_distribution">Degree distribution and its summary statistics</a></td><td><code>degree_distribution</code></td><td>3</td><td>The histogram, the mean, the population variance, the least and the largest degree, and the Gini coefficient; for all, in- or out-degrees, with loops or without.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/networkit.html">NetworKit</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">No nodes: the shares and the mean are 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(N_0=n\), mean and variance 0; the Gini coefficient is 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">An undirected loop adds 2 to the degree of its node, a directed one adds 1 to its in-degree and 1 to its out-degree.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Every parallel edge counts.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">In- and out-degrees have the same mean \(m/n\) and, in general, different variances.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## Degree distribution and its summary statistics {#degree_distribution}

**Not established: one source.** A value of it is still to be written by the next run of the tools (`degree_distribution`, `degree_distribution_in`, `degree_distribution_noloops`, `degree_distribution_out`).

Measure id: `degree_distribution`. Original family: Descriptive statistics.

<p><strong>Definition.</strong> The histogram, the mean, the population variance, the least and the largest degree, and the Gini coefficient; for all, in- or out-degrees, with loops or without.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-degree_distribution-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-degree_distribution-igraph">details</a> Before comparing, our script takes a step (<code>degree_distribution</code>, <code>degree_distribution_in</code>, <code>degree_distribution_noloops</code>, <code>degree_distribution_out</code>): the shares multiplied by n to give counts. igraph (R) itself returns the share of the nodes with each degree, not their number.</td><td></td><td></td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-degree_distribution-networkit">details</a></td><td><code>clusteringPerDegree; gini</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 12 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (R): <code>degree_distribution</code>, <code>degree_distribution_in</code>, <code>degree_distribution_noloops</code>, <code>degree_distribution_out</code></li>
<li>NetworKit: <code>degree_distribution</code>, <code>degree_distribution_in</code>, <code>degree_distribution_noloops</code>, <code>degree_distribution_out</code></li>
<li>NetworkX: <code>degree_distribution</code>, <code>degree_distribution_in</code>, <code>degree_distribution_noloops</code>, <code>degree_distribution_out</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-degree_distribution-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-degree_distribution-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (R) 2.3.4 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-degree_distribution-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworKit 11.3 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
