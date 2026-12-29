"""One draw of a tool at one seed, for a pool of processes started afresh.

Such a process gets a function by the name of its module and imports it. An oracle script has no
name to import: it is __main__ on its own and `unit_...` where harness/unit.py loads it for the
adapter. So the function stands here, beside the scripts, on the path that the pool hands on.
"""


def draw(job):
    f, g, niter, nrand, s = job
    return f(g, niter=niter, nrand=nrand, seed=s)
