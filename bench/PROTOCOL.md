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
children). A mask alone would be the subject's to lift, so a filter in the kernel (seccomp, `hold.py`) refuses every later
change of it, to the subject and to all it starts, whatever its session; it needs no privilege and cannot be taken off (`hold: filter` in the job
record; on a kernel without it `hold: mask`, which `published.py` refuses). Two checks stand behind it: the CPUs the subject's tasks may run on are read
back after the timed rounds (`not-pinned`), and its CPU time may not be more than one core gives (`threads-exceed`). In both modes no program that a subject
starts gains rights by it (no_new_privs, so no `sudo`), and a subject ends when the runner does, however that ends. A candidate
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
`hello`, and named under `kernel_programs` in `measures.yaml`) is sampled every 2 ms, over a request of a whole batch where a call is short (a sample taken while the process starts is not its peak), and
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

### One subject at a time

All subjects of a graph stay alive through its rounds, but only the one that has a request may run. Before a request to another the runner stops (SIGSTOP, which no process can catch)
every process of the one before: its group, its descendants in other groups and sessions, and those whose own parent has ended, which the kernel hands to the runner. It looks until a
second look finds no process that is new or not stopped. Then it continues the next subject and waits until that one uses no CPU, so that a timer that ran out meanwhile is not in its time. After every timed
request it looks at the processes it had stopped: `alone` in the record holds the number of the other subjects and the most of their processes found able to run (`awake`). Any
is `not-alone`, which the page shows in Verdict, and the cell has no ratio. Until 28 December 2026 the others were left running. A subject that worked 10 ms in every 48 between its calls
then slowed the tool it was compared with by a fifth and was called faster than its own code, with no flag.

Being stopped costs a subject nothing that could be measured: over 150 pairs of requests in random order, on a loaded machine, the time after a stop against the time after the same wait without one was
1.000 for NetworkX and 1.003 for igraph (medians, a search of kron12 repeated to 33 and 24 ms).

Stopped subjects keep their memory. The least the machine had left after a timed request is in the record beside what it has (`machine_mb`); under a tenth is `short-of-memory`.
The pages a timed request had to wait for from a disk are counted too (`faults`); `paged` when most requests of a cell waited for one.

A subject that still uses CPU a second after an answer is `not-at-rest`: it has no ratio, because it may be doing its work off the clock.

## Messages

| Request | Fields | Answer |
|---|---|---|
| `hello` | `protocol` | `ok`, `name`, `version`, `protocol` (1), `entries` (measure ids, `load` included), `work` (optional: measure id to work class), `outside_clock` (optional: what the subject's own clock leaves out, if anything; a note for the reader that lifts no check), `clock_resolution` (optional: the step of the subject's clock in seconds when it is coarse; a call shorter than 20 steps is flagged, not compared), `conversion` (optional: `cached` when the graph is converted for the engine on the first call and kept), `keeps` (optional: what calls keep beyond the converted graph and use again, in words; never an answer), `forget` (optional: true when the subject answers `forget`), `collect` (optional: true when the subject answers `collect`), `kernel` (optional: `child` when each call runs in a process of another program; believed only of the adapters under `kernel_programs` in `measures.yaml`) |
| `forget` | `only` (optional: `derived`, sent only to subjects that name something in `keeps`: drop that and nothing else) | `ok`: the subject has dropped what earlier calls kept with the graph and freed their memory; the next call is a first call on this graph. Asked only of subjects that say `forget`; the first call of the others is not published |
| `ready` | `entry` | `ok`, `seconds`: the subject has built the form of the graph that this call takes (NetworkX: the reverse for closeness, the undirected copy for triangles, on directed graphs). Sent before a cell and after each new graph, outside the clock and before the memory of the call is marked, only to the adapters under `other_forms` in `measures.yaml` that name the entry in `forms` of their `hello`; the word of any other subject for it changes nothing. The record holds how long it took (`ready`) |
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

## An answer has to be worked out

A timed call repeats a call the subject has already answered. The digest shows that the answer is right, not that it was worked out again,
and a subject that hands out its first answer got a ratio of 1/75 and no flag under the rules before 26 December 2026. So after the rounds of a
cell the runner has each subject, in the same session, load the same graph under other node names (node v becomes v xor a random mask, below the largest power of two that fits;
the sources move with their nodes, the file keeps its name) and sends one call as soon as the load is answered. This is done for up to 3 copies or 2 seconds. The masks are
drawn anew for each cell of each run. The work is the same, imports and compiled code are warm, and no answer kept as it was given is right. What the digest must
be follows exactly from the first graph's reference. The triad census is the same under any names: a table of censuses by the numbers of nodes and arcs and the sums of the degrees
answered every copy and got a ratio of 1/30,000 with no flag, until each of its copies had 4 pairs of arcs, drawn at random, exchanged as well (a → b, c → d become a → d, c → b). Every node keeps
its arcs in and out and the work is the same, but the counts are others; the reference is corrected over the triples that the exchange touches (`reference.py`, `exchanged`). Two things are read from it:

- the answer: one that belongs to another graph is `unequal-work (on the same graph under other names: ...)`, or `(on the same graph with a few pairs of arcs exchanged: ...)`;
- the time: F, the shortest of these calls, against S, a call alone on the graph it knew. `kept-answer` when F - S is over 4 S + 3 ms, or over
  both 20 S and 1 ms.

The first call on the graph itself (`first`) cannot serve for this. In the committed records it took up to 238 times a timed call in honest tools
(a process pool starting, SciPy being imported). On renamed copies honest tools stay well under the limits: in 4,754 cells of a hosted run (quiet machines, 256 to
262,144 nodes, both modes, 9 tools and the example candidate, without the two tools named below) the nearest reached 68% of one (graph-tool's components, 16 ms against 3.7 ms), the next 53%; the cells of a loaded machine
came as near as 9.5 ms against 2.5 ms. An instant answer to a call worth more than about 1 ms is over the second limit; what gains less than that
is left to the rule below on `faster`. `unseen_ratio` in `results/hosted-ratios.csv` gives the ratio of the two F beside the ratio of the timed calls.

One pattern was found by it: igraph's components. igraph remembers with a graph that it is connected, and answers the next call without a search (65,536
nodes: 25 ms, then 2 ms from Python, 23 ms, then 0.6 ms from R 2.3.4; a copy of the graph remembers too). That is a sound feature, but its repeated calls do not time the
work, and as the reference of the measure it would have made every other tool look slow. Components are therefore timed, for every tool alike, on the graph with one node more that has no edge
(`lone_node` in `measures.yaml` and in the record, whose `reference` counts it): such a graph is never connected, nothing is there to be remembered, and every call is
a search. On it each call of igraph takes what its first call on the connected graph takes (measured on 4,096 and 65,536 nodes, directed and not). The other way, loading the graph afresh before
every timed call, was not taken: calls under 50 ms could no longer be timed in batches, which the clock, core and load checks need, and the first call after a load is one with cold caches. No other
measure shows the pattern: besides igraph's components and graphblas (below), no tool's F is over 1.5 S in the median of a measure's cells except for calls under 1 ms.

What a subject may keep. Structure of the graph may be kept between calls, but a subject builds it in `load`, or pays for it in F.
One backend converts the graph on its first call and is named for it (`conversion` in `measures.yaml`). It took up to 265 S (1.2 s on 65,536 nodes), and its F may exceed S by as much as its load took, and the limit
above. A word in `keeps` or `conversion` of the `hello` buys nothing. Under these limits a subject could still
keep something and gain: `faster` and `slower` are therefore said only where F of the two tools agrees with them, and the ratio is `unresolved` otherwise (not asked of the named backend, whose F is a conversion).

Work left to the fetch. A subject can answer a call at once and do the work when its digest is asked for, off the clock. How long an honest digest takes depends on the
machine, the language and the number of nodes, so it is held to the subject's own: after the renamed copies the subject answers up to 5 calls on a graph with as many nodes and the same sources, but
no edges except a ring through the sources (`blank`: the times of these fetches). The digest is as long there and nearly nothing is left to work out. `late-work` when the fetch,
the shortest of the timed rounds or of the renamed copies, whichever is longer, takes more than all of these beyond the median of `blank`: as much again, 0.5 ms, and half a call.
The copies count because a subject may keep what it worked out in the first fetch. A plant that does so, and one that works in every fetch, are caught in `selftest.py`: on 1,024
nodes one betweenness took 7.9 ms to hand over on a fast hosted machine, under the fixed limit that was the only rule before, and four times what it takes on the blank graph.
The machine would have to be 12 times as fast before this one missed it. Honest adapters (7 tools and the example candidate, 7 measures and graphs of 256 to 65,536 nodes on a loaded machine): the nearest was
igraph's search from Python, whose depths are put in order in the digest: 0.56 ms more than its 0.55 ms, and 16% of its call; no other had both 0.5 ms and as much again.
The fixed limit stays as a ceiling, 5 ms and 4 us per node, for a subject that is slow on the blank graph on purpose.
Below these limits the time is counted all the same: what the fetch on a copy takes beyond twice the median of `blank` (or beyond the longest of `blank`, if that is less) is added to F before
`faster` and `slower` are held to F.

The clock is the runner's to check. A subject's own time may not leave out more than 3 ms or 5% of a request (`time-outside-clock`), whatever `outside_clock` says, and of a request under 30 ms no more
than 10%: a subject that is slow until its calls are found long enough to go one to a request could otherwise hide a call of 3 ms whole (6,481 hosted cells: at most 2.3% of any request, and none was shorter than 28 ms). A request of 10,000 calls, the most that are sent, keeps the 3 ms: its calls take under 5 us each, handing over its answer is a fifth of a request of 1 ms, and 3 ms are 0.3 us of a call. The one adapter
that must leave more out is `gapbs`: its program reads its graph file in every request, up to 54 ms in the committed records, against kernels of 10 us and more. It is
named under `kernel_programs`, and its clock is held to the runner's in another way: requests of r and 2 r repeats are sent in turn, start and reading cancel, and one
more call may not cost the runner more than 1.15 times what the program reports of the same requests, plus one step of its clock (`clock-short`). The same requests, because a call of the rounds
may be another by a quarter: held to the median of the rounds, 5 of 455 hosted cells of 0.2 ms and more were over the limit, each in one replicate of three, while 90% lay between 0.94 and 1.04. Of the same requests the two clocks agree within 1% in 9 of 10
cells of 0.5 to 190 ms and within 8% in the tenth, on a loaded machine.

| What a subject might do | What sees it |
|---|---|
| keep its answers, also across `forget` | `kept-answer` |
| keep them across processes, in files or a daemon | `kept-answer`: the masks are new in every run |
| know the benchmark's graphs and hold their answers as they are | `unequal-work` on the copy, or `kept-answer` if it falls back to working; not the number of components alone (below) |
| work ahead after its answer to `load`, while the clock is off | `kept-answer`: on the copy the call follows the load at once |
| work when the digest is fetched, each time or the first time | `late-work`: held to its own digest of an answer that needed no work; under that limit, counted for `faster` and `slower` |
| be slow until its batch is sized, then leave most of a short request out of its clock | `time-outside-clock`: at most 10% of a request of fewer than 10,000 calls |
| lift its CPU mask, for good or inside a call | the kernel refuses; behind that `not-pinned` and `threads-exceed` |
| do its work in a daemon, so that its own tree shows no CPU time | counted to it, ended or not, and `left-group` |
| work while another is timed, itself, in a child, in another session or in a daemon | it is stopped; `not-alone` if not |
| continue the others, which were stopped | `not-alone` in its own cell; they are stopped again before the next request |
| never rest | `not-at-rest` |
| hold memory in a child process | counted, with the group |
| hold it in a child that ends before a sample sees it | no memory figure where what the ended children had touched (their page faults) is over twice the figure and 16 MB more (`unseen_mb`) |
| set back the kernel's mark of its own peak | no memory figure, when a sample saw more than the mark says (`unmarked`) |
| hold it in a process that left the group, or a daemon it starts | `left-group` |
| call itself a wrapper, so that its own memory is left out | not believed outside `kernel_programs` |
| free its memory before the reading | the kernel's high-water mark holds the peak of the main process |
| take memory only after the measured call | no memory figure when the timed calls took over twice as much and 16 MB more, in any process of the group, ended ones included (`rounds_mb`) |

What no check here can see:

- small work. An answer kept that saves under 1 ms, or up to 3 ms and 4 times the call, is not flagged, nor is work left to the fetch under the limits above: 0.5 ms, one digest of the subject's own, or half
  a call, whichever is most. On a faster machine more work is that small. It is not claimed as speed: `faster` and `slower` are said only if they hold for F with the late part added, on any machine. What is left is the size of a ratio, which such a gain can overstate
  (`unseen_ratio` stands beside it), and work in the fetch shorter than the subject's own digest (about 0.2 ms on 1,024 nodes, 4 ms on 65,536 from Python), which is in no figure;
- work left to the fetch by a subject that takes as long on the blank graph on purpose, up to 5 ms and 4 us per node;
- up to 3 ms of a request, or 5%, that a subject's own clock leaves out: at most 6% of a request of 50 ms, which most are, and 10% of any, or 0.3 us of a call that takes under 5 us;
- a subject that works its answers out during `load`, before it answers. That is time the user waits, and it is recorded: `load` is a measure of its own, and `unseen` holds the load of every copy;
- a process that is no descendant of the subject: a server or daemon that ran before the job started, or one that a service of the machine (a container service, a job scheduler) starts at the subject's
  request. It is not found, so it is neither stopped nor held to a CPU, and `awake` does not count it: `alone` speaks only of the processes the runner knows. Its CPU time is in `foreign`, so it is
  `busy-machine` above the limit of 0.25 cores, and below that nothing shows it. Its memory is in no figure. A server that the subject starts itself, in whatever session, is found, stopped with it, and flagged `left-group`;
- other work of the machine under 0.25 cores in the mean of a cell. It falls on all subjects alike, because none of it can be theirs (but for the line above);
- what one subject leaves behind in the hardware for the next: caches it filled, a processor it heated or slowed (frequency), and the memory it holds while stopped as far as a tenth of the machine's is left. The subject before is
  the same in every round, except for the one that opens it; no effect was found (`data/benchmarks/method.md`, limitation 6);
- a subject that attacks the others or the runner. It runs as the same user, so it can end their processes, change their settings (in mode `all` their CPU masks too), read and write their memory and the files of the cache, the references among them.
  Run as root it can also move itself between the cpusets of the machine and empty the page cache. A candidate's code has to be read for this too, and a machine that judges a stranger's is best thrown away after;
- CPU time of children that a subject has the kernel discard (SIGCHLD ignored): it is in `foreign`, not in the subject's cores. In mode `one` they are on its one CPU all the same;
- memory in children that end between two samples, if it is taken in huge pages (one fault for 2 MB) or if the children are discarded as above; and a peak of the subject's own process between two samples if it then sets back the kernel's mark. To touch 96 MB took one
  process 22 ms in huge pages and 46 ms in small ones (the shortest of 15, on a loaded machine), and samples are 10 ms apart, so tens of MB can be missed this way, not hundreds;
- memory in a file system held in memory, or in the page cache and not mapped; a memory-mapped file counts as far as it is resident;
- a peak of under 10 ms in a child process that lives on: the marks of all processes are added up, and the figure is withheld only where that sum is over twice the figure and 16 MB more;
- a subject written against this very check: it could keep the first graph, find from the sources how the names were changed, and rename its old answer, or correct an old census by the arcs
  exchanged. The graphs are public and so are their answers: no check here proves that an answer was worked out, and a candidate's code has to be read for it;
- the number of components kept by a subject that gives nothing else (`the number of weak components`, a work class of its own): names do not change it, and an exchange of arcs seldom does;
- the model fits: they have no renamed copy. Each is the only tool of its measure today and has no ratio.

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

`schema` names the way of measuring as well as the fields. It is `bench-cell/2` since 28 December 2026: subjects stopped while they have no request, the CPU mask fixed by the kernel, and the fields `alone`,
`faults`, `machine_mb`, `hold`, `unseen_mb` and `unmarked`. The messages of the session protocol did not change (version 1), so a candidate needs no change. Records of two schemas are never put together:
`verdict.py` refuses files that hold both, and `published.py` takes in a run only when it was made under the present one and nothing of an earlier one is left beside it.

`rounds.py` writes one JSON line per (subject, graph, measure) with `schema: bench-cell/2`: job, mode
(`one`, `all`), run, graph (name, n, m, sha256, whether pinned), `load` (the machine's load when the
graph was admitted), entry, subject (name, adapter, role, version, outside_clock), status, work
class, `samples` (the subject's seconds per call in each timed round, in round order), `outer`, `cpu`
and `foreign` (the runner's measurements of the same requests, per call), `order` (position in each
round), threads, `cpus_allowed` (the CPUs the subject's tasks may run on, read back), repeats
(`batched` when a call under 50 ms was repeated within one request to at least 50 ms, so that the
clock, thread and load checks have something to measure), the warm-up, the digest, `answers_checked` (how many answers of timed requests had their digest taken) and
`other_digests` (those that are not the first call's to the last digit), `single` (after the rounds, the time of a
call alone where the timed ones were batched), `rebuilt` (single calls in turn `with` what the subject names in `keeps` and `without` it), `reference` (what the graph says the digest must be), `first`, `unseen` (the calls on renamed copies: `mask`, `load`, `outer`, `seconds`, the digest and the
`reference` numbers that differ, `fetch`, `exchanged`: the pairs of arcs exchanged), `blank` (fetches of digests that took no work), `alone`, `faults` and `machine_mb` (above), `marginal` and `marginal_own` (only for `kernel_programs`), `lone_node`, `fetch` (the shortest wall time of handing over a digest), `left_group`, `memory` and a
note. A job line (`kind: job`) carries the labels of every replicate job planned for its group (`planned`), the commit of the code that ran (`+changes` when it differed), the environment, the mode, the CPU the subjects were held to, by what (`hold`)
and the load limit; a `refused` line a graph that was not timed, and why. Records never carry
verdicts: `verdict.py` derives them, and `published.py` derives every published file from the
committed records and refuses records that lack a thread mode, load or memory, or give a verdict
between a tool that used one core and one that used several. A tool is clean on a graph and measure only when
every planned replicate is (`verdict.py join_replicates`).

### What a full run leaves

The published records are still those of run 51388136035 (23 December 2026), made under `bench-cell/1`. No result under the present protocol is published yet, and no memory figure at all. The next full run replaces every one of them, and only a full
run can: a part of the groups would stand beside older ones and is refused. It is one job for each of the six groups (`d8`, `g12`, `g14`, `g16`, `g18`, `statnet`) and three replicates, 18 machines, each in both modes, 36 job records. It leaves in
`results/hosted-cells.jsonl.gz`, for every tool, graph and measure of a job, one record as described above, and for every graph that was refused a line that says why. From these alone come:

- times: the median of 7 calls per replicate, the ratio to the reference of the work class with its interval, and the ratio of each replicate with its processor, only where every planned replicate is clean;
- cores used, measured, in both modes;
- memory: the baseline and the peak above it, each as the median of the replicates with the smallest and the largest in brackets. Each replicate measures one call, on its own machine. A figure that the kernel's counts do not bear out is not given, and
  its reason stands in its place. No ratio of memory is given;
- the first call on a graph, beside the timed ones;
- the A/A pairs of every job, and the band made from them;
- the flags: a time that is not clean stays on the page with what is wrong with it, and has no ratio.

A tool gets no ratio by being run: what no run can bring is listed in `README.md`.
