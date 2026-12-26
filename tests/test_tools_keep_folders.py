"""The release's checking tools remove only what they made, and read what they were given (v0.6.29, the second bug hunt).

A folder named on a command line may hold somebody's files: an earlier run's kept proof, a worktree with work not yet
committed. check_rebuild.sh emptied four folders of CAR_REBUILD_DIR before it began and when it ended; community_file.py's
plan emptied --out and took a worktree at --work/tree away by force. (scripts/build/rust_release.py's --stage did the
same: test_rust_release.NamedStageTests.) And profile_scan.py passed over every binary, and said there was nothing
to find, where the folder it was given stood under a release/build of its own.
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
for folder in (ROOT / "scripts" / "build",):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import community_file  # noqa: E402

TOOLS = ROOT / "src" / "advanced" / "rust" / "tools"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def bash():
    """Git's own bash: a bare `bash` may be the Windows Subsystem for Linux's, which starts no such script."""
    git = shutil.which("git")
    for above in Path(git).resolve().parents if git else ():
        if (above / "bin" / "bash.exe").is_file():
            return str(above / "bin" / "bash.exe")
    return None


def ran(*command, cwd=None, env=None):
    return subprocess.run([str(each) for each in command], cwd=cwd, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", creationflags=NO_WINDOW)


class Folder(unittest.TestCase):
    def setUp(self):
        self._scratch = tempfile.TemporaryDirectory(prefix="car-tools-", ignore_cleanup_errors=True)
        self.addCleanup(self._scratch.cleanup)
        self.root = Path(self._scratch.name)

    def theirs(self, *names) -> dict:
        for name in names:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("theirs: " + name, encoding="utf-8")
        return {self.root / name: "theirs: " + name for name in names}

    def assertKept(self, theirs):
        for path, text in theirs.items():
            self.assertTrue(path.is_file(), "%s is gone" % path)
            self.assertEqual(path.read_text(encoding="utf-8"), text)


@unittest.skipUnless(bash(), "Git's bash runs check_rebuild.sh")
class RebuildFolderTests(Folder):
    def test_a_run_removes_its_own_folder_and_nothing_an_earlier_one_kept(self):
        """cargo is a stand-in that fails, so each run ends where a stopped one does: its sources unpacked, nothing built."""
        fake = self.root / "bin" / "cargo"
        fake.parent.mkdir()
        fake.write_bytes(b"#!/bin/sh\necho stand-in cargo >&2\nexit 9\n")
        # A small repository of the shape the script unpacks, with the script and the scan it starts with as they are.
        repo = self.root / "repo"
        for name in ("src/rust/Cargo.toml", "src/advanced/rust/Cargo.toml", ".codex-plugin/plugin.json",
                     "assets/codex-auto-resume.ico"):
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            (repo / name).write_text("stand-in\n", encoding="utf-8")
        for name in ("src/rust/tools/rustflags.sh", "src/advanced/rust/tools/check_rebuild.sh",
                     "src/advanced/rust/tools/profile_scan.py"):
            (repo / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, repo / name)
        for command in (("init", "-q"), ("add", "-A"), ("-c", "user.name=ExampleUser", "-c", "user.email=user@example.invalid",
                                                        "commit", "-q", "-m", "the tree")):
            self.assertEqual(ran("git", *command, cwd=repo).returncode, 0)
        named = self.root / "rebuild"
        theirs = self.theirs(*("rebuild/%s/proof.txt" % each for each in ("with", "without", "twice", "elsewhere")))
        environ = dict(os.environ, CAR_REBUILD_DIR=named.as_posix(),
                       PATH=os.pathsep.join((str(fake.parent), str(Path(sys.executable).parent), os.environ["PATH"])))
        script = "src/advanced/rust/tools/check_rebuild.sh"
        kept = []
        for options in (("--keep",), (), ("--keep",)):
            done = ran(bash(), script, *options, cwd=repo, env=environ)
            self.assertEqual(done.returncode, 9, done.stdout + done.stderr)
            self.assertIn("stand-in cargo", done.stderr)
            self.assertKept(theirs)
            now = {each for each in named.iterdir() if each.name.startswith("run.")}
            self.assertLessEqual(set(kept), now)
            self.assertEqual(len(now) - len(kept), 1 if options else 0, "a run that keeps leaves one folder, any other none")
            kept = sorted(now)
            for each in kept:
                self.assertTrue((each / "with" / "src" / "rust" / "Cargo.toml").is_file())


class PlanFolderTests(Folder):
    def test_a_plan_is_not_written_over_a_folder_that_holds_anything(self):
        theirs = self.theirs("plan/notes.txt")
        said = io.StringIO()
        with contextlib.redirect_stderr(said), self.assertRaises(SystemExit) as caught:
            community_file.main(["plan", "--queue", str(self.root / "queue"), "--out", str(self.root / "plan"),
                                 "--work", str(self.root / "work")])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("is not an empty folder", said.getvalue())
        self.assertKept(theirs)

    def test_the_tests_run_in_a_worktree_of_their_own_beside_one_that_was_there(self):
        repo = self.root / "repo"
        repo.mkdir()
        for command in (("init", "-q"), ("config", "user.name", "ExampleUser"), ("config", "user.email", "user@example.invalid"),
                        ("commit", "-q", "--allow-empty", "-m", "first")):
            self.assertEqual(ran("git", *command, cwd=repo).returncode, 0)
        work = self.root / "work"
        work.mkdir()
        self.assertEqual(ran("git", "worktree", "add", "-q", "--detach", work / "tree", cwd=repo).returncode, 0)
        theirs = self.theirs("work/tree/not-committed.txt")
        tool = community_file.Repo(str(repo))
        commit = ran("git", "rev-parse", "HEAD", cwd=repo).stdout.strip()
        place = tool.worktree(work, "tree", commit)
        self.assertTrue((place / ".git").is_file())
        self.assertNotEqual(place, work / "tree")
        tool.drop_worktree(place)
        self.assertFalse(place.exists())
        self.assertKept(theirs)


class ProfileScanFolderTests(Folder):
    def scan(self, work):
        spec = importlib.util.spec_from_file_location("profile_scan", TOOLS / "profile_scan.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with contextlib.redirect_stdout(io.StringIO()) as said:
            return module.scan(work, "ExampleUser"), said.getvalue()

    def test_a_work_folder_under_a_release_build_is_scanned_like_any_other(self):
        for named in ("plain", "release/build/scratch", "target/release/build/scratch"):
            with self.subTest(named):
                work = self.root / named
                target = work / "with" / "src" / "rust" / "target" / "release"
                (target / "build" / "some-crate").mkdir(parents=True)
                (target / "build" / "some-crate" / "build_script_build.exe").write_bytes(b"MZ C:\\Users\\ExampleUser\\x")
                (target / "app.exe").write_bytes(b"MZ nothing of anybody")
                self.assertEqual(self.scan(work)[0], 0, "a build script's own program ships nowhere")
                (target / "app.exe").write_bytes(b"MZ C:\\Users\\ExampleUser\\x")
                bad, said = self.scan(work)
                self.assertEqual(bad, 1, said)
                self.assertIn("app.exe", said)

    def test_a_scan_that_read_no_binary_is_not_a_clean_one(self):
        (self.root / "with" / "target" / "release").mkdir(parents=True)
        bad, said = self.scan(self.root)
        self.assertEqual(bad, 1)
        self.assertIn("no .exe, .dll or .pdb to scan", said)


if __name__ == "__main__":
    unittest.main()
