---
title: "Edge-list and adjacency-list text formats"
layout: default
parent: "Input and output"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Edge-list and adjacency-list text formats {#concept-top}

**Not established: one source.** [SNAP read and write](#io_snap): see the first lines there.

Family: [Input and output](index.html). Subfamily: Edge-list and adjacency-list formats. Concept id: `text_edge_list_io`. 9 measures.

## Definition {#concept-definition}



*Definition partly written:* No quantity is defined here: a format is a rule for writing a network down, and an entry is checked by whether the network read from a file is the one the file describes (nodes in order, edges, weights). The rules below are those the check applies, taken from the description of each format; io\_text\_formats lists further formats by name only.

## Variants {#concept-variants}

<div class="table-wrapper"><table class="variants"><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th><th>What changes</th></tr></thead><tbody><tr><td><a href="#io_adjacency">ADJACENCY read and write</a></td><td><code>io_adjacency</code></td><td>1</td><td>A square matrix of numbers: entry (i, j) is the weight of the edge from i to j, 0 means none; an undirected network is read from the upper triangle.</td></tr><tr><td><a href="#io_csv">CSV read and write</a></td><td><code>io_csv</code></td><td>1</td><td>“source,target[,weight]” on each line; or a node and its neighbours; or a square matrix whose nonzero entries are edges.</td></tr><tr><td><a href="#io_edgelist">EDGELIST read and write</a></td><td><code>io_edgelist</code></td><td>3</td><td>A line is “source target [weight]”, split on white space or commas; # starts a comment; nodes in the order in which they are first named.</td></tr><tr><td><a href="#io_konect">KONECT read and write</a></td><td><code>io_konect</code></td><td>1</td><td>A first line that starts with % says symmetric or not and the kind of weights, then “i j [weight [time]]”; nodes are numbered from 1.</td></tr><tr><td><a href="#io_lgl">LGL read and write</a></td><td><code>io_lgl</code></td><td>1</td><td>“# name” opens the list of a node; each line after it is “neighbour [weight]”.</td></tr><tr><td><a href="#io_metis">METIS read and write</a></td><td><code>io_metis</code></td><td>1</td><td>A header “n m [fmt [ncon]]”, then one line for each node with its neighbours, and weights where fmt says so.</td></tr><tr><td><a href="#io_ncol">NCOL read and write</a></td><td><code>io_ncol</code></td><td>1</td><td>“source target [weight]” on each line, names split on white space, nodes in the order in which they are first named.</td></tr><tr><td><a href="#io_snap">SNAP read and write</a></td><td><code>io_snap</code></td><td>1</td><td>Lines that start with # are comments, then “from to” pairs; an undirected pair is written once.</td></tr></tbody></table></div>

## ADJACENCY read and write {#io_adjacency}

Measure id: `io_adjacency`. Original family: Input and output.

<p><strong>Definition.</strong> A square matrix of numbers: entry (i, j) is the weight of the edge from i to j, 0 means none; an undirected network is read from the upper triangle.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_adjacency-pyigraph">details</a></td><td><code>Read_Adjacency</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (Python): <code>io_adjacency</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_adjacency-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## CSV read and write {#io_csv}

Measure id: `io_csv`. Original family: Input and output.

<p><strong>Definition.</strong> “source,target[,weight]” on each line; or a node and its neighbours; or a square matrix whose nonzero entries are edges.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>CSVEventDrivenImporter; CSVExporter; CSVImporter; VisioExporter</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>JGraphT: <code>io_csv</code>, <code>io_csv_adjlist</code>, <code>io_csv_matrix</code></li>
</ul>
</details>

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## EDGELIST read and write {#io_edgelist}

Measure id: `io_edgelist`. Original family: Input and output.

<p><strong>Definition.</strong> A line is “source target [weight]”, split on white space or commas; # starts a comment; nodes in the order in which they are first named.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkx.html">NetworkX</a></td><td><a class="st st-t st-ok" href="../../method.html#state-checked-agrees"><span class="g" aria-hidden="true">✓</span>checked, agrees</a></td><td>the definition</td><td></td><td><code>generate_adjlist; generate_edgelist; parse_adjlist; parse_edgelist; read_adjlist; read_edgelist; write_adjlist; write_edgelist</code></td><td></td></tr><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_edgelist-pyigraph">details</a></td><td><code>Read_Edgelist; write_edgelist</code></td><td>API listing</td></tr><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_edgelist-networkit">details</a></td><td><code>EdgeListReader; EdgeListWriter</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 3 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworKit: <code>io_edgelist_int</code></li>
<li>NetworkX: <code>io_edgelist</code>, <code>io_edgelist_int</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_edgelist-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (Python) 1.0.0 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: python-igraph Graph methods and module functions.
- <a id="why-io_edgelist-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworKit 11.3 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph), [hagberg2008exploring](../../references.html#hagberg2008exploring), [staudt2016networkit](../../references.html#staudt2016networkit)

## Extra file formats: ncol, lgl, dimacs, graphdb, adjacency list {#io_text_formats}

Measure id: `io_text_formats`. Original family: Input and output.

**Not written out:** this measure is known only by its name in the documentation of the tools below.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/igraph.html">igraph (R)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td></td><td>Not compared yet: the tool lists the measure, and its values have not been compared. <a href="#why-io_text_formats-igraph">details</a></td><td></td><td>documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_text_formats-igraph"></a>**[igraph (R)](../../tools/igraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not compared yet. igraph (R) 2.3.4 was run here for other measures, but its values for this one have not been compared with the reference value. Listed in: R package igraph: exported functions and help titles.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## KONECT read and write {#io_konect}

Measure id: `io_konect`. Original family: Input and output.

<p><strong>Definition.</strong> A first line that starts with % says symmetric or not and the kind of weights, then “i j [weight [time]]”; nodes are numbered from 1.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_konect-networkit">details</a></td><td><code>KONECTGraphReader</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworKit: <code>io_konect</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_konect-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworKit 11.3 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)

## LGL read and write {#io_lgl}

Measure id: `io_lgl`. Original family: Input and output.

<p><strong>Definition.</strong> “# name” opens the list of a node; each line after it is “neighbour [weight]”.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_lgl-pyigraph">details</a></td><td><code>Read_Lgl; write_lgl</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (Python): <code>io_lgl</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_lgl-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## METIS read and write {#io_metis}

Measure id: `io_metis`. Original family: Input and output.

<p><strong>Definition.</strong> A header “n m [fmt [ncon]]”, then one line for each node with its neighbours, and weights where fmt says so.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_metis-networkit">details</a></td><td><code>METISGraphReader; METISGraphWriter</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworKit: <code>io_metis</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_metis-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworKit 11.3 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)

## NCOL read and write {#io_ncol}

Measure id: `io_ncol`. Original family: Input and output.

<p><strong>Definition.</strong> “source target [weight]” on each line, names split on white space, nodes in the order in which they are first named.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: there is only one comparison, and it agrees. <a href="#why-io_ncol-pyigraph">details</a></td><td><code>Read_Ncol; write_ncol</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>igraph (Python): <code>io_ncol</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_ncol-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> igraph (Python) 1.0.0 was run, but no comparison settles whether its value is right. It agrees on pair, which is the only comparison made; the state needs at least 2. Of 1 comparison with the reference value 1 agrees and 0 differ.

**Tools cited:** [csardi2006igraph](../../references.html#csardi2006igraph)

## SNAP read and write {#io_snap}

**Not established: one source.** The answer is written in NetworKit's own format, which the reference restates (`io_snap`).

Measure id: `io_snap`. Original family: Input and output.

<p><strong>Definition.</strong> Lines that start with # are comments, then “from to” pairs; an undirected pair is written once.</p>

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Compared with</th><th>Why, if not agrees, and any step before the comparison</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>the definition</td><td>Not judged: one source. It is equal only to a restatement of itself or to our own formula on its output. <a href="#why-io_snap-networkit">details</a></td><td><code>SNAPGraphReader; SNAPGraphWriter</code></td><td></td></tr></tbody></table></div>

<details><summary>Values computed here for this measure: 1 (entries of the manifest, by tool)</summary>
<ul>
<li>NetworKit: <code>io_snap</code></li>
</ul>
</details>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_snap-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> NetworKit 11.3 was run, but no comparison settles whether its value is right. Its value equals the reference on pair, but the definition it is held to there restates this tool's own procedure: the two are one source, and their equality is no agreement.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)
{% endraw %}
