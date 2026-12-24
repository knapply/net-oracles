# Judge your own library

You have a library that computes network measures and want to know which of its answers are right. You write three
small files outside this repository; the runner starts your library, gives it 37 graphs, and compares every answer
with those of established tools, published tables and direct evaluations of the definitions. Nothing is installed
into your library and nothing is published.

You need a checkout of this repository and Python 3.12 or later:

```sh
pip install -r runner/requirements.txt
```

## 1. Three files

Make a directory, here `mylib/`. The files below are complete and work as printed (a test runs them): the "library"
is the few functions in the middle of `adapter.py`. Yours would be imported there.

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
            for v in {v for v, _w in g["out"][u]}:
                if v not in dist:
                    dist[v], paths[v] = dist[u] + 1, 0.0
                    todo.append(v)
                if dist[v] == dist[u] + 1:
                    paths[v] += paths[u]
        share = dict.fromkeys(order, 0.0)
        for u in reversed(order):
            for v in {v for v, _w in g["out"][u] if dist[v] == dist[u] + 1}:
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
you can name are the keys of `harness/manifest/*.yaml`; each says which function and options it means (`params`) and
how answers are compared (`compare`, values if absent). Start with a few. If your library is imported from the
adapter's directory, put `sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))` first: the runner starts the
adapter from its own directory. A measure you cannot compute on some graph should raise
`runner.adapters.host.Unsupported`; it is reported, not judged.

## 2. Run it

From the checkout (`--out` is any directory of yours; one measure takes about a second):

```sh
python3 -m runner verify --candidate mylib --out mylib-out
```

## 3. Read the answer

The first lines are your library by measure:

- `WRONG` names a measure, how many of its rows failed and on how many graphs, and what your value turned out to be.
  "All equal n times the reference" or "All equal bct (its reason)" is a convention you follow and have not
  declared. "No reading tried fits" is a wrong answer; the smallest graph that shows it is named, with the index and
  both numbers.
- `NO ANSWER` groups the rows where your library stopped, refused, or loaded another graph than the one it was given.
- `NO PIN` counts rows where there is no value to hold you to. They are not wrong.

A row is one comparison: a graph, a measure and one source of the right answer. All of them are in
`mylib-out/rows.jsonl`.

The library printed above has one finding, on every undirected graph: its betweenness counts each pair of nodes
twice, once from either end, as one of the tools here (`bct`) does.

## 4. Change it or declare it

A mismatch stays one until you act. Change the library (halve the sum on undirected graphs), or, if you mean the
convention, say so. The run wrote what fits to `mylib-out/readings.toml`, one entry per failing row. Copy the ones
you mean to `mylib/expect/documented.toml` and fill in each `reason`:

```toml
[[documented]]
fixture = "karate"
measure = "betweenness"
oracle = "definition"
reason = "ordered pairs are counted: twice the value on an undirected graph"
reading = [{same_as = "bct"}]            # another source's value; or a factor, [{scale = 2.0}]
```

The runner then holds your value to the reading: anything else on that row is wrong again. Record the values that no
reference holds, look at them, and run once more:

```sh
python3 -m runner verify --candidate mylib --out mylib-out --pin
python3 -m runner verify --candidate mylib --out mylib-out
```

## 5. Time it

Timing is a second program with its own protocol, because it asks other things of your library: the same measure
many times, on larger graphs, with the clock inside your process. An adapter for one does not serve the other.

| | Judging | Timing |
|---|---|---|
| command | `python3 -m runner verify --candidate DIR` | `python3 bench/rounds.py --candidate DIR` |
| complete example | this page | `bench/example_candidate/` |
| who speaks the protocol | `runner.adapters.host` for a Python module; a program in another language reads and writes the messages itself (`runner/candidate.py`) | your program (`bench/PROTOCOL.md`) |
| `candidate.toml` | `name`, `protocol = 1`, `cmd` with `{python}` and `{dir}` | `name`, `protocol = 1`, `cmd` run in the directory, `threads` |
| `entries.toml` | `[verify]`: measure = call | optional; the measures are named in the answer to `hello` |
| measures | keys of `harness/manifest/*.yaml` | keys of `bench/measures.yaml` |
| graph file | CSV: `from,to[,weight]` | `NETEDGE1`, binary (`bench/README.md`) |
| proof of the load | `loaded_n`, `loaded_m`, `degree_digest`, `edge_digest` (the host derives them from `describe`) | `n`, `m`, `deg_sq`, `deg_max`, and `out_sq` on a directed graph |
| `call` answers | `inner_s`, `token` | `status`, `seconds` (a list, one per repeat), `threads`, `handle` when `keep` is set |
| `fetch` answers | the whole answer | a `digest` with the measure's `check` keys (`bench/measures.yaml`), the proof that equal work was done |

```sh
python3 bench/rounds.py --graphs kron10 --tools networkx --candidate DIR --out cells.jsonl
python3 bench/verdict.py report cells.jsonl
```

A machine that is busy with something else is refused (exit code 3), not timed.
