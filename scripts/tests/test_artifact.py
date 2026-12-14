"""Tests of scripts/artifact.py with a mocked API (no network), and the rule that artifacts are
downloaded only through it.

    python3 -m unittest discover -s scripts/tests -p 'test_artifact*.py'
"""
import contextlib
import hashlib
import io
import re
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))
import artifact  # noqa: E402

REPO = artifact.REPO
RUN, ART, JOB = 4242, 77, 9001
RID = 1000


def make_zip(entries):
    """entries: [(name, bytes, mode or None)]; mode sets the unix bits of external_attr."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data, mode in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 1, 0, 0, 0))
            if mode is not None:
                info.external_attr = mode << 16
            z.writestr(info, data)
    return buf.getvalue()


def files_sha256(files):
    return "".join(f"{hashlib.sha256(d).hexdigest()}  {p}\n" for p, d in sorted(files.items())).encode()


def good_zip():
    files = {"a.txt": b"alpha\n", "sub/b.csv": b"1,2\n"}
    entries = [(p, d, 0o100755 if p == "a.txt" else 0o100644) for p, d in files.items()]
    entries.append(("FILES.sha256", files_sha256(files), 0o100644))
    return make_zip(entries)


class FakeApi:
    """The REST answers of one run, one artifact and one job; `calls` records each path."""

    def __init__(self, zip_bytes, run=None, digest=None, log=None, artifact=None, extra_jobs=None,
                 compare="behind"):
        self.zip = zip_bytes
        self.compare = compare      # the status of compare main...HEAD_SHA
        # extra_jobs: [(job dict, log text, or None for a 404, or a Refused to raise)]
        self.extra_jobs = extra_jobs or []
        self.run = {"id": RUN, "event": "push", "status": "completed", "conclusion": "success",
                    "path": ".github/workflows/packs.yml", "head_sha": "a" * 40,
                    "repository": {"id": RID, "full_name": REPO},
                    "head_repository": {"id": RID, "full_name": REPO}}
        self.run.update(run or {})
        d = hashlib.sha256(zip_bytes).hexdigest() if digest is None else digest
        self.log = log if log is not None else (
            "2026-12-06T10:00:00.0000000Z ##[group]Run d=${DIGEST#sha256:}\n"
            "2026-12-06T10:00:00.1000000Z echo \"artifact-sha256 $NAME $d\"\n"
            f"2026-12-06T10:00:00.2000000Z artifact-sha256 pack-x {d}\n")
        self.artifact = {"id": ART, "name": "pack-x", "expired": False, "size_in_bytes": len(zip_bytes),
                         "workflow_run": {"id": RUN, "repository_id": RID, "head_repository_id": RID}}
        self.artifact.update(artifact or {})
        self.calls = []

    def json(self, path):
        self.calls.append(path)
        if path == f"repos/{REPO}/actions/runs/{RUN}":
            return self.run
        if path == f"repos/{REPO}/compare/main...{self.run['head_sha']}":
            return {"status": self.compare}
        if path.startswith(f"repos/{REPO}/actions/runs/{RUN}/artifacts?"):
            return {"artifacts": [self.artifact]}
        if path.startswith(f"repos/{REPO}/actions/runs/{RUN}/jobs?"):
            return {"jobs": [{"id": JOB, "name": "pack", "status": "completed", "conclusion": "success"}]
                    + [j for j, _ in self.extra_jobs]}
        raise AssertionError(path)

    def raw(self, path):
        self.calls.append(path)
        if path == f"repos/{REPO}/actions/jobs/{JOB}/logs":
            return self.log.encode()
        if path == f"repos/{REPO}/actions/artifacts/{ART}/zip":
            return self.zip
        for job, text in self.extra_jobs:
            if path == f"repos/{REPO}/actions/jobs/{job['id']}/logs":
                if text is None:
                    raise artifact.Refused("api", f"gh api {path}: gh: Not Found (HTTP 404)")
                if isinstance(text, Exception):
                    raise text
                return text.encode()
        raise AssertionError(path)

    def downloaded(self):
        return any(p.endswith("/zip") for p in self.calls)


class FetchCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "q"

    def tearDown(self):
        self.tmp.cleanup()

    def fetch(self, api, **kw):
        if "head_sha" not in kw and not kw.get("require_main"):
            kw["head_sha"] = api.run["head_sha"]          # every fetch names its commit
        with contextlib.redirect_stderr(io.StringIO()) as err:
            r = artifact.fetch(RUN, "pack-x", self.out, api=api, **kw)
        return r, err.getvalue()

    def refused(self, api, reason, **kw):
        with self.assertRaises(artifact.Refused) as e:
            self.fetch(api, **kw)
        self.assertEqual(e.exception.reason, reason, str(e.exception))
        self.assertFalse(self.out.exists(), "a refusal leaves no quarantine directory")
        return api


class TestRunChecks(FetchCase):
    def test_fork_run_refused(self):
        api = self.refused(FakeApi(good_zip(), run={"head_repository": {"id": 5, "full_name": "someone/net-oracles"}}),
                           "fork")
        self.assertFalse(api.downloaded())

    def test_fork_artifact_refused(self):
        api = self.refused(FakeApi(good_zip(), artifact={"workflow_run": {"id": RUN, "repository_id": RID,
                                                                           "head_repository_id": 5}}), "fork")
        self.assertFalse(api.downloaded())

    def test_other_repository_refused(self):
        self.refused(FakeApi(good_zip(), run={"repository": {"id": 5, "full_name": "someone/else"}}), "repository")

    def test_pull_request_run_refused(self):
        for event in ("pull_request", "pull_request_target", "workflow_run", "issue_comment"):
            api = self.refused(FakeApi(good_zip(), run={"event": event}), "event")
            self.assertFalse(api.downloaded(), event)

    def test_unknown_workflow_refused(self):
        for path in (".github/workflows/pages.yml", ".github/workflows/evil.yml", "fuzz.yml",
                     ".github/workflows/sub/packs.yml"):
            api = self.refused(FakeApi(good_zip(), run={"path": path}), "workflow")
            self.assertFalse(api.downloaded(), path)

    def test_every_allowed_workflow_and_event_taken(self):
        for w in artifact.ALLOWED_WORKFLOWS:
            for ev in artifact.ALLOWED_EVENTS:
                r, _ = self.fetch(FakeApi(good_zip(), run={"path": f".github/workflows/{w}", "event": ev}))
                self.assertEqual(r["files"], 3)
                self.tmp.cleanup()
                self.tmp = tempfile.TemporaryDirectory()
                self.out = Path(self.tmp.name) / "q"

    def test_failed_run_needs_the_flag(self):
        self.refused(FakeApi(good_zip(), run={"conclusion": "failure"}), "conclusion")
        r, err = self.fetch(FakeApi(good_zip(), run={"conclusion": "failure"}), allow_failed=True)
        self.assertEqual(r["conclusion"], "failure")
        self.assertIn("allow-failed", err)

    def test_cancelled_or_running_refused(self):
        self.refused(FakeApi(good_zip(), run={"conclusion": "cancelled"}), "conclusion", allow_failed=True)
        self.refused(FakeApi(good_zip(), run={"status": "in_progress", "conclusion": None}), "status")

    def test_expired_and_missing_artifact_refused(self):
        self.refused(FakeApi(good_zip(), artifact={"expired": True}), "expired")
        self.refused(FakeApi(good_zip(), artifact={"name": "other"}), "no_artifact")

    def test_bad_name_refused(self):
        with self.assertRaises(artifact.Refused) as e:
            artifact.fetch(RUN, "../x&name=y", self.out, api=FakeApi(good_zip()))
        self.assertEqual(e.exception.reason, "name")


class TestDigest(FetchCase):
    def test_digest_mismatch_refused(self):
        self.refused(FakeApi(good_zip(), digest="0" * 64), "digest_mismatch")

    def test_api_digest_disagrees_refused(self):
        api = self.refused(FakeApi(good_zip(), artifact={"digest": "sha256:" + "1" * 64}), "digest_mismatch")
        self.assertFalse(api.downloaded())

    def test_no_digest_line_refused(self):
        api = self.refused(FakeApi(good_zip(), log="2026-12-06T10:00:00Z nothing here\n"), "no_digest")
        self.assertFalse(api.downloaded())

    def test_echoed_command_is_not_a_digest_line(self):
        d = hashlib.sha256(good_zip()).hexdigest()
        self.refused(FakeApi(good_zip(), log=f"2026-12-06T10:00:00Z echo artifact-sha256 pack-x {d}\n"), "no_digest")

    def test_two_digests_refused(self):
        d = hashlib.sha256(good_zip()).hexdigest()
        log = f"artifact-sha256 pack-x {d}\nartifact-sha256 pack-x {'2' * 64}\n"
        self.refused(FakeApi(good_zip(), log=log), "ambiguous_digest")


class TestOrigin(FetchCase):
    """A run binds an artifact to a commit, not to reviewed code: a caller names the commit it
    trusts, or asks for a commit on main."""

    def test_a_fetch_that_names_no_commit_is_refused(self):
        """The plant: the default fetch took a run of any branch (any commit); now it asks nothing of
        the API and refuses."""
        api = FakeApi(good_zip(), run={"head_branch": "unmerged"})
        with self.assertRaises(artifact.Refused) as e:
            artifact.fetch(RUN, "pack-x", self.out, api=api)
        self.assertEqual(e.exception.reason, "origin")
        self.assertEqual(api.calls, [])
        self.assertFalse(self.out.exists())
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(artifact.main(["fetch", str(RUN), "pack-x", "--out", str(self.out)]), 2)

    def test_the_result_names_the_commit_and_branch(self):
        r, _ = self.fetch(FakeApi(good_zip(), run={"head_branch": "some-branch"}))
        self.assertEqual((r["head_sha"], r["head_branch"], r["on_main"]), ("a" * 40, "some-branch", None))

    def test_a_run_of_another_commit_is_refused(self):
        """The plant: an artifact of a dispatch on an unmerged branch, asked for by main's commit."""
        api = self.refused(FakeApi(good_zip()), "head_sha", head_sha="b" * 40)
        self.assertFalse(api.downloaded())
        self.refused(FakeApi(good_zip()), "head_sha", head_sha="aaaa")
        r, _ = self.fetch(FakeApi(good_zip()), head_sha="a" * 40)
        self.assertEqual(r["head_sha"], "a" * 40)

    def test_a_run_off_main_is_refused_when_main_is_required(self):
        for status in ("ahead", "diverged", None):
            api = self.refused(FakeApi(good_zip(), compare=status), "not_on_main", require_main=True)
            self.assertFalse(api.downloaded())
        self.refused(FakeApi(good_zip(), run={"head_sha": None}), "not_on_main", require_main=True)

    def test_a_run_on_main_is_taken(self):
        for status in ("identical", "behind"):
            self.setUp()
            r, _ = self.fetch(FakeApi(good_zip(), compare=status), require_main=True)
            self.assertTrue(r["on_main"])


class TestUnpack(FetchCase):
    def test_good_artifact_accepted(self):
        zb = good_zip()
        api = FakeApi(zb, artifact={"digest": "sha256:" + hashlib.sha256(zb).hexdigest()})
        r, _ = self.fetch(api)
        self.assertEqual(r["sha256"], hashlib.sha256(zb).hexdigest())
        self.assertEqual((r["files"], r["checked_against_listings"]), (3, 2))
        self.assertEqual((self.out / "a.txt").read_bytes(), b"alpha\n")
        self.assertEqual((self.out / "sub/b.csv").read_bytes(), b"1,2\n")
        for p in self.out.rglob("*"):
            if p.is_file():
                self.assertEqual(stat.S_IMODE(p.stat().st_mode) & 0o111, 0, f"{p} has an execute bit")
        self.assertTrue(any(c.endswith("/zip") for c in api.calls))

    def test_path_escape_zip_refused(self):
        for name in ("../evil.txt", "a/../../evil.txt", "/etc/evil", "C:/evil", "a\\..\\evil"):
            self.refused(FakeApi(make_zip([(name, b"x", 0o100644)])), "zip_path")
        self.assertFalse((Path(self.tmp.name) / "evil.txt").exists())

    def test_symlink_zip_refused(self):
        self.refused(FakeApi(make_zip([("ok.txt", b"x", 0o100644), ("link", b"/etc/passwd", 0o120777)])),
                     "zip_symlink")

    def test_other_types_refused(self):
        self.refused(FakeApi(make_zip([("fifo", b"", 0o010644)])), "zip_type")

    def test_size_caps(self):
        old = artifact.MAX_FILE_BYTES
        artifact.MAX_FILE_BYTES = 10
        try:
            self.refused(FakeApi(make_zip([("big", b"x" * 11, 0o100644)])), "zip_size")
        finally:
            artifact.MAX_FILE_BYTES = old
        old = artifact.MAX_TOTAL_BYTES
        artifact.MAX_TOTAL_BYTES = 15
        try:
            zb = make_zip([("a", b"x" * 8, None), ("b", b"y" * 8, None)])
            # the API's size is checked before downloading, the members' sizes after
            api = self.refused(FakeApi(zb), "too_large")
            self.assertFalse(api.downloaded())
            self.refused(FakeApi(zb, artifact={"size_in_bytes": 1}), "zip_size")
        finally:
            artifact.MAX_TOTAL_BYTES = old

    def test_duplicate_refused(self):
        self.refused(FakeApi(make_zip([("a.txt", b"1", None), ("A.TXT", b"2", None)])), "zip_duplicate")

    def test_files_sha256_mismatch_refused(self):
        listing = files_sha256({"a.txt": b"other\n"})
        self.refused(FakeApi(make_zip([("a.txt", b"alpha\n", None), ("FILES.sha256", listing, None)])),
                     "files_sha256")

    def test_files_sha256_unlisted_refused(self):
        listing = files_sha256({"a.txt": b"alpha\n"})
        self.refused(FakeApi(make_zip([("a.txt", b"alpha\n", None), ("extra", b"?", None),
                                       ("FILES.sha256", listing, None)])), "files_sha256")

    def test_sidecar_mismatch_refused(self):
        self.refused(FakeApi(make_zip([("p.tar.zst", b"data", None),
                                       ("p.tar.zst.sha256", ("0" * 64 + "  p.tar.zst\n").encode(), None)])),
                     "files_sha256")

    def test_out_must_be_fresh_and_outside_a_repository(self):
        self.out.mkdir()
        with self.assertRaises(artifact.Refused) as e:
            self.fetch(FakeApi(good_zip()))
        self.assertEqual(e.exception.reason, "out_exists")
        repo = Path(self.tmp.name) / "repo"
        (repo / ".git").mkdir(parents=True)
        with self.assertRaises(artifact.Refused) as e:
            artifact.fetch(RUN, "pack-x", repo / "sub" / "q", api=FakeApi(good_zip()))
        self.assertEqual(e.exception.reason, "out_in_repository")


# ------------------------------------------------------------------ the rule

ALLOWED = {"scripts/artifact.py", "scripts/tests/test_artifact.py"}
FORBIDDEN = re.compile(r"gh\s+run\s+download|actions/artifacts|/artifacts/", re.I)


def tracked():
    r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True)
    return [p for p in r.stdout.decode().split("\0") if p]


class TestTheRule(unittest.TestCase):
    """Artifacts are downloaded only through scripts/artifact.py."""

    @classmethod
    def setUpClass(cls):
        if not (ROOT / ".git").exists():
            raise unittest.SkipTest("not a git checkout")

    def test_no_other_download_path(self):
        r = subprocess.run(["git", "-C", str(ROOT), "grep", "-nIiE",
                            r"gh[[:space:]]+run[[:space:]]+download|actions/artifacts|/artifacts/", "--", "."]
                           + [f":(exclude){p}" for p in sorted(ALLOWED)], capture_output=True, text=True)
        self.assertIn(r.returncode, (0, 1), r.stderr)
        self.assertEqual(r.stdout, "", "artifact downloads outside scripts/artifact.py:\n" + r.stdout)

    def test_no_cross_run_download_action(self):
        # actions/download-artifact with run-id or github-token reads another run's artifacts
        bad = []
        for rel in tracked():
            if not rel.startswith(".github/") or not rel.endswith((".yml", ".yaml")):
                continue
            lines = (ROOT / rel).read_text().splitlines()
            for i, line in enumerate(lines):
                if "download-artifact" not in line:
                    continue
                indent = len(line) - len(line.lstrip(" -"))
                for j in range(i + 1, len(lines)):
                    nxt = lines[j]
                    if nxt.strip() and (len(nxt) - len(nxt.lstrip(" ")) < indent or nxt.lstrip().startswith("- ")):
                        break
                    if re.match(r"\s*(run-id|github-token|repository)\s*:", nxt):
                        bad.append(f"{rel}:{j + 1}: {nxt.strip()}")
        self.assertEqual(bad, [])

    def test_the_patterns_catch(self):
        for text in ("gh run download 1 -n x", "gh  run download", "GET /repos/o/r/actions/artifacts/1/zip",
                     "https://api.github.com/repos/o/r/actions/runs/1/artifacts/"):
            self.assertTrue(FORBIDDEN.search(text), text)
        for text in ("uses: actions/upload-artifact@v4", "uses: actions/download-artifact@v4",
                     "path: artifacts", "artifacts/cells-*.jsonl"):
            self.assertFalse(FORBIDDEN.search(text), text)



def job(jid, name, conclusion="success", status="completed"):
    return {"id": jid, "name": name, "status": status, "conclusion": conclusion}


class TestJobsWithoutLog(FetchCase):
    def digest(self):
        return hashlib.sha256(good_zip()).hexdigest()

    def test_skipped_job_is_not_read(self):
        api = FakeApi(good_zip(), extra_jobs=[(job(9002, "update", conclusion="skipped"), None)])
        r, err = self.fetch(api)
        self.assertEqual(r["jobs_without_log"], [])
        self.assertNotIn(f"repos/{REPO}/actions/jobs/9002/logs", api.calls)

    def test_lost_log_accepted_when_api_digest_agrees(self):
        api = FakeApi(good_zip(), artifact={"digest": "sha256:" + self.digest()},
                      extra_jobs=[(job(9003, "sized-large", conclusion="failure"), None)])
        r, err = self.fetch(api, allow_failed=False)
        self.assertEqual(r["jobs_without_log"], ["sized-large"])
        self.assertIn("sized-large", err)

    def test_lost_log_refused_without_api_digest(self):
        api = self.refused(FakeApi(good_zip(), extra_jobs=[(job(9003, "sized-large", conclusion="failure"), None)]),
                           "log_missing")
        self.assertFalse(api.downloaded())

    def test_lost_log_refused_when_api_digest_differs(self):
        self.refused(FakeApi(good_zip(), artifact={"digest": "sha256:" + "b" * 64},
                             extra_jobs=[(job(9003, "sized-large", conclusion="failure"), None)]),
                     "digest_mismatch")

    def test_other_log_error_refused(self):
        boom = artifact.Refused("api", "gh api x: HTTP 500 server error")
        self.refused(FakeApi(good_zip(), artifact={"digest": "sha256:" + self.digest()},
                             extra_jobs=[(job(9004, "r", conclusion="failure"), boom)]), "api")

    def test_404_on_unfinished_job_refused(self):
        self.refused(FakeApi(good_zip(), artifact={"digest": "sha256:" + self.digest()},
                             extra_jobs=[(job(9005, "r", conclusion=None, status="in_progress"), None)]), "api")

    def test_conflicting_digest_in_another_job_still_refused(self):
        other = f"2026-12-06T10:00:00Z artifact-sha256 pack-x {'c' * 64}\n"
        self.refused(FakeApi(good_zip(), extra_jobs=[(job(9006, "other"), other)]), "ambiguous_digest")

if __name__ == "__main__":
    unittest.main()
