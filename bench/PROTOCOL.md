# Session protocol, version 1

One protocol for every subject the timing runner (`bench/rounds.py`) measures: the tool adapters in
`bench/adapters` (served by `common.py`, `adapters/common.R` and `adapters/gapbs.py` with `--session`),
adapters from `--adapters-dir`, and candidate implementations passed with `--candidate DIR`.

## Process

The runner starts the subject's command once per (subject, graph), in its own process group, with the
thread variables set by the runner (`OMP_NUM_THREADS`, `OMP_THREAD_LIMIT`, `OPENBLAS_NUM_THREADS`,
`MKL_NUM_THREADS`, `BLIS_NUM_THREADS`, `VECLIB_MAXIMUM_THREADS`, `NUMEXPR_NUM_THREADS`,
`RAYON_NUM_THREADS`, `NUMBA_NUM_THREADS`: the threads offered, 0 meaning every CPU offered). A job runs
in one thread mode: `one` (`--threads 1`) or `all` (`--threads 0`). In mode `one` the runner also holds
every subject to one CPU (the same CPU for all, set before the command starts and inherited by its
children), and reads the CPUs the subject's tasks may run on back after the timed rounds: a subject
that left the CPU is flagged. A candidate
gets a scrubbed environment (`PATH`, `HOME`, `LANG`, `TMPDIR`, the R library variables and the thread
variables only) and runs in its own directory. Requests are JSON lines on standard input; each gets
exactly one JSON line on standard output; standard error is the log. Lines on standard output that do
not start with `{` are ignored.

The runner, not the subject, takes the wall time of every request (`outer`), the CPU time of the
subject's processes over the request (from `/proc`, reaped children included), the CPU time the rest
of the machine spent over the same request (`foreign`: the machine's busy time from `/proc/stat` less
the subject's and the runner's own) and the memory of the warm-up call (below); it applies the time
limit per call and kills the process group when it is exceeded. No reference value is ever computed
in the subject's process. After every timed request the runner fetches the digest of its answer, outside
the clock, and holds each to the graph.

Memory is the runner's measurement, on the warm-up call of each measure: the resident memory of every
process of the subject's group, summed, read before the graph is loaded (`preload_mb`), before the
call (`base_mb`) and as a peak during it (`peak_mb`): the kernel's high-water mark of the subject's
main process, reset by the runner before the call, and the group sampled every 10 ms, whichever is
larger (`method` says which were available). `call_mb` is the peak above the memory before the call,
`above_preload_mb` the peak above the memory before the graph was read.

The memory before the graph is read after the subject was primed: it loads a graph of 40 nodes (directed as
the real one is) and makes each of its calls three times, then drops the graph's
leftovers (`forget`). What a subject imports, compiles or starts on first use is thus in no memory figure, for
every subject alike (`primed`). A subject whose kernel is a process of its own (`kernel: child` in its
`hello`) is sampled every 2 ms, over a request of a whole batch where a call is short (a sample taken while the process starts is not its peak), and
its record says whether a sample saw such a process (`kernel_seen`); without one there is no figure. That process
reads the graph itself, so both of its figures are the peak above the memory before the call, less what
the same program holds on the 40-node graph (`image_mb`); the wrapper's memory is not the tool's.

No figure holds what an earlier measure left: a subject with more than 1 MB resident beside its graph after `forget`
is started, primed and loaded afresh before the next measure's warm-up call.

The first call on a graph is part of the record (`first`): `seconds`, the runner's wall time of the
warm-up request, made after `forget`, so that a conversion of the graph for an engine is in it (`fresh`), and
`start`, the same for the first call in the process, on the 40-node graph: imports, compilation, thread
pools. The page shows the first beside the timed calls.

Before each graph the runner measures the machine's load over one second; above the limit (0.25 cores
of work that is not the runner's) it waits up to two minutes for a quiet second, and then refuses the
graph: a `refused` record, no cells, exit code 3 once the other graphs are done. The same holds for a
graph file whose sha256 is not the one pinned in `bench/graphs.lock`. After every answer of a timed
round the runner waits until the subject's processes use no CPU for 20 ms (at most a second; the
longest wait of a cell is its `settle`), so that threads still spinning after a call do not run into
the next subject's time.

## Messages

| Request | Fields | Answer |
|---|---|---|
| `hello` | `protocol` | `ok`, `name`, `version`, `protocol` (1), `entries` (measure ids, `load` included), `work` (optional: measure id to work class), `outside_clock` (optional: what the subject's own clock leaves out, if anything), `clock_resolution` (optional: the step of the subject's clock in seconds when it is coarse; a call shorter than 20 steps is flagged, not compared), `conversion` (optional: `cached` when the graph is converted for the engine on the first call and kept), `keeps` (optional: what calls keep beyond the converted graph and use again, in words), `forget` (optional: true when the subject answers `forget`), `collect` (optional: true when the subject answers `collect`), `kernel` (optional: `child` when each call runs in a process of another program) |
| `forget` | `only` (optional: `derived`, sent only to subjects that name something in `keeps`: drop that and nothing else) | `ok`: the subject has dropped what earlier calls kept with the graph and freed their memory; the next call is a first call on this graph. Asked only of subjects that say `forget`; the first call of the others is not published |
| `collect` | none | `ok`: the runtime has collected its garbage. Sent before every timed request, outside the clock, to subjects that say `collect`: a runtime that collects when its heap is full (R) otherwise makes some calls pay for the garbage of earlier ones. What a call collects while it runs stays in its time. The record holds how long it took (`collect`), and the page says so |
| `load` (may come again with another graph: the first is dropped) | `path`, `format` (`netedge1`), `n`, `m`, `directed` (the edge file's own flag), `bytes`, `threads` | `ok`, `n`, `m`, `deg_sq` (sum over nodes of the squared count of edge endpoints), `deg_max`, `directed` (optional), on a directed graph `out_sq` (sum over nodes of the squared out-degree), `threads` used, `seconds` (build time) |
| `call` | `cell`, `entry`, `params`, `threads`, `repeats`, `keep`, optional `spec` (from the candidate's `entries.toml`) | `status` (`ok`, `unsupported`, `error`), `seconds` (the subject's own clock around the call only: one per repeat, or one number, the mean of a batch timed with one pair of clock readings, which is what the adapters here send), `threads` used, `handle` when `keep` is true (the runner asks it of every call, timed or not: a subject cannot tell which one is checked), `note` |
| `fetch` | `handle` | `ok`, `digest`: small deterministic numbers computed from the kept result, outside the clock, that prove the work: the `keys` of one of the answers under `work: reference` of the measure (`measures.yaml`, and below); a cell without them is flagged `work-unproven` |
| `calib` | none | `seconds` of an empty call (the adapter's own overhead) |
| `quit` | none | `ok`, then the process exits |

### The digest: equal work is proved against the graph

A subject is not held to the other subjects but to the graph: before the timing the runner computes from
the edge file and `PATH.sources` what the answer must be (`bench/reference.py`) and records it with the
cell (`reference`). The rule is that no value of an answer can be zeroed or replaced without a flag. For a
measure with a value x(v) per node (nodes numbered from 0) the digest holds, not rounded:

- `sum`: the sum of x(v);
- `id_sum`: the sum of v x(v);
- `at_sources`: the list of x at the sources, in the order of `PATH.sources`;
- `form`: which answer it is, where the measure accepts several.

| Measure | x(v) | Also | `form` |
|---|---|---|---|
| `bfs` | depth from the first source, -1 when not reached | `reached` | |
| `components` | the smallest node id in the weak component of v | `components` | |
| `triangles` | triangles at v, or its local clustering coefficient (0 below two neighbours), in the simple undirected graph | | `counts`, `clustering` |
| `closeness` | along out-arcs, 0 when v reaches no other node; r nodes reached, s the sum of their distances: r / s, or (r / (n - 1)) (r / s) | | `reachable`, `wasserman-faust` |
| `pagerank` | of the power iteration (from the uniform vector, stopped when the sum of absolute changes is below n x 1e-6), or of the solved system | | `iterated`, `solved` |
| `betweenness` | over the shared sources, each ordered pair counted once, on an undirected graph too (double the values of a tool that halves them), not normalized | | |
| `triad_census` | (none) | `census`: the 16 counts in MAN order | |

Whole numbers must be equal. The others must be within the rounding of double precision
(`reference.<form>.rtol`, derived in `bench/reference.py`), and a solved PageRank within 1e-8 of each value.
A digest that misses is `unequal-work`; one that lacks a key is `work-unproven`; so is one where the right
answer is 0 throughout, as the triangles of a graph that has none. A fit (`work: agreement`) is held to the
tool's fit in standard errors.

The `load` answer is checked against the file: a subject whose `n`, `m` or `deg_sq` differs, or on a
directed graph whose `out_sq` differs (a graph read backwards or symmetrized), or whose `directed`
differs from the file's flag, is refused for that graph (status `wrong-graph`). The `directed` of the
request is always the flag in the file's header. A directed graph is searched along out-arcs unless
the measure's work class says otherwise; measures with `applies_to: directed` in `measures.yaml`
(the triad census) are asked on directed graphs only. Edge files are `NETEDGE1` (see `bench/README.md`) with
`PATH.sources`, the 16 seeded search sources every subject uses.

## Candidates

A candidate is a directory outside the repository (the example is `bench/example_candidate`, a plain
Python reference implementation):

```
candidate.toml   name, protocol = 1, cmd = [...] (run in the directory), threads, [limits], [work]
entries.toml     optional: measure id -> opaque call spec, sent as `spec` with each call
```

`[limits]` takes `max_edges` and `closeness_max_nodes_times_edges` (size gates). `[work]` declares the
work class of each entry; the names are those of `measures.yaml` `work`. Records carry the subject's
role (`tool`, `control`, `candidate`); `verdict.py export --tools-only` drops every candidate record,
so the publishable half never contains one.

## Records

`rounds.py` writes one JSON line per (subject, graph, measure) with `schema: bench-cell/1`: job, mode
(`one`, `all`), run, graph (name, n, m, sha256, whether pinned), `load` (the machine's load when the
graph was admitted), entry, subject (name, adapter, role, version, outside_clock), status, work
class, `samples` (the subject's seconds per call in each timed round, in round order), `outer`, `cpu`
and `foreign` (the runner's measurements of the same requests, per call), `order` (position in each
round), threads, `cpus_allowed` (the CPUs the subject's tasks may run on, read back), repeats
(`batched` when a call under 50 ms was repeated within one request to at least 50 ms, so that the
clock, thread and load checks have something to measure), the warm-up, the digest, `answers_checked` (how many answers of timed requests had their digest taken) and
`other_digests` (those that are not the first call's to the last digit), `single` (after the rounds, the time of a
call alone where the timed ones were batched), `rebuilt` (single calls in turn `with` what the subject names in `keeps` and `without` it), `reference` (what the graph says the digest must be), `first`, `memory` and a
note. A job line (`kind: job`) carries the labels of every replicate job planned for its group (`planned`), the commit of the code that ran (`+changes` when it differed), the environment, the mode, the CPU the subjects were held to
and the load limit; a `refused` line a graph that was not timed, and why. Records never carry
verdicts: `verdict.py` derives them, and `published.py` derives every published file from the
committed records and refuses records that lack a thread mode, load or memory, or give a verdict
between a tool that used one core and one that used several. A tool is clean on a graph and measure only when
every planned replicate is (`verdict.py join_replicates`).
