---
title: "Epidemic dynamics states (SI, SIS, SIR, SIRS)"
layout: default
parent: "Statistical fitting"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Epidemic dynamics states (SI, SIS, SIR, SIRS) {#concept-top}

Family: [Statistical fitting](index.html). Subfamily: Dynamics states. Concept id: `epidemic_dynamics_state`. 4 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>network with node set \(V\), \(n=|V|\), and edge set \(E\)</td></tr><tr><td>\(S,E,I,R\)</td><td>the states: susceptible, exposed (infected and not yet infectious), infectious, recovered</td></tr><tr><td>\(\beta\)</td><td>chance of infection over one edge in one step (discrete time) or rate over one edge (continuous time)</td></tr><tr><td>\(\gamma\)</td><td>chance or rate of leaving \(I\)</td></tr><tr><td>\(\mu,\ \sigma,\ r\)</td><td>chances of returning from \(R\) to \(S\), of passing from \(E\) to \(I\), and of infection without a contact</td></tr><tr><td>\(m_v\)</td><td>number of edges into \(v\) from infectious nodes</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Note:* The models are those of the review by Pastor-Satorras et al. (2015); the discrete steps are the usual synchronous ones. What is compared is the expected share of nodes in each state after each step, from one infected node: exactly from the chain over all joint states on small networks, from many runs elsewhere.

<div class="formula-block"><p class="formula-name"><strong>One step in discrete time</strong> <span class="applies">applies to: any</span></p><div class="formula">\[P(v\ \text{is infected})=1-(1-r)(1-\beta)^{m_v}\]</div><p class="formula-where">Every node moves at the same time, given the states before the step. An infectious node leaves \(I\) with chance \(\gamma\): to \(S\) in SIS, to \(R\) in SIR, SIRS and SEIR, never in SI. In SIRS a recovered node returns to \(S\) with chance \(\mu\); in SEIR an infected node waits in \(E\) and passes to \(I\) with chance \(\sigma\).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_sirs_state">SIRSState</a></td><td><code>cat_sirs_state</code></td><td>1</td><td>SIRS: a recovered node becomes susceptible again.</td></tr><tr><td><a href="#cat_sir_state">SIRState</a></td><td><code>cat_sir_state</code></td><td>1</td><td>SIR: an infectious node recovers for good.</td></tr><tr><td><a href="#cat_sis_state">SISState</a></td><td><code>cat_sis_state</code></td><td>1</td><td>SIS: an infectious node becomes susceptible again; also with infection without a contact.</td></tr><tr><td><a href="#cat_si_state">SIState</a></td><td><code>cat_si_state</code></td><td>1</td><td>SI: a node once infected stays infectious.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/graphtool.html">graph-tool</a></th></tr></thead><tbody><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Each parallel edge is a separate chance of infection.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Infection passes along the direction of an edge.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="At least one node has no edge to any other node (degree 0), in a graph that has other edges."><strong>Isolated nodes</strong></td><td class="def">A node without an incoming edge is never infected by a contact.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details><details><summary>Isolated nodes</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [pastorsatorras2015epidemic](../../references.html#pastorsatorras2015epidemic) Pastor-Satorras, R.; Castellano, C.; Van Mieghem, P.; Vespignani, A. (2015) Epidemic Processes in Complex Networks. *Reviews of Modern Physics*, 87(3), 925–979. doi:10.1103/RevModPhys.87.925

## SIRSState {#cat_sirs_state}

Measure id: `cat_sirs_state`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> SIRS: a recovered node becomes susceptible again.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-cat_sirs_state-graphtool">details</a></td><td><code>SIRSState</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>epi_sirs_discrete</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_sirs_state-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Tools cited:** [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## SIRState {#cat_sir_state}

Measure id: `cat_sir_state`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> SIR: an infectious node recovers for good.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-cat_sir_state-graphtool">details</a></td><td><code>SIRState</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>epi_sir_discrete</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_sir_state-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Tools cited:** [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## SISState {#cat_sis_state}

Measure id: `cat_sis_state`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> SIS: an infectious node becomes susceptible again; also with infection without a contact.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-cat_sis_state-graphtool">details</a></td><td><code>SISState</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>epi_sis_discrete</code>, <code>epi_sis_spontaneous</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_sis_state-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Tools cited:** [peixoto2014graphtool](../../references.html#peixoto2014graphtool)

## SIState {#cat_si_state}

Measure id: `cat_si_state`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> SI: a node once infected stays infectious.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-cat_si_state-graphtool">details</a></td><td><code>SIState</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>epi_si_discrete</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_si_state-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> graph-tool 4.1 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**Tools cited:** [peixoto2014graphtool](../../references.html#peixoto2014graphtool)
{% endraw %}
