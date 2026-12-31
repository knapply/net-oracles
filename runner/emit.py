"""`python3 -m runner emit`: reference values written through the adapter protocol.

    python3 -m runner emit --tool NAME --out DIR [--refs DIR] [--fixtures A,B] [--entries REGEX] [--jobs N]
    python3 -m runner emit --candidate DIR --name NAME --out DIR [--refs DIR] ...

The golden writer as a driver of the one tool interface: for every fixture of the reference
directory (`--refs`, default harness/) one child process speaks the protocol (hello, load with the
load proof, then one call and one fetch per entry), and what it answers is stored as
DIR/<NAME>/<fixture>/<entry>.csv with DIR/<NAME>/VERSION (hello's version). A fetch offers
`golden`: an adapter that answers with the body of the golden file has it stored as it is, after
the one golden parser read it; an adapter that answers values has them written with one number per
line (a grouped vector, references.flatten, one group per line). A refusal (`unsupported`) writes
nothing and is listed; any other failure fails the run.

A fixture whose load proof fails ends the run, unless `--load-mismatch report`: its values are then
written and the fixture is listed in the report (`load_mismatch`), for a tool known to read a
fixture differently from its file until that is fixed.

`--tool NAME` serves the units of a tool tracked in the manifest (harness/unit.py) and plans every
entry that lists it; `--candidate DIR` plans the entries of its entries.toml [verify] and needs
`--name`, the directory its values are written under. `--report FILE` writes what was written and
every refusal as JSON. Nothing is judged here: `runner verify` judges, on the same protocol.
"""
import argparse
import concurrent.futures
import importlib.util
import json
import os
import re
import sys
import tempfile
import time

from runner import candidate as candmod, cells, config, references as refs, run as runmod, verify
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
    if len(flat) >= 2 and flat[0] == float("-inf") and flat[1] >= 0 and float(flat[1]).is_integer():
        rows, i, ok = [], 2, True
        for _ in range(int(flat[1])):
            if i >= len(flat) or not float(flat[i]).is_integer() or flat[i] < 0 or i + 1 + int(flat[i]) > len(flat):
                ok = False
                break
            k = int(flat[i])
            rows.append(tuple(flat[i + 1:i + 1 + k]))
            i += 1 + k
        if ok and i == len(flat):
            return rows
    return list(flat)


def text_of(rows):
    """One row per line, cells as runner/cells.py writes them (the form harness/common.py write_values
    writes: 17 significant digits, nan, inf, -inf, NA)."""
    return "value\n" + "".join(cells.format_line(v) + "\n" for v in rows)


def emit_fixture(cand, cfg, g, gid, plan, out_dir, name, log_dir, report_load=False, peaks=None):
    """One child for one fixture. Returns (written paths, refusals, version, packages, load mismatch or
    None). `report_load`: a failed load proof is returned, not raised. `peaks`, when given, receives
    each cell's highest sampled resident memory and wall time ({fixture, entry, peak_mb, seconds, status}): the child's
    resident memory while the cell ran, what it still holds from earlier cells included. A cell
    that crosses the memory limit fails the fixture, but only once the rest of its plan has run in
    a fresh child, so that one run measures every cell; any other failure ends the fixture."""
    lim = dict(cfg["limits"])
    argv = list(cand.cmd)
    env = config.child_env(cfg, 1, cand.env)
    written, refused, mismatch, first_oom = [], [], None, None
    starts = 0

    def start():
        nonlocal mismatch, starts
        err = os.path.join(log_dir, f"{name}-{gid}.err" if not starts else f"{name}-{gid}.{starts}.err")
        starts += 1
        child = runmod.Child(argv, env, config.REPO, err, lim, time.monotonic(), lambda cpu: None)
        try:
            hello, _, _ = child.rpc({"op": "hello"}, before_hello=True)
            if hello["ok"] is False:
                raise runmod.CellFail(Status.missing_tool,
                                      str(hello.get("missing_tool") or hello.get("error"))[:250])
            runmod.check_shape("hello", hello)
            child.t0 = time.monotonic()
            lresp, _, _ = child.rpc({"op": "load", **{k: v for k, v in g.items() if k not in
                                                      ("degree_digest", "edge_digest", "tags", "meta_sha256", "sha256")
                                                      and v is not None}})
            if lresp["ok"] is False:
                raise runmod.failure_of("load", lresp)
            runmod.check_shape("load", lresp)
            try:
                runmod.check_load(lresp, g, g.get("degree_digest"), g.get("edge_digest"))
            except runmod.CellFail as e:
                if not report_load:
                    raise
                mismatch = str(e)
        except BaseException:
            child.kill()
            raise
        return child, hello

    child, hello = start()
    try:
        for key, call, mode in plan:
            if child is None:
                child, _ = start()
            child.t0 = begun = time.monotonic()
            child.cell_peak_kb = 0
            try:
                cell = emit_cell(child, key, call, mode, gid, out_dir, name, refused, written)
            except runmod.CellFail as e:
                if peaks is not None:
                    peaks.append({"fixture": gid, "entry": key, "peak_mb": child.cell_peak_kb // 1024,
                                  "seconds": round(time.monotonic() - begun, 1), "status": getattr(e.status, "value", e.status)})
                fail = e if str(e.detail).startswith(key) else runmod.CellFail(e.status, f"{key} on {gid}: {e.detail}")
                if e.status != Status.oom:
                    raise fail from e
                first_oom = first_oom or fail
                child.kill()
                child = None
                continue
            if peaks is not None:
                child.sample()
                peaks.append({"fixture": gid, "entry": key, "peak_mb": child.cell_peak_kb // 1024,
                              "seconds": round(time.monotonic() - begun, 1), "status": cell})
    finally:
        if child is not None:
            child.kill()
    if first_oom is not None:
        raise first_oom
    return written, refused, hello["version"], hello.get("packages"), mismatch


def emit_cell(child, key, call, mode, gid, out_dir, name, refused, written):
    """One cell on the fixture the child has loaded: its file written (`written`) or its refusal
    listed (`refused`). Returns "written" or "refused"."""
    resp, _, _ = child.rpc({"op": "call", "entry": key, "loops": 1,
                            "settings": {"call": call, "mode": mode, "fixture": gid}})
    if resp["ok"] is False:
        if resp.get("unsupported"):
            refused.append({"fixture": gid, "entry": key, "reason": str(resp["unsupported"])[:250]})
            return "refused"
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
    return "written"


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
    ap.add_argument("--load-mismatch", choices=("fail", "report"), default="fail",
                    help="a fixture whose load proof fails: fail the run (default), or write its values and list it")
    ap.add_argument("--jobs", type=int, default=1, help="fixtures at once, one child each")
    ap.add_argument("--config")
    ap.add_argument("--mem-mb", type=int,
                    help="this run's limit of a child's resident memory, in place of [limits] mem_mb of the "
                         "config (a run that checks bytes, not resources, on a machine with more memory)")
    ap.add_argument("--wall-s", type=float,
                    help="this run's wall limit of one cell, in place of [limits] wall_s of the config (a run "
                         "that checks bytes, not speed, on references a slow scripted oracle wrote)")
    ap.add_argument("--print-slowest", type=int, default=0, metavar="N",
                    help="print the N cells that took longest, a run that fails included (the report lists every cell's seconds)")
    ap.add_argument("--print-peak-mb", type=int,
                    help="print every cell whose highest sampled resident memory reached this many MB "
                         "(the report lists every cell's peak)")
    args = ap.parse_args(argv)
    if bool(args.tool) == bool(args.candidate):
        ap.error("one of --tool NAME and --candidate DIR")
    over = {k: v for k, v in (("mem_mb", args.mem_mb), ("wall_s", args.wall_s)) if v}
    cfg = config.load(args.config, {"limits": over} if over else None)
    with tempfile.TemporaryDirectory() as scratch:
        return run(ap, args, cfg, scratch)


def run(ap, args, cfg, scratch):
    if args.tool:
        _unit_module().write_candidate(args.tool, __import__("pathlib").Path(scratch) / "cand")
        cand, name = candmod.load(os.path.join(scratch, "cand")), args.tool
    else:
        if not args.name:
            ap.error("--candidate needs --name, the directory its values are written under")
        cand, name = candmod.load(args.candidate), args.name
    catalog = verify.corpus(args.refs)
    want = set(args.fixtures.split(",")) if args.fixtures else None
    sel = re.compile(args.entries) if args.entries else None
    manifest = [(key, spec) for _area, key, spec in refs.load_manifest(args.refs, cand.verify_entries)
                if not sel or sel.search(key)]
    log_dir = os.path.join(scratch, "logs")
    os.makedirs(log_dir)
    written, refused, versions, packages, mismatches, peaks = [], [], set(), None, [], []
    work = []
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
        work.append((gid, g, plan))

    def one(item):
        gid, g, plan = item
        try:
            return gid, emit_fixture(cand, cfg, g, gid, plan, args.out, name, log_dir,
                                     args.load_mismatch == "report", peaks), None
        except runmod.CellFail as e:
            return gid, None, e

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        results = list(pool.map(one, work))
    if args.print_peak_mb is not None:
        for p in sorted(peaks, key=lambda p: (p["fixture"], p["entry"])):
            if p["peak_mb"] >= args.print_peak_mb:
                print(f"emit: {name} {p['entry']} on {p['fixture']}: peak resident memory {p['peak_mb']} MB "
                      f"({p['status']}; limit {cfg['limits']['mem_mb']} MB)")
    for p in sorted(peaks, key=lambda p: (-p["seconds"], p["fixture"], p["entry"]))[:args.print_slowest]:
        print(f"emit: {name} {p['entry']} on {p['fixture']}: {p['seconds']} s ({p['status']})")
    if args.report:
        def report(**more):
            with open(args.report, "w") as f:
                json.dump({"tool": name, "packages": packages, "refused": refused, "load_mismatch": mismatches,
                           "written": sorted(os.path.relpath(p, args.out).replace(os.sep, "/") for p in written),
                           "mem_mb": cfg["limits"]["mem_mb"],
                           "peaks": sorted(peaks, key=lambda p: (p["fixture"], p["entry"])), **more}, f, indent=1)
    for gid, got, err in results:
        if err is not None:
            log = os.path.join(log_dir, f"{name}-{gid}.err")
            tail = open(log, errors="replace").read()[-2000:] if os.path.exists(log) else ""
            status = getattr(err.status, "value", err.status)
            print(f"emit: {name} on {gid}: {status}: {err}\n{tail}", file=sys.stderr)
            if args.report:
                report(failed={"fixture": gid, "status": status, "detail": str(err)})
            return 1
        w, r, version, packages, mismatch = got
        if mismatch:
            mismatches.append({"fixture": gid, "detail": mismatch})
            print(f"emit: {name} on {gid}: load proof failed, reported: {mismatch}", file=sys.stderr)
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
    n_ref = sum(1 for x in refused if x["reason"].startswith("refused:"))
    print(f"emit: {name}: wrote {len(written)} golden files, {len(refused) - n_ref} cells without a value, "
          f"{n_ref} refused"
          + (f", {len(mismatches)} fixtures loaded differently from their files" if mismatches else ""))
    if args.report:
        report()
    return 0


if __name__ == "__main__":
    sys.exit(main())
