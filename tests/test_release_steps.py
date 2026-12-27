"""release.yml's guards, run as the runner runs them: each step's own script, in Git's bash, with a stand-in `gh`.

Until v0.6.29 the tests read these steps and asked whether a command stood in them, and in what order. What they did
was not asked, and three did the wrong thing (the second bug hunt): a commit of dev that a promotion had merged passed for
one of main's; a look at the release that timed out was read as "there is none"; and nothing asked, before the release was
made on the tag, whether the tag still named the commit the run had tested. Nothing here reaches the network: `gh` is a
script in a scratch folder, and `git` works in repositories made there.
"""
from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
VERSION = "9.9.9"
COMMIT, OTHER = "a" * 40, "b" * 40


def bash():
    """Git's own bash: a bare `bash` may be the Windows Subsystem for Linux's."""
    git = shutil.which("git")
    for above in Path(git).resolve().parents if git else ():
        if (above / "bin" / "bash.exe").is_file():
            return str(above / "bin" / "bash.exe")
    return shutil.which("bash") if os.name != "nt" else None


def scripts(workflow: str, name: str) -> list:
    """The `run: |` of every step called `name`, as the runner hands it to bash."""
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    steps = re.findall(r"(?ms)^      - name: %s\n(.*?)(?=^      - |^  \S|\Z)" % re.escape(name), text)
    return [textwrap.dedent(re.search(r"(?ms)^        run: \|\n((?:          .*\n|\n)+)", step).group(1)) for step in steps]


@unittest.skipUnless(bash(), "Git's bash runs these steps")
class StepCase(unittest.TestCase):
    def setUp(self):
        self._scratch = tempfile.TemporaryDirectory(prefix="car-release-steps-", ignore_cleanup_errors=True)
        self.addCleanup(self._scratch.cleanup)
        self.root = Path(self._scratch.name)
        (self.root / "bin").mkdir()
        self.asked = self.root / "asked"

    def gh(self, script: str) -> None:
        """A `gh` that writes down what it is asked, then does what `script` says."""
        (self.root / "bin" / "gh").write_bytes(
            b'#!/bin/sh\nprintf "%s\\n" "$*" >> "$ASKED"\n' + textwrap.dedent(script).encode("utf-8") + b"\n")

    def step(self, script: str, cwd: Path | None = None, **told):
        environ = dict(os.environ, ASKED=self.asked.as_posix(), VERSION=VERSION, GH_REPO="ExampleUser/example",
                       GITHUB_REF_NAME="v" + VERSION, GITHUB_SHA=COMMIT,
                       PATH=str(self.root / "bin") + os.pathsep + os.environ["PATH"])
        environ["FETCH_" + "TOKEN"] = VERSION            # any word: these repositories ask for none
        environ.update({name: str(value) for name, value in told.items()})
        path = self.root / "step.sh"
        path.write_bytes(script.encode("utf-8"))
        done = subprocess.run([bash(), "--noprofile", "--norc", "-e", path.as_posix()], cwd=cwd or self.root, env=environ,
                              capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        return done.returncode, done.stdout + done.stderr


class OnMainTests(StepCase):
    """main's own commits are its first parents: a promotion makes dev's its ancestors too."""

    def git(self, *args, cwd=None) -> str:
        done = subprocess.run(["git", *map(str, args)], cwd=cwd or self.repo, capture_output=True, text=True,
                              encoding="utf-8", creationflags=NO_WINDOW)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout.strip()

    def setUp(self):
        super().setUp()
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "ExampleUser")
        self.git("config", "user.email", "user@example.invalid")

        def commit(title):
            self.git("commit", "-q", "--allow-empty", "-m", title)
            return self.git("rev-parse", "HEAD")

        first = commit("first")
        self.git("checkout", "-q", "-b", "dev")
        dev = commit("dev's work")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "promotion", "dev")
        promotion = self.git("rev-parse", "HEAD")
        last = commit("a fix on main")
        self.git("checkout", "-q", "dev")
        ahead = commit("not promoted")
        self.own, self.not_own = (first, promotion, last), {"merged": dev, "ahead": ahead}
        self.clone = self.root / "clone"
        self.git("clone", "-q", "--no-local", self.repo, self.clone)

    def test_only_a_commit_of_mains_own_is_released_or_synced(self):
        for workflow, name, count in (("release.yml", "Refuse a tag that is not on main", 1),
                                      ("sync-ko.yml", "Refuse anything that is not on main", 2)):
            found = scripts(workflow, name)
            self.assertEqual(len(found), count, name)
            for script in found:
                for commit in self.own:
                    with self.subTest(workflow=workflow, own=commit):
                        self.git("checkout", "-q", "--detach", commit, cwd=self.clone)
                        code, said = self.step(script, self.clone)
                        self.assertEqual(code, 0, said)
                for which, commit in self.not_own.items():
                    with self.subTest(workflow=workflow, which=which):
                        self.git("checkout", "-q", "--detach", commit, cwd=self.clone)
                        code, said = self.step(script, self.clone)
                        self.assertEqual(code, 1, said)
                        self.assertIn("::error::", said)


class RepublishTests(StepCase):
    def look(self, answer: str):
        self.gh(answer)
        return self.step(scripts("release.yml", "Refuse to republish a version that already has assets")[0])

    def test_no_release_is_the_one_answer_that_allows_a_first_one(self):
        code, said = self.look('echo "release not found" >&2; exit 1')
        self.assertEqual(code, 0, said)
        self.assertIn("publishing is allowed", said)

    def test_a_look_that_failed_is_not_an_answer(self):
        for wrong in ("error connecting to api.example.invalid", "HTTP 502: Bad Gateway", "HTTP 401: Bad credentials", ""):
            with self.subTest(wrong):
                code, said = self.look('echo "%s" >&2; exit 1' % wrong)
                self.assertEqual(code, 1, said)
                self.assertIn("could not be read", said)
                self.assertNotIn("publishing is allowed", said)

    def test_a_published_version_is_never_published_again(self):
        code, said = self.look('printf "false\\none.zip\\ntwo.exe\\n"')
        self.assertEqual(code, 1, said)
        for word in ("already has published assets", "one.zip", "two.exe", "A published version is immutable"):
            self.assertIn(word, said)

    def test_a_draft_a_stopped_run_left_is_named_as_one(self):
        for files, answer in ((1, 'printf "true\\none.zip\\n"'), (0, 'printf "true\\n"')):
            with self.subTest(files):
                code, said = self.look(answer)
                self.assertEqual(code, 1, said)
                self.assertIn("left a draft of it with %d file(s)" % files, said)
                self.assertNotIn("immutable", said)


class PublishedCommitTests(StepCase):
    def publish(self, answer: str):
        self.asked.unlink(missing_ok=True)
        (self.root / "dist").mkdir(exist_ok=True)
        (self.root / "dist" / "release-title.txt").write_bytes(b"v9.9.9 \xe2\x80\x94 a title")
        self.gh('if [ "$1" = api ]; then %s; fi' % answer)
        code, said = self.step(scripts("release.yml", "Publish the GitHub release")[0], STANDARD_ZIP="dist/s.zip",
                               ADVANCED_ZIP="dist/a.zip", STANDARD_SETUP="dist/s.exe", ADVANCED_SETUP="dist/a.exe")
        asked = self.asked.read_text(encoding="utf-8").splitlines()
        return code, said, [line for line in asked if line.startswith("release create")]

    def test_the_release_is_made_while_the_tag_names_the_commit_the_run_tested(self):
        code, said, made = self.publish("echo " + COMMIT)
        self.assertEqual((code, len(made)), (0, 1), said)
        self.assertIn(" --verify-tag ", made[0])
        self.assertIn("api repos/ExampleUser/example/commits/refs/tags/v9.9.9 --jq .sha", self.asked.read_text(encoding="utf-8"))

    def test_a_tag_moved_or_gone_since_makes_none(self):
        for which, answer in (("moved", "echo " + OTHER), ("gone", "echo 'No commit found' >&2; exit 1"), ("no word", ":")):
            with self.subTest(which):
                code, said, made = self.publish(answer)
                self.assertEqual((code, made), (1, []), said)
                self.assertIn("::error::", said)

    def test_every_job_of_a_push_checks_out_the_commit_it_named(self):
        text = (WORKFLOWS / "release.yml").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r"(?m)^\s+ref: (.*)$", text)), {"${{ github.event.inputs.ref || github.sha }}"})
        self.assertEqual(len(re.findall(r"(?m)^\s+ref: ", text)),
                         text.count("uses: actions/checkout@") + text.count("uses: ./.github/workflows/"))


if __name__ == "__main__":
    unittest.main()
