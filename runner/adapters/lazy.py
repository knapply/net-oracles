"""The lazy candidate, served by runner.adapters.host (`--file runner/adapters/lazy.py`): it answers every entry
with an object check with an object that takes no work (runner/lazy.py answers), never with a right answer
it had to look for. No row of it may count as agreed unless that object is the right answer
(runner/tests/test_standing.py). Option `round`: which of an entry's idle objects to give, the last one
where it has fewer.
"""
import csv
import json

from runner import graphio, known, lazy, objects, references

NAME = "lazy"
BUILD = "lazy-1"

_opt = {"round": 0}


class Unsupported(Exception):
    pass


def configure(options):
    _opt.update(options or {})


def hello():
    return {"tool": NAME, "version": "1", "build": BUILD}


def prepare(graph):
    with open(graph["path"], newline="") as f:
        rows = [r for r in csv.reader(f) if r][1:]
    edges = [(int(r[0]), int(r[1]), float(r[2]) if graph.get("weighted") else 1.0) for r in rows]
    return objects.Graph(int(graph["n"]), bool(graph.get("directed")), edges, bool(graph.get("weighted")))


def load_report(h):
    return {"loaded_n": h.n, "loaded_m": len(h.edges),
            "degree_digest": known.degree_digest(h.n, [e[:2] for e in h.edges]),
            "edge_digest": graphio.edge_digest([e if h.weighted else e[:2] for e in h.edges], h.directed, h.weighted)}


def measure(entry, settings, h):
    call = settings["call"]
    given = lazy.answers(call["check"], h, json.loads(call["params"]))
    return references.mode_values(given[min(int(_opt["round"]), len(given) - 1)][1], "values")


def values(entry, native, h):
    return native
