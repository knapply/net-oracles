---
title: "Contacts active at a time or in a window"
layout: default
parent: "Temporal and events"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Contacts active at a time or in a window {#concept-top}

Family: [Temporal and events](index.html). Subfamily: Temporal descriptives. Concept id: `temporal_active`. 2 measures.

## Notation {#concept-notation}

<div class="table-wrapper"><table class="notation"><thead><tr><th>Symbol</th><th>Meaning</th></tr></thead><tbody><tr><td>\((u,v,s,e)\)</td><td>a contact from \(u\) to \(v\) (either way when undirected) that starts at time \(s\) and ends at \(e\ge s\); instantaneous when \(e=s\)</td></tr><tr><td>\([a,b)\)</td><td>a window: from \(a\) up to but not including \(b\)</td></tr></tbody></table></div>

## Definition {#concept-definition}

Which contacts are going on at a given time, or at any time in a window. It is the step that cuts a temporal network into static ones.

*Definition partly written:* No original source is named: the rule is the half-open reading of a time interval that the comparison states, and other readings (a contact still active at its end) give other sets.

<div class="formula-block"><p class="formula-name"><strong>Active at a time</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\mathcal A(t)=\{(u,v,s,e):\ s\le t&lt;e\ \text{ or }\ s=t=e\}\]</div><p class="formula-where">An instantaneous contact is active at its one moment. A contact that lasts is no longer active at its end.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Active in a window</strong> <span class="applies">applies to: any</span></p><div class="formula">\[\mathcal A[a,b)=\{(u,v,s,e):\ s&lt;b\ \text{and}\ e&gt;a\}\ \cup\ \{(u,v,s,e):\ s=e,\ a\le s&lt;b\}\]</div><p class="formula-where">The contacts active at some time of the window.</p></div>

<div class="formula-block"><p class="formula-name"><strong>Series of windows</strong> <span class="applies">applies to: any</span></p><div class="formula">\[[a_k,a_k+w),\qquad a_k=s_{\min}+k\,h,\qquad k=0,1,\dots\ \text{while } a_k\le e_{\max}\]</div><p class="formula-where">Width \(w\) and step \(h\), from the first start \(s_{\min}\) as long as a window begins no later than the last end \(e_{\max}\). Windows overlap for \(h&lt;w\) (sliding) and follow each other for \(h=w\) (tumbling).</p></div>

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#temporal_active">Active at a time</a></td><td><code>temporal_active</code></td><td>1</td><td>The contacts active at each of a series of times: every half unit from one unit before the first start to one unit after the last end.</td></tr><tr><td><a href="#temporal_windows">Active in a window</a></td><td><code>temporal_windows</code></td><td>1</td><td>The contacts active in each window of a sliding (width 3, step 1) or tumbling (width 2, step 2) series.</td></tr></tbody></table></div>

## Edge cases {#concept-edge-cases}

<div class="table-wrapper edge-wrap"><table class="edge-cases"><thead><tr><th>Case</th><th>The published definition gives</th><th><a href="../../tools/tsna.html">tsna / networkDynamic</a></th></tr></thead><tbody><tr><td title="The graph has nodes but no edges (m = 0)."><strong>Edgeless graph</strong></td><td class="def">No contact is active at any time, and there is no first start, so no window.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several edges with the same source and target (same endpoints, for undirected edges)."><strong>Parallel edges</strong></td><td class="def">Every contact is listed for itself, also several between the same two nodes.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="An edge whose source and target are the same node."><strong>Self-loops</strong></td><td class="def">A contact of a node with itself is a contact like any other.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="Several shortest paths of equal length, equal scores, or equal eigenvalues, including ties that arise only in floating point (for example equal sums of reciprocals)."><strong>Ties and equal values</strong></td><td class="def">A contact that ends at \(a\) is not in \([a,b)\) unless it is instantaneous; one that starts at \(b\) is not either.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr><tr><td title="The same measure applied to an undirected graph (each edge usable both ways) and to a directed graph (edges usable from source to target only), including which degree or distance direction is scored."><strong>Undirected versus directed input</strong></td><td class="def">Direction plays no part.</td><td><span class="nr" title="The sources do not record this tool&#x27;s behaviour on this input.">not recorded</span></td></tr></tbody></table></div>

**Behaviour by case.** What each tool does, as observed (run entries) or documented (documented entries), with the source of the statement.

<div class="edge-details"><details><summary>Edgeless graph</summary><ul><li>No tool entries.</li></ul></details><details><summary>Parallel edges</summary><ul><li>No tool entries.</li></ul></details><details><summary>Self-loops</summary><ul><li>No tool entries.</li></ul></details><details><summary>Ties and equal values</summary><ul><li>No tool entries.</li></ul></details><details><summary>Undirected versus directed input</summary><ul><li>No tool entries.</li></ul></details></div>

## References {#concept-references}

- [holme2012temporal](../../references.html#holme2012temporal) Holme, P.; Saramäki, J. (2012) Temporal Networks. *Physics Reports*, 519(3), 97–125. doi:10.1016/j.physrep.2012.03.001

## Active at a time {#temporal_active}

Measure id: `temporal_active`. Original family: Temporal and events.

Name: Contacts active at a time.

**Definition.** The contacts that are going on at each of a series of times.

<p><strong>What is computed.</strong> The contacts active at each of a series of times: every half unit from one unit before the first start to one unit after the last end.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tsna.html">tsna / networkDynamic</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-temporal_active-tsna">details</a></td><td><code>is.active</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>tsna / networkDynamic: <code>temporal_active</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-temporal_active-tsna"></a>**[tsna / networkDynamic](../../tools/tsna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> tsna / networkDynamic 0.3.6 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**References:** [holme2012temporal](../../references.html#holme2012temporal)

**Tools cited:** [handcock2008statnet](../../references.html#handcock2008statnet)

## Active in a window {#temporal_windows}

Measure id: `temporal_windows`. Original family: Temporal and events.

Name: Contacts active in a window.

**Definition.** The contacts that are going on at some time in each window of a sliding or tumbling series.

<p><strong>What is computed.</strong> The contacts active in each window of a sliding (width 3, step 1) or tumbling (width 2, step 2) series.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/tsna.html">tsna / networkDynamic</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged yet: the tool is run for this measure, and its values are still to be judged. <a href="#why-temporal_windows-tsna">details</a></td><td><code>is.active</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 2 (entries of the manifest, by tool)</summary>
<ul>
<li>tsna / networkDynamic: <code>temporal_windows_sliding</code>, <code>temporal_windows_tumbling</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-temporal_windows-tsna"></a>**[tsna / networkDynamic](../../tools/tsna.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> tsna / networkDynamic 0.3.6 was run, but no comparison settles whether its value is right. Its values are computed here, and the comparison that judges them has not been made since the entry was added to the measure.

**References:** [holme2012temporal](../../references.html#holme2012temporal)

**Tools cited:** [handcock2008statnet](../../references.html#handcock2008statnet)
{% endraw %}
