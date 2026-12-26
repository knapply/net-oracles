---
title: "Open triad term"
layout: default
parent: "Statistical fitting"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Open triad term {#concept-top}

Family: [Statistical fitting](index.html). Subfamily: ERGM terms. Concept id: `ergm_open_triad`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(d_v\)</td><td>degree of node \(v\)</td></tr><tr><td>\(T\)</td><td>number of triangles</td></tr></tbody></table></div>

## Definition {#concept-definition}



<div class="formula-block"><p class="formula-name"><strong>Open triads</strong> <span class="applies">applies to: undirected, simple</span></p><div class="formula">\[\sum_v\binom{d_v}{2}-3T\]</div><p class="formula-where">The number of sets of three nodes joined by exactly two ties: paths of two ties, less the three that each triangle holds.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Change statistic of a tie</strong> <span class="applies">applies to: undirected, pair</span></p><div class="formula">\[\Delta_{ij}=s(y^{+ij})-s(y^{-ij})\]</div><p class="formula-where">The statistic \(s\) with the tie \(ij\) less the statistic without it, everything else unchanged.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_opentriad">Opentriad</a></td><td><code>cat_opentriad</code></td><td>1</td><td>The statistic of a network and its change statistics.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/ergm.html">ergm (statnet)</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">0.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Every pair of distinct nodes is joined by an edge. All nodes are structurally equivalent."><strong>Complete graph</strong></td><td class="def">0: every set of three nodes is a triangle. Taking one tie away opens \(n-2\) triads.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">\(\binom{n-1}{2}\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Complete graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Star</summary><ul><li>No tool entries.</li></ul></details></div>

## Opentriad {#cat_opentriad}

Measure id: `cat_opentriad`. Original family: Cohesion and subgroups.

<p><strong>Definition.</strong> The statistic of a network and its change statistics.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ergm.html">ergm (statnet)</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td></td><td>Wrong on some inputs: The change statistic of opentriad is off by 2^32 (F234). <a href="#why-cat_opentriad-ergm">details</a></td><td><code>opentriad</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_opentriad-ergm"></a>**[ergm (statnet)](../../tools/ergm.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> ergm (statnet) gives a wrong result on some inputs. The change statistic of opentriad is off by 2^32 (F234). Each finding has a program that shows it, with what it prints and the versions it was run on. ergm (statnet) 4.12.0 was run for the comparisons. Apart from the program of the finding the measure was not compared with the reference value. Findings: [F234](../../findings.html#f234). **State by the comparisons alone** (reported in docs): Not compared yet. ergm (statnet) 4.12.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: network, ergm and tergm exported functions and help titles; ergm term list from search.ergmTerms().

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f234">F234</a></td><td>ergm (statnet)</td><td>defect</td><td>The change statistic of opentriad is off by 2^32</td></tr></tbody></table></div>

**Tools cited:** [hunter2008ergm](../../references.html#hunter2008ergm)
{% endraw %}
