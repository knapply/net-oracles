# Shared benchmark runner

One command line for every tool, one runner, one results format (`data/benchmarks/results.csv`).

    pip install numpy pyyaml
    python3 bench/run.py --suite smoke --tools networkx --out /tmp/results.csv
    python3 bench/run.py --list          # adapters, suites, measures
    python3 bench/run.py --check         # adapters against measures.yaml

- `adapters/<tool>.py` (or `.R`): one adapter per tool. Run alone: `python3 bench/adapters/networkx.py --measure bfs --graph PATH --threads 1 --reps 3` prints one JSON line (tool, tool_version, measure, graph, threads, seconds list, peak_megabytes, status `ok|timeout|error|unsupported`, digest of the result).
- `measures.yaml`: measure ids, the label written to the CSV, repeats, and the call each adapter makes. `graphs.yaml`: suites of graphs (seeded generators; downloads pinned by sha256).
- `run.py`: builds the graphs, then runs every (tool, graph, measure) in a fresh process with a timeout; takes wall time and peak resident memory of the child from the operating system (rusage), the adapter's own measure-only times and memory above its pre-load baseline, the median of the repeats, the environment (CPU, cores offered, memory), and appends rows to `--out` (raw JSON lines next to it, or `--raw`).
- `--adapters-dir DIR` (repeatable): load more adapters from outside this repository; a same-named file overrides the one here.
- Graph files (`*.edges`): `NETEDGE1`, node count and directed flag (u64 each), then u32 pairs, little-endian. `PATH.sources` lists the 16 seeded search sources, so every language uses the same ones.
- `merge_hosted.py` and `.github/workflows/bench.yml`: hosted runs; see `data/benchmarks/method.md` and below.

## Interleaved timing: rounds, A/A, verdicts

    python3 bench/rounds.py --group g12 --rounds 7 --out cells.jsonl               # every tool, one machine
    python3 bench/rounds.py --graphs kron10 --tools networkx,pyigraph --candidate bench/example_candidate --out cells.jsonl
    python3 bench/verdict.py report cells.jsonl --page hosted.md --csv ratios.csv --aa-csv aa.csv
    python3 bench/verdict.py export --tools-only cells.jsonl -o tools.jsonl          # candidate records dropped
    python3 bench/selftest.py                                                         # timing-truth plants
    python3 bench/smoke.py --tool networkx                                            # one tool, both paths

- `rounds.py` starts every subject (each adapter, an A/A twin of the control tool, each `--candidate`) once per graph as a session (`PROTOCOL.md`), checks its load answer against the file, then per measure makes one warm-up call (its result fetched outside the clock for the digest) and `--rounds` timed rounds in rotated order (A B C, B C A, ...). Per sample it records the subject's own time, the runner's wall time of the request and the CPU time of the subject's process group. Graph groups (`graphs.yaml` `groups`) are sized for one hosted job each.
- `verdict.py` derives everything from the records: the timing-truth checks (clock, threads), equal work (the `work` declarations in `measures.yaml`; digests checked within a class), ratios to the class reference with 95% bootstrap intervals over paired rounds, the A/A interval, and the page `bench/results/hosted.md` (hosted-runner timings with intervals, never combined with the headline tables).
- `selftest.py` runs the plants in `plants/` (an honest subject, and subjects that misreport their clock, use more threads than they declare, do half the work, or read the wrong graph) and the example candidate; every lie must be flagged and the honest subjects must pass.
- `smoke.py` fails (with a GitHub error annotation) when a tool does not answer every measure `measures.yaml` documents for it; the `bench` workflow runs it per tool. `install.sh` installs tools on a hosted runner.
- Example candidate: `example_candidate/` (protocol 1 on its own, standard library only). `run.py --adapters-dir` keeps working, and `rounds.py` takes `--adapters-dir` too.

## Add a tool in one file

Checklist, for people and for language models:

1. Copy `adapters/_template.py` to `adapters/<tool>.py` (the file name is the adapter name; `tool` inside is the id in `data/tools.json`). For R, copy `adapters/igraph.R`.
2. Implement `version()`, `load(ctx)` (build the tool's graph from `ctx.edges`, an `(m, 2)` uint32 array; `ctx.n`, `ctx.directed`) and `threads(requested)` (0 means every CPU offered; return the number used).
3. Put one callable per measure in `calls`, `calls[id](G, ctx) -> digest dict` (the call is what is timed). Measure ids are the keys of `measures.yaml`. Leave out what the tool cannot do, or `raise NotImplementedError("why")`: that is recorded as `unsupported`, not as a failure.
4. Use the tool only through its public interface, and apply the conventions in `measures.yaml` (damping 0.85, tolerance 1e-6, at most 100 iterations; BFS from `ctx.sources[0]`; betweenness from `ctx.sources`).
5. Digest: small, deterministic numbers (counts, sums rounded to 6 digits with `sig`, `vec`) so tools can be compared; the runner warns when two tools differ on a shared key.
6. Add the call text per measure under the tool's name in `measures.yaml`, then `python3 bench/run.py --check` and `python3 bench/run.py --suite tiny --tools <tool> --out /tmp/t.csv`.
7. Name the tool in `data/tools.json` if it is not there, and run `python3 scripts/build.py --check`.

An adapter named like its tool (`networkx.py`) is fine: the template removes its own directory from `sys.path` so the real package is imported.
Adapters that need an extra interpreter read `BENCH_PYTHON_<NAME>` (for example `GRAPH_TOOL_PY` for graph-tool). Anything an adapter builds is cached next to the graph in `--prepare`, which is not measured.

## Statistical-model suite (statnet, RSiena)

    python3 bench/run.py --suite statnet-small --out /tmp/stat.csv      # R: network ergm latentnet tergm RSiena sand
    python3 bench/run.py --suite statnet-ladder --graphs gnm50,gnm100 --out /tmp/stat.csv

Model fits are measures with `model: true` in `measures.yaml`; they run on the graphs whose `model` (graphs.yaml) lists them under `tasks`. Datasets come from the R packages through `data/export_statnet.R` (Florentine marriage, faux.mesa.high, the Lazega collaboration network from `sand`, the Sampson monks panel, the RSiena s50 excerpt); the size ladder is uniform random graphs (`gnm50` to `gnm6400`, average degree 6) with an edges + gwesp(0.25) model. The van de Bunt freshmen data is not shipped in RSiena, so it is not run.

Seeds, burn-in, interval, sample size, iteration limits and RSiena's `nsub` and `n3` are fixed under `controls` in `measures.yaml`; the runner writes them with the model to `PATH.model`, which the adapters read. The digest of a fit has `coef` and `se` (term order) plus iteration counts; the runner compares two tools' fits as the largest coefficient difference in standard errors against `agreement` in `measures.yaml` (printed as `AGREEMENT` lines and stored in the raw file), not as equality. `--adapters-dir` may also hold `measures.overlay.yaml` (`calls: {measure: {tool: text}}`, `suite_tools: [names]`) to document the calls of extra tools and add them to the statnet suites. The ergm adapter records the number of MCMLE rounds and the nominal MCMC steps (rounds times burn-in plus sample size times interval).

## GitHub-hosted limits (as met by the `bench` workflow, December 2026)

- `ubuntu-latest` was Ubuntu 26.04: 4 cores, 15.7 GB of memory, about 88 GB of free disk (more than the 14 GB guaranteed; do not rely on it). The CPU model differs from job to job (AMD EPYC 7763, 9V74, 9V45; Intel Xeon 8573C, 6973P, 6975P), which is why ratios are only taken within one job.
- Job times with 7 rounds: g12 10 to 13 minutes, g14 19 to 24, g16 22 to 26, g18 8 to 10 (most cells are size-gated), statnet 12 to 15; a full run of 5 groups times 3 replicates took 26 minutes of wall time. Nothing came near the 6-hour job limit or the memory limit (at most about 1.3 GB in use at the end of a job), so larger groups fit; the per-call budget (60 s) and the cell budget (300 s for all rounds) are what bound a job.
- Free accounts run at most 20 jobs at once: 15 group jobs, 14 smoke jobs and the self-test queue a little.
- Kinks met and fixed: NetworkX's PageRank needs SciPy (was `error`); graphblas-algorithms and nx-parallel implement only some measures, and graphblas-algorithms runs OpenMP threads (now declared); the conda graph-tool environment restored from the cache failed once (now built fresh, about a minute); CRAN binaries of igraph need the system GLPK library; R's `proc.time` counts milliseconds only (now `Sys.time`); igraph's PageRank uses OpenMP threads, caught by the thread check (the Python adapter now keeps igraph to one thread); sna's closeness needs memory in n squared (now size-gated); the commit job failed once on a tool id (`nx_parallel`, fixed before this rework).
