"""What the workflows run is pinned (finding B21): every action a workflow or a local action uses is
named by a full commit sha with the release it is in a comment (a tag can be moved to other code; a
commit cannot); a workflow that writes (any `write` permission) runs on a named runner image, not one
that moves; every package `pip install` names outside a lock is pinned by version; and the installer of
the conda environments, micromamba, comes only through harness/tools/micromamba.sh, which refuses bytes
whose sha256 is not the one in harness/tools/locks/micromamba.txt. Each rule has a plant."""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / "harness" / "tools" / "micromamba.sh"

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+)(.*)$")
PINNED = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_./-]+)?@[0-9a-f]{40}")
COMMENT = re.compile(r"\s+#\s*v\d+\.\d+\.\d+\s*$")
WRITES = re.compile(r"^\s*[a-z-]+:\s*write\s*$", re.M)
RUNS_ON = re.compile(r"^\s*runs-on:\s*(.+?)\s*$", re.M)
PIP = re.compile(r"pip install\b(.*)$", re.M)


def workflow_files(root: Path = ROOT) -> list[Path]:
    return sorted((root / ".github" / "workflows").glob("*.yml")) + sorted((root / ".github" / "actions").glob("*/action.yml"))


def unpinned_uses(text: str) -> list[str]:
    """`uses:` lines that are not a local action and not OWNER/REPO[/PATH]@SHA40  # vX.Y.Z."""
    bad = []
    for n, line in enumerate(text.splitlines(), 1):
        m = USES.match(line)
        if not m:
            continue
        ref, rest = m.group(1), m.group(2)
        if ref.startswith("./"):
            continue
        if not PINNED.fullmatch(ref) or not COMMENT.fullmatch(rest):
            bad.append(f"{n}: {line.strip()}")
    return bad


def moving_runners(text: str) -> list[str]:
    """In a workflow that writes, every runner image that moves (`-latest`, or one an expression picks)."""
    if not WRITES.search(text):
        return []
    return [r for r in RUNS_ON.findall(text) if "latest" in r or "${{" in r]


def unpinned_pip(text: str) -> list[str]:
    """Packages a `pip install` names without `==VERSION` (a `-r FILE` lock, or a list read from a lock
    with `$(...)`, is pinned where it is written)."""
    bad = []
    for args in PIP.findall(text):
        words = args.split()
        i = 0
        while i < len(words):
            w = words[i]
            if w.startswith("$(") or w.startswith("#") or w in ("&&", "||", ";", ">", "2>&1", "|"):
                break
            if w in ("-r", "--requirement", "-c", "--constraint", "-e"):
                i += 2
                continue
            if w.startswith("-") or w.startswith(">"):
                i += 1
                continue
            if "==" not in w:
                bad.append(w)
            i += 1
    return bad


def unchecked_micromamba(text: str) -> list[str]:
    """A micromamba that does not come through harness/tools/micromamba.sh: the setup action (it takes
    whatever release is newest and checks no hash)."""
    return [line.strip() for line in text.splitlines() if "setup-micromamba" in line]


class Workflows(unittest.TestCase):
    def test_every_action_is_pinned_by_commit(self):
        bad = {str(p.relative_to(ROOT)): unpinned_uses(p.read_text()) for p in workflow_files()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_writing_workflows_name_their_runner_image(self):
        bad = {str(p.relative_to(ROOT)): moving_runners(p.read_text()) for p in workflow_files()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_pip_installs_are_pinned(self):
        bad = {str(p.relative_to(ROOT)): unpinned_pip(p.read_text()) for p in workflow_files()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_micromamba_only_through_the_checked_script(self):
        bad = {str(p.relative_to(ROOT)): unchecked_micromamba(p.read_text()) for p in workflow_files()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    # ---- plants: the workflows as they were before the fix
    def test_plant_a_movable_tag(self):
        self.assertEqual(len(unpinned_uses("    steps:\n      - uses: actions/checkout@v4\n")), 1)

    def test_plant_a_short_sha_or_no_version_comment(self):
        self.assertEqual(len(unpinned_uses("      - uses: actions/checkout@11d5960a\n")), 1)
        self.assertEqual(len(unpinned_uses(
            "      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262\n")), 1)
        self.assertEqual(len(unpinned_uses(
            "      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4\n")), 1)
        self.assertEqual(unpinned_uses(
            "      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262  # v4.4.0\n"
            "        uses: ./.github/actions/r-lock\n"), [])

    def test_plant_latest_runner_in_a_writing_workflow(self):
        old = "jobs:\n  pack:\n    runs-on: ubuntu-latest\n    permissions:\n      contents: write\n"
        self.assertEqual(moving_runners(old), ["ubuntu-latest"])
        self.assertEqual(moving_runners(old.replace("write", "read")), [])

    def test_plant_unpinned_pip(self):
        self.assertEqual(unpinned_pip("      - run: python -m pip install -q numpy pyyaml\n"), ["numpy", "pyyaml"])
        self.assertEqual(unpinned_pip("      - run: python -m pip install -q -r harness/tools/locks/main.txt\n"
                                      "      - run: python -m pip install -q PyYAML==6.0.4\n"), [])

    def test_plant_setup_micromamba(self):
        self.assertEqual(len(unchecked_micromamba("      - uses: mamba-org/setup-micromamba@v2\n")), 1)


class MicromambaScript(unittest.TestCase):
    """harness/tools/micromamba.sh against a lock of its own (a copy of the script next to a test lock),
    served from a local file: the pinned bytes are installed, any others refused and not written."""

    def run_script(self, blob: bytes, pinned: bytes):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        (d / "tools" / "locks").mkdir(parents=True)
        shutil.copy(SCRIPT, d / "tools" / "micromamba.sh")
        sha = hashlib.sha256(pinned).hexdigest()
        assets = ("linux-64", "linux-aarch64", "osx-arm64", "osx-64", "win-64")
        (d / "tools" / "locks" / "micromamba.txt").write_text(
            "version 9.9.9\n" + "".join(f"sha256-micromamba-{a} {sha}\n" for a in assets))
        (d / "served").write_bytes(blob)
        out = d / "bin" / "micromamba"
        env = dict(os.environ, MICROMAMBA_URL=(d / "served").as_uri())
        r = subprocess.run(["bash", str(d / "tools" / "micromamba.sh"), str(out)], capture_output=True, text=True, env=env)
        return r, out

    @unittest.skipUnless(shutil.which("curl") and shutil.which("bash"), "needs curl and bash")
    def test_pinned_bytes_are_installed(self):
        r, out = self.run_script(b"the pinned installer\n", b"the pinned installer\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(out.read_bytes(), b"the pinned installer\n")
        self.assertTrue(os.access(out, os.X_OK))

    @unittest.skipUnless(shutil.which("curl") and shutil.which("bash"), "needs curl and bash")
    def test_plant_other_bytes_are_refused(self):
        r, out = self.run_script(b"another installer\n", b"the pinned installer\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("refused", r.stderr)
        self.assertFalse(out.exists())
        self.assertFalse(Path(str(out) + ".part").exists())


if __name__ == "__main__":
    unittest.main()
