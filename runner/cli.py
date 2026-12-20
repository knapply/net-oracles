"""Command line: `python3 -m runner selftest | run SPEC.json`."""
import argparse
import json
import sys

from runner import config, judge, plan as planmod, run as runmod, store as storemod


def cmd_run(args):
    cfg = config.load(args.config)
    with open(args.spec) as f:
        spec = json.load(f)
    plan = planmod.expand(spec, planmod.host_context(cfg))
    st = storemod.Store(args.store or config.store_path(cfg), emit=lambda s: print(s, file=sys.stderr))
    try:
        ex = runmod.Executor(cfg, st, out_dir=args.out)
        recs = ex.run(plan, audit_seed=args.seed)
        v = judge.judge(plan, recs, ex.blob_getter(), cfg, ex.audit_rows)
    finally:
        st.close()
    for line in v.summary_lines():
        print(line)
    return 0 if v.passed else 1


def main(argv):
    ap = argparse.ArgumentParser(prog="python3 -m runner")
    sub = ap.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("selftest", help="run the planted faults through the real executor and judge")
    st.add_argument("--only", help="comma-separated plant ids")
    st.add_argument("-v", "--verbose", action="store_true", help="print executor progress lines")
    st.add_argument("--count", action="store_true",
                    help="print the number of plants a full selftest runs (len(PLANTS)) and exit")
    sub.add_parser("known", help="known answers through the NetworkX adapter and a candidate", add_help=False)
    sub.add_parser("verify", help="a candidate on the small corpus against a reference pack", add_help=False)
    sub.add_parser("randomized", help="the layered checks of the randomized measures", add_help=False)
    sub.add_parser("emit", help="reference values of a tool, written through the adapter protocol", add_help=False)
    rn = sub.add_parser("run", help="plan, run and judge a plan spec (JSON)")
    rn.add_argument("spec")
    rn.add_argument("--store")
    rn.add_argument("--out", required=True)
    rn.add_argument("--config")
    rn.add_argument("--seed", default="")
    if argv and argv[0] == "known":
        from runner import known_run
        return known_run.main(argv[1:])
    if argv and argv[0] == "emit":
        from runner import emit
        return emit.main(argv[1:])
    if argv and argv[0] == "randomized":
        from runner import randomized
        return randomized.main(argv[1:])
    if argv and argv[0] == "verify":
        from runner import verify
        return verify.main(argv[1:])
    args = ap.parse_args(argv)
    if args.cmd == "selftest":
        from runner import selftest
        if args.count:
            print(len(selftest.PLANTS))
            return 0
        return selftest.main(only=args.only.split(",") if args.only else None, verbose=args.verbose)
    return cmd_run(args)
