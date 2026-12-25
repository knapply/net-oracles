"""Records every file of the repository that a Python program opens (scripts/opened.py reads the record).
Python imports this module at the start of each process when this directory is on PYTHONPATH; without the
variable OPENED it does nothing. One line per file and process, appended at once, so that a worker that ends
without its exit handlers is recorded too."""
import os
import sys

_dir, _root = os.environ.get("OPENED"), os.environ.get("GITHUB_WORKSPACE") or os.getcwd()
if _dir:
    _root = os.path.realpath(_root) + os.sep
    _out = os.path.realpath(_dir)
    os.makedirs(_out, exist_ok=True)
    _seen, _busy = set(), [False]

    def _hook(event, args):
        if event != "open" or _busy[0] or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        if isinstance(args[0], str) and args[0].startswith("/proc/"):    # the runner's sampling: no file of ours
            return
        _busy[0] = True
        try:
            p = os.path.abspath(os.fsdecode(args[0]))
            if p not in _seen and p.startswith(_root) and not p.startswith(_out) and "/.git/" not in p:
                _seen.add(p)
                fd = os.open(os.path.join(_out, f"{os.getpid()}.txt"), os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
                os.write(fd, (p[len(_root):] + "\n").encode())
                os.close(fd)
        except (OSError, ValueError):
            pass
        finally:
            _busy[0] = False

    sys.addaudithook(_hook)
