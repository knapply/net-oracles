---
title: "Matrix and spreadsheet formats"
layout: default
parent: "Input and output"
grand_parent: Measures
nav_exclude: true
---

{% raw %}

# Matrix and spreadsheet formats {#concept-top}

Family: [Input and output](index.html). Subfamily: Matrix and spreadsheet formats. Concept id: `matrix_file_io`. 9 measures.

## Definition {#concept-definition}

Matrix and spreadsheet formats. Entries grouped here: Excel (xlsx) reader and writer; MATLAB read and write; MATRIX read and write; MATRIXMARKET read and write; MTX read and write; Multi-matrix DL, edgelist23, nodelist, ranklist, pilesort, VNA; and 3 more.

*Definition not yet written.* The sources list matrix and spreadsheet readers and writers (UCINET DL and binary datasets, MATLAB, MATRIX, Matrix Market, MTX, RB, XLSX) by name only; no specification of these formats is among the sources, and the UCINET entries are documented, never run.

## Variants {#concept-variants}

<div class="table-wrapper"><table><thead><tr><th>Variant</th><th>Measure id</th><th>Tools</th></tr></thead><tbody><tr><td><a href="#io_xlsx">Excel (xlsx) reader and writer</a></td><td><code>io_xlsx</code></td><td>1</td></tr><tr><td><a href="#io_matlab">MATLAB read and write</a></td><td><code>io_matlab</code></td><td>1</td></tr><tr><td><a href="#io_matrix">MATRIX read and write</a></td><td><code>io_matrix</code></td><td>1</td></tr><tr><td><a href="#io_matrixmarket">MATRIXMARKET read and write</a></td><td><code>io_matrixmarket</code></td><td>1</td></tr><tr><td><a href="#io_mtx">MTX read and write</a></td><td><code>io_mtx</code></td><td>1</td></tr><tr><td><a href="#io_ucinet_multi">Multi-matrix DL, edgelist23, nodelist, ranklist, pilesort, VNA</a></td><td><code>io_ucinet_multi</code></td><td>1</td></tr><tr><td><a href="#io_rb">RB read and write</a></td><td><code>io_rb</code></td><td>1</td></tr><tr><td><a href="#io_ucinet_binary">UCINET binary dataset reader (.##h / .##d)</a></td><td><code>io_ucinet_binary</code></td><td>1</td></tr><tr><td><a href="#io_dl">UCINET DL text read and write</a></td><td><code>io_dl</code></td><td>2</td></tr></tbody></table></div>

## Excel (xlsx) reader and writer {#io_xlsx}

Measure id: `io_xlsx`. Original family: Input and output.

**Definition.** Excel (xlsx) reader and writer.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: UCINET is proprietary Windows software, never run here; listed in its documentation. <a href="#why-io_xlsx-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_xlsx-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run. UCINET is proprietary, commercial software for Windows; it was never run in this survey (it cannot be run headless on the Linux test machines), so no value from it is compared with the reference value. Documentation source: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet)

## MATLAB read and write {#io_matlab}

Measure id: `io_matlab`. Original family: Input and output.

**Definition.** MATLAB read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-io_matlab-networkit">details</a></td><td><code>MatReader; MatWriter</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_matlab-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. NetworKit 11.2.2 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (NetworKit public classes and functions); API names: MatReader; MatWriter.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)

## MATRIX read and write {#io_matrix}

Measure id: `io_matrix`. Original family: Input and output.

**Definition.** MATRIX read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/jgrapht.html">JGraphT</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-io_matrix-jgrapht">details</a></td><td><code>MatrixExporter</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_matrix-jgrapht"></a>**[JGraphT](../../tools/jgrapht.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. JGraphT 1.5.2 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (JGraphT 1.5.2 javadoc: all classes and interfaces (org.jgrapht.\*)); API names: MatrixExporter.

**Tools cited:** [michail2020jgrapht](../../references.html#michail2020jgrapht)

## MATRIXMARKET read and write {#io_matrixmarket}

Measure id: `io_matrixmarket`. Original family: Input and output.

**Definition.** MATRIXMARKET read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/rustworkx.html">rustworkx</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-io_matrixmarket-rustworkx">details</a></td><td><code>read_matrix_market; read_matrix_market_file</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_matrixmarket-rustworkx"></a>**[rustworkx](../../tools/rustworkx.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. rustworkx 0.18.1 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (rustworkx public functions and generators); API names: read\_matrix\_market; read\_matrix\_market\_file.

**Tools cited:** [tool_rustworkx](../../references.html#tool_rustworkx)

## MTX read and write {#io_mtx}

Measure id: `io_mtx`. Original family: Input and output.

**Definition.** MTX read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a></td><td>Not judged: its only agreement is on a constant reference (the same value on every fixture), which is no evidence. <a href="#why-io_mtx-networkit">details</a></td><td><code>MTXGraphReader</code></td><td></td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_mtx-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-nj" href="../../method.html#state-not-judged"><span class="g" aria-hidden="true">○</span>not judged</a> No checked state for NetworKit: the cross-tool agreement lane on reference pack 2026.12.4 has no judged row that supports one. Its value equals the others' on pair/io\_mtx\_coordinate, but there the reference is one constant on every fixture (harness/constant\_references.tsv), so agreeing on it says nothing about the input.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)

## Multi-matrix DL, edgelist23, nodelist, ranklist, pilesort, VNA {#io_ucinet_multi}

Measure id: `io_ucinet_multi`. Original family: Input and output.

**Definition.** Multi-matrix DL, edgelist23, nodelist, ranklist, pilesort, VNA.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: UCINET is proprietary Windows software, never run here; listed in its documentation. <a href="#why-io_ucinet_multi-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_ucinet_multi-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run. UCINET is proprietary, commercial software for Windows; it was never run in this survey (it cannot be run headless on the Linux test machines), so no value from it is compared with the reference value. Documentation source: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet)

## RB read and write {#io_rb}

Measure id: `io_rb`. Original family: Input and output.

**Definition.** RB read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/networkit.html">NetworKit</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-io_rb-networkit">details</a></td><td><code>RBGraphReader</code></td><td>API listing</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_rb-networkit"></a>**[NetworKit](../../tools/networkit.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. NetworKit 11.2.2 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (NetworKit public classes and functions); API names: RBGraphReader.

**Tools cited:** [staudt2016networkit](../../references.html#staudt2016networkit)

## UCINET binary dataset reader (.##h / .##d) {#io_ucinet_binary}

Measure id: `io_ucinet_binary`. Original family: Input and output.

**Definition.** UCINET binary dataset reader (.##h / .##d).

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: UCINET is proprietary Windows software, never run here; listed in its documentation. <a href="#why-io_ucinet_binary-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_ucinet_binary-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run. UCINET is proprietary, commercial software for Windows; it was never run in this survey (it cannot be run headless on the Linux test machines), so no value from it is compared with the reference value. Documentation source: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet)

## UCINET DL text read and write {#io_dl}

Measure id: `io_dl`. Original family: Input and output.

**Definition.** UCINET DL text read and write.

**Implementations**

<div class="table-wrapper"><table><thead><tr><th>Tool</th><th>State</th><th>Why, if not agrees</th><th>API names</th><th>Source</th></tr></thead><tbody><tr><td><a href="../../tools/pyigraph.html">igraph (Python)</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: listed in the tool's public API listing; no comparison set up for this measure yet. <a href="#why-io_dl-pyigraph">details</a></td><td><code>Read_DL</code></td><td>API listing</td></tr><tr><td><a href="../../tools/ucinet.html">UCINET</a></td><td><a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a></td><td>Not run: UCINET is proprietary Windows software, never run here; listed in its documentation. <a href="#why-io_dl-ucinet">details</a></td><td></td><td>published documentation</td></tr></tbody></table></div>

**Why these entries are not checked, agrees.** States are defined on [How entries are labelled](../../method.html).

- <a id="why-io_dl-pyigraph"></a>**[igraph (Python)](../../tools/pyigraph.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run for this measure. igraph (Python) 1.0.0 was run in this survey on other measures, but no comparison against the reference value has been set up for this one yet (not yet wired up). Documentation source: the tool's public API listing (python-igraph Graph methods and module functions); API names: Read\_DL.
- <a id="why-io_dl-ucinet"></a>**[UCINET](../../tools/ucinet.html)** <a class="st st-t st-docs" href="../../method.html#state-reported-in-docs"><span class="g" aria-hidden="true">·</span>reported in docs</a> Not run. UCINET is proprietary, commercial software for Windows; it was never run in this survey (it cannot be run headless on the Linux test machines), so no value from it is compared with the reference value. Documentation source: published help pages and program documentation.

**Tools cited:** [borgatti2002ucinet](../../references.html#borgatti2002ucinet), [csardi2006igraph](../../references.html#csardi2006igraph)
{% endraw %}
