"""Test tool module: reports what its process can see of its environment."""
import os

NAME = "probe"


def version():
    return "1"


def prepare(graph):
    return graph


def measure(entry, settings, handle):
    with open("/proc/self/environ", "rb") as f:
        names = sorted(kv.split(b"=", 1)[0].decode() for kv in f.read().split(b"\0") if kv)
    if entry == "count":
        return [float(len(names))]
    if entry == "cwd":
        return [float(len(os.getcwd()))]
    raise ValueError("unknown entry")


def to_values(result):
    return result


def names():
    with open("/proc/self/environ", "rb") as f:
        return sorted(kv.split(b"=", 1)[0].decode() for kv in f.read().split(b"\0") if kv)
