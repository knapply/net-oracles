"""`python3 -m runner emit`: reference values written through the adapter protocol.

    python3 -m runner emit --tool NAME --out DIR [--refs DIR] [--fixtures A,B] [--entries REGEX]
    python3 -m runner emit --candidate DIR --name NAME --out DIR [--refs DIR] ...

The golden writer as a driver of the one tool interface: for every fixture of the reference
directory (`--refs`, default harness/) one child process speaks the protocol (hello, load with the
load proof, then one call and one fetch per entry), and what it answers is stored as
DIR/<NAME>/<fixture>/<entry>.csv with DIR/<NAME>/VERSION (hello's version). A fetch offers
`golden`: an adapter that answers with the body of the golden file has it stored as it is, after
the one golden parser read it; an adapter that answers values has them written with one number per
line (a grouped vector, references.flatten, one group per line). A refusal (`unsupported`) writes
nothing and is listed; any other failure fails the run.

`--tool NAME` serves the units of a tool tracked in the manifest (harness/unit.py) and plans every
entry that lists it; `--candidate DIR` plans the entries of its entries.toml [verify] and needs
`--name`, the directory its values are written under. `--report FILE` writes what was written and
every refusal as JSON. Nothing is judged here: `runner verify` judges, on the same protocol.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import tempfile
import time

from runner import candidate as candmod, config, references as refs, run as runmod, verify
from runner.schema import Status


def _unit_module():
    path = os.path.join(config.REPO, "harness", "unit.py")
    spec = importlib.util.spec_from_file_location("harness_unit", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def unflatten(flat):
    """The rows of a flat vector (references.flatten): plain values one per row, or the groups of
    the header form."""
    if len(flat) >= 2 and flat[0] == float("-inf") and flat[1] >= 0 and flat[1] == int(flat[1]):
        rows, i, ok = [], 2, True
        for _ in range(int(flat[1])):
            if i >= len(flat) or flat[i] < 0 or flat[i] != int(flat[i]) or i + 1 + int(flat[i]) > len(flat):
                ok = False
                break
            k = int(flat[i])
            rows.append(tuple(flat[i + 1:i + 1 + k]))
            i += 1 + k
        if ok and i == len(flat):
            return rows
    return list(flat)


def text_of(rows):
    """One row per line at 17 significant digits (the form harness/common.py write_values writes)."""
    out = ["value\n"]
    for v in rows:
        if isinstance(v, tuple):
            out.append(" ".join(f"{float(x):.17g}" for x in v) + "\n")
        else:
            out.append(f"{float(v):.17g}\n")
    return "".join(out)


def emit_fixture(cand, cfg, g, gid, plan, out_dir, name, log_dir, emit):
    """One child for one fixture. Returns (written paths, refusals, version, packages)."""
    lim = dict(cfg["limits"])
    argv = list(cand.cmd)
    env = config.child_env(cfg, 1, cand.env)
    child = runmod.Child(argv, env, config.REPO, os.path.join(log_dir, f"{name}-{gid}.err"), lim,
                         time.monotonic(), lambda cpu: None)
    written, refused = [], []
    try:
        hello, _, _ = child.rpc({"op": "hello"}, before_hello=True)
        if hello["ok"] is False:
            raise runmod.CellFail(Status.missing_tool, str(hello.get("missing_tool") or hello.get("error"))[:250])
        runmod.check_shape("hello", hello)
        child.t0 = time.monotonic()
        lresp, _, _ = child.rpc({"op": "load", **{k: v for k, v in g.items() if k not in
                                                  ("degree_digest", "edge_digest", "tags", "meta_sha256", "sha256")
                                                  and v is not None}})
        if lresp["ok"] is False:
            raise runmod.failure_of("load", lresp)
        runmod.check_shape("load", lresp)
        runmod.check_load(lresp, g, g.get("degree_digest"), g.get("edge_digest"))
        for key, call, mode in plan:
            child.t0 = time.monotonic()
            resp, _, _ = child.rpc({"op": "call", "entry": key, "loops": 1,
                                    "settings": {"call": call, "mode": mode, "fixture": gid}})
            if resp["ok"] is False:
                if resp.get("unsupported"):
                    refused.append({"fixture": gid, "entry": key, "reason": str(resp["unsupported"])[:250]})
                    continue
                raise runmod.CellFail(Status.error, f"{key} on {gid}: {str(resp.get('error'))[:250]}")
            runmod.check_shape("call", resp)
            child.t0 = time.monotonic()
            fresp, _, _ = child.rpc({"op": "fetch", "token": resp["token"], "golden": True})
            if fresp["ok"] is False:
                raise runmod.CellFail(Status.error, f"{key} on {gid}: fetch: {str(fresp.get('error'))[:250]}")
            runmod.check_shape("fetch", fresp)
            if "golden" in fresp:
                text = fresp["golden"]
                if not isinstance(text, str) or not text.endswith("\n") or text.split("\n", 1)[0] != "value":
                    raise runmod.CellFail(Status.garbage, f"{key} on {gid}: the golden text has no `value` header line")
                refs.parse_golden_text(text)             # must read as numbers
            else:
                text = text_of(unflatten(list(runmod.doubles(fresp["values"]))))
            d = os.path.join(out_dir, name, gid)
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, key + ".csv")
            with open(path, "w", newline="") as f:
                f.write(text)
            written.append(path)
    finally:
        child.kill()
    return written, refused, hello["version"], hello.get("packages")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python3 -m runner emit", description=__doc__.split("\n\n")[0])
    ap.add_argument("--tool")
    ap.add_argument("--candidate")
    ap.add_argument("--name")
    ap.add_argument("--refs", default=os.path.join(config.REPO, "harness"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--fixtures")
    ap.add_argument("--entries")
    ap.add_argument("--report")
    ap.add_argument("--config")
    args = ap.parse_args(argv)
    if bool(args.tool) == bool(args.candidate):
        ap.error("one of --tool NAME and --candidate DIR")
    cfg = config.load(args.config)
    scratch = tempfile.TemporaryDirectory()
    if args.tool:
        _unit_module().write_candidate(args.tool, __import__("pathlib").Path(scratch.name) / "cand")
        cand, name = candmod.load(os.path.join(scratch.name, "cand")), args.tool
    else:
        if not args.name:
            ap.error("--candidate needs --name, the directory its values are written under")
        cand, name = candmod.load(args.candidate), args.name
    catalog = verify.corpus(args.refs)
    want = set(args.fixtures.split(",")) if args.fixtures else None
    sel = re.compile(args.entries) if args.entries else None
    manifest = [(key, spec) for _area, key, spec in refs.load_manifest(args.refs, cand.verify_entries)
                if not sel or sel.search(key)]
    log_dir = os.path.join(scratch.name, "logs")
    os.makedirs(log_dir)
    written, refused, versions, packages = [], [], set(), None
    for gid, g in catalog.items():
        if want and gid not in want:
            continue
        plan = []
        for key, spec in manifest:
            if args.tool and args.tool not in spec.get("oracles", {}):
                continue
            if verify.applies(spec, g):
                os_ = spec.get("oracles", {}).get(name) or {}
                plan.append((key, cand.verify_entries[key] or spec.get("params"),
                             os_.get("compare", spec.get("compare", "values"))))
        try:
            w, r, version, packages = emit_fixture(cand, cfg, g, gid, plan, args.out, name, log_dir, print)
        except runmod.CellFail as e:
            log = os.path.join(log_dir, f"{name}-{gid}.err")
            tail = open(log, errors="replace").read()[-2000:] if os.path.exists(log) else ""
            print(f"emit: {name} on {gid}: {e.status.value if hasattr(e.status, 'value') else e.status}: {e}\n{tail}",
                  file=sys.stderr)
            return 1
        written += w
        refused += r
        versions.add(version)
    if len(versions) > 1:
        print(f"emit: the adapter reported different versions: {sorted(versions)}", file=sys.stderr)
        return 1
    if versions:
        os.makedirs(os.path.join(args.out, name), exist_ok=True)
        with open(os.path.join(args.out, name, "VERSION"), "w", newline="") as f:
            f.write(versions.pop().rstrip("\n") + "\n")
    print(f"emit: {name}: wrote {len(written)} golden files, {len(refused)} refused")
    if args.report:
        with open(args.report, "w") as f:
            json.dump({"tool": name, "packages": packages, "refused": refused,
                       "written": sorted(os.path.relpath(p, args.out).replace(os.sep, "/") for p in written)},
                      f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
