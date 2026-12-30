"""Configuration. The only module under runner/ that may read os.environ.

`runner/config.toml` holds the settings; the process environment is read only
through `env()` and only for the names in ALLOWED_ENV. Children never inherit
the environment: `child_env()` builds theirs from the config.
"""
import copy
import os
import platform
import tomllib

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.toml")
ALLOWED_ENV = ("PATH", "HOME", "GITHUB_RUN_ID", "GITHUB_SHA", "SYSTEMROOT", "OPENED",
               "NETORACLES_EVERY_NETWORK", "NETORACLES_PRINT_WITHOUT")          # two switches of a test


def env(name, default=None):
    if name not in ALLOWED_ENV:
        raise KeyError(f"environment variable {name} is not on the allowlist {ALLOWED_ENV}")
    return os.environ.get(name, default)


def load(path=None, overrides=None):
    """Load the TOML config; `overrides` is a nested dict merged on top."""
    with open(path or DEFAULT_PATH, "rb") as f:
        cfg = tomllib.load(f)
    if overrides:
        _merge(cfg, overrides)
    return cfg


def _merge(base, extra):
    for k, v in extra.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _merge(base[k], v)
        else:
            base[k] = copy.deepcopy(v)


def store_path(cfg):
    p = cfg["store"]["path"]
    return p if os.path.isabs(p) else os.path.join(REPO, p)


def run_id():
    return env("GITHUB_RUN_ID") or None


def commit():
    return env("GITHUB_SHA") or None


def opened_record():
    """The folder a trace of opened files is written to (scripts/opened.py), or None."""
    return os.path.realpath(env("OPENED")) if env("OPENED") else None


def with_variables(extra):
    """The environment of this process with `extra` over it: what the fault proxy hands to the candidate it wraps."""
    return {**os.environ, **{k: str(v) for k, v in extra.items()}}


def child_env(cfg, threads=None, extra=None):
    """The scrubbed environment of a child: PATH, the config's constants, the
    thread pins for the declared thread count, the BLAS kernel on x86-64, PYTHONPATH, and `extra` (the
    variables the tool's catalog entry names)."""
    e = {"PATH": env("PATH") or "/usr/local/bin:/usr/bin:/bin"}
    e.update({k: str(v) for k, v in cfg.get("children", {}).get("env", {}).items()})
    if platform.machine().lower() in ("x86_64", "amd64"):
        e.update({k: str(v) for k, v in cfg.get("children", {}).get("env_x86_64", {}).items()})
    if threads is not None:
        for name in cfg["children"]["thread_vars"]["names"]:
            e[name] = str(int(threads))
    e["PYTHONPATH"] = REPO
    if os.name == "nt" and env("SYSTEMROOT"):
        # Windows: a process without SYSTEMROOT cannot start its socket and crypto libraries
        e["SYSTEMROOT"] = env("SYSTEMROOT")
    if extra:
        e.update({k: str(v) for k, v in extra.items()})
    return e
