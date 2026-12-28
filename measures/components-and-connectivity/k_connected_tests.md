---
title: "K-connectivity tests"
layout: default
parent: "Components and connectivity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# K-connectivity tests {#concept-top}

Family: [Components and connectivity](index.html). Subfamily: Connected components. Concept id: `k_connected_tests`. 2 measures.

## Definition {#concept-definition}



*Definition not yet written.* Documented only (NetworkX tests of local k-edge connectivity and kl-connectivity), never run; the sources give the name and the tool's function, not a formula, and no verified bibliography entry for the original definition is available.

## Variants {#concept-variants}

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th></tr></thead><tbody><tr><td><a href="#cat_connected_is_kl">Is kl connected</a></td><td><code>cat_connected_is_kl</code></td><td>1</td></tr><tr><td><a href="#cat_connected_edge_is_k_locally-connectivity">Is locally k edge connected (connectivity)</a></td><td><code>cat_connected_edge_is_k_locally@connectivity</code></td><td>1</td></tr></tbody></table></div>

## Is kl connected {#cat_connected_is_kl}

Measure id: `cat_connected_is_kl`. Original family: Components and connectivity.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_connected_is_kl-networkx">details</a></td><td><code>is_kl_connected</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_connected_is_kl-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)

## Is locally k edge connected (connectivity) {#cat_connected_edge_is_k_locally-connectivity}

Measure id: `cat_connected_edge_is_k_locally@connectivity`. Original family: Components and connectivity.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_connected_edge_is_k_locally-connectivity-networkx">details</a></td><td><code>is_locally_k_edge_connected</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_connected_edge_is_k_locally-connectivity-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworkX 3.7 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: networkx public API (algorithms, generators, linalg, readwrite).

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
