---
title: "Feedback arc and vertex sets"
layout: default
parent: "Graph theory and combinatorics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Feedback arc and vertex sets {#concept-top}

Family: [Graph theory and combinatorics](index.html). Subfamily: Cycles. Concept id: `feedback_sets`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>graph with node set \(V\) and edge set \(E\); every edge has a source and a target (the two ends of an undirected edge are interchangeable)</td></tr><tr><td>\(n=|V|\)</td><td>number of nodes</td></tr><tr><td>\(m=|E|\)</td><td>number of edges</td></tr><tr><td>\(F\subseteq E\ \text{or}\ V\)</td><td>feedback arc set or feedback vertex set</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* Defined from the textbook problem without a cited primary source; whether a tool finds the smallest set or an approximation is said at its entry.

<div class="formula-block"><p class="formula-name"><strong>Feedback arc set and feedback vertex set</strong> <span class="applies">applies to: directed</span></p><div class="formula">\[G-F\ \text{acyclic},\qquad \mathrm{fas}(G)=\min|F|\ (F\subseteq E),\quad \mathrm{fvs}(G)=\min|F|\ (F\subseteq V)\]</div><p class="formula-where">The fewest arcs (nodes) whose removal leaves a DAG; both are NP-hard. A loop must be removed (or its node). Equivalent to the least number of arcs to reverse to obtain a DAG.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#feedback_sets">Feedback arc and vertex sets</a></td><td><code>feedback_sets</code></td><td>1</td><td>The size of a smallest feedback arc set or vertex set, whether the set a tool returns leaves no cycle, and the bound of the approximation by Eades, Lin and Smyth.</td></tr><tr><td><a href="#cat_break_cycle">Break cycles</a></td><td><code>cat_break_cycle</code></td><td>1</td><td>Cycle breaking by removing arcs; documented only.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/pyigraph.html">igraph (Python)</a></th><th><a href="../../tools/sknetwork.html">scikit-network</a></th></tr></thead><tbody><tr><td title="The graph has no nodes (n = 0)."><strong>Empty graph</strong></td><td class="def">\(F=\emptyset\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">\(F=\emptyset\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">Every loop must be in \(F\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Many minimum sets exist; the size is unique.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Directed notion.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Empty graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## Feedback arc and vertex sets {#feedback_sets}

**One source on some networks:** `gt_fvs_size` on 5 of 41.

Measure id: `feedback_sets`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> The size of a smallest feedback arc set or vertex set, whether the set a tool returns leaves no cycle, and the bound of the approximation by Eades, Lin and Smyth.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-feedback_sets-igraph">details</a></td><td><code>feedback_arc_set; feedback_vertex_set</code></td><td>API listing</td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: feedback_arc_set(method='eades') removes more than its guarantee when a node has a self-loop (F350). <a href="#why-feedback_sets-pyigraph">details</a></td><td><code>feedback_arc_set; feedback_vertex_set</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 6 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (Python): <code>gt_fas_eades_bound</code>, <code>gt_fas_eades_valid</code>, <code>gt_fas_size</code>, <code>gt_fas_valid</code>, <code>gt_fvs_size</code>, <code>gt_fvs_valid</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-feedback_sets-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.
- <a id="why-feedback_sets-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> igraph (Python) gives a wrong result on some inputs. feedback\_arc\_set(method='eades') removes more than its guarantee when a node has a self-loop (F350). Each finding has a program that shows it, with what it prints and the versions it was run on. igraph (Python) 1.0.0 was run for the comparisons. No other comparison settles whether its value is right. Findings: [F350](../../findings.html#f350). **State by the comparisons alone** (not judged): igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f350">F350</a></td><td>igraph (Python)</td><td>defect</td><td>feedback_arc_set(method='eades') removes more than its guarantee when a node has a self-loop</td></tr></tbody></table></div>

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## Break cycles {#cat_break_cycle}

Measure id: `cat_break_cycle`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> Cycle breaking by removing arcs; documented only.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sknetwork.html">scikit-network</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_break_cycle-sknetwork">details</a></td><td><code>break_cycles</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_break_cycle-sknetwork"></a>**[scikit-network](../../tools/sknetwork.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. scikit-network 0.33.5 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: scikit-network public classes and functions.

**Tools cited:** [tool_sknetwork](../../references.html#tool_sknetwork)
{% endraw %}
