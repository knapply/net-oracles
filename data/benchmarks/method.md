# Benchmark method

This file describes how the timing rows in `results.csv` were produced. Only the other tools' results are kept. Each row is one tool on one graph and one measure.

## Suites

- `size-ladder`: 24 graphs from about 1,000 to several hundred thousand nodes (road networks, citation graphs, generated random and scale-free graphs). Each tool ran in a fresh process per graph. The time is the median of 3 runs (1 run for betweenness and closeness, which are measured on a sample of sources, as the measure name states). Budget: 240 s per tool and graph. Every multithreaded tool ran in each of the three thread modes below.
- `size-ladder-graph-tool`: the same 24 graphs for graph-tool, run in a container image with 5 CPUs and a budget of 600 s per tool and graph, because the tool is distributed as a container image.
- `gap-kernels`: the kernels of the GAP Benchmark Suite (breadth-first search, PageRank, connected components, betweenness on 4 sources) on two generated graphs with about 4.2 million nodes and 128 million edges, with 1 thread and with all offered threads. Budget: 20 s per kernel.
- `python-comparison` and `r-comparison`: a smaller set of measures (degree build, components, betweenness, closeness, harmonic closeness, k-cores, maximal cliques, Louvain communities, triad census, constraint, eigenvector centrality, QAP and MRQAP in R) against NetworkX, igraph, NetworKit and sna. Times are medians of runs of at least 0.2 s. NetworkX and igraph used 1 thread; NetworKit used all offered threads. The R rows come from the printed output of the run and are rounded to 0.1 ms.
- `networkx-backends`: NetworkX functions on sparse, medium and dense generated graphs from 1,000 to 10,000 nodes, with the nx-parallel backend and the graphblas-algorithms backend where they implement the function. Budget: 20 s per call; the time is the cold call, conversion into the backend excluded unless stated.

## Measurement

- Time: wall clock of the measure call after the graph is loaded in memory, unless the measure name says "build".
- Memory: peak resident memory of the process during the call, above the process's resident memory before the graph was read (`peak_megabytes`). For the `gap-kernels` suite the value is the whole-process peak.
- `status` is `over-budget` when the tool did not finish within the budget; `seconds` is then empty.
- Thread modes (`thread_mode`): every timed cell is recorded three ways, so tools are compared like for like: `one` (one thread each), `all` (every core offered) and `default` (each tool's own default, which is what most users get). A single-threaded tool has the same value in every mode. `threads` is the number of threads the tool ran with (`all` means every CPU offered to the container; empty where the run did not record it).
- Each row records the version of the tool where it was recorded; the main versions are NetworkX 3.7, igraph 1.0.0 (Python) and 2.3.4 (R), NetworKit 11.2.2, graph-tool 3.9 and GAP Benchmark Suite revision 941462c7c42e.

## Hardware

A 24-core x86-64 desktop processor (8 performance cores and 16 efficiency cores) in a Linux container on a Windows host, 16.6 GB of memory for the main runs and 4.9 GB for the graph-tool run. Other workloads on the machine were paused during the main runs. Timings from a different machine will differ; ratios between tools are more portable than absolute times.

## Limits

Results are single runs of a fixed protocol on one machine, not a statistical sample. Default settings of each tool were used. Where two tools compute a measure with different conventions (see the measure pages), the measures are comparable in cost but not identical in output.

## Shared runner and hosted runs

The adapters and the runner in `bench/` (see `bench/README.md`) produce rows in the same format. One adapter per tool gives every tool the same command line, the same graphs (seeded generators and checked downloads, `bench/graphs.yaml`) and the same measure ids (`bench/measures.yaml`). Every (tool, graph, measure) runs in a fresh process; the time is the median of the repeats of the measure call after the graph is built, the memory is the peak resident memory above the process's resident memory before the graph was read, and a run that does not finish within the budget is killed and recorded as `over-budget`. The runner also records the wall time and the child's peak resident memory from the operating system, a short digest of each result (to notice a tool computing something different), and the environment (CPU, cores offered, memory, versions).

Two kinds of rows are kept apart and never combined in one table:

- Headline rows (`results.csv`): dedicated hardware, described in the section above, with other workloads paused.
- Hosted rows (`hosted.csv`, suite `hosted`) and hosted comparisons (`bench/results/hosted.md`, `hosted-ratios.csv`, `hosted-aa.csv`): the `bench` workflow runs on GitHub-hosted runners (4 cores, 16 GB) weekly, on request and when the runner changes. These are hosted-runner timings with intervals, not a defended scoreboard. One job holds every tool for one group of graphs (`bench/graphs.yaml` `groups`), so tools are compared on the same machine: each tool is started once per graph, loads it (the load answer is checked against the file), makes one warm-up call, then 7 timed calls in rounds whose order rotates (A B C, B C A, ...). The control tool runs twice as two separate subjects (an A/A pair); the spread of its ratio is the job's own noise. Ratios are the median time of a tool over the median time of the reference of its work class, with a 95% bootstrap interval over paired rounds; the band of a job is the larger of 10% and its median A/A half-width; a ratio is faster or slower when its whole interval clears the band ("wide interval" when the interval itself is wider than the band), within band when its whole interval lies inside it, and unresolved otherwise. Three replicate jobs per group run on three machines; the page shows the median of their ratios and an interval spanning all of theirs. Tools are compared only within one declared work class (`bench/measures.yaml` `work`); a tool whose result digest disagrees with the rest of its class, whose own clock disagrees with the runner's, or that uses more CPU than the threads it declares, is flagged and gets no ratio. The groups hold undirected and directed graphs (directed G(n, m) and directed R-MAT); on a directed graph every search follows out-arcs, closeness included (each tool's call is pinned to that direction, and the digest proves it), and the triad census (16 counts) is timed only after every tool's counts equal a brute-force census on small directed graphs (`bench/oracle.py`). Calls under 1 ms are repeated within one call to about 10 ms and marked. `hosted.csv` keeps the median seconds of each tool's samples (the last replicate) for the tables of this page, and `hosted-environments.json` the runner of each job; absolute times are not comparable with the headline rows. Hosted rows with status `error` mean the tool failed on that graph and measure.
