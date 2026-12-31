# Shared benchmark runner

One command line for every tool, one runner, one results format (the columns of `data/benchmarks/results.csv`).

    pip install numpy pyyaml
    python3 bench/run.py --suite smoke --tools networkx --out /tmp/results.csv
    python3 bench/run.py --list          # adapters, suites, measures
    python3 bench/run.py --check         # adapters against measures.yaml

- `adapters/<tool>.py` (or `.R`): one adapter per tool. Run alone: `python3 bench/adapters/networkx.py --measure bfs --graph PATH --threads 1 --reps 3` prints one JSON line (tool, tool_version, measure, graph, threads, seconds list, peak_megabytes, status `ok|timeout|error|unsupported`, digest of the result).
- `measures.yaml`: measure ids, the label written to the CSV, repeats, and the call each adapter makes. `graphs.yaml`: suites of graphs (seeded generators; downloads pinned by sha256; `python3 bench/graphs.py downloads` fetches each and prints its sha256 against the pin).
- Directed graphs: `dgnm<S>` (directed G(n, m), exactly 8 x 2^S distinct arcs) and `dkron<S>` (R-MAT pairs read as arcs), S from 8 to 22; the edge file's flag is what `rounds.py` sends in `load`, and adapters build directed graphs from it. Searches follow out-arcs: closeness is pinned to the distances from each node along out-arcs in every tool (NetworkX's own closeness uses in-distances, so its adapter passes `reverse_view(G)`; python-igraph's default ignores direction, so its adapter passes `mode="out"`), and the digest's `unreached` and `unreached_id_sum` (nodes whose closeness is 0 or undefined) prove the direction within the work class. Group `d8` holds the small directed graphs (sna's triad census grows with n cubed and is size-gated above 600 nodes); `g12` to `g18` hold a `dgnm` and a `dkron` graph each.
- `triad_census` (directed graphs only): the 16 MAN counts in MAN order, 003 included, compared exactly across tools (`census`, `triads`); each tool's raw ordering is declared under `conventions` in `measures.yaml`.
- `oracle.py`: oracle first. On small directed graphs every subject's triad census must equal a brute-force census over every triple, and its closeness must leave unreached exactly the nodes without out-arcs; the `bench` workflow runs it before the timed rounds of each group and in the self-test. `tests/`: unit tests of the direction handling and the census digest (`python3 -m unittest discover -s bench/tests`).
- `run.py` (the quick look, the smoke test and the statistical models; nothing published is made from its rows): builds the graphs, then runs every (tool, graph, measure) in a fresh process with a timeout; takes wall time and peak resident memory of the child from the operating system (rusage), the adapter's own measure-only times and memory above its pre-load baseline (`peak_method` in the raw line says whether the peak is that of the call or, where the kernel's mark could not be reset, of the whole process), the median of the repeats, the environment (CPU, cores offered, memory, load, installed packages), and appends rows to `--out` (raw JSON lines next to it, or `--raw`). It refuses to start on a busy machine (more than 0.25 cores of other work; `--allow-busy` to run anyway), and a row during which the machine was busy is kept in the raw file as `refused-busy` and not written to the CSV.
- `graphs.lock`: the sha256, node and edge count of every generated graph (`python3 bench/graphs.py lock` prints the lines). A graph file that differs from its pin, or a generated graph without one, is refused (`--allow-unpinned` admits the second, never the first).
- `--adapters-dir DIR` (repeatable): load more adapters from outside this repository; a same-named file overrides the one here.
- Graph files (`*.edges`): `NETEDGE1`, node count and directed flag (u64 each), then u32 pairs, little-endian. `PATH.sources` lists the 16 seeded search sources, so every language uses the same ones.
- `published.py` and `.github/workflows/bench.yml`: hosted runs; see `data/benchmarks/method.md` and below. `results/hosted-cells.jsonl.gz` holds the records of the published hosted run; `python3 bench/published.py check` derives the page, the ratio and A/A tables, `data/benchmarks/hosted.csv` and `hosted-environments.json` from it again and fails on any difference.

## Interleaved timing: rounds, A/A, verdicts

    python3 bench/rounds.py --group g12 --rounds 7 --out cells.jsonl               # every tool, one machine
    python3 bench/rounds.py --graphs kron10 --tools networkx,pyigraph --candidate bench/example_candidate --out cells.jsonl
    python3 bench/verdict.py report cells.jsonl --page hosted.md --csv ratios.csv --aa-csv aa.csv
    python3 bench/verdict.py export --tools-only cells.jsonl -o tools.jsonl          # candidate records dropped
    python3 bench/selftest.py                                                         # timing-truth plants
    python3 bench/smoke.py --tool networkx                                            # one tool, both paths

- `rounds.py` starts every subject (each adapter, an A/A twin of the control tool, each `--candidate`) once per graph as a session (`PROTOCOL.md`), checks its load answer against the file, then per measure makes one warm-up call (its memory measured by the runner) and `--rounds` timed rounds in rotated order (A B C, B C A, ...). The digest of every answer, timed calls included, is fetched outside the clock. Per sample it records the subject's own time, the runner's wall time of the request, the CPU time of the subject's processes and the CPU time of everything else on the machine. Graph groups (`graphs.yaml` `groups`) are sized for one hosted job each.
- Thread modes: `--threads 1` is mode `one` (one thread each, every subject held to the same single CPU by a mask that the kernel then refuses to change (`hold.py`), and the hold read back), `--threads 0` mode `all` (every CPU offered). A job is one mode; ratios are taken within a mode only, and in mode `all` only between tools that used more than one core, as measured (`verdict.py MORE_THAN_ONE`); every table names its mode and the cores each tool used.
- Load: a graph is timed only after a second in which the rest of the machine used at most `--load-limit` cores (0.25); otherwise the runner waits `--quiet-wait` seconds and then refuses the graph (exit code 3). `--allow-busy` times it anyway, and `verdict.py` then flags every cell whose requests saw more than the limit (`busy-machine`): such a cell gets no ratio. After an answer the runner waits until the subject has come to rest (`settle` in the record; one that never does is `not-at-rest`), and all other subjects are stopped while one has a request (`PROTOCOL.md`, "One subject at a time").
- Published: `results/hosted.md` (the page), `results/hosted-ratios.csv`, `results/hosted-aa.csv` and `results/hosted-changes.json` (changes of rule that altered published verdicts without a new measurement), regenerated by every hosted run (artifact `hosted-comparisons`; committed on `main`).
- `verdict.py` derives everything from the records: the timing-truth checks (the subject's clock against the runner's: at most 3 ms or 5% of a request apart, and never more than 10% of a short one of fewer than 10,000 calls; CPU time against the declared threads; one thread and one CPU in mode `one`; the machine's load), equal work (the `work` declarations in `measures.yaml`; every digest held to what the graph says, `reference.py`), the join of the replicates (one that is unfinished or wrong leaves the tool without a ratio), ratios to the class reference with 95% bootstrap intervals over paired rounds, the A/A pairs, and the page `bench/results/hosted.md` (hosted-runner timings with intervals). The band of a job and mode is the largest of 10%, the median A/A half-width and the 95th percentile of how far the A/A ratios are from 1 (the largest, with fewer than 20 pairs); the page states per job how many A/A intervals hold 1 and how many A/A pairs the band would still call faster or slower.
- `selftest.py` runs the plants in `plants/` (an honest subject, and subjects that misreport their clock by half, by double or by 15%, use more threads than they declare on long and on 5 ms calls, lift the one-CPU hold for good or inside each call, work between their calls in a thread or a daemon, never rest, continue the subjects that were stopped, wait for the disk, hide memory in a child that ends at once, do half the work, do the whole of it only on the first call or only for the last of a batch, read the wrong graph, read a directed graph backwards, or search it as if it were undirected), a planted busy machine (two processes burning CPU: the graph must be refused, and with `--allow-busy` every cell flagged), a graph file changed by one byte (refused), a subject that remembers that a graph is connected, as igraph does (its components must cost it a search every time), a subject that keeps its answers (in memory, in files, worked out after the load, or built in), one that works when its answer is fetched, each time or the first time only, one that explains a shaved clock in words, one that is slow until its batch is sized, 96 MB in a process that left the group or in a daemon, calls that hold 96 MB in the subject and in a child process (both measured, and not counted to the next call), and the example candidate; every lie must be flagged and the honest subjects must pass. `tests/test_fairness.py` and `tests/test_alone.py` plant the same faults in the rules themselves.
- `smoke.py` fails (with a GitHub error annotation) when a tool does not answer every measure `measures.yaml` documents for it; the `bench` workflow runs it per tool. `install.sh` installs tools on a hosted runner.
- Example candidate: `example_candidate/` (protocol 1 on its own, standard library only). `run.py --adapters-dir` keeps working, and `rounds.py` takes `--adapters-dir` too.

### A candidate of your own

`runner/JUDGE_YOUR_LIBRARY.md` ("Time it") goes through it once from the directory to the ratio. In short:

- Pass its directory with `--candidate`, and a tool with `--tools` that declares the same work: a ratio is taken within one work class (`work` in `measures.yaml`; the table under "What the next hosted run must record" names the tools of each).
- `--threads 1` and `--threads 0` are two runs. The first is the one for a library that uses one core.
- `verdict.py report` prints one `CANDIDATE` line for each graph and measure: the median of the timed calls with the fastest and the slowest, the memory before the graph was read (the baseline) and what the peak of a call was above it, the ratio to the reference with its interval and verdict, or why there is none.
- `--csv ratios.csv` writes the same as a table, a row for each subject. `--page` writes the page with the candidate in its tables; such a page says at its head that it is no published one. The published page is made from records without candidates (`export --tools-only`).

## Add a tool in one file

Checklist, for people and for language models:

1. Copy `adapters/_template.py` to `adapters/<tool>.py` (the file name is the adapter name; `tool` inside is the id in `data/tools.json`). For R, copy `adapters/igraph.R`.
2. Implement `version()`, `load(ctx)` (build the tool's graph from `ctx.edges`, an `(m, 2)` uint32 array; `ctx.n`, `ctx.directed`) and `threads(requested)` (0 means every CPU offered; return the number used).
3. Put one callable per measure in `calls`, `calls[id](G, ctx) -> digest dict` (the call is what is timed). Measure ids are the keys of `measures.yaml`. Leave out what the tool cannot do, or `raise NotImplementedError("why")`: that is recorded as `unsupported`, not as a failure.
4. Use the tool only through its public interface, and apply the conventions in `measures.yaml` (damping 0.85, tolerance 1e-6, at most 100 iterations; BFS from `ctx.sources[0]`; betweenness from `ctx.sources`).
5. Digest: the numbers that prove the work (`bench/PROTOCOL.md`, "The digest"): `node_digest(values, ctx)` for a value per node, `part_digest(labels, ctx)`, `closeness_digest(values, ctx, form)`, `betweenness_digest(values, ctx)` (undoes the two usual normalizations). They are compared with what the graph says (`bench/reference.py`); a cell that differs, or proves nothing, gets no ratio. Return a function from the call, so that the digest is computed outside the clock.
6. Add the call text per measure under the tool's name in `measures.yaml`, then `python3 bench/run.py --check` and `python3 bench/run.py --suite tiny --tools <tool> --out /tmp/t.csv`.
7. Name the tool in `data/tools.json` if it is not there, and run `python3 scripts/build.py --check`.

An adapter named like its tool (`networkx.py`) is fine: the template removes its own directory from `sys.path` so the real package is imported.
Adapters that need an extra interpreter read `BENCH_PYTHON_<NAME>` (for example `GRAPH_TOOL_PY` for graph-tool). Anything an adapter builds is cached next to the graph in `--prepare`, which is not measured.

## Statistical-model suite (statnet, RSiena)

    python3 bench/run.py --suite statnet-small --out /tmp/stat.csv      # R: network ergm latentnet tergm RSiena sand
    python3 bench/run.py --suite statnet-ladder --graphs gnm50,gnm100 --out /tmp/stat.csv

Model fits are measures with `model: true` in `measures.yaml`; they run on the graphs whose `model` (graphs.yaml) lists them under `tasks`. Datasets come from the R packages through `data/export_statnet.R` (Florentine marriage, faux.mesa.high, the Lazega collaboration network from `sand`, the Sampson monks panel, the RSiena s50 excerpt); the size ladder is uniform random graphs (`gnm50` to `gnm6400`, average degree 6) with an edges + gwesp(0.25) model. The van de Bunt freshmen data is not shipped in RSiena, so it is not run.

Seeds, burn-in, interval, sample size, iteration limits and RSiena's `nsub` and `n3` are fixed under `controls` in `measures.yaml`; the runner writes them with the model to `PATH.model`, which the adapters read. The digest of a fit has `coef` and `se` (term order) plus iteration counts; the runner compares two tools' fits as the largest coefficient difference in standard errors against `agreement` in `measures.yaml` (printed as `AGREEMENT` lines and stored in the raw file), not as equality. `--adapters-dir` may also hold `measures.overlay.yaml` (`calls: {measure: {tool: text}}`, `suite_tools: [names]`) to document the calls of extra tools and add them to the statnet suites. The ergm adapter records the number of MCMLE rounds and the nominal MCMC steps (rounds times burn-in plus sample size times interval).

## What the next hosted run must record

It has to hold every group: its records are `bench-cell/2`, and `published.py` refuses them beside older ones (`PROTOCOL.md`, "What a full run leaves").

A measure has ratios when the records of at least two tools prove the same work on the same kind of cores. The records of run 52308335562 do that for all seven measures below; the adapters send, and `rounds.py` records, what that needs: the digest named below, the `reference` beside it, the CPU time of requests of at least 50 ms, and `first`, `memory` (`primed`, `kernel_seen`) and the `commit`. `smoke.py` fails a tool whose answer is not the reference's or proves nothing, so a run that passes brings these back:

| Measure | Digest | Tools that can be compared |
|---|---|---|
| `bfs` | depths: `reached`, `sum`, `id_sum`, `at_sources`; gapbs: `reached`, after its verifier passed | networkx, pyigraph, networkit, graphtool, graphblas, igraph, gapbs |
| `components` (on the graph with a lone node more) | smallest node of each part: `components`, `sum`, `id_sum`, `at_sources`; gapbs: `components`, verified | pyigraph, networkit, graphtool, igraph, sna, gapbs; networkx and nx_parallel (the number alone) with each other |
| `pagerank` | `sum`, `id_sum`, `at_sources`, `form` | pyigraph and igraph (solved); networkx and graphblas (iterated) |
| `triangles` | the same, `form` counts or clustering | networkx, graphblas, nx_parallel, pyigraph, igraph; networkit and graphtool on undirected graphs |
| `betweenness` | `sum`, `id_sum`, `at_sources` | networkx, nx_parallel, pyigraph, graphtool |
| `closeness` | the same, `form` | networkx, networkit, pyigraph, igraph, graphtool |
| `triad_census` | `census` | networkx, pyigraph, igraph, sna |

What no run can bring back as things stand:

- networkit's betweenness (draws its own sources) and gapbs's (draws its own, divides the scores by the largest).
- networkit's, graphtool's and gapbs's PageRank: each stops by a rule of its own, and nothing else runs under that rule.
- gapbs's triangles: one total for the graph, a class of its own.
- sna's closeness: it is 0 for a node that does not reach every other, so it proves less than the other tools' values, and sna has a class of its own.
- igraph for R has no betweenness from given sources.
- Triangles on graphs that have none (`road8`): a right 0 shows no work.
- gapbs on small graphs: its timer counts in steps of 10 microseconds, so calls under 0.2 ms have no ratio.
- The fits (ergm, latentnet, tergm, RSiena) and the building of a network object: one tool each.
- A tool in mode `all` that is the only one of its measure to use several cores, or that uses one (its ratio is in mode `one`).

`definitions.py --cache DIR` computes the references a second time from the definitions of the measures and writes `results/reference-definitions.json`; run it when a graph or a measure is added. `reference.py --group G` computes what the answers must be once per graph, in the workflow's `references` job; the group jobs take the files and compute nothing.

## GitHub-hosted limits (as met by the `bench` workflow, December 2026)

- `ubuntu-latest` was Ubuntu 26.04: 4 cores, 15.7 GB of memory, about 88 GB of free disk (more than the 14 GB guaranteed; do not rely on it). The CPU model differs from job to job (AMD EPYC 7763, 9V74, 9V45; Intel Xeon 8573C, 6973P, 6975P), which is why ratios are only taken within one job.
- Job times with 7 rounds (runs 47657431804 and 47660415391): g12 9 to 13 minutes, g14 19 to 31, g16 22 to 27, g18 8 to 10 (most cells are size-gated), statnet 12 to 15; a full run of 5 groups times 3 replicates took 26 to 31 minutes of wall time. Closeness on the scale-16 graphs and the latent space fit on faux.mesa.high run out of the per-call budget and are recorded as `over-budget`. Nothing came near the 6-hour job limit or the memory limit (at most about 1.3 GB in use at the end of a job), so larger groups fit; the per-call budget (60 s) and the cell budget (300 s for all rounds) are what bound a job.
- Since 22 December 2026 a job runs its group in both thread modes and repeats calls under 50 ms to 50 ms requests: d8 took 4 minutes per mode and g12 20 minutes per mode (run 50986781834), about twice the time per mode of the figures above, so about four times per job; still far from the job limit.
- Run 51388136035 (23 December 2026, both modes, every measure): d8 9 to 10 minutes per job, g12 41 to 43, g14 103 to 113, g16 68 to 72, g18 45 to 59, statnet 25 to 26, of 340 allowed. What has come since costs little there: calling everything on the 40-node graph takes the nine tools together 2.2 s of CPU time per graph and mode. The references (`reference.py`) are computed in a job of their own, once per graph: about 5 s of CPU time for all of g12, 45 s for g14, 4 minutes for g18 and 9 minutes for g16, 8 of them closeness on road16, measured on a loaded machine (limit 60 minutes).
- Run 51677195660 (24 December 2026, d8 and g12, one replicate, every answer proved, memory taken anew per measure): d8 13 minutes, g12 46. Taking the digest of every timed answer, the single calls and the calls without what graphblas keeps came after it.
- Run 52308335562 (28 December 2026, all six groups, both modes, three replicates, one subject at a time, a candidate beside the tools): d8 16 to 21 minutes per job, g12 49 to 57, g14 134 to 142, g16 81 to 88, g18 77 to 89, statnet 27 to 32, of 340 allowed; the references took at most 3 minutes 20 seconds; 2 hours 38 minutes from the first job to the last.
- The converter of the GAP suite takes the largest node id that has an edge for the last node, so kron14 and dkron14 lost their last node, which has none (found on 24 December 2026, when `cc` was held to the graph: 3,866 components for 3,867). The adapter now gives the serialized graph all its nodes; the gapbs times of these two graphs published before run 52308335562 were for 16,383 of 16,384 nodes.
- Free accounts run at most 20 jobs at once: 15 group jobs, 14 smoke jobs and the self-test queue a little.
- Kinks met and fixed: NetworkX's PageRank needs SciPy (was `error`); graphblas-algorithms and nx-parallel implement only some measures, and graphblas-algorithms runs OpenMP threads (now declared); the conda graph-tool environment restored from the cache failed once (now built fresh, about a minute); CRAN binaries of igraph need the system GLPK library; R's `proc.time` counts milliseconds only (now `Sys.time`); igraph's PageRank uses OpenMP threads, caught by the thread check (the Python adapter now keeps igraph to one thread); sna's closeness needs memory in n squared (now size-gated); the commit job failed once on a tool id (`nx_parallel`, fixed before this rework).
