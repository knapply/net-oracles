---
title: "Epidemic simulation (SIR, SIS, SEIR)"
layout: default
parent: "Temporal and events"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Epidemic simulation (SIR, SIS, SEIR) {#concept-top}

Family: [Temporal and events](index.html). Subfamily: Diffusion simulation. Concept id: `epidemic_simulation`. 3 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(G=(V,E)\)</td><td>network with node set \(V\), \(n=|V|\), and edge set \(E\)</td></tr><tr><td>\(S,E,I,R\)</td><td>the states: susceptible, exposed (infected and not yet infectious), infectious, recovered</td></tr><tr><td>\(\beta\)</td><td>chance of infection over one edge in one step (discrete time) or rate over one edge (continuous time)</td></tr><tr><td>\(\gamma\)</td><td>chance or rate of leaving \(I\)</td></tr><tr><td>\(\mu,\ \sigma,\ r\)</td><td>chances of returning from \(R\) to \(S\), of passing from \(E\) to \(I\), and of infection without a contact</td></tr><tr><td>\(m_v\)</td><td>number of edges into \(v\) from infectious nodes</td></tr></tbody></table></div>

## Definition {#concept-definition}

The course of an infection that spreads over the edges of a network from one node, simulated many times: the mean share of nodes in each state over time (Pastor-Satorras et al. 2015).

*Note:* The models are those of the review by Pastor-Satorras et al. (2015). What is compared is the expected share of nodes in each state at given times or after given steps, from one infected node: exactly from the chain over all joint states on small networks, from many runs elsewhere.

<div class="formula-block"><p class="formula-name"><strong>One step in discrete time</strong> <span class="applies">applies to: any</span></p><div class="formula">\[P(v\ \text{is infected})=1-(1-r)(1-\beta)^{m_v}\]</div><p class="formula-where">Every node moves at the same time, given the states before the step. An infectious node leaves \(I\) with chance \(\gamma\): to \(S\) in SIS, to \(R\) in SIR, SIRS and SEIR, never in SI. In SIRS a recovered node returns to \(S\) with chance \(\mu\); in SEIR an infected node waits in \(E\) and passes to \(I\) with chance \(\sigma\).</p></div>

<div class="formula-block"><p class="formula-name"><strong>Continuous time</strong> <span class="applies">applies to: any</span></p><div class="formula">\[v:\ S\to I\ \text{at rate}\ \beta\,m_v,\qquad I\to R\ \text{(SIR) or}\ I\to S\ \text{(SIS) at rate}\ \gamma\]</div><p class="formula-where">The waiting times are exponential and independent; the states change one node at a time.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#cat_epidemic_seir_simulation">Epidemic Simulation SEIR</a></td><td><code>cat_epidemic_seir_simulation</code></td><td>2</td><td>SEIR in discrete steps: the mean share of nodes in each of the four states after each step.</td></tr><tr><td><a href="#cat_sir">Sir</a></td><td><code>cat_sir</code></td><td>2</td><td>SIR in continuous time, from a node drawn at random: the mean infected and recovered shares at given times and the mean final recovered share.</td></tr><tr><td><a href="#epidemic_sis_simulation">SIS in continuous time</a></td><td><code>epidemic_sis_simulation</code></td><td>1</td><td>SIS in continuous time with \(\beta=\tfrac12\), \(\gamma=1\), from a given node: the mean infected share at given times. No node is ever in \(R\), so the recovered shares reported beside it are 0.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/igraph.html">igraph (R)</a></th><th><a href="../../tools/graphtool.html">graph-tool</a></th><th><a href="../../tools/networkit.html">NetworKit</a></th><th><a href="../../tools/eon.html">EoN</a></th></tr></thead><tbody><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Each parallel edge is a separate chance of infection.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An undirected graph with more than one connected component, or a directed graph that is not weakly connected: some pairs of nodes have no path."><strong>Disconnected graph</strong></td><td class="def">The infection stays in the part of the network that the first node reaches.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">Only the first node is ever infected; in continuous time its expected share is \(e^{-\gamma t}/n\).</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A loop changes nothing: a node does not infect itself.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Disconnected graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [pastorsatorras2015epidemic](../../references.html#pastorsatorras2015epidemic) Pastor-Satorras, R.; Castellano, C.; Van Mieghem, P.; Vespignani, A. (2015) Epidemic Processes in Complex Networks. *Reviews of Modern Physics*, 87(3), 925–979. doi:10.1103/RevModPhys.87.925

## Epidemic Simulation SEIR {#cat_epidemic_seir_simulation}

Measure id: `cat_epidemic_seir_simulation`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> SEIR in discrete steps: the mean share of nodes in each of the four states after each step.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-cat_epidemic_seir_simulation-networkit">details</a></td><td><code>EpidemicSimulationSEIR</code></td><td>API listing</td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>graph-tool: <code>epi_seir_discrete</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_epidemic_seir_simulation-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [peixoto2014graphtool](../../references.html#peixoto2014graphtool), [staudt2016networkit](../../references.html#staudt2016networkit)

## Sir {#cat_sir}

Measure id: `cat_sir`. Original family: Graph theory and combinatorics.

<p><strong>Definition.</strong> SIR in continuous time, from a node drawn at random: the mean infected and recovered shares at given times and the mean final recovered share.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a></td><td>the definition</td><td>Different convention (not named): igraph's sir reads a multigraph's parallel edges as one contact (rate beta per infected neighbour); the definition counts each parallel edge (rate beta per infectious arc). <em>(reason incomplete)</em> <a href="#why-cat_sir-igraph">details</a></td><td><code>sir</code></td><td>API listing</td></tr><tr><td><a href="../../tools/eon.html">EoN</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>EoN: <code>epi_sir_continuous</code></li>
<li>igraph (R): <code>epi_sir_continuous</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-cat_sir-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-conv" href="../../method.html#state-checked-convention"><span class="g" aria-hidden="true">≠</span>checked, differs by convention</a> igraph's sir reads a multigraph's parallel edges as one contact (rate beta per infected neighbour); the definition counts each parallel edge (rate beta per infectious arc). igraph (R) 2.3.4 was run. Of 24 comparisons with the reference value 23 agree and 1 differs, on multi\_loops\_und. **Reason incomplete:** the convention is not named, and the reason is still in the words of the comparison set-up.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>epi_sir_continuous</code></td><td>igraph (R)</td><td>any</td><td>differs</td><td>multi_edges, (no value) directed, (no value) null_graph</td><td></td><td>abs 0.04, rel 0</td><td><code>igraph::sir(g, beta = 0.5, gamma = 1, no.sim = 10000), states at the times and at the end</code></td><td>igraph's sir reads a multigraph's parallel edges as one contact (rate beta per infected neighbour); the definition counts each parallel edge (rate beta per infectious arc).</td></tr></tbody></table></div>

**Harness files:** [harness/manifest/epidemics.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/epidemics.yaml); [harness/golden/igraph/](https://github.com/knapply/net-oracles/tree/main/harness/golden/igraph/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>epi_sir_continuous</code></td><td>igraph (R)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_epidemics.R">r_epidemics.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/igraph/karate/epi_sir_continuous.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [tool_eon](../../references.html#tool_eon)

## SIS in continuous time {#epidemic_sis_simulation}

Measure id: `epidemic_sis_simulation`. Original family: Temporal and events.

Name: SIS epidemic in continuous time.

**Definition.** The mean course of an epidemic in which infected nodes become susceptible again, simulated event by event.

<p><strong>What is computed.</strong> SIS in continuous time with \(\beta=\tfrac12\), \(\gamma=1\), from a given node: the mean infected share at given times. No node is ever in \(R\), so the recovered shares reported beside it are 0.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/eon.html">EoN</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>Gillespie_simple_contagion</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>EoN: <code>epi_sis_continuous</code></li>
</ul>
</details>

**References:** [pastorsatorras2015epidemic](../../references.html#pastorsatorras2015epidemic)

**Tools cited:** [tool_eon](../../references.html#tool_eon)
{% endraw %}
