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
in the subject's process.

Memory is the runner's measurement, on the warm-up call of each measure: the resident memory of every
process of the subject's group, summed, read before the graph is loaded (`preload_mb`), before the
call (`base_mb`) and as a peak during it (`peak_mb`): the kernel's high-water mark of the subject's
main process, reset by the runner before the call, and the group sampled every 10 ms, whichever is
larger (`method` says which were available). `call_mb` is the peak above the memory before the call,
`above_preload_mb` the peak above the memory before the graph was read.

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
| `hello` | `protocol` | `ok`, `name`, `version`, `protocol` (1), `entries` (measure ids, `load` included), `work` (optional: measure id to work class), `outside_clock` (optional: what the subject's own clock leaves out, if anything), `clock_resolution` (optional: the step of the subject's clock in seconds when it is coarse; a call shorter than 20 steps is flagged, not compared) |
| `load` | `path`, `format` (`netedge1`), `n`, `m`, `directed` (the edge file's own flag), `bytes`, `threads` | `ok`, `n`, `m`, `deg_sq` (sum over nodes of the squared count of edge endpoints), `deg_max`, `directed` (optional), on a directed graph `out_sq` (sum over nodes of the squared out-degree), `threads` used, `seconds` (build time) |
| `call` | `cell`, `entry`, `params`, `threads`, `repeats`, `keep`, optional `spec` (from the candidate's `entries.toml`) | `status` (`ok`, `unsupported`, `error`), `seconds` (the subject's own clock around the call only: one per repeat, or one number, the mean of a batch timed with one pair of clock readings, which is what the adapters here send), `threads` used, `handle` when `keep` is true, `note` |
| `fetch` | `handle` | `ok`, `digest`: small deterministic numbers computed from the kept result, outside the clock, among them a `check` key of the measure (`measures.yaml`); a cell without one is flagged `work-unproven` |
| `calib` | none | `seconds` of an empty call (the adapter's own overhead) |
| `quit` | none | `ok`, then the process exits |

Betweenness is held to the graph itself: the runner computes from the edge file and `PATH.sources` what
the digest must hold, and records it with the cell (`reference`, `bench/reference.py`). The digest needs
three things, in full double precision, not rounded, not normalized and with every ordered pair (s, t)
counted once, on an undirected graph too (double the values of a tool that halves them):
`pair_sum`, the sum over all nodes, which must be the sum of d(s, t) - 1 over the sources s and the nodes
t != s they reach; `id_sum`, the sum of each value times its node's id; and `at_sources`, the list of the
values at the sources, in the order of `PATH.sources`. Each must be within `reference.rtol` of the
recorded number (8 (n + arcs + 16) 2^-53, the rounding of the sums in double precision). A digest that
misses is `unequal-work`, which includes a run from other sources; one without the three is
`work-unproven`.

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
clock, thread and load checks have something to measure), the warm-up, the digest, `reference` (betweenness: what the graph says the digest must be), `memory` and a
note. A job line (`kind: job`) carries the environment, the mode, the CPU the subjects were held to
and the load limit; a `refused` line a graph that was not timed, and why. Records never carry
verdicts: `verdict.py` derives them, and `published.py` derives every published file from the
committed records and refuses records that lack a thread mode, load or memory, or give a verdict
between unequal thread counts.
