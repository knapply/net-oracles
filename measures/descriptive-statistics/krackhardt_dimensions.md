---
title: "Krackhardt graph-theoretic dimensions"
layout: default
parent: "Descriptive statistics"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Krackhardt graph-theoretic dimensions {#concept-top}

Family: [Descriptive statistics](index.html). Subfamily: Efficiency, compactness and hierarchy. Concept id: `krackhardt_dimensions`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(n\)</td><td>number of nodes</td></tr><tr><td>\(W\)</td><td>a weakly connected component, with \(n_W\) nodes and \(m_W\) arcs</td></tr><tr><td>\(i\to^{*}j\)</td><td>there is a directed path from \(i\) to \(j\)</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* The formulas are those of the documentation of sna, which gives them for Krackhardt's chapter of 1994. The chapter itself was not read, so the values are held to sna's documentation and have no established answer. UCINET's version is documented only and was not run.

<div class="formula-block"><p class="formula-name"><strong>Connectedness</strong> <span class="applies">applies to: directed, normalized</span></p><div class="formula">\[\frac{\sum_W\binom{n_W}{2}}{\binom n2}\]</div><p class="formula-where">The share of the pairs of nodes that lie in one weak component.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Hierarchy</strong> <span class="applies">applies to: directed, normalized</span></p><div class="formula">\[1-\frac{|\{\{i,j\}: i\to^{*}j\text{ and }j\to^{*}i\}|}{|\{\{i,j\}: i\to^{*}j\text{ or }j\to^{*}i\}|}\]</div><p class="formula-where">One minus the share, among the pairs joined by a path, of those joined in both directions. Not defined without arcs.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Efficiency</strong> <span class="applies">applies to: directed, normalized</span></p><div class="formula">\[1-\frac{\sum_W\bigl(m_W-(n_W-1)\bigr)}{\sum_W\bigl(n_W(n_W-1)-(n_W-1)\bigr)}\]</div><p class="formula-where">One minus the arcs beyond those a tree of each component needs, over the most there can be. An undirected edge is two arcs.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Least upper boundedness</strong> <span class="applies">applies to: directed, normalized</span></p><div class="formula">\[1-\frac{V}{\sum_W(n_W-1)(n_W-2)/2}\]</div><p class="formula-where">\(V\) counts the pairs of one component without a least upper bound. An upper bound of \(i\) and \(j\) reaches both (a node reaches itself); it is the least one when every other upper bound reaches it.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#krackhardt_dimensions">Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness)</a></td><td><code>krackhardt_dimensions</code></td><td>2</td><td>The four numbers of the network.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/sna.html">sna</a></th><th><a href="../../tools/ucinet.html">UCINET</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Connectedness 0; the other three are 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has exactly one node (n = 1), with or without a self-loop."><strong>Single node</strong></td><td class="def">No pairs: 0/0, not defined.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop is left out.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Parallel arcs count once.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="One centre joined to every other node and no other edges."><strong>Star</strong></td><td class="def">A star with its arcs pointing away from the centre is an out-tree: all four are 1.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Single node</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Star</summary><ul><li>No tool entries.</li></ul></details></div>

## Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness) {#krackhardt_dimensions}

**Not established for every form.** `krackhardt_dimensions`: the reading or the scale is sna's own, which the reference restates.

Measure id: `krackhardt_dimensions`. Original family: Descriptive statistics.

<p><strong>Definition.</strong> The four numbers of the network.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a></td><td>the definition</td><td>Wrong on some inputs: lubness counts pairs that have a least upper bound by its own help page as violations (F260). <a href="#why-krackhardt_dimensions-sna">details</a></td><td><code>connectedness; lubness</code></td><td></td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared: UCINET is commercial software for Windows and was never run here. <a href="#why-krackhardt_dimensions-ucinet">details</a></td><td><code>Fragmentation, Krackhardt graph-theoretic dimensions (connectedness, hierarchy, efficiency, LUBness)</code></td><td>published documentation</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>sna: <code>krackhardt_dimensions</code>, <code>krackhardt_lubness</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-krackhardt_dimensions-sna"></a>**[sna](../../tools/sna.html)** <a class="st st-t st-defect" href="../../method.html#state-checked-defect"><span class="g" aria-hidden="true">✗</span>checked, defect</a> sna gives a wrong result on some inputs. lubness counts pairs that have a least upper bound by its own help page as violations (F260). Each finding has a program that shows it, with what it prints and the versions it was run on. sna 2.8 was run for the comparisons. Of 39 comparisons with the reference value 33 agree and 6 differ. Findings: [F260](../../findings.html#f260). **State by the comparisons alone** (checked, differs by convention): Connectedness of one node, where there is no pair to be connected: sna gives 1, the reference value NaN. sna reads a weighted network as ties and no ties, so an edge of weight 0 disappears. Its least upper bounds follow another rule than its help page states (F260). sna 2.8 was run. Of 39 comparisons with the reference value 33 agree and 6 differ, on gnp\_dir\_sparse, multi\_loops\_dir, real\_small\_borders\_europe, real\_small\_glottolog\_chibchan, real\_small\_go\_slim and single\_node.
- <a id="why-krackhardt_dimensions-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Never run here: UCINET is commercial, closed-source software for Windows. Listed in: published help pages and program documentation.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>krackhardt_dimensions</code></td><td>sna</td><td>any</td><td>differs</td><td>one_node</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>c(sna::connectedness(m), sna::hierarchy(m, measure = 'krackhardt'), sna::efficiency(m)) on the 0/1 adjacency matrix without its diagonal (an undirected edge is two arcs)</code></td><td>Connectedness of a single node: sna gives 1, the definition NaN (1 - V / MaxV with no pair, 0 / 0); the hierarchy and the efficiency are NaN on both sides.</td></tr><tr><td><code>krackhardt_lubness</code></td><td>sna</td><td>any</td><td>differs</td><td>not_strongly_connected</td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>sna::lubness(m) on the 0/1 adjacency matrix without its diagonal (an undirected edge is two arcs)</code></td><td>The normalization, the weak-component sum and the NaN rule agree with sna on every digraph of 3 and 4 nodes and 1,500 random ones of 5 to 8. The difference is the least upper bound (F260). sna's help page defines it as an upper bound lying on a path from every upper bound to both nodes, which is the upper bound every other one reaches (the definition oracle's rule). The values sna returns follow a different rule, the upper bound that reaches every other upper bound (the most distant one): on all 5,660 digraphs that were run its counts equal that rule exactly, and its counts differ from the documented rule on 341. Example: arcs 0 -&gt; 1, 2 -&gt; 0, 3 -&gt; 0 on 4 nodes: the pair (0, 1) has the upper bounds 0, 2 and 3 and 0 is the one all reach; the definition counts 1 violation (score 2/3), sna 2 (score 1/3). Networks in which every node reaches every other (and every undirected network) are not affected.</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/descriptive_more.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/descriptive_more.yaml); [harness/golden/sna/](https://github.com/knapply/net-oracles/tree/main/harness/golden/sna/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>krackhardt_dimensions</code></td><td>sna</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_descriptive_more.R">r_descriptive_more.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sna/karate/krackhardt_dimensions.csv">karate</a></td></tr><tr><td><code>krackhardt_lubness</code></td><td>sna</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_descriptive_more.R">r_descriptive_more.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sna/karate/krackhardt_lubness.csv">karate</a></td></tr></tbody></table></div>

**Findings**

<div class="table-wrapper"><table><thead><tr><th>Id</th><th>Tool</th><th>Kind</th><th>Title</th></tr></thead><tbody><tr><td><a href="../../findings.html#f260">F260</a></td><td>sna</td><td>defect</td><td>lubness counts pairs that have a least upper bound by its own help page as violations</td></tr></tbody></table></div>

**Rules fitted to the tool's output.** Each of these rules was found by running the tool, from its output alone. That the tool's value equals such a rule shows what the tool did on the networks compared. It is no agreement with a definition and no second source.

- sna, <code>krackhardt_lubness</code>: fitted to the tool's output, <code>krackhardt_lubness_as_sna</code>

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [butts2008sna](../../references.html#butts2008sna)
{% endraw %}
