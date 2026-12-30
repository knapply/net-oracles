"""Kinds of input a candidate says it does not take (expect/declined.toml).

    [[declined]]
    input = "negative_weights"                  # a kind of INPUTS
    measures = ["distances_weighted"]           # manifest entries it holds for; left out: all it maps
    reason = "Dijkstra's method needs lengths of zero or more"

A refusal is a limitation, not an error, as it is for the tools that are tracked here, provided it
is said beforehand and kept: on every graph of that kind the candidate must refuse (raise
runner.adapters.host.Unsupported, or answer `unsupported`). A row it refuses so is `declined`, a
state of its own: never agreed, never not judged, its share printed beside the verdict, and capped
like every row that is not value-checked by expect/budget.toml. A value in place of the refusal is
`answered_where_declined`, which fails, and so does a crash, a timeout or an unreadable answer."""
import os
import tomllib

from runner import candidate
from runner.schema import Outcome, Status

FILE = "declined.toml"
DECLINED = "declined"                           # the class of such a row
# What a library can reasonably not take, as properties of the graph: its direction, or a tag of the
# corpus. Tags that describe a graph's origin or shape for this repository's own use are left out.
INPUTS = ("directed", "undirected", "weighted", "negative_weights", "negative_cycle", "zero_weights",
          "fractional_weights", "loops", "multi_edges", "isolates", "disconnected", "not_strongly_connected", "edgeless", "one_node")


def load(path):
    """The entries of the file, [] when there is none."""
    if not os.path.exists(path):
        return []
    with candidate.reading(path), open(path, "rb") as f:
        rows = tomllib.load(f).get("declined", [])
        if not isinstance(rows, list) or not all(isinstance(e, dict) for e in rows):
            raise ValueError("declined is a list of tables, [[declined]]")
        return rows


def problems(entries, mapped):
    """What is wrong with the entries: `mapped` are the measures the candidate answers."""
    out = []
    for i, e in enumerate(entries, 1):
        at = f"entry {i} ({e.get('input')!r})"
        out += [f"{at}: unknown key {k!r}" for k in sorted(set(e) - {"input", "measures", "reason"})]
        if e.get("input") not in INPUTS:
            out.append(f"{at}: input is not a kind of graph a candidate can decline ({', '.join(INPUTS)})")
        reason = e.get("reason")
        if not isinstance(reason, str) or not reason.strip() or "\n" in reason.strip():
            out.append(f"{at}: needs a reason, in one line")
        ms = e.get("measures")
        if ms is not None and (not isinstance(ms, list) or not ms):
            out.append(f"{at}: measures is a list of entries, or left out for all of them")
        else:
            out += [f"{at}: the candidate maps no measure {m!r}" for m in ms or () if m not in mapped]
    return out


def reason_for(entries, entry, graph):
    """The reason the candidate gives for not taking `graph` ({directed, tags}) on `entry`, or None."""
    kinds = set(graph.get("tags") or ()) | {"directed" if graph["directed"] else "undirected"}
    if graph.get("weighted"):
        kinds.add("weighted")
    for e in entries:
        if e.get("input") in kinds and (e.get("measures") is None or entry in e["measures"]):
            return f"{e['input']}: {str(e.get('reason', '')).strip()}"
    return None


def mark(b):
    """Write the reason into the meta of every planned row the candidate declines."""
    for m in b.meta.values():
        g = b.catalog.get(m["fixture"])
        why = reason_for(b.declined, m["entry"], g) if g else None
        if why:
            m["declined"] = why


def unused(b):
    """Entries that decline nothing of a whole run: they say something no row tests."""
    out = []
    for i, e in enumerate(b.declined, 1):
        if not any(reason_for([e], m["entry"], b.catalog[m["fixture"]]) for m in b.meta.values()
                   if m["fixture"] in b.catalog):
            out.append(f"entry {i} ({e.get('input')!r}): no row of the run is of that kind")
    return out


def settle(row, why, status, detail):
    """The outcome of a declined row, from what the candidate did: refused, answered, or broke."""
    if status == Status.unsupported:
        row.outcome, row.detail = Outcome.declined, f"declined ({why})"
    elif status == Status.ok:
        row.outcome = Outcome.answered_where_declined
        row.detail = f"expect/declined.toml says the candidate does not take this input ({why}), and it gave a value"
    else:                                                   # blocked:<status> stands, a crash among them
        row.detail = f"{detail}; expect/declined.toml promises a refusal here ({why})"
    row.info["class"] = str(row.outcome)
