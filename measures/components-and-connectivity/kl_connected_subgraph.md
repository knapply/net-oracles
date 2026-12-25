---
title: "KL-connected subgraph"
layout: default
parent: "Components and connectivity"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# KL-connected subgraph {#concept-top}

Family: [Components and connectivity](index.html). Subfamily: Robustness and percolation. Concept id: `kl_connected_subgraph`. 1 measure.

## Definition {#concept-definition}

KL-connected subgraph. Entries grouped here: Kl.

*Definition not yet written.* Documented only (NetworkX kl-connected subgraph), never run; the sources give the name and the tool's function, not a formula, and no verified bibliography entry for the original definition is available.

## Kl {#st_kl}

**One source on some networks:** `st_kl` on 26 of 37.

Measure id: `st_kl`. Original family: Graph theory and combinatorics.

**Definition.** Kl.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>Wrong on some inputs: kl_connected_subgraph ignores the path length bound k it documents (F097). <a href="#why-st_kl-networkx">details</a></td><td><code>kl_connected_subgraph</code></td><td></td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-st_kl-networkx"></a>**[NetworkX](../../tools/networkx.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> NetworkX gives a wrong result on some inputs. kl\_connected\_subgraph ignores the path length bound k it documents (F097). Each finding has a program that shows it, with what it prints and the versions it was run on. NetworkX 3.7 was run for the comparisons. Of 31 comparisons with the reference value 9 agree and 22 differ. Findings: [F097](../../findings.html#f097). **State by the comparisons alone** (checked, differs by convention): kl\_connected\_subgraph documents paths of length at most k but counts paths of any length, found in the whole network (F097), so it keeps edges whose ends have no short second path. Under that rule the reference value is NetworkX's. NetworkX 3.7 was run. Of 31 comparisons with the reference value 9 agree and 22 differ, on davis\_twomode, florentine, gnp\_dir\_sparse, gnp\_und\_sparse, karate, kite and 16 more.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>st_kl</code></td><td>NetworkX</td><td>any</td><td>differs</td><td></td><td>direction</td><td>abs 0, rel 0</td><td><code>per edge: 1 if kept by nx.kl_connected_subgraph(G_sorted, 2, l), l = 2, 3</code></td><td>F097: kl_connected_subgraph documents paths of length at most k but counts paths of any length, found one after another in the whole input graph rather than in the subgraph being built, so it keeps edges whose ends have no common neighbour (a 4-cycle is kept whole). Re-running that reading (has the edge's ends another path in the graph, and a third after removing a shortest one) reproduces NetworkX on all 27 fixtures, and on the five real networks listed (activsg200, borders_africa, borders_europe, go_slim, osm_village: equal on every edge, measured); the fixtures listed are those where it differs from the definition.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/structure_nx.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/structure_nx.yaml); [harness/golden/networkx/](https://github.com/knapply/net-oracles/tree/main/harness/golden/networkx/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>st_kl</code></td><td>NetworkX</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/structure_nx_networkx_oracle.py">structure_nx_networkx_oracle.py</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/networkx/karate/st_kl.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f097">F097</a></td><td>NetworkX</td><td>defect</td><td>kl_connected_subgraph ignores the path length bound k it documents</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring)
{% endraw %}
