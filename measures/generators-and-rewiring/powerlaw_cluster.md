---
title: "Power-law cluster graph"
layout: default
parent: "Generators and rewiring"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Power-law cluster graph {#concept-top}

Family: [Generators and rewiring](index.html). Subfamily: Growth and attachment models. Concept id: `powerlaw_cluster`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(m\)</td><td>edges per new node</td></tr><tr><td>\(p\)</td><td>probability of a triad-formation step</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The model is written from the paper; the tool function was recorded by name only.

<div class="formula-block"><p class="formula-name"><strong>Power-law cluster model (Holme and Kim 2002)</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[\text{first edge by preferential attachment; each further edge: with probability }p\text{ to a random neighbour of the last target, otherwise preferential attachment}\]</div><p class="formula-where">Adding triad formation to linear attachment raises clustering while keeping the power-law degree tail. A generator returns a random sample, so a result is reproducible only for a fixed seed and random generator; tools use different generators.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_cluster_powerlaw">Powerlaw cluster graph</a></td><td><code>cat_cluster_powerlaw</code></td><td>1</td><td>The Holme-Kim model above.</td></tr></tbody></table></div>

## References {#concept-references}

- [holme2002growing](../../references.html#holme2002growing) Holme, P.; Kim, B.J. (2002) Growing Scale-Free Networks with Tunable Clustering. *Physical Review E*, 65(2), 026107. doi:10.1103/PhysRevE.65.026107

## Powerlaw cluster graph {#cat_cluster_powerlaw}

Measure id: `cat_cluster_powerlaw`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> The Holme-Kim model above.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_cluster_powerlaw-networkx">details</a></td><td><code>powerlaw_cluster_graph</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_cluster_powerlaw-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
