"""The release must repeat every repository tag reader even after a green push."""
import ast
import os
from pathlib import Path
import re
import sys
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests/rustdiff"))


def reads_tags(source):
    # Include the common Python readers that fetch a tagged package for their callers.
    if re.search(r"(?m)^\s*(?:from|import) (?:released|schemagolden|legacy_bootstraps|test_released_calls|"
                 r"test_rust_install|test_rust_oldup|test_rust_release|test_legacy_bootstraps)\b", source):
        return True
    # Git calls on the checkout, including helper wrappers. A literal HEAD archive and
    # fixed commit hashes are independent of tags. Scratch repositories create their own tags.
    if not re.search(r"git|\bgh\b|/releases", source):
        return False
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, (ast.List, ast.Tuple)):
            args = node.elts
        elif isinstance(node, ast.Call) and getattr(node.func, "id", getattr(node.func, "attr", "")) in ("git", "_git"):
            args = [ast.Constant("git"), *node.args]
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if re.match(r"^(?:git (?:tag|describe|show v\d)|gh release list)\b", node.value):
                return True
            continue
        else:
            continue
        words = [arg.value if isinstance(arg, ast.Constant) else None for arg in args]
        if words[:2] == ["gh", "release"] and words[2:3] == ["list"]:
            return True
        if words[:2] == ["gh", "api"] and any(re.search(r"/releases(?:\?|$)", str(w)) for w in words):
            return True
        if not words or words[0] != "git":
            continue
        for i, word in enumerate(words):
            if word == "tag":
                option = words[i + 1] if i + 1 < len(words) else None
                if option is None or (str(option).startswith("-") and option not in ("-d", "--delete")):
                    return True
            if word in ("describe", "for-each-ref"):
                return True
            if word in ("show", "archive", "ls-tree", "rev-parse", "cat-file"):
                tail = ast.unparse(ast.List(elts=args[i + 1:], ctx=ast.Load()))
                if word in ("show", "archive") and "HEAD" not in words and not re.search(r"'[0-9a-f]{7,}:", tail):
                    return True
                if re.search(r"refs/tags/|'v\d+\.|\b(?:tag|TAG|REFERENCE|OLDER|OLDEST_READER)\b", tail):
                    return True
    return False


class TaggedTests(unittest.TestCase):
    def test_reused_runs_still_check_each_lane_after_the_build(self):
        source = (ROOT / ".github/workflows/rust.yml").read_text(encoding="utf-8")
        for name, lane, count in [("rust-core", "core", 7), ("rust-proxy", "proxy", 3)]:
            block = source.split("\n  " + name + ":\n")[1].split("\n  #")[0]
            self.assertIn("fetch-depth: 0", block)
            self.assertIn("if: inputs.reuse", block)
            self.assertIn("if: ${{ !inputs.reuse }}", block)
            command = f'python tests/rustdiff/tagged.py {lane} "$env:PART/{count}"'
            self.assertLess(block.index("Take the Rust build"), block.index(command))
            self.assertIn("ref: ${{ inputs.ref }}", block)
            self.assertIn("PART: ${{ matrix.part }}", block.split(command)[0])

    def test_discovery_recognises_lists_and_indirect_tag_arguments(self):
        for tool, rest in (("git", "tag --sort=-creatordate"), ("git", "describe --tags"),
                           ("git", "show v1.0:some_file"), ("gh", "release list"),
                           ("gh", "api repos/owner/repo/releases")):
            args = [tool, *rest.split()]
            self.assertTrue(reads_tags("subprocess.run(%r)" % args), args)
        self.assertTrue(reads_tags('name = "v1.2:file"\nsubprocess.run(["git", "show", name])'))
        self.assertTrue(reads_tags('from released import package'))

    def test_no_reader_is_missing(self):
        import tagged
        for suite in ("tests", "src/advanced/tests"):
            for path in (ROOT / suite).glob("test_*.py"):
                if reads_tags(path.read_text(encoding="utf-8")):
                    self.assertIn(path.relative_to(ROOT).as_posix(), tagged.FILES, path.name)

    def test_both_editions_and_the_proxy_run_every_reader_once(self):
        import tagged
        found = []
        for lane, count in (("standard", 7), ("advanced", 7), ("proxy", 3)):
            pieces = tagged.parts(lane, count)
            self.assertTrue(all(pieces))
            found.extend(path for piece in pieces for path in piece)
        self.assertCountEqual(found, tagged.FILES + [p for p in tagged.FILES if p.startswith("tests/")])
        for name in ("compat", "convergence", "legacy_bootstraps", "privacy_claims", "gui_own_values", "setup", "rust_release"):
            self.assertIn("tests/test_%s.py" % name, tagged.FILES)

    def test_the_lane_verdict_reaches_the_job(self):
        import tagged
        lanes = tagged.lanes
        with mock.patch.dict(os.environ, CODEX_AR_EDITION="standard"), mock.patch.object(
                lanes, "run_files", return_value=1) as run:
            paths = ["tests/test_compat.py"]
            with mock.patch.object(tagged, "parts", return_value=[paths]):
                self.assertEqual(tagged.main("core", "1/1"), 1)
                run.assert_called_once_with("standard", paths, None, True, [])
            with mock.patch.object(tagged, "parts", return_value=[["tests/test_rust_release.py"]]), mock.patch.object(
                    Path, "is_file", return_value=False), self.assertRaisesRegex(SystemExit, "proof binary"):
                tagged.main("core", "1/1")
        ledger = lanes.deal.ledger()
        with mock.patch.dict(os.environ), mock.patch.object(ledger.refpython, "select") as select, mock.patch.object(
                ledger, "run", return_value=1) as run:
            self.assertEqual(tagged.main("proxy", "1/3"), 1)
            select.assert_called_once_with("bundled")
            run.assert_called_once_with(lanes.deal.run_names(tagged.parts("proxy", 3)[0]), False)
