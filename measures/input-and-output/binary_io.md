---
title: "Binary and serialization formats"
layout: default
parent: "Input and output"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Binary and serialization formats {#concept-top}

Family: [Input and output](index.html). Subfamily: Binary and serialization formats. Concept id: `binary_io`. 4 measures.

## Definition {#concept-definition}

Binary and serialization formats. Entries grouped here: GRAPHTOOLBINARY read and write; NETWORKITBINARY read and write; PICKLE read and write; THRILLGRAPHBINARY read and write.

*Definition not yet written.* The sources name four binary and serialization formats of documented-only listings (a graph-tool binary, a NetworKit binary, Python pickle, a Thrill graph binary) and give no checkable specification of any of them.

## Variants {#concept-variants}

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th></tr></thead><tbody><tr><td><a href="#io_graphtoolbinary">GRAPHTOOLBINARY read and write</a></td><td><code>io_graphtoolbinary</code></td><td>1</td></tr><tr><td><a href="#io_networkitbinary">NETWORKITBINARY read and write</a></td><td><code>io_networkitbinary</code></td><td>1</td></tr><tr><td><a href="#io_pickle">PICKLE read and write</a></td><td><code>io_pickle</code></td><td>1</td></tr><tr><td><a href="#io_thrillgraphbinary">THRILLGRAPHBINARY read and write</a></td><td><code>io_thrillgraphbinary</code></td><td>1</td></tr></tbody></table></div>

## GRAPHTOOLBINARY read and write {#io_graphtoolbinary}

Measure id: `io_graphtoolbinary`. Original family: Input and output.

**Definition.** GRAPHTOOLBINARY read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_graphtoolbinary-networkit">details</a></td><td><code>GraphToolBinaryReader; GraphToolBinaryWriter</code></td><td></td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_graphtoolbinary-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworKit 11.3 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)

## NETWORKITBINARY read and write {#io_networkitbinary}

Measure id: `io_networkitbinary`. Original family: Input and output.

**Definition.** NETWORKITBINARY read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_networkitbinary-networkit">details</a></td><td><code>NetworkitBinaryReader; NetworkitBinaryWriter</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_networkitbinary-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)

## PICKLE read and write {#io_pickle}

Measure id: `io_pickle`. Original family: Input and output.

**Definition.** PICKLE read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_pickle-pyigraph">details</a></td><td><code>Read_Pickle; Read_Picklez; write_pickle; write_picklez</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_pickle-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## THRILLGRAPHBINARY read and write {#io_thrillgraphbinary}

Measure id: `io_thrillgraphbinary`. Original family: Input and output.

**Definition.** THRILLGRAPHBINARY read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_thrillgraphbinary-networkit">details</a></td><td><code>ThrillGraphBinaryReader; ThrillGraphBinaryWriter</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_thrillgraphbinary-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. NetworKit 11.3 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: NetworKit public classes and functions.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
