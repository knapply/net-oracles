# Judge your own library

You have a library that computes network measures and want to know which of its answers are right. You write three
small files outside this repository; the runner starts your library, gives it those of 41 graphs that each measure
applies to, and compares the answers with those of established tools, published tables and direct evaluations of the definitions. Nothing is installed
into your library and nothing is published.

You need a checkout of this repository and Python 3.12 or later:

```sh
pip install -r runner/requirements.txt
```

## 1. Three files

Make a directory, here `mylib/`. The files below are complete and work as printed (a test runs them): the "library"
is the few functions in the middle of `adapter.py`. Yours would be imported there. A library that Python cannot import
speaks the protocol itself: section 9 has the same in JavaScript.

```python
# file: adapter.py
import csv
from collections import deque

NAME = "mylib"


def version():
    return "0.1"


def prepare(graph):                      # read the graph into your library's own structure
    out = [[] for _ in range(graph["n"])]                     # nodes are 0 .. n-1; some have no edge
    into = [[] for _ in out] if graph["directed"] else out    # an undirected edge is listed once
    with open(graph["path"], newline="") as f:                # from,to or from,to,weight; loops and
        for row in csv.DictReader(f):                         # parallel edges occur
            u, v, w = int(row["from"]), int(row["to"]), float(row.get("weight") or 1)
            out[u].append((v, w))
            into[v].append((u, w))
    return {"out": out, "into": into, "directed": graph["directed"]}


def describe(g):                         # what your structure holds, read back out of it: the proof of the load
    edges, loops = [], {}
    for u, row in enumerate(g["out"]):
        for v, w in row:
            if u == v and not g["directed"]:                  # an undirected loop is listed twice at its node
                loops[u, w] = loops.get((u, w), 0) + 1
            elif g["directed"] or u < v:
                edges.append((u, v, w))
    edges += [(u, u, w) for (u, w), k in loops.items() for _ in range(k // 2)]
    return {"n": len(g["out"]), "edges": edges}


def degree(g):
    return [len(a) + (len(b) if g["directed"] else 0) for a, b in zip(g["out"], g["into"])]


def components(g):                       # any labels will do: the runner compares the groups
    label = [None] * len(g["out"])
    for s in range(len(label)):
        todo = [s] if label[s] is None else []
        while todo:
            u = todo.pop()
            if label[u] is None:
                label[u] = 1000 + s
                todo += [v for v, _w in g["out"][u] + g["into"][u]]
    return label


def betweenness(g):                      # Brandes' method
    total = [0.0] * len(g["out"])
    for s in range(len(total)):
        dist, paths, order, todo = {s: 0}, {s: 1.0}, [], deque([s])
        while todo:
            u = todo.popleft()
            order.append(u)
            for v, _w in g["out"][u]:             # a parallel edge is a path of its own
                if v not in dist:
                    dist[v], paths[v] = dist[u] + 1, 0.0
                    todo.append(v)
                if dist[v] == dist[u] + 1:
                    paths[v] += paths[u]
        share = dict.fromkeys(order, 0.0)
        for u in reversed(order):
            for v in [v for v, _w in g["out"][u] if dist[v] == dist[u] + 1]:
                share[u] += paths[u] / paths[v] * (1 + share[v])
            total[u] += share[u] if u != s else 0.0
    return total


def measure(entry, settings, g):         # settings["call"] is what entries.toml says for the entry
    return {"degree": degree, "components": components, "betweenness": betweenness}[settings["call"]["fn"]](g)
```

```toml
# file: candidate.toml
name = "mylib"
protocol = 1
cmd = ["{python}", "-P", "-m", "runner.adapters.host", "--tool", "mylib", "--file", "{dir}/adapter.py", "--offline"]
```

```toml
# file: entries.toml
[verify]                                 # a measure of this repository = whatever your measure() needs to compute it
degree_all = {fn = "degree"}
components_weak = {fn = "components"}
betweenness = {fn = "betweenness"}
```

`measure` returns a number, a list with one value per node, or a list of lists; `None` is "no value". The measures
you can name are the keys of `harness/manifest/*.yaml`. [Names and manifest keys](../keys.md) leads to them from the names
people use, with the parameters, what to return (shown on one small network) and whether the value is established; in the
checkout, `grep -i "k-core" data/keys.csv` finds `coreness_all`. In the manifest (format: `harness/README.md`) each entry
says which function and options it means (`params`) and how answers are compared (`compare`, values if absent). What it
computes and what it returns is written out in words under its key in `harness/statements/`, in the file `AREA.toml` (`computes`, `returns`, and
`input` where it is asked of something made from the network), AREA being the `area` column of `data/keys.csv`. These texts
are in the reference pack (`statements/`) and are all an answer needs: where the manifest or a comment
names a file of `harness/derived/` for how an input is made from the network (`derived/nx_shims.py` and others), that file
is the reference tools' program for the rule the `input` text gives in full, in the harness archive and not in the pack, and
you need not read it. An entry is
a measure with its parameters, so one measure can have several; where this page and the reports say "measure", they mean the
entry you named. Start with a few. If your library is imported from the
adapter's directory, put `sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))` first: the runner starts the
adapter from its own directory. `prepare` is told `path`, `n`, `directed`, `weighted` and, on a network of two modes,
`type`, a list with 0 or 1 for each node: which mode it is of. Nothing it is told names the network. Where an entry's `params`
give a value for each network by its name (`nodes` of `ergm_fit_exact5_dir_stars`: the five nodes the model is fitted on), the call
gives the one of the network at hand: `settings["given"]["nodes"]`. A measure is not asked on a network where no source has a value
(the search was not made at that size, or the source is a check of other networks): no answer could be judged there, and the report counts
these under `not asked` (`summary.json`: `not_asked`, cells and rows). A failure of your library there, a refusal or an error, is
therefore not counted, and a pin of yours on such a cell is not held. After the run your
library is asked again on copies of some of them whose nodes are renamed. That finds an answer kept by a network's file, its order or
the names of its nodes. It is then asked on up to four small networks that the run makes (9 to 12 nodes, connected, no
loops or parallel edges), from a seed drawn in the run, each measure it had right for which there is a definition script; what is due there is computed by the definition scripts of this
repository after your library has answered. For these measures a table of the public answers does not pass. The networks are left in
the run's output (`fresh/und.csv` and the like), so that a wrong answer can be looked into. The report's line
`networks made in this run` counts the measures asked so and names why others were not; from the runner archive alone, which has no
definition scripts, none is. It is still no proof that every answer was computed: a library that looked up the public networks and computed
on all others would pass. A pass says that the answers compared were right within their tolerances, on these networks.
Some measures ask for an object, a tour or an embedding, instead of a value: section 7
says how to write one down. Where a measure of yours refuses a graph (negative weights,
say), raise `runner.adapters.host.Unsupported("why")`: the rows are listed under your reason. They fail the run until
you declare that kind of input (step 4).

## 2. Run it

From the checkout (`--out` is any directory of yours, a new temporary one if you leave it out; the three
measures above take some seconds):

```sh
python3 -m runner verify --candidate mylib --out mylib-out
```

## 3. Read the answer

The first line counts your measures. `judged` are those with at least one row on which your value was compared with an
established one (or fits a reading that you declared and the runner tested); they have no wrong row or some. Apart from
them, by name, stand the measures that your library declines on every input and those that no row held to a value, each with what its rows
were instead (no value there, a bound, one source, an estimate). Then your library by measure:

- `WRONG` names a measure, how many of its rows failed and on how many graphs, and what your value turned out to be.
  "All equal n times the reference" or "All equal bct (its reason)" is a convention you follow and have not
  declared, and the line says at once what declaring it would do: one that a source of the measure documents may explain at most a tenth of
  a run that passes, and any other leads to no pass at all, so that converting the value in your adapter is the short way (step 4). A source that itself departs from the
  established value is no exception to a convention: your value is held to the established one there too. "No reading tried fits" is a wrong answer; the smallest graph that shows it is named, with the index and
  both numbers. Where all the graphs it fails on are of a kind (with loops, undirected, in pieces) that no graph on which it agrees is of, the line names
  the kind: look there first. A reading under another option of the measure names only the options that your answers show on those graphs.
- `NO ANSWER` groups the rows where your library stopped, refused, or loaded another graph than the one it was given.
- `DECLINED` counts rows where your library refused, as you said it would (step 4).
- `NOT JUDGED` counts rows where there is no value to hold you to: the measure has none there, or the source differs
  in a documented way. They are neither right nor wrong, and the verdict line counts them apart from the rows that
  agree.

On the larger networks (`--sized`) no definition is evaluated: what is right there is what two libraries that share no
code agree on. About half of these cells have one library only (often igraph, whose R and Python packages are one
library), and there your row is under `ONE SOURCE` below, matched or not. A match with it is worth this much: you and
that library give the same number. If both follow the same convention or make the same mistake, it does not show, so the
match is no agreement with an established answer and is not counted as one.

The references of more than 1,000 values are kept as summaries: 256 of the values one by one, the extremes, the order
statistics, the places of NaN and infinities, and 128 weighted sums over blocks of the rest. A row that agrees with all of
them has the class `match_summary` and is counted apart from `match`, because one wrong value that is not among the 256 can
hide in the sum of its block. Its `detail` says how large that error can be for your vector and that tolerance, if the
values beside it are exact, and `reach` in `rows.jsonl` holds the numbers. At a tolerance of 1e-9 on 5,000 nodes with values
of very different size, an error of 1e-8 in one such value passed 200 times of 200, one of 1e-7 126 times, one of 1e-6 3
times, and one of 1e-5 never. All of this is said of one wrong value. The weights are public, and three or four errors in one block
can be made to cancel in its sums: an answer made so passes with errors nearly as large as the values. The summary shows a mistake;
it shows nothing against an answer built to pass it. A right library can fail such a sum by chance: at most 1 in 10,000 runs of 10,000 such rows.
Where the reference is made of whole numbers its SHA-256 decides instead: every value is held to the tolerance, and the row
is a `match`. The small networks are compared value by value.

A row that agrees on an object (a partition, a tour, a colouring) says that yours is a valid answer with the property
the measure states. Where that does not show that the method in the measure's name made it, the row's `detail` says so.

- `VALID ONLY` counts answers that are objects (a set, a tour, a partition) with the property asked for that a program
  doing no work could have given: one group for all nodes, the nodes in index order. Where the runner can neither show
  the answer to be the best nor better than those, the row proves nothing and is not counted as agreed.
- `BOUND ONLY` counts values held to a limit on one side: an approximation no worse than its guarantee, a heuristic no
  better than the optimum. The value is not past the limit; how good it is on the other side is not
  judged, so these rows are counted apart and not as agreed.
- `ONE SOURCE` counts rows on which no two sources agree, so there is no established answer: your value is not judged,
  whether it is that source's or another. On the larger networks this is settled for each network and measure. The line says on how many it is another; those are worth a look of your own.
- `UNDECIDED` counts answers on which the runner's own check stopped, at its limit of time or of cases to try. It is never counted as a pass. A check has 180 seconds of processor time, 30 minutes by the clock and 4 GB of memory beyond the
  run's own, on every system (`runner/guarded.py`). On Linux and macOS it runs in a fork of the run, on Windows, which has none, in a worker process that is ended at the limit. The memory limit is the kernel's on Linux and Windows; macOS enforces none,
  so there the run reads the memory the check holds every 50 ms. Where no process with limits can be had, the check is refused with its name (`check_failed`) and the run fails: it never runs without them.
- `A NUMBER WHERE THERE IS NO VALUE` names the networks on which the sources declare that the measure has no value, and you returned a number. It is neither
  right nor wrong, and counted apart: read the reason given, and return `None` or NaN there if you agree with it.
- `NO SOURCE THERE` counts rows whose source has no value on that network: a published table of three networks is no source on a fourth. They are in no
  count of the verdict. `NOT JUDGED` counts rows beside a source that has a value and gives nothing to hold yours to. Both give the reasons, with a pin and without.
- `CHECK FAILED` counts answers on which the runner's own check broke. That is an error of the runner, not of your
  library: the run fails with exit code 2, and the line of the row is what to report.

A cell is a measure on a graph. A row is one comparison: a cell and one source of the right answer, so a cell often has several rows. The verdict
leads with the cells, and in both counts the parts named add up to the total. All rows are in
`mylib-out/rows.jsonl`. `--fixtures karate,kite` and `--entries REGEX` narrow a run.

Memory: the runner keeps the reference values of every network of a run until its end, so what it needs grows with
the measures mapped times the networks asked. With every measure mapped, one run over two networks of 15 and 34 nodes
took 125 MB, one over the three largest of the small corpus (130, 140 and 200 nodes) 2.0 GB, and one over all 41 at once
passed 5.7 GB and was stopped. A library that maps many measures is judged network by network, a few to a run
(`--fixtures A,B --out DIR-1`, then the next), each run with its own verdict and its own `rows.jsonl`; a run narrowed
so is no gate, and the gate of section 8, which takes the whole corpus in one run, needs that memory.

The library printed above has one finding, on every undirected graph: its betweenness counts each pair of nodes
twice, once from either end. The output puts it as "All equal 2 times the reference" and adds how many of the rows equal `bct`
too: that tool counts so by itself, and takes no graph with loops or parallel edges, so the other rows have no such source.

Below the lines by measure stand `outcomes` and `classes`: every row under one word for what holds it.

| class | the row |
|---|---|
| `match` | your value is the established one, within the tolerance |
| `match_summary` | your value agrees with every number of the summary that is kept of a long reference; the row says how large an error of one value that can miss (several made to cancel in the sums can be far larger) |
| `mismatch.value`, `mismatch.shape` | your value is another, or has another length: the row fails |
| `documented` | this source differs from the established value here, as the manifest says; your value was held to what the manifest says of it |
| `undefined` | the measure, or this source, has no value here |
| `unpinned` | nothing to hold your value to (the row's detail says why), and no record of it yet; `--pin` (step 4) makes one, and the row is then `undefined` or `documented` |
| `drift` | your value is no longer the one you pinned: the row fails |
| `own_tested` | you declared a reading, it held, and the manifest knows it for the measure: some source here documents it |
| `own_unlisted` | you declared a reading and it held, but no source of the measure documents it: it rests on your word |
| `own_untested` | you declared a difference without a reading: it rests on your word |
| `partial` | the source holds a part of the answer, and yours agrees with that part |

The runner also plants wrong answers in rows of yours that agreed, and each has to come out as wrong; a failure to notice one fails the run. A
plant that finds no agreed row of its kind (a run whose only measure asks for an object holds no plain list of numbers to
falsify) is named as `not planted`: that alarm is not proved in this run, and it fails nothing by itself. Where a row that agreed could
have carried it and it was planted nowhere, the run fails. The gate (section 8) is stricter: there every plant has to find its place.

The last line is the verdict: `verify passes`, `verify fails: ` with the reason, or `verify does not pass: ` with the reason where no row
failed and yet the run leans on your own word too much. The exit code (step 4) and `exit`, `says`, `why` and `passed` in `summary.json` say the same.
A line `not judged by this command` before it names your measures that draw at random, which another command judges (section 10).

## 4. Change it or declare it

A mismatch stays one until you act. Change the library (halve the sum on undirected graphs), or, if you mean the
convention, say so. Declaring it takes the rows out of the failures; it does not turn them into agreement, and a convention that
touches many rows does not lead to a pass (below). Before you declare anything, read what it leads to:

| your value is | the class of the row | a run with such rows |
|---|---|---|
| what a source of the measure documents: the output of one (`same_as = "bct"`), or a form of its `expect` in the manifest | `own_tested` | passes, if they are at most a tenth of the rows held to a value |
| any other factor or output, `n` times the value for one | `own_unlisted` | does not pass (exit code 3), however well the reading fits |

In the second case the short way is one line in the adapter that converts: `return [x / g["n"] for x in values]`. The run wrote what fits to `mylib-out/readings.toml`, one entry per
measure as soon as any failing row fits, with the number of rows behind each form and of those that fit none. Copy the ones you mean to `mylib/expect/documented.toml` and fill in each `reason`:

```toml
[[documented]]
measure = "betweenness"
reason = "ordered pairs are counted: twice the value on an undirected graph"
reading = [{same_as = "bct"}, {scale = 2.0}]    # another source's value, or a factor: one of them has to hold on each row
```

Such an entry speaks of the measure on every network and touches only rows on which your value is not the reference. With `fixture = "karate"` and `oracle = "definition"` beside
`measure` it speaks of that one row. A factor may be a count of the network, as a word: `n` (nodes), `n - 1`, `m` (edges as the file lists them), `2m`, `n(n - 1)`,
`n(n - 1)/2`, `(n - 1)(n - 2)`, `(n - 1)(n - 2)/2`, or one over any of them, `1/n`, `1/(n - 1)`, `2/((n - 1)(n - 2))`.

The runner then holds your value to the reading: anything else on such a row is wrong again. A factor holds for the whole
answer (some values equal and others doubled is wrong), and a reading that every answer would fit is refused. Record the values that no
reference holds, look at them, and run once more:

```sh
python3 -m runner verify --candidate mylib --out mylib-out --pin
python3 -m runner verify --candidate mylib --out mylib-out
```

For the library above the declared run ends with "verify does not pass: no row failed, and ..." and exit code 3. Its rows
that equal `bct` are `own_tested`, and they are more than the tenth of the rows held to a value that a pass allows; the others, on graphs with
loops or parallel edges, are `own_unlisted` (twice the reference is a fit, and no tool's documented convention), and no run with such a row passes.
So the way to a pass here is the change: with `return total if g["directed"] else [x / 2 for x in total]` the last line is "verify passes with ...".
Declare a convention that touches few rows, or to have it held while you know that the run is no pass.

A row whose source differs in a documented way is first judged once your value has a pin, so the run with `--pin` can name a few rows
that the one before did not; an entry for the whole measure takes them too where its reading holds.

A fitted value (an exponent, a coefficient) can fail because the search stopped early. If it equals a tool that does so, the
line names the tool with its stopping rule and offers the reading; declared, the row counts as a documented difference, not as
agreement. If it is as near as that tool but not equal to it, the line says so and offers nothing: carry the search on.

If your library does not take some kind of graph, say so once, in `mylib/expect/declined.toml`:

```toml
[[declined]]
input = "negative_weights"
measures = ["distances_weighted"]        # leave it out if it holds for every measure you have
reason = "shortest paths here need weights of zero or more"
```

Such rows are `declined`: they do not fail the run, and they are never counted as agreed; the closing line gives their
share. You are held to it: a value or a crash on such a graph is a failure. The kinds are `directed`, `undirected`,
`weighted`, `negative_weights`, `negative_cycle`, `zero_weights`, `fractional_weights`, `loops`, `multi_edges`, `isolates`,
`disconnected`, `not_strongly_connected`, `edgeless` and `one_node`.

The exit code says the same to a script:

| code | meaning |
|---|---|
| 0 | the run passes |
| 1 | a row or a check failed |
| 2 | the run could not be made: usage, references, or your files (one that cannot be read, an adapter that does not start; the last line names it), or the runner's own check broke on an answer (`CHECK FAILED`) |
| 3 | no row failed, but rows rest on their author's word alone, or your own declarations or refusals carry too much of the run |

Nothing but 0 is a pass, and the code, the last line and `summary.json` never differ. Rows that are not judged leave the code at 0; the last line
counts them. `--gate` is the strict run: a row that is not judged for want of a pin fails there, and a declaration
that gives no reading rests on your word. So does a reading that the manifest does not know for the measure: it must be
a form that one of the measure's sources documents, or the output of one of them. Even readings that hold
may explain at most a tenth of the rows held to a value, at least one row must agree with an established answer, and at
most half of the rows may be declined. No file of yours moves these limits: past them, change the library. It also needs `[verify]` in `expect/budget.toml`: the most rows of each kind
that is not checked against a value, `declined` among them.

**Answers that you estimate from random draws.** Some measures have an exact value that a tool may estimate: where a
random walk ends, how often an edge is in a random spanning tree, the curve of an epidemic, the mean of a statistic
over simulated networks (`runner/catalog/sampling.toml` lists them, with the draws each asks for). Without a word from
you, your answer is held to the exact value. If it comes from draws, say so and how many, at least as many as asked:

```text
[estimates]                  # in entries.toml
rw_end = {draws = 20000}
```

It then has the room those draws leave, each value and all of them together, and is counted as an estimate, not as
agreement, for an error smaller than that room cannot be seen. `within_sampling` in `[verify]` of
`expect/budget.toml` caps those rows, and `coarse` the rows whose reference is itself rounded.

## 5. Small graphs with exact answers

These need no other tool: paths, cycles, stars, grids and the like, and directed graphs made to trip a common mistake
in strong components, each with its answer worked out by hand (`runner/catalog/known.toml`, whose `entry` and
`settings` are the names to answer to; components are answered as their sizes, largest first). This lane is always
strict, so it asks for more: a build id that your adapter reports and `candidate.toml` repeats, and two files under
`mylib/expect/` that say how many rows there are and how many may be waived (none). Whatever they allow, no run passes
that declares more than half of its rows unsupported or holds more than a tenth to a value of its own, nor one whose
planted wrong answers could ride only on rows it declares away. The last line begins with the number of rows that
agree with a known answer.

```python
# add to: adapter.py
def hello():                             # takes the place of version(): the id changes with every build of yours
    return {"tool": NAME, "version": version(), "build": "b1"}
```

```toml
# add to: candidate.toml
build = "b1"
```

```toml
# add to: entries.toml
[known]
degree = {fn = "degree"}
```

```toml
# add to: expect/budget.toml
[known]
```

```sh
python3 -m runner known --candidate mylib --write-expect
python3 -m runner known --candidate mylib --tools "" --out mylib-known
```

## 6. Time it

Timing is a second program with its own protocol, because it asks other things of your library: the same measure
many times, on larger graphs, with the clock inside your process. An adapter for one does not serve the other.

| | Judging | Timing |
|---|---|---|
| command | `python3 -m runner verify --candidate DIR` | `python3 bench/rounds.py --candidate DIR` |
| complete example | this page | `bench/example_candidate/` |
| who speaks the protocol | `runner.adapters.host` for a Python module; a program in another language reads and writes the messages itself (section 9) | your program (`bench/PROTOCOL.md`) |
| `candidate.toml` | `name`, `protocol = 1`, `cmd` with `{python}` and `{dir}` | `name`, `protocol = 1`, `cmd` run in the directory, `threads` |
| `entries.toml` | `[verify]`: measure = call | optional; the measures are named in the answer to `hello` |
| measures | keys of `harness/manifest/*.yaml` | keys of `bench/measures.yaml` |
| graph file | CSV: `from,to[,weight]` | `NETEDGE1`, binary (`bench/README.md`) |
| proof of the load | `loaded_n`, `loaded_m`, `degree_digest`, `edge_digest` (the host derives them from `describe`) | `n`, `m`, `deg_sq`, `deg_max`, and `out_sq` on a directed graph |
| `call` answers | `inner_s`, `token` | `status`, `seconds` (a list, one per repeat, or one number, their mean), `threads`, `handle` when `keep` is set |
| `fetch` answers | the whole answer | a `digest` with the measure's `check` keys (`bench/measures.yaml`), the proof that equal work was done; without one the cell is flagged `work-unproven` and gets no ratio |

From the beginning to the end:

1. Copy `bench/example_candidate/` to a directory of yours, here `mytimed/`. Put `name = "mylib"` into its `candidate.toml` and into
   the answer to `hello` in `candidate.py`; `read_graph` builds your library's graph, and the table `fn` in `main` holds the call for each
   measure. Remove what your library does not have, there and from `entries` in the answer to `hello`. What `fetch` answers must be worked out from
   your library's own result. `[work]` in `candidate.toml` says what work each call does; change it where yours does other work.
2. Choose a tool that does the same work, because a ratio is taken only within one class of work. NetworkX, which `runner/requirements.txt`
   installs, does the work of the example in `bfs`, `pagerank`, `triangles`, `betweenness`, `closeness` and `triad_census`. In `components` it
   does not: it counts them, and the example labels every node. `bench/README.md` has the tools of each class.
3. Run both on one graph, on one thread, then read the records:

```sh
python3 bench/rounds.py --graphs kron10 --tools networkx --candidate mytimed --threads 1 --out cells.jsonl
python3 bench/verdict.py report cells.jsonl --csv ratios.csv --page page.md
```

`--threads 1` holds every program to one processor; `--threads 0`, which is also what you get without the option, offers all of them, and there a ratio
is given only between programs that used several. `--measures bfs,triangles` asks for some measures only. `--out` appends, so take a
new file for a new run. The report has a line for each graph and measure of your library:

```text
JOB adhoc one: band 10%, A/A 1 pairs, 1 hold 1, 0 called; busy cells 1 of 5 measured; load before 0.04
CANDIDATE mylib adhoc one kron10 bfs: median 2.4 ms (2.35 to 2.45, 7 rounds); memory 41 MB before the graph, at the
    peak 4.2 MB more; ratio to networkx 1.6 [1.58, 1.62]: slower
CANDIDATE mylib adhoc one kron10 components: no ratio: over-budget (60 s per call)
CANDIDATE mylib adhoc one urand10 bfs: median 7 ms (6.86 to 7.14, 7 rounds); memory 41 MB before the graph, at the
    peak 4.2 MB more; no ratio: busy-machine (0.57 cores of other work)
```

The times and sizes in this sample are made up: a test makes the records and holds the lines. In them stand the median of the timed calls with the
fastest and the slowest, the memory of the process before it read the graph, what the peak of one call was above that, and the
ratio of your median to that of the tool named, with an interval. Above one is slower. `slower` and `faster` are said only where the whole
interval lies outside the band, which the `JOB` line gives; `bench/PROTOCOL.md` explains the words after `no ratio`. `ratios.csv` has the
same as a table with a row for each program, `page.md` as a page.

A machine that is busy with something else is refused (exit code 3), not timed. With `--allow-busy` it is timed all the same, and what was measured under
load gets no ratio: enough to see that your program answers. A directory made for judging is not one for
timing: its `cmd` holds `{python}` and `{dir}`, which only the judge fills in.

## 7. Answers that are objects

Many networks have several right tours, embeddings or decompositions, so for these measures the runner compares no
values. You return the object itself and the runner tests it against the network; an answer of `1` ("mine is valid")
is read as an object and fails. The manifest says for each such measure what to return (`object`, `lines`): one number
per line, or a list of numbers where a line holds several. Nodes and edges are counted from 0, an edge's position is its
place in the graph file, and a set, a list or a walk whose length can vary is preceded by its length where several follow
one another. Return `None` alone for "there is none" (a network that is not planar has no planar embedding, one in
several parts no spanning tree): the runner
searches for itself, and `None` is wrong where it finds one; where its search stops at a limit the row is `undecided`.

The forms that need a word more than the manifest's line, each with an answer that is right (a test runs them):

| measure | graph (edges) | what to return |
|---|---|---|
| `pl_embedding_valid`, `st_embedding_euler` | `0-1 1-2 2-0 2-3` | `[2, 1, 2, 2, 2, 0, 3, 0, 1, 3, 1, 2]`: per node how many neighbours it has, then these in the order met going round the node, the same way round for all |
| `pl_embedding_darts` | `0-1 0-1 1-1` | `[2, 0, 2, 4, 3, 1, 4, 5]`: the same with edge ends in place of neighbours: edge `e` has the ends `2e` (at its first node) and `2e + 1`, so parallel edges and loops are told apart |
| `pl_layout_valid` | `0-1 1-2 2-0` | `[[0, 0, 1, 2], [1, 0, 2, 0], [0, 1, 0, 1]]`: per node x, y (whole numbers, 0 to 2n - 4 and 0 to n - 2), then its neighbours in the cyclic order of the embedding drawn |
| `pl_kuratowski_valid`, `st_kuratowski`, `pl_kuratowski_contained` | `0-1 0-2 0-3 0-4 1-2 1-3 1-4 2-3 2-4 3-5 5-4 5-6` | `[[0, 1], [0, 2], [0, 3], [0, 4], [1, 2], [1, 3], [1, 4], [2, 3], [2, 4], [3, 5], [4, 5]]`: the edges of a subdivision of K5 or K3,3, here K5 with node 5 on one of its edges; for `pl_kuratowski_contained` they may hold more |
| `pl_outerplanar_valid` | `0-1 0-2 0-3 1-2 1-3 2-3 3-4` | `[[0, 1], [0, 2], [0, 3], [1, 2], [1, 3], [2, 3]]`: the edges of a subdivision of K4 or K2,3 |
| `st_asteroidal_valid` | `0-1 1-2 0-3 3-4 0-5 5-6` | `[2, 4, 6]`: three nodes, any two joined by a path that keeps away from the third and its neighbours |
| `ap_tw_min_degree_valid` | `0-1 1-2 2-3 3-0` | `[2, [0, 1, 2], [0, 2, 3], [-1, 0, 1]]`: the width, the bags, then `-1` and two bags for each tie of the tree |
| `st_fill_valid` | `0-1 1-2 2-3 3-0` | `[1, [0, 2]]`: how many edges are added, then each; `[0]` where none is needed |
| `st_junction_valid` | `0-1 1-2 2-3 3-0` | `[[0, 0, 1, 2], [0, 0, 2, 3], [1, 0, 2], [-1, 0, 2], [-1, 2, 1]]`: `0` and a clique or `1` and a separator, then `-1` and two of these sets for each tie |
| `st_tsp_valid` | `0-1 1-2` | `[5, 0, 1, 2, 1, 0, 5, 1, 0, 1, 2, 1, 3, 0, 1, 2]`: two closed walks and one that need not be closed, each along edges of the network and past every node, each after its length |
| `st_mwm_pairs_valid` | `0-1 1-2 2-3` | `[2, 0, 1, 2, 3, 2, 0, 1, 2, 3, 2, 0, 1, 2, 3]`: three matchings (the heaviest; the heaviest and the lightest of those with the most pairs), each its number of pairs and their nodes |
| `st_kfactor_edges_valid` | `0-1 1-2 2-3 3-0` | `[2, 0, 1, 2, 3, 4, 0, 1, 1, 2, 2, 3, 3, 0]`: edges that meet every node once, then edges that meet every node twice, each after their number; `None` in the place of one that does not exist |
| `gb_spanner_ok` | `0-1 1-2 2-3 3-0` | `[[1, 2], [2, 3], [3, 0]]`: the edges kept; every other one is at most 3 times as long the way round |
| `bmatching_valid` | `0-1 1-2 2-0 1-1` | `[2, 0, 1, 2, 0, 1, 2, 0, 1]`: three times (most edges, heaviest, greedy) the number of edges and their positions, where node `v` may have `1 + v % 3` of them |
| `cr_cycle_valid` | `0->1 1->0 1->2 2->1` | `[0.5, 2, 3]`: the least ratio, then the positions of the cycle's edges in their order; edge `e` costs `(7e + 3) % 11 - 3` and takes `1 + e % 3` |
| `cr_cycle_valid_karp` | `0->1 1->0 1->2 2->1` | `[3.5, 0, 1]`: the same for the greatest mean cost |
| `ap_nx_random_valid` | `0-1 1-2 0-2 2-3 3-4` | `[2, 2, 4, 93, 3, 3, 1, 2, 4, 2, 2, 4]`: a maximal independent set after its size; how many of 200 draws (a node, two of its neighbours) closed a triangle; a lower bound on the diameter; two cuts, each its size, the number of nodes on one side and those nodes |

## 8. Hold every release to it: the gate

A run as in step 2 judges by the references of the checkout, says what it finds and lets you narrow it. `--gate` is the form for a
release: the references come from one archive that is named by its sha256, no option can narrow the run, and what your library is
held to is read from a copy that you keep apart from the change under test. It says nothing of the measures your `entries.toml` does not name. It asks for four things more.

The library printed above does not pass as it is: its betweenness on undirected graphs differs from the definition, and declaring that would
explain more than a tenth of its rows. Halve it first (`return total if g["directed"] else [x / 2 for x in total]`).

1. A reference pack, and which one it is. Build it from the commit of this repository you mean to be held to (many minutes on one core; the published
   packs up to 2026.12.5 are in an older format, which this runner refuses). `TAG` is a version of your choice in the form `2026.12.7`.

   ```sh
   pip install --require-hashes -r packs/requirements.txt
   python3 scripts/refpack.py build TAG --commit COMMIT --out dist
   sha256sum dist/refpack-TAG.tar.zst
   ```

   ```toml
   # gate file: pin.toml
   tag = "TAG"
   commit = "COMMIT"
   refpack_sha256 = "SHA256"
   ```

2. A build id that your adapter reports, as in step 5: `hello()` in `adapter.py`, `build` in `candidate.toml`.

3. The number of rows, so that one that goes missing fails, and how many rows of each kind that is not compared by value you accept.
   This command writes `expect/rows.toml` from the pack (again when the pin moves or `entries.toml` changes on purpose).

   ```sh
   python3 -m runner verify --candidate mylib --pack dist/refpack-TAG.tar.zst --pack-sha256 SHA256 --write-expect
   ```

   Rows with no established answer are not passed over: your value there is written to `expect/pins.tsv` by a run with `--pin`, and a later value
   that differs from it fails as drift. That run also names every kind of row that is over your budget, with its number
   (`FAIL expect/budget.toml: [verify] documented = 39 rows, the budget allows 0`).

   ```sh
   python3 -m runner verify --candidate mylib --pack dist/refpack-TAG.tar.zst --pack-sha256 SHA256 --pin
   ```

   The file with the numbers is yours to write; a kind it does not name may have no row. For the library above (the numbers move with the references):

   ```toml
   # gate file: expect/budget.toml
   [verify]
   documented = 39                          # the source differs in a documented way: your value is held to its pin
   partial = 2
   undefined = 58                           # the measure has no value there
   ```

4. The protected copy, `--base`: your candidate's directory as it was reviewed last, in a release job the one of the branch you merge into.
   `pin.toml`, `entries.toml`, `overlay.yaml` and `expect/` are read from there, and the gate fails and names each file that differs in the change under
   test. To change one on purpose, run it once with `--accept-expect-change`, which prints the difference for a person to read.

```sh
cp -r mylib mylib-base
python3 -m runner verify --candidate mylib --gate --base mylib-base --pack dist/refpack-TAG.tar.zst --pack-sha256 SHA256 --out gate-out
```

`gate-out` has to be new or empty, and takes about 1 GB, most of it the pack unpacked (`gate-out/pack`, which can be deleted afterwards). `--fixtures`, `--entries`, `--no-canaries`, `--pin` and `--write-expect` are refused here. Wrong answers planted by
the runner itself have to come out as planted ("canaries at their planted outcome 13 of 13", and more where the run has large networks, rows of your own, declined inputs or measures that ask
for an object: each of these kinds has a wrong answer of its own). A plant that finds no row of its kind fails the gate, so a library whose measures all return
objects or lists of lists maps a plain one besides, `degree_all` for one. The exit codes are those of step 4; the gate passes on 0 alone, as it does
for the library above once these four things are there.

## 9. A program in another language

The runner starts `cmd` once per graph and writes one request a line to its standard input, a JSON object; the program
answers each with one line on standard output, a JSON object with `"ok": true` and the fields below, and leaves when its input
ends. Standard error is the log (`mylib-out/logs/`). Nothing else may go to standard output. A field that is missing or of another kind
ends the cell as `blocked:garbage`, with the name of the field. Further fields are ignored.

| request | its fields | the answer has to hold | and may hold |
|---|---|---|---|
| `hello`, first | `op` | `tool` and `version` (text), `pid` and `threads` (whole numbers) | `build` (text, step 5) |
| `load`, next | `path` of the CSV file, `n`, `directed`, `weighted` (true or false), `format`, and `type` on a network of two modes | `loaded_n`, `loaded_m` (whole numbers), `degree_digest`, `edge_digest` (text), `seconds` (a number) | |
| `call`, once per measure | `entry` (the measure), `settings` (`call`: what `entries.toml` says; `mode`: how answers are compared; `given`, only where the entry's `params` give a value by network: that of this network), `loops` | `inner_s`: a list, the seconds of each of the `loops` repeats; `token`: a text of your choice that names the answer | |
| `fetch`, after each `call` | `token`, `file` | `len`, a whole number, and `values`, a flat list of `len` numbers | `file` in place of `values` |

- `values` is one list of numbers, for a node measure one per node 0 .. n - 1, for a partition any label per node. `null` is "no value";
  the bare words `NaN`, `Infinity` and `-Infinity` are taken too, though JSON has none. An answer that is a list of lists is written flat:
  `-Infinity`, the number of lists, then each list after its length. For the mode `distribution` the lists stand in ascending order. For the
  modes `sorted`, `sets`, `edges` and `cycles` the lists come in any order, and what else is free the mode says: in `sorted` nothing (the arc
  `[u, v]` is not `[v, u]`), in `sets` the order of the numbers of a list, in `edges` which of the first two numbers of a list comes first (a
  weight after them keeps its place), in `cycles` the node a cycle is begun at and, on an undirected network, the way round it.
- In place of `values` a long answer can go into the file whose path the request offers: `len` numbers of 8 bytes, little-endian IEEE doubles, and
  nothing else; then answer `file` with that same path.
- Where the program cannot answer: `{"ok": false, "unsupported": "why"}` for a graph or a measure it does not take (step 4),
  `{"ok": false, "error": "why"}` for a failure, and to `hello` `{"ok": false, "missing_tool": "why"}` where the library is not there.
- An answer has 600 seconds, and a program that uses no processor time and writes nothing is stopped before that (`runner/config.toml`, `[limits]`).

The two digests prove which graph the library holds, so work them out from its own structure, not from the file. Both are SHA-256 in lower-case hex.

- `loaded_m` counts the edges held: a parallel edge each time, a loop once.
- `degree_digest`: the degrees of all nodes in ascending order, each as 4 bytes, unsigned, little-endian. A loop counts 2 in an undirected graph; in a
  directed one the degree is in-degree plus out-degree.
- `edge_digest`: first the text `edges 1`, a line feed, `1` or `0` for directed, a space, `1` or `0` for weighted, a line feed. Then every edge, sorted by
  first node, second node and weight: the two nodes as 4 bytes each, unsigned, little-endian, an undirected edge with its smaller node first, and on a weighted graph
  the weight as an 8-byte little-endian double, with -0 written as 0.

For the undirected graph of the three nodes 0, 1, 2 and the one edge 0-1 without weights:

| | value |
|---|---|
| `loaded_n`, `loaded_m` | 3, 1 |
| `degree_digest` | `45adb8cb9992e0cbf88fa58318655bf3eff7d9c673c95a075084019c7bd36483` |
| `edge_digest` | `ba5df2df50fe0da0c64812ef15bc68c04dc53d792e16495b34db8034a84d16af` |

Two more on the same three nodes: a directed network with the edges 2->0 and 0->1, and an undirected one with 2-1 of weight 0.5 and 0-1 of weight 2:

| | directed | weighted |
|---|---|---|
| `loaded_n`, `loaded_m` | 3, 2 | 3, 2 |
| `degree_digest` | `6262c97b9d5012bb62acb236d2f7bc008e5a44085b357d45671b93dc7d573670` | `6262c97b9d5012bb62acb236d2f7bc008e5a44085b357d45671b93dc7d573670` |
| `edge_digest` | `fa98c1cfe9c606f6072c6dc40f5f51227a4f4d549417665f8415eb70362581df` | `2ed57985c4a6d2c9c34dd3c8cd9f2763f1b4f1adf76ac828b7f64adf17ed8d2b` |

A complete adapter, with Node.js 18 or later and nothing installed (a test runs these files):

```js
// node file: adapter.mjs
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";

let graph = null, answer = null, calls = 0;

function load(path, n, directed) {       // the "library": per node the ties [neighbour, weight] that go out and come in
  const out = Array.from({ length: n }, () => []);
  const into = directed ? Array.from({ length: n }, () => []) : out;
  const [head, ...rows] = readFileSync(path, "utf8").trim().split(/\r?\n/);
  const col = Object.fromEntries(head.split(",").map((name, i) => [name, i]));
  for (const row of rows) {
    const x = row.split(",");
    const u = Number(x[col.from]), v = Number(x[col.to]), w = "weight" in col ? Number(x[col.weight]) : 1;
    out[u].push([v, w]);                 // an undirected loop is held twice at its node
    into[v].push([u, w]);
  }
  return { n, directed, out, into };
}

function edgesOf(g) {                    // read back out of what is held, never from the file
  const edges = [];
  g.out.forEach((row, u) => {
    const loops = row.filter(([v]) => v === u).sort((a, b) => a[1] - b[1]);
    for (const [v, w] of row) if (g.directed ? v !== u : v > u) edges.push([u, v, w]);
    loops.forEach(([v, w], i) => { if (g.directed || i % 2 === 0) edges.push([u, v, w]); });
  });
  return edges;
}

const u32 = (x) => { const b = Buffer.alloc(4); b.writeUInt32LE(x); return b; };
const f64 = (x) => { const b = Buffer.alloc(8); b.writeDoubleLE(x + 0); return b; };
const sha256 = (parts) => createHash("sha256").update(Buffer.concat(parts)).digest("hex");
const degree = (g) => g.out.map((row, u) => row.length + (g.directed ? g.into[u].length : 0));

function proof(g, weighted) {
  const edges = edgesOf(g).sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]);
  const flags = Buffer.from(`edges 1\n${g.directed ? 1 : 0} ${weighted ? 1 : 0}\n`);
  return {
    loaded_n: g.n, loaded_m: edges.length,
    degree_digest: sha256(degree(g).sort((a, b) => a - b).map(u32)),
    edge_digest: sha256([flags, ...edges.flatMap(([u, v, w]) => (weighted ? [u32(u), u32(v), f64(w)] : [u32(u), u32(v)]))]),
  };
}

function components(g) {                 // any label per group
  const label = Array(g.n).fill(null);
  for (let s = 0; s < g.n; s++) {
    const todo = label[s] === null ? [s] : [];
    while (todo.length) {
      const u = todo.pop();
      if (label[u] !== null) continue;
      label[u] = s;
      for (const [v] of [...g.out[u], ...g.into[u]]) todo.push(v);
    }
  }
  return label;
}

const measures = { degree, components };

function respond(q) {
  const t0 = performance.now(), seconds = () => (performance.now() - t0) / 1000;
  if (q.op === "hello") return { tool: "mynode", version: "0.1", pid: process.pid, threads: 1 };
  if (q.op === "load") {
    graph = load(q.path, q.n, q.directed);
    const took = seconds();
    return { ...proof(graph, q.weighted), seconds: took };
  }
  if (q.op === "call") {
    const f = measures[q.settings.call.fn];
    if (!f) return { ok: false, unsupported: `no measure ${q.settings.call.fn}` };
    const inner_s = [];
    for (let i = 0; i < q.loops; i++) {
      const start = performance.now();
      answer = f(graph);
      inner_s.push((performance.now() - start) / 1000);
    }
    return { inner_s, token: `t${++calls}` };
  }
  if (q.op === "fetch") return { len: answer.length, values: answer };
  return { ok: false, error: `unknown op ${q.op}` };
}

for await (const line of createInterface({ input: process.stdin })) {
  let r;
  try { r = { ok: true, ...respond(JSON.parse(line)) }; } catch (e) { r = { ok: false, error: String(e) }; }
  process.stdout.write(JSON.stringify(r) + "\n");
}
```

```toml
# node file: candidate.toml
name = "mynode"
protocol = 1
cmd = ["node", "{dir}/adapter.mjs"]
```

```toml
# node file: entries.toml
[verify]
degree_all = {fn = "degree"}
components_weak = {fn = "components"}
```

```sh
python3 -m runner verify --candidate mynode --out mynode-out
```

It ends with "verify passes with ...". The same directory with other measures in `measures` and `entries.toml` is all a larger library needs.

## 10. Methods that draw at random

Louvain, Leiden, label propagation and the like give another answer for every seed, and several are right. `verify` does not judge
them; its report names yours and this command, which holds the law of many answers to the law of established tools:

```sh
python3 -m runner randomized --candidate mylib --write-expect
python3 -m runner randomized --candidate mylib --jobs 1
```

The first writes the digests of your answers to `mylib/expect/randomized.tsv`; the second judges. Without the first every
`determinism` row fails with "no pinned digest", for the same seeds have to give the same answers in every later run too. The measures are the
entries of `harness/manifest/*.yaml` with a `randomized:` block (`compare: distribution`), and they are mapped in a table of their own; in `[verify]` they are refused:

```toml
# random file: entries.toml
[randomized]
label_prop_seeds = {fn = "label_propagation"}
```

`measure` finds the list of seeds in `settings["seeds"]` and returns one flat list: for every seed a block, which is the length of the
rest of the block, then a label per node. An entry whose block says `returns: quality_labels` wants the quality that your library reports before the labels, and
counts it in the length. For two seeds on three nodes `[3, 0, 0, 1, 3, 0, 0, 0]`, with a quality `[4, 0.12, 0, 0, 1, 4, 0.0, 0, 0, 0]`.

```python
# random file: adapter.py
import csv
import random

NAME = "mylib"


def version():
    return "0.1"


def prepare(graph):
    with open(graph["path"], newline="") as f:
        return {"n": graph["n"], "edges": [(int(r["from"]), int(r["to"]), float(r.get("weight") or 1)) for r in csv.DictReader(f)]}


def describe(g):
    return g


def label_propagation(g, seed):          # until every node holds a label that is most frequent among its neighbours
    rng = random.Random(seed)            # the seed alone decides the answer
    near = [set() for _ in range(g["n"])]
    for u, v, _w in g["edges"]:
        if u != v:
            near[u].add(v)
            near[v].add(u)
    label = list(range(g["n"]))

    def heaviest(u):
        held = [label[v] for v in near[u]]
        top = max(map(held.count, held))
        return sorted({x for x in held if held.count(x) == top})

    while True:
        order = [u for u in range(g["n"]) if near[u]]
        rng.shuffle(order)
        for u in order:
            label[u] = rng.choice(heaviest(u))
        if all(label[u] in heaviest(u) for u in order):
            return label


def measure(entry, settings, g):
    out = []
    for seed in settings["seeds"]:
        block = globals()[settings["call"]["fn"]](g, seed)
        out += [len(block)] + block
    return out
```

What is asked of the answers: each is a partition with the properties the method promises; a reported quality is the exact one of the
partition beside it; over 200 seeds the qualities and the numbers of groups follow the law of the established tools; and the same seeds give the same
answers at one thread and at several. `harness/randomized.md` says how, and how small a fault a pass can miss.

A law is tested, so a right library fails by chance now and then: if a `dist` or `pooled` row fails and nothing else
does, ask that entry once more with other seeds (`--entries ENTRY --first-seed 20001`; a law that differs fails again
on the same rows, a right one passes, and both runs are reported), and do the same for a single failed coefficient of a
Monte Carlo ERGM fit in `verify`, with another seed of your own chains (`harness/randomized.md`, "A law that fails once").

Then the runner plants faults in your answers, and each has to be found. A fault that has no place in your measures is reported as
`not planted` and fails nothing: where no quality is reported none can be falsified. In a run of all networks and seeds one that a row
of yours could carry and that found no place fails the run; a run narrowed by `--entries`, `--fixtures` or `--seeds` only names it.
The last line is `randomized passes` or `randomized fails: ` with the reason, and the exit code 0 or 1.
