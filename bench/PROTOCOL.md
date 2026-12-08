# Session protocol, version 1

One protocol for every subject the timing runner (`bench/rounds.py`) measures: the tool adapters in
`bench/adapters` (served by `common.py`, `adapters/common.R` and `adapters/gapbs.py` with `--session`),
adapters from `--adapters-dir`, and candidate implementations passed with `--candidate DIR`.

## Process

The runner starts the subject's command once per (subject, graph), in its own process group, with the
thread variables set by the runner (`OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS`,
`RAYON_NUM_THREADS`, `NUMBA_NUM_THREADS`: the threads offered, 0 meaning every CPU offered). A candidate
gets a scrubbed environment (`PATH`, `HOME`, `LANG`, `TMPDIR`, the R library variables and the thread
variables only) and runs in its own directory. Requests are JSON lines on standard input; each gets
exactly one JSON line on standard output; standard error is the log. Lines on standard output that do
not start with `{` are ignored.

The runner, not the subject, takes the wall time of every request (`outer`), the CPU time of the
subject's whole process group over the request (from `/proc`, reaped children included) and its peak
resident memory; it applies the time limit per call and kills the process group when it is exceeded.
No reference value is ever computed in the subject's process.

## Messages

| Request | Fields | Answer |
|---|---|---|
| `hello` | `protocol` | `ok`, `name`, `version`, `protocol` (1), `entries` (measure ids, `load` included), `work` (optional: measure id to work class), `outside_clock` (optional: what the subject's own clock leaves out, if anything) |
| `load` | `path`, `format` (`netedge1`), `n`, `m`, `directed` (the edge file's own flag), `bytes`, `threads` | `ok`, `n`, `m`, `deg_sq` (sum over nodes of the squared count of edge endpoints), `deg_max`, `directed` (optional), on a directed graph `out_sq` (sum over nodes of the squared out-degree), `threads` used, `seconds` (build time) |
| `call` | `cell`, `entry`, `params`, `threads`, `repeats`, `keep`, optional `spec` (from the candidate's `entries.toml`) | `status` (`ok`, `unsupported`, `error`), `seconds` (one per repeat, the subject's own clock around the call only), `threads` used, `handle` when `keep` is true, `note` |
| `fetch` | `handle` | `ok`, `digest`: small deterministic numbers computed from the kept result, outside the clock |
| `calib` | none | `seconds` of an empty call (the adapter's own overhead) |
| `quit` | none | `ok`, then the process exits |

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

`rounds.py` writes one JSON line per (subject, graph, measure) with `schema: bench-cell/1`: job, run,
graph (name, n, m, sha256), entry, subject (name, adapter, role, version, outside_clock), status, work
class, `samples` (the subject's seconds per timed round, in round order), `outer` and `cpu` (the
runner's measurements per sample), `order` (position in each round), threads, repeats (`batched` when a
call under 1 ms was repeated to about 10 ms), the warm-up, the digest, memory and a note. A job line
(`kind: job`) carries the environment. Records never carry verdicts: `verdict.py` derives them.
