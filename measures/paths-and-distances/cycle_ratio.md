---
title: "Minimum and maximum cycle ratio"
layout: default
parent: "Paths and distances"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Minimum and maximum cycle ratio {#concept-top}

Family: [Paths and distances](index.html). Subfamily: Path enumeration and counting. Concept id: `cycle_ratio`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(c(e)\)</td><td>cost of arc \(e\)</td></tr><tr><td>\(t(e)\)</td><td>time of arc \(e\), above 0</td></tr><tr><td>\(Z\)</td><td>a directed cycle that repeats no node</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Minimum cycle ratio</strong> <span class="applies">applies to: directed, weighted</span></p><div class="formula">\[\rho^{*}=\min_{Z}\frac{\sum_{e\in Z}c(e)}{\sum_{e\in Z}t(e)}\]</div><p class="formula-where">The least cost per unit of time over all directed cycles. Defined when the network has a cycle.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Minimum cycle mean</strong> <span class="applies">applies to: directed, weighted</span></p><div class="formula">\[\mu^{*}=\min_{Z}\frac{1}{|Z|}\sum_{e\in Z}c(e)\]</div><p class="formula-where">The same with \(t(e)=1\): the least mean cost of an arc over all directed cycles (Karp 1978).</p></div>

<div class="formula-block"><p class="formula-name"><strong>As a threshold</strong> <span class="applies">applies to: directed, weighted</span></p><div class="formula">\[\rho^{*}=\max\{\lambda:\ \sum_{e\in Z}(c(e)-\lambda\,t(e))\ge0\ \text{for every cycle }Z\}\]</div><p class="formula-where">The largest \(\lambda\) that leaves no cycle of negative length. The maximum is minus the minimum with every cost negated.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cycle_ratio">Minimum/maximum cycle ratio and mean cycle</a></td><td><code>cycle_ratio</code></td><td>3</td><td>The mean and the ratio, each as a minimum and as a maximum, and a cycle that attains the value.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/networkx.html">NetworkX</a></th><th><a href="../../tools/jgrapht.html">JGraphT</a></th><th><a href="../../tools/boost.html">Boost Graph Library</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No cycle: the minimum over an empty set is not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="A directed graph in which some node cannot reach another along edge directions although the graph may be weakly connected (not strongly connected)."><strong>Directed graph, unreachable pairs</strong></td><td class="def">Cycles in different strongly connected parts are compared with each other; no path between them is needed.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is a cycle of one arc with ratio \(c(e)/t(e)\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Of parallel arcs each gives cycles of its own.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with a negative weight."><strong>Negative weights</strong></td><td class="def">Costs may be negative: the value is then negative or not, as the formula gives.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Edges with weight 0."><strong>Zero weights</strong></td><td class="def">A cycle whose costs are all 0 has ratio 0; that is a value, not the absence of a cycle.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">Several cycles may attain the value: the value is unique, the cycle is not.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Directed graph, unreachable pairs</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Negative weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Zero weights</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [karp1978characterization](../../references.html#karp1978characterization) Karp, R.M. (1978) A Characterization of the Minimum Cycle Mean in a Digraph. *Discrete Mathematics*, 23(3), 309–311.

## Minimum/maximum cycle ratio and mean cycle {#cycle_ratio}

**One source on some networks:** `cr_mean_weighted_min` on 2 of 6.

Measure id: `cycle_ratio`. Original family: Paths and distances.

<p><strong>Definition.</strong> The mean and the ratio, each as a minimum and as a maximum, and a cycle that attains the value.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cycle_ratio-jgrapht">details</a></td><td><code>HowardMinimumMeanCycle</code></td><td>API listing</td></tr><tr><td><a href="../../tools/boost.html">Boost Graph Library</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: maximum_ and minimum_cycle_mean (and _ratio) return the value for a graph without cycles on graphs that have one (F201); minimum_ and maximum_cycle_mean return the sum of |cost| for a graph without cycles once that sum passes about 1.3e8 (F450). <a href="#why-cycle_ratio-boost">details</a> Before comparing, our script takes a step (<code>cr_mean_max</code>, <code>cr_mean_min</code>, <code>cr_mean_weighted_max</code>, <code>cr_mean_weighted_min</code>, <code>cr_ratio_max</code>, <code>cr_ratio_min</code>): infinity and NaN written as no value. Boost Graph Library itself returns an infinite or undefined number for a network without a cycle.</td><td><code>howard_cycle_ratio; maximum_cycle_ratio; minimum_cycle_ratio</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 10 (entries of the manifest, by tool)</summary>
<ul>
<li>Boost Graph Library: <code>cr_mean_max</code>, <code>cr_mean_min</code>, <code>cr_mean_weighted_max</code>, <code>cr_mean_weighted_min</code>, <code>cr_ratio_max</code>, <code>cr_ratio_min</code></li>
<li>NetworkX: <code>cr_mean_max</code>, <code>cr_mean_min</code>, <code>cr_ratio_max</code>, <code>cr_ratio_min</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cycle_ratio-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. JGraphT 1.5.2 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*).
- <a id="why-cycle_ratio-boost"></a>**[Boost Graph Library](../../tools/boost.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> Boost Graph Library gives a wrong result on some inputs. maximum\_ and minimum\_cycle\_mean (and \_ratio) return the value for a graph without cycles on graphs that have one (F201); minimum\_ and maximum\_cycle\_mean return the sum of \|cost\| for a graph without cycles once that sum passes about 1.3e8 (F450). Each finding has a program that shows it, with what it prints and the versions it was run on. Boost Graph Library 1.92 was run for the comparisons. Of 64 comparisons with the reference value 64 agree and 0 differ. The networks compared do not meet the defect. Findings: [F201](../../findings.html#f201), [F450](../../findings.html#f450).

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f201">F201</a></td><td>Boost Graph Library</td><td>defect</td><td>maximum_ and minimum_cycle_mean (and _ratio) return the value for a graph without cycles on graphs that have one</td></tr><tr><td><a href="../../findings.html#f370">F370</a></td><td>Boost Graph Library</td><td>limitation</td><td>minimum_ and maximum_cycle_mean (and _ratio) work to a tolerance of 0.005 that does not scale with the costs</td></tr><tr><td><a href="../../findings.html#f450">F450</a></td><td>Boost Graph Library</td><td>defect</td><td>minimum_ and maximum_cycle_mean return the sum of |cost| for a graph without cycles once that sum passes about 1.3e8</td></tr></tbody></table></div>

**Tools cited:** [hagberg2008exploring](../../references.html#hagberg2008exploring), [michail2020jgrapht](../../references.html#michail2020jgrapht), [siek2002boost](../../references.html#siek2002boost)
{% endraw %}
