"""What the workflows run is pinned (finding B21): every action a workflow or a local action uses is
named by a full commit sha with the release it is in a comment, a container by its digest, the theme of the pages by its commit (a tag can be moved to other code; a
commit cannot); a workflow that writes (any `write` permission) runs on a named runner image, not one
that moves; every `pip install` goes through harness/tools/pip_lock.py, which takes the packages of a
lock and requires the sha256 the lock holds for them; and the installer of
the conda environments, micromamba, comes only through harness/tools/micromamba.sh, from the conda-forge
package (immutable under its name) and never from the release assets of micromamba-releases (replaced in
place on 18 December 2026), and the script refuses a package, binary or version that is not the one in
harness/tools/locks/micromamba.txt. Each rule has a plant."""
import hashlib
import io
import os
import re
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
SCRIPT = ROOT / "harness" / "tools" / "micromamba.sh"

USES = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+)(.*)$")
PINNED = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_./-]+)?@[0-9a-f]{40}")
IMAGE = re.compile(r"docker://[a-z0-9./_-]+@sha256:[0-9a-f]{64}")
THEME = re.compile(r"^remote_theme:\s*[\w.-]+/[\w.-]+@[0-9a-f]{40}\s*(?:#.*)?$", re.M)
COMMENT = re.compile(r"\s+#\s*v\d+\.\d+\.\d+\s*$")
WRITES = re.compile(r"^\s*[a-z-]+:\s*write\s*$", re.M)
RUNS_ON = re.compile(r"^\s*runs-on:\s*(.+?)\s*$", re.M)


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
        if ref.startswith("./") or IMAGE.fullmatch(ref):
            continue
        if not PINNED.fullmatch(ref) or not COMMENT.fullmatch(rest):
            bad.append(f"{n}: {line.strip()}")
    return bad


def moving_runners(text: str) -> list[str]:
    """In a workflow that writes, every runner image that moves (`-latest`, or one an expression picks)."""
    if not WRITES.search(text):
        return []
    return [r for r in RUNS_ON.findall(text) if "latest" in r or "${{" in r]


def unhashed_pip(text: str) -> list[str]:
    """Lines that call pip themselves: a version alone does not fix the bytes, and pip fetches a
    dependency a requirements file forgets at whatever version is newest."""
    return [line.strip() for line in text.splitlines()
            if not line.lstrip().startswith("#") and re.search(r"\b(?:pip3?|uv pip|pipx) install\b|\buv(?:x| tool| run --with)\b", line)]


def unchecked_micromamba(text: str) -> list[str]:
    """A micromamba that does not come through harness/tools/micromamba.sh: the setup action (it takes
    whatever release is newest and checks no hash), or a download of a release asset of
    micromamba-releases (whose bytes can be replaced under the same name, as on 18 December 2026)."""
    return [line.strip() for line in text.splitlines()
            if "setup-micromamba" in line or "micromamba-releases/releases" in line]


def installers() -> list[Path]:
    """The files that may install micromamba: every workflow and the harness's shell tools."""
    return workflow_files() + sorted((ROOT / "harness" / "tools").glob("*.sh")) + sorted((ROOT / "bench").glob("*.sh"))


def newest_of_the_day(text: str) -> list[str]:
    """Lines that take conda or R packages at whatever version is served: a micromamba environment of packages named in
    the line (not an explicit lock; platforms.yml and oracle_env.sh hand on a list where a platform has no lock), and
    install.packages of a repository that is no dated snapshot."""
    code = [ln for ln in text.splitlines() if not ln.lstrip().startswith("#")]
    dated = re.search(r"packagemanager\.posit\.co/cran/.+/\$day\"", text) and '"snapshot" {print $2}' in text
    return [ln.strip() for ln in code if re.search(r"\bcreate -y\b.* -c conda-forge [a-z]", ln)
            or "install.packages(" in ln and not (dated and "options(repos = c(CRAN = '$repo')" in ln)]


class Workflows(unittest.TestCase):
    def test_every_action_is_pinned_by_commit(self):
        bad = {str(p.relative_to(ROOT)): unpinned_uses(p.read_text()) for p in workflow_files()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_writing_workflows_name_their_runner_image(self):
        bad = {str(p.relative_to(ROOT)): moving_runners(p.read_text()) for p in workflow_files()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_every_pip_install_requires_hashes(self):
        bad = {str(p.relative_to(ROOT)): unhashed_pip(p.read_text()) for p in installers()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_conda_and_r_packages_come_from_a_lock_or_a_dated_snapshot(self):
        bad = {str(p.relative_to(ROOT)): newest_of_the_day(p.read_text()) for p in installers()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_the_bench_times_the_versions_the_oracles_checked(self):
        """bench/requirements.txt against the oracles' locks: the tool itself and numpy, scipy and networkx."""
        def version(path, name):
            return re.search(rf"(?m)^{re.escape(name)}==(\S+)", (ROOT / path).read_text())[1]
        envs = "harness/oracles/envs/"
        for name, path in (("numpy", "harness/tools/locks/main.txt"), ("scipy", "harness/tools/locks/main.txt"),
                           ("networkx", "harness/tools/locks/main.txt"), ("igraph", envs + "pyigraph.txt"),
                           ("networkit", envs + "networkit.txt"), ("graphblas-algorithms", envs + "graphblas.txt"),
                           ("python-graphblas", envs + "graphblas.txt"), ("suitesparse-graphblas", envs + "graphblas.txt")):
            self.assertEqual(version("bench/requirements.txt", name), version(path, name), name)
        r = re.search(r"(?m)^R (\S+)", (ROOT / "harness/tools/locks/r.txt").read_text())[1]
        bench = (ROOT / ".github/workflows/bench.yml").read_text()
        self.assertEqual(re.findall(r'r-version: "(.*?)"', bench), [r] * bench.count("actions/setup-r@"))

    @unittest.skipUnless(shutil.which("Rscript"), "R is not installed")
    def test_an_r_package_at_another_version_stops_the_bench(self):
        def run(*lines, pkgs=("utils",)):
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / "r.txt").write_text("# a lock\nsnapshot 2026-11-30\n" + "\n".join(lines) + "\n")
                return subprocess.run(["Rscript", str(ROOT / "bench/versions.R"), str(Path(d) / "r.txt"), *pkgs], capture_output=True).returncode
        r = subprocess.run(["Rscript", "-e", "cat(as.character(getRversion()))"], capture_output=True, text=True).stdout
        self.assertEqual(run(f"R {r}", f"utils {r}"), 0)
        self.assertEqual(run(f"R {r}"), 0)                                 # not in the lock: printed
        self.assertEqual(run(f"R {r}", "utils 0.0.1"), 1)
        self.assertEqual(run("R 0.0.1", f"utils {r}"), 1)
        self.assertEqual(run(f"R {r}", pkgs=("nosuchpackage",)), 1)

    def test_plant_the_newest_of_the_day(self):
        """The bench's installs as they were before 25 December 2026."""
        self.assertEqual(len(newest_of_the_day('          "$RUNNER_TEMP/micromamba" create -y -q -n gt -c conda-forge python=3.12 graph-tool numpy\n'
                                               "  Rscript -e \"install.packages($pk, Ncpus = 4)\"\n")), 2)
        self.assertEqual(len(unhashed_pip('python -m pip install -q "${py[@]}"\n')), 1)

    def test_micromamba_only_through_the_checked_script(self):
        bad = {str(p.relative_to(ROOT)): unchecked_micromamba(p.read_text()) for p in installers()}
        self.assertEqual({k: v for k, v in bad.items() if v}, {})

    def test_the_theme_of_the_pages_is_pinned_by_commit(self):
        self.assertTrue(THEME.search((ROOT / "_config.yml").read_text()))

    def test_plant_the_theme_or_the_container_by_name_alone(self):
        self.assertFalse(THEME.search("remote_theme: just-the-docs/just-the-docs\n"))
        self.assertFalse(THEME.search("remote_theme: just-the-docs/just-the-docs@v0.12.0\n"))
        self.assertEqual(len(unpinned_uses("      - uses: docker://ghcr.io/actions/jekyll-build-pages:v1.0.13\n")), 1)

    def test_no_action_runs_a_container_by_its_tag(self):
        """actions/jekyll-build-pages, at any commit, is a tag of an image, so its image is used itself."""
        self.assertEqual([p.name for p in workflow_files() if "actions/jekyll-build-pages@" in p.read_text().replace(
            "docker://ghcr.io/actions/jekyll-build-pages@sha256:", "")], [])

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

    def test_plant_pip_without_hashes(self):
        """The installs as they were before 23 December 2026."""
        self.assertEqual(len(unhashed_pip("      - run: python -m pip install -q -r harness/tools/locks/main.txt\n"
                                          "      - run: python -m pip install -q PyYAML==6.0.4\n"
                                          "  if \"$vpy\" -m pip install -q --no-cache-dir -r \"$req\"; then\n")), 3)
        self.assertEqual(unhashed_pip("      - run: python harness/tools/pip_lock.py install packs/requirements.txt\n"), [])

    def test_plant_setup_micromamba(self):
        self.assertEqual(len(unchecked_micromamba("      - uses: mamba-org/setup-micromamba@v2\n")), 1)

    def test_plant_a_release_asset(self):
        # oracle_env.sh and platforms.yml before 19 December 2026
        self.assertEqual(len(unchecked_micromamba(
            '      "https://github.com/mamba-org/micromamba-releases/releases/download/$V-0/$A" -o "$MM"\n')), 1)


PLACEHOLDER = b"/home/conda/feedstock_root/build_artifacts/micromamba_1/_h_env_placehold_placehold_placehold"
NEW_PREFIX = b"/opt/micromamba-unrelocated-prefix"


def relocated(data: bytes) -> bytes:
    """conda's rewrite of a binary file's prefix, written apart from the script's: each NUL-terminated
    string holding the placeholder gets every placeholder replaced and NULs to its old length."""
    def one(m: re.Match) -> bytes:
        n = m.group().count(PLACEHOLDER)
        return m.group().replace(PLACEHOLDER, NEW_PREFIX) + b"\0" * ((len(PLACEHOLDER) - len(NEW_PREFIX)) * n)
    return re.sub(re.escape(PLACEHOLDER) + rb"[^\0]*\0", one, data)


def binary(version: str) -> bytes:
    """A stand-in micromamba: a shell script that prints its version, then two strings holding the
    build prefix (one of them twice) the way a conda-forge binary holds its OpenSSL directories."""
    return (b"#!/bin/sh\necho " + version.encode() + b"\nexit 0\n"
            + PLACEHOLDER + b"/ssl\0" + PLACEHOLDER + b"/lib:" + PLACEHOLDER + b"/lib64\0tail\0")


def package(bin_bytes: bytes) -> bytes:
    """A conda package (.tar.bz2) holding bin/micromamba and its info/has_prefix line."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:bz2") as tar:
        for name, data in (("bin/micromamba", bin_bytes),
                           ("info/has_prefix", PLACEHOLDER + b" binary bin/micromamba\n")):
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


class MicromambaScript(unittest.TestCase):
    """harness/tools/micromamba.sh against a lock of its own (a copy of the script next to a test lock),
    the package served from a local file: the pinned package becomes the pinned binary; a package, a
    binary or a version other than the pinned ones is refused and nothing is written."""

    def run_script(self, served: bytes, pinned_pkg: bytes, pinned_bin: bytes, version: str = "9.9.9"):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        (d / "tools" / "locks").mkdir(parents=True)
        shutil.copy(SCRIPT, d / "tools" / "micromamba.sh")
        (d / "tools" / "locks" / "micromamba.txt").write_text(
            f"version {version}\nbuild 0\n"
            f"sha256-package-linux-64 {hashlib.sha256(pinned_pkg).hexdigest()}\n"
            f"sha256-micromamba-linux-64 {hashlib.sha256(pinned_bin).hexdigest()}\n")
        (d / "served").write_bytes(served)
        out = d / "bin" / "micromamba"
        env = dict(os.environ, MICROMAMBA_URL=(d / "served").as_uri(), MICROMAMBA_SUBDIR="linux-64")
        r = subprocess.run(["bash", str(d / "tools" / "micromamba.sh"), str(out)], capture_output=True, text=True, env=env)
        return r, out

    def refused(self, r, out: Path, why: str) -> None:
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("refused", r.stderr)
        self.assertIn(why, r.stderr)
        self.assertFalse(out.exists())
        self.assertEqual(sorted(p.name for p in out.parent.iterdir()), [])   # nothing left behind

    @unittest.skipUnless(all(map(shutil.which, ("curl", "bash", "tar", "perl"))), "needs curl, bash, tar and perl")
    def test_pinned_package_is_installed_relocated(self):
        pkg = package(binary("9.9.9"))
        want = relocated(binary("9.9.9"))
        self.assertNotIn(PLACEHOLDER, want)
        self.assertEqual(len(want), len(binary("9.9.9")))
        r, out = self.run_script(pkg, pkg, want)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(out.read_bytes(), want)
        self.assertTrue(os.access(out, os.X_OK))

    @unittest.skipUnless(all(map(shutil.which, ("curl", "bash", "tar", "perl"))), "needs curl, bash, tar and perl")
    def test_plant_a_replaced_package_is_refused(self):
        # the package served is not the pinned one: what happened to the release assets on 18 Dec
        r, out = self.run_script(package(binary("9.9.9") + b"rebuilt"), package(binary("9.9.9")),
                                 relocated(binary("9.9.9")))
        self.refused(r, out, "the package micromamba-9.9.9-0 (linux-64) has sha256")

    @unittest.skipUnless(all(map(shutil.which, ("curl", "bash", "tar", "perl"))), "needs curl, bash, tar and perl")
    def test_plant_a_binary_other_than_pinned_is_refused(self):
        # the pinned package, but the binary pin is of the unrelocated bytes (the lock before 19 Dec)
        pkg = package(binary("9.9.9"))
        r, out = self.run_script(pkg, pkg, binary("9.9.9"))
        self.refused(r, out, "bin/micromamba of micromamba-9.9.9-0 (linux-64) has sha256")

    @unittest.skipUnless(all(map(shutil.which, ("curl", "bash", "tar", "perl"))), "needs curl, bash, tar and perl")
    def test_plant_another_version_is_refused(self):
        pkg = package(binary("9.9.8"))
        r, out = self.run_script(pkg, pkg, relocated(binary("9.9.8")))
        self.refused(r, out, "reports version '9.9.8', the pin is 9.9.9")


if __name__ == "__main__":
    unittest.main()
