---
title: "Group geometry"
layout: default
parent: "Paths and distances"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Group geometry {#concept-top}

**Not established: one source.** [Group geometry](#group_geometry): see the first lines there.

Family: [Paths and distances](index.html). Subfamily: Geometry. Concept id: `group_geometry`. 1 measure.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\(S\)</td><td>a group of \(m\) located nodes</td></tr><tr><td>\(c\)</td><td>centroid of the group: the mean coordinate (planar) or the geographic midpoint, the normalized mean of the unit vectors (longitude and latitude)</td></tr><tr><td>\(\ell(i,c)\)</td><td>distance from node \(i\) to the centroid: Euclidean or great-circle</td></tr></tbody></table></div>

## Definition {#concept-definition}



*Definition partly written:* No primary publication defines these summaries; the definitions follow the description of the compared outputs (size, centroid, mean and root-mean-square distance from the centroid per group).

<div class="formula-block"><p class="formula-name"><strong>Group geometry</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\bar\ell=\frac1m\sum_{i\in S}\ell(i,c),\qquad \ell_{\mathrm{rms}}=\sqrt{\frac1m\sum_{i\in S}\ell(i,c)^2}\]</div><p class="formula-where">Size \(m\), centroid, mean distance and root-mean-square distance from the centroid. Defined for \(m\ge1\); for a geographic group the mean unit vector can be 0 (antipodal points), when the midpoint is not defined.</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#group_geometry">Group geometry</a></td><td><code>group_geometry</code></td><td>2</td><td>Per group: size, centroid, mean distance and root-mean-square distance of the members from the centroid.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/s2.html">s2 (sphere geometry)</a></th><th><a href="../../tools/sf.html">sf (planar geometry)</a></th></tr></thead><tbody><tr><td title="A group, source set, target set or sample that is empty, a single node, or the whole node set."><strong>Degenerate group or subset input</strong></td><td class="def">An empty group has no centroid; a single node has distance 0 to its own centroid.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Degenerate group or subset input</summary><ul><li>No tool entries.</li></ul></details></div>

## Group geometry {#group_geometry}

**Not established: one source.** A value of it is still to be written by the next run of the tools (`spatial_group_geometry_c1`, `spatial_group_geometry_c2_p1`, `spatial_group_geometry_c2_p1_5`, `spatial_group_geometry_c3_manhattan`, `spatial_group_geometry_c4_p3`, `spatial_group_geometry_c5_chebyshev`, `spatial_group_geometry_pl3`). No tool returns this value: the tools give parts of it, and a script written here computes the rest (`group_geometry_lonlat`, `group_geometry_planar`, `spatial_group_geometry_ll2_chord`, `spatial_group_geometry_ll3_chord`, `spatial_group_geometry_ll3_surface`).

Measure id: `group_geometry`. Original family: Paths and distances.

<p><strong>Definition.</strong> Per group: size, centroid, mean distance and root-mean-square distance of the members from the centroid.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/s2.html">s2 (sphere geometry)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-group_geometry-s2">details</a></td><td></td><td></td></tr><tr><td><a href="../../tools/sf.html">sf (planar geometry)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-group_geometry-sf">details</a></td><td></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 12 (entries of the manifest, by tool)</summary>
<ul>
<li>s2 (sphere geometry): <code>group_geometry_lonlat</code></li>
<li>sf (planar geometry): <code>group_geometry_planar</code></li>
<li>scipy (a second source, not a surveyed tool): <code>spatial_group_geometry_c1</code>, <code>spatial_group_geometry_c2_p1</code>, <code>spatial_group_geometry_c2_p1_5</code>, <code>spatial_group_geometry_c3_manhattan</code>, <code>spatial_group_geometry_c4_p3</code>, <code>spatial_group_geometry_c5_chebyshev</code>, <code>spatial_group_geometry_ll2_chord</code>, <code>spatial_group_geometry_ll3_chord</code>, <code>spatial_group_geometry_ll3_surface</code>, <code>spatial_group_geometry_pl3</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-group_geometry-s2"></a>**[s2 (sphere geometry)](../../tools/s2.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> s2 (sphere geometry) 1.1.13 was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.
- <a id="why-group_geometry-sf"></a>**[sf (planar geometry)](../../tools/sf.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> sf (planar geometry) 1.1.3 (GEOS 3.12.1) was run, but no comparison settles whether its value is right. Its value equals the reference on complete5\_dir, complete6, cycle7\_dir, davis\_twomode, empty, florentine and 31 more, but the value there is computed by a script written here from what the tool gives, with the definition's own formula: the two are one source, and their equality is no agreement.

**Conventions and tolerances.** Tolerance is the bound used when comparing a tool's values with the reference value: `abs` and `rel` (0 means exact).

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Scope</th><th>Outcome</th><th>Differs when</th><th>Conventions</th><th>Tolerance</th><th>Call</th><th>Note</th></tr></thead><tbody><tr><td><code>group_geometry_lonlat</code></td><td>s2 (sphere geometry)</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-09, rel 1e-12</td><td><code>size, s2::s2_centroid_agg(group points) as longitude and latitude, mean and root-mean-square of s2::s2_distance(member, centroid, radius = 6371008.7714)</code></td><td></td></tr><tr><td><code>group_geometry_planar</code></td><td>sf (planar geometry)</td><td>any</td><td>agrees</td><td></td><td></td><td>abs 1e-12, rel 1e-12</td><td><code>size, sf::st_centroid(st_union(group points)), mean and root-mean-square of sf::st_distance(member, centroid)</code></td><td></td></tr></tbody></table></div>

**Harness files:** [harness/manifest/roles.yaml](https://github.com/knapply/net-oracles/tree/main/harness/manifest/roles.yaml); [harness/golden/s2/](https://github.com/knapply/net-oracles/tree/main/harness/golden/s2/); [harness/golden/sf/](https://github.com/knapply/net-oracles/tree/main/harness/golden/sf/)

**Where the values come from.** The script that computes each tool's reference values, and the file of one network (the others lie beside it). [harness/provenance](https://github.com/knapply/net-oracles/tree/main/harness/provenance) lists every file with its sha256 and the hosted run that wrote it; a run's record has its commit, runner image and processor.

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Tool</th><th>Script</th><th>Values</th></tr></thead><tbody><tr><td><code>group_geometry_lonlat</code></td><td>s2 (sphere geometry)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_roles.R">r_roles.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/s2/karate/group_geometry_lonlat.csv">karate</a></td></tr><tr><td><code>group_geometry_planar</code></td><td>sf (planar geometry)</td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/oracles/r_roles.R">r_roles.R</a></td><td><a href="https://github.com/knapply/net-oracles/blob/main/harness/golden/sf/karate/group_geometry_planar.csv">karate</a></td></tr></tbody></table></div>

**Tools cited:** [pebesma2018sf](../../references.html#pebesma2018sf), [tool_s2](../../references.html#tool_s2)
{% endraw %}
