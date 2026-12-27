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

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G_t\)</td><td>the network of generation \(t\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The formula describes the network up to the numbering of its nodes, which is no part of the definition here.

<div class="formula-block"><p class="formula-name"><strong>Growth</strong> <span class="applies">applies to: undirected</span></p><div class="formula">\[G_0=K_2,\qquad G_{t+1}=G_t\ \text{and, for every edge }uv\text{ of }G_t,\text{ a new node joined to }u\text{ and }v\]</div><p class="formula-where">Generation \(t\) has \(3^t\) edges and \(3(3^{t-1}+1)/2\) nodes for \(t\ge1\) (Dorogovtsev, Goltsev and Mendes 2002, whose count of generations starts at the single edge with \(t=-1\), one lower than here).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_dorogovtsev_goltsev_mendes">Dorogovtsev goltsev mendes graph</a></td><td><code>cat_dorogovtsev_goltsev_mendes</code></td><td>2</td><td>The network of a given generation.</td></tr><tr><td><a href="#dorogovtsev_goltsev_mendes_graph">Dorogovtsev-Goltsev-Mendes graph</a></td><td><code>dorogovtsev_goltsev_mendes_graph</code></td><td>1</td><td>The same network under another function.</td></tr></tbody></table></div>

## References {#concept-references}

- [dorogovtsev2002pseudofractal](../../references.html#dorogovtsev2002pseudofractal) Dorogovtsev, S.N.; Goltsev, A.V.; Mendes, J.F.F. (2002) Pseudofractal Scale-Free Web. *Physical Review E*, 65(6), 066122.

## Dorogovtsev goltsev mendes graph {#cat_dorogovtsev_goltsev_mendes}

Measure id: `cat_dorogovtsev_goltsev_mendes`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> The network of a given generation.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-cat_dorogovtsev_goltsev_mendes-networkx">details</a></td><td><code>dorogovtsev_goltsev_mendes_graph</code></td><td></td></tr><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_dorogovtsev_goltsev_mendes-rustworkx">details</a></td><td><code>dorogovtsev_goltsev_mendes_graph</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworkX: <code>gen_dgm</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_dorogovtsev_goltsev_mendes-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworkX 3.7 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.
- <a id="why-cat_dorogovtsev_goltsev_mendes-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. rustworkx 0.18.1 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: rustworkx public functions and generators.

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [tool_rustworkx](../../references.html#tool_rustworkx)

## Dorogovtsev-Goltsev-Mendes graph {#dorogovtsev_goltsev_mendes_graph}

Measure id: `dorogovtsev_goltsev_mendes_graph`. Original family: Generators and rewiring.

<p><strong>Definition.</strong> The same network under another function.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-dorogovtsev_goltsev_mendes_graph-networkit">details</a></td><td><code>DorogovtsevMendesGenerator; DynamicDorogovtsevMendesGenerator</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-dorogovtsev_goltsev_mendes_graph-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
