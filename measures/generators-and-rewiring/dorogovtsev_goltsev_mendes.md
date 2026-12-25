---
title: "Dorogovtsev-Goltsev-Mendes graph"
layout: default
parent: "Generators and rewiring"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Dorogovtsev-Goltsev-Mendes graph {#concept-top}

Family: [Generators and rewiring](index.html). Subfamily: Growth and attachment models. Concept id: `dorogovtsev_goltsev_mendes`. 2 measures.

## Definition {#concept-definition}

Dorogovtsev-Goltsev-Mendes graph. Entries grouped here: Dorogovtsev goltsev mendes graph; Dorogovtsev-Goltsev-Mendes graph.

*Definition not yet written.* Documented by name only; the sources record the tool function and no definition, and no primary paper was checked.

## Variants {#concept-variants}

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th></tr></thead><tbody><tr><td><a href="#cat_dorogovtsev_goltsev_mendes">Dorogovtsev goltsev mendes graph</a></td><td><code>cat_dorogovtsev_goltsev_mendes</code></td><td>2</td></tr><tr><td><a href="#dorogovtsev_goltsev_mendes_graph">Dorogovtsev-Goltsev-Mendes graph</a></td><td><code>dorogovtsev_goltsev_mendes_graph</code></td><td>1</td></tr></tbody></table></div>

## Dorogovtsev goltsev mendes graph {#cat_dorogovtsev_goltsev_mendes}

Measure id: `cat_dorogovtsev_goltsev_mendes`. Original family: Generators and rewiring.

**Definition.** Dorogovtsev goltsev mendes graph.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-cat_dorogovtsev_goltsev_mendes-networkx">details</a></td><td><code>dorogovtsev_goltsev_mendes_graph</code></td><td></td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_dorogovtsev_goltsev_mendes-rustworkx">details</a></td><td><code>dorogovtsev_goltsev_mendes_graph</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_dorogovtsev_goltsev_mendes-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.
- <a id="why-cat_dorogovtsev_goltsev_mendes-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. rustworkx 0.18.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: rustworkx public functions and generators.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [tool_rustworkx](../../references.html#tool_rustworkx)

## Dorogovtsev-Goltsev-Mendes graph {#dorogovtsev_goltsev_mendes_graph}

Measure id: `dorogovtsev_goltsev_mendes_graph`. Original family: Generators and rewiring.

**Definition.** Dorogovtsev-Goltsev-Mendes graph.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-dorogovtsev_goltsev_mendes_graph-networkit">details</a></td><td><code>DorogovtsevMendesGenerator; DynamicDorogovtsevMendesGenerator</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-dorogovtsev_goltsev_mendes_graph-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
