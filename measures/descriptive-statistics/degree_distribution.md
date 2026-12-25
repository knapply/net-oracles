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

## Definition {#concept-definition}

Degree distribution and summary statistics. Entries grouped here: Degree distribution and its summary statistics.

*Definition not yet written.* Documented only (NetworKit degree distribution and summary statistics), never run; the sources give the name and the tool's function, not a formula, and no verified bibliography entry for the original definition is available.

## Degree distribution and its summary statistics {#degree_distribution}

**Not established: one source.** No tool returns this value: the tools give parts of it, and a script written here computes the rest (`degree_distribution`, `degree_distribution_in`, `degree_distribution_noloops`, `degree_distribution_out`).

Measure id: `degree_distribution`. Original family: Descriptive statistics.

**Definition.** Degree distribution and its summary statistics.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-degree_distribution-networkx">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-degree_distribution-igraph">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-degree_distribution-networkit">details</a></td><td><code>clusteringPerDegree; gini</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-degree_distribution-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-degree_distribution-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (R) 2.3.4 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-degree_distribution-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
