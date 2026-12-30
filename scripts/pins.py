#!/usr/bin/env python3
"""The pins of the reference pack: one pack for the agreement lane and the example candidate, and an
alarm when the pack no longer holds the networks of the tree.

    python3 scripts/pins.py check            # every pin names one pack, and it holds the tree's fixtures
    python3 scripts/pins.py check --lock     # and the tree's harness/ is the pack's, byte for byte
    python3 scripts/pins.py move DIR         # point every pin at the pack whose archives are in DIR

The pins are agreement/pin.toml (the pack scripts/agreement.py judges, with its tool versions and
its `[fixtures]`: the sha256 of each network's edges.csv, 16 hex digits, and the sized
assets scripts/sized_agreement.py judges) and the pin.toml of every
candidate in examples/ (tag, commit, sha256 of the pack, and the sized assets of the same tag).

`check` fails when

- the pins do not all name one tag, one commit and one sha256;
- a network of harness/fixtures is not in the pinned pack, or its edges differ, and
  agreement/unpacked_fixtures.toml does not list it: a network the agreement lane does not judge is
  named there, with the reason and the date it was added, until a pack holds it;
- a network of the pinned pack is no longer in the tree;
- the published list of the small networks (data/fixtures.json) is not the tree's;
- a listed network is in the pack as it is in the tree (the listing is stale: drop it);
- the pinned commit is not in the history of HEAD. A branch may pin a commit of its own, which reaches main with
  the branch if it is merged and not squashed or rebased; on main this alarm says when it did not;
- README.md says that the pinned pack is not published and its tag exists, or does not say so and the tag does not exist
  (asked only in a clone that has the tags of the packs before it).

A network joins the tree before any pack can hold it; the list is what keeps that interval visible. With `--lock` the list must be empty, and no file of harness/ may
differ between the pinned commit and HEAD: what is judged is then exactly what is committed.

`move` reads refpack-TAG.tar.zst, harness-TAG.tar.zst and the sized assets a candidate pins from DIR,
holds each to its .sha256 file, reads the tag, commit, tool versions and networks out of the archives
and rewrites every pin; nothing is typed by hand. packs/LOCK_PACK.md has the whole procedure.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORMS = {"tag": r"\d{4}\.\d{2}\.\d+", "commit": r"[0-9a-f]{40}", "refpack_sha256": r"[0-9a-f]{64}"}
TIERS = ("mid", "large")
LIST = Path("agreement") / "unpacked_fixtures.toml"


def digest(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()[:16]


def tree_fixtures(root: Path) -> dict[str, str]:
    """{network: digest of its edges.csv} of harness/fixtures."""
    return {p.parent.name: digest(p.read_bytes()) for p in sorted((root / "harness" / "fixtures").glob("*/edges.csv"))}


def pack_fixtures(files: dict[str, bytes]) -> dict[str, str]:
    """The same of the files of a reference pack."""
    return {rel.split("/")[1]: digest(b) for rel, b in sorted(files.items())
            if rel.startswith("fixtures/") and rel.endswith("/edges.csv") and rel.count("/") == 2}


def candidate_pins(root: Path) -> list[Path]:
    return sorted((root / "examples").glob("*/pin.toml"))


def read(path: Path) -> dict:
    return tomllib.loads(path.read_text()) if path.exists() else {}


def fixture_problems(pinned: dict[str, str], tree: dict[str, str], listed: dict[str, dict]) -> list[str]:
    """Where the pinned pack's networks and the tree's differ without a listing, and stale listings."""
    out = []
    for g in sorted(set(pinned) | set(tree)):
        if pinned.get(g) == tree.get(g):
            if g in listed:
                out.append(f"{LIST}: {g} is in the pinned pack as it is in the tree: drop the listing")
        elif g not in tree:
            out.append(f"fixture {g} is in the pinned pack but not in harness/fixtures")
        elif g not in listed:
            out.append(f"fixture {g} is " + ("not in the pinned pack" if g not in pinned else "another network in the pinned pack")
                       + f": no agreement state says anything about it. Cut a pack and move the pins (packs/LOCK_PACK.md), "
                       f"or list it in {LIST} until one is cut")
    out += [f"{LIST}: {g} is not in harness/fixtures" for g in sorted(set(listed) - set(tree) - set(pinned))]
    return out


def history_problem(root: Path, commit: str) -> str | None:
    """Why the pinned commit is not one that HEAD contains; None where it is."""
    r = subprocess.run(["git", "-C", str(root), "merge-base", "--is-ancestor", commit, "HEAD"], capture_output=True, text=True)
    return None if r.returncode == 0 else (
        f"agreement/pin.toml: commit {commit} is not in the history of HEAD, so no release can be cut from it on main "
        "(a branch that pins its own commit is merged, never squashed or rebased)" + (f": {r.stderr.strip()}" if r.stderr.strip() else ""))


def published_problem(tags: set[str], tag: str, readme: str) -> str | None:
    """Whether README.md says of the pinned pack's release what the tags of the clone show; None without tags of packs."""
    if not any(re.fullmatch(FORMS["tag"], t) for t in tags):
        return None
    said = f"Pack {tag}, which the example candidate is pinned to, is not published" in " ".join(readme.split())
    return None if said != (tag in tags) else (
        f"README.md says that pack {tag} is not published, and its tag exists" if said else
        f"README.md does not say that pack {tag} is not published, and no tag of it exists")


def check(root: Path = ROOT, lock: bool = False) -> list[str]:
    main = read(root / "agreement" / "pin.toml")
    out = []
    if (root / ".git").exists() and (why := history_problem(root, str(main.get("commit")))):
        out.append(why)
    if (root / ".git").exists() and (root / "README.md").exists():
        tags = subprocess.run(["git", "-C", str(root), "tag"], capture_output=True, text=True).stdout.split()
        if why := published_problem(set(tags), str(main.get("tag")), (root / "README.md").read_text()):
            out.append(why)
    for k, form in FORMS.items():
        if not re.fullmatch(form, str(main.get(k, ""))):
            out.append(f"agreement/pin.toml: {k} {main.get(k)!r} is not of the form {form}")
    for p in candidate_pins(root):
        pin, rel = read(p), p.relative_to(root)
        out += [f"{rel}: {k} {pin.get(k)!r}, agreement/pin.toml {main.get(k)!r}: one pack for every pin"
                for k in FORMS if pin.get(k) != main.get(k)]
        out += [f"{rel}: [sized.{tier}] {k} {s.get(k)!r}, the pack's {main.get(k)!r}"
                for tier, s in sorted((pin.get("sized") or {}).items()) for k in ("tag", "commit") if s.get(k) != main.get(k)]
        for tier, s in sorted((pin.get("sized") or {}).items()):
            theirs = ((main.get("sized") or {}).get(tier) or {}).get("sha256")
            if s.get("sha256") != theirs:
                out.append(f"{rel}: [sized.{tier}] sha256 {s.get('sha256')!r}, agreement/pin.toml {theirs!r}")
    for tier in TIERS:
        s = (main.get("sized") or {}).get(tier) or {}
        out += [f"agreement/pin.toml: [sized.{tier}] {k} {s.get(k)!r}, the pack's {main.get(k)!r}"
                for k in ("tag", "commit") if s.get(k) != main.get(k)]
    listed = {}
    for r in read(root / LIST).get("fixture", []):
        if not all(str(r.get(k) or "").strip() for k in ("name", "why", "added")):
            out.append(f"{LIST}: a listing needs name, why and added: {r}")
        listed[r.get("name")] = r
    if not main.get("fixtures"):
        out.append("agreement/pin.toml: no [fixtures] (the networks of the pinned pack)")
    else:
        out += fixture_problems(main["fixtures"], tree_fixtures(root), listed)
    public = root / "data" / "fixtures.json"
    if public.exists():
        named = {f["name"] for f in json.loads(public.read_text()) if f["tier"] == "small"}
        out += [f"data/fixtures.json (the published list of networks) and harness/fixtures disagree on {g}"
                for g in sorted(named ^ set(tree_fixtures(root)))]
    if lock:
        out += [f"locked, but {LIST} lists {g}" for g in sorted(listed)]
        r = subprocess.run(["git", "-C", str(root), "diff", "--name-only", str(main.get("commit")), "HEAD", "--", "harness"],
                           capture_output=True, text=True)
        changed = r.stdout.split()
        if r.returncode != 0:
            out.append(f"the pinned commit cannot be compared with HEAD: {r.stderr.strip()}")
        elif changed:
            out.append(f"{len(changed)} files of harness/ differ from the pinned commit (the first: {changed[0]})")
    return out


# ------------------------------------------------------------------ move

def archive(directory: Path, name: str) -> str:
    """The sha256 of an archive of `directory`, held to its .sha256 file."""
    have = hashlib.sha256((directory / name).read_bytes()).hexdigest()
    want = (directory / (name + ".sha256")).read_text().split()
    if want != [have, name]:
        sys.exit(f"{name}: sha256 {have}, its .sha256 file says {' '.join(want)}")
    return have


def sized_block(tier: str, meta: dict, sha: str) -> list[str]:
    q = json.dumps
    return [f"[sized.{tier}]", f"tag = {q(meta['version'])}", f"commit = {q(meta['harness_commit'])}", f"sha256 = {q(sha)}"]


def agreement_pin(meta: dict, sha: str, fixtures: dict[str, str], sized: dict[str, str]) -> str:
    q = json.dumps
    return "\n".join([
        "# The reference pack the cross-tool agreement lane judges (scripts/agreement.py), written by",
        "# scripts/pins.py move. CI takes refpack-TAG.tar.zst from the tag's release and refuses it unless",
        "# its sha256, PACK.json's tag and harness commit are these.",
        f"tag = {q(meta['version'])}", f"commit = {q(meta['harness_commit'])}", f"refpack_sha256 = {q(sha)}", "",
        "# The sized assets cut from the same commit: what scripts/sized_agreement.py judges.",
        *(ln for tier in TIERS for ln in [*sized_block(tier, meta, sized[tier]), ""]),
        "# The tool versions of the pinned pack, as its PACK.json records them (tool_versions): the version",
        "# each tool's values in the pack were computed with. scripts/agreement.py refuses a pack whose",
        "# PACK.json differs; scripts/version_lock.py holds data/tools.json pack_version to them.",
        "[tool_versions]", *(f"{k} = {q(v, ensure_ascii=False)}" for k, v in sorted(meta["tool_versions"].items())), "",
        "# The networks of the pinned pack: the first 16 hex digits of the sha256 of each edges.csv.",
        "# scripts/agreement.py refuses a pack whose networks differ; scripts/pins.py check fails when the",
        "# tree's differ.",
        "[fixtures]", *(f"{k} = {q(v)}" for k, v in sorted(fixtures.items())), ""])


def candidate_pin(old: dict, meta: dict, sha: str, harness_sha: str, sized: dict[str, str]) -> str:
    q = json.dumps
    out = ["# The reference pack this candidate is gated against (scripts/refpack.py; the packs workflow",
           "# publishes it), written by scripts/pins.py move. CI fetches or rebuilds the pack and refuses it",
           "# unless its sha256 is this one.",
           f"tag = {q(meta['version'])}", f"commit = {q(meta['harness_commit'])}", f"refpack_sha256 = {q(sha)}",
           f"harness_sha256 = {q(harness_sha)}"]
    for tier in sorted(old.get("sized") or {}):
        out += ["", f"# The sized asset of the {tier} tier (scripts/refpack.py sized): its fixtures, goldens, manifest and",
                "# admission rule at the same commit, refused unless its sha256 is this one.",
                *sized_block(tier, meta, sized[tier])]
    return "\n".join(out) + "\n"


def move(directory: Path, root: Path = ROOT) -> list[str]:
    sys.path.insert(0, str(ROOT / "scripts"))
    import refpack
    packs = sorted(directory.glob("refpack-*.tar.zst"))
    if len(packs) != 1:
        sys.exit(f"{directory}: {len(packs)} reference packs, one is needed")
    sha = archive(directory, packs[0].name)
    files = refpack.read_tar_zst(packs[0])
    meta = json.loads(files["PACK.json"])
    tag = meta["version"]
    if packs[0].name != f"refpack-{tag}.tar.zst":
        sys.exit(f"{packs[0].name}: PACK.json says {tag}")
    texts = {root / "agreement" / "pin.toml": agreement_pin(meta, sha, pack_fixtures(files),
                                                             {t: archive(directory, f"sized-{t}-{tag}.tar.zst") for t in TIERS})}
    harness_sha = archive(directory, f"harness-{tag}.tar.zst")
    for p in candidate_pins(root):
        old = read(p)
        sized = {t: archive(directory, f"sized-{t}-{tag}.tar.zst") for t in sorted(old.get("sized") or {})}
        texts[p] = candidate_pin(old, meta, sha, harness_sha, sized)
    for p, t in texts.items():
        p.write_text(t)
    return [str(p.relative_to(root)) for p in texts]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--lock", action="store_true", help="the state at the lock: nothing listed, harness/ as pinned")
    m = sub.add_parser("move")
    m.add_argument("dir", type=Path, help="directory of the pack's archives and .sha256 files")
    a = ap.parse_args(argv)
    if a.cmd == "move":
        for p in move(a.dir):
            print("wrote", p)
        import prose_numbers            # the command of README.md that builds the pack names the pinned commit
        print("\n".join(prose_numbers.write()))
        return 0
    bad = check(lock=a.lock)
    print("\n".join(bad), file=sys.stderr) if bad else None
    pin = read(ROOT / "agreement" / "pin.toml")
    print(f"pins: {len(bad)} problem(s)" if bad else
          f"pins: every pin names pack {pin['tag']}, and it holds the tree's {len(tree_fixtures(ROOT))} networks"
          + (" and its harness/" if a.lock else "")
          + ("" if a.lock or not read(ROOT / LIST) else f" but {len(read(ROOT / LIST).get('fixture', []))} listed in {LIST}"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
