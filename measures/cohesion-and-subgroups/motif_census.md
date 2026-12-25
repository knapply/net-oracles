---
title: "Motif census"
layout: default
parent: "Cohesion and subgroups"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Motif census {#concept-top}

Family: [Cohesion and subgroups](index.html). Subfamily: Triads, motifs and local structure. Concept id: `motif_census`. 1 measure.

## Definition {#concept-definition}

Motif census. Entries grouped here: Motif census.

*Definition not yet written.* Documented only (BCT, graph-tool and igraph motif census), never run; the sources give the name and the tool's function, not a formula, and no verified bibliography entry for the original definition is available.

## Motif census {#motif_census}

Measure id: `motif_census`. Original family: Cohesion and subgroups.

**Definition.** Motif census.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td><code>count_motifs; graphlets; motifs; sample_motifs</code></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-motif_census-pyigraph">details</a></td><td><code>motifs_randesu; motifs_randesu_estimate; motifs_randesu_no</code></td><td></td></tr><tr><td><a href="../../tools/sna.html">sna</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td></td><td></td><td></td></tr><tr><td><a href="../../tools/graphtool.html">graph-tool</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's documentation; no comparison set up for this measure yet. <a href="#why-motif_census-graphtool">details</a></td><td><code>motif_significance; motifs</code></td><td>documentation</td></tr><tr><td><a href="../../tools/bct.html">BCT (Octave)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-motif_census-bct">details</a></td><td><code>find_motif34; motif3funct_bin; motif3funct_wei; motif3struct_bin; motif3struct_wei; motif4funct_bin; motif4funct_wei; motif4struct_bin; motif4struct_wei</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-motif_census-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> No checked state for igraph (Python): the cross-tool agreement lane on reference pack 2026.12.6 has no judged row that supports one. Its value equals the reference on complete5\_dir/motif\_census\_4\_directed, cycle7\_dir/motif\_census\_4\_directed, empty/motif\_census\_4\_directed, gnp\_dir\_dense/motif\_census\_4\_directed, gnp\_dir\_sparse/motif\_census\_4\_directed, multi\_loops\_dir/motif\_census\_4\_directed and 10 more, but the definition it is held to there restates this tool's own procedure, so the two are one source and their equality is no agreement.
- <a id="why-motif_census-graphtool"></a>**[graph-tool](../../tools/graphtool.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. graph-tool 3.9 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's documentation (graph-tool public classes and functions); API names: motif\_significance; motifs.
- <a id="why-motif_census-bct"></a>**[BCT (Octave)](../../tools/bct.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. BCT (Octave) 2019-03-03 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (bctpy public functions (the Python port of the Brain Connectivity Toolbox function set)); API names: find\_motif34; motif3funct\_bin; motif3funct\_wei; motif3struct\_bin; motif3struct\_wei; motif4funct\_bin; motif4funct\_wei; motif4struct\_bin; motif4struct\_wei.

**Tools cited:** [butts2008sna](../../references.html#butts2008sna), [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [peixoto2014graphtool](../../references.html#peixoto2014graphtool), [rubinov2010complex](../../references.html#rubinov2010complex)
{% endraw %}
