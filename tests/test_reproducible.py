"""The executables are reproducible: the same source always compiles to the same bytes.

The in-box C# compiler has no /deterministic switch. Two builds of the same source were
diffed byte for byte and differed in exactly two fields - the COFF header's TimeDateStamp
and the module's MVID in the #GUID metadata heap - and nothing else: not the IL, not the
resources, not the manifest. scripts/build/normalize_pe.py sets the first to a constant and the
second to a GUID derived from the module's own content, which is what Roslyn's
/deterministic does. These tests compile real executables with the real compiler, twice,
and hold the normaliser to that.
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import struct
import re
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
_HERE = str(Path(__file__).resolve().parent)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
sys.path.insert(0, str(ROOT / "scripts" / "build"))

import normalize_pe  # noqa: E402

CSC = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
SOURCE = """
using System;
static class Program {
    static int Main(string[] args) { Console.WriteLine("reproducible " + args.Length); return 0; }
}
"""


def compile_once(folder: Path) -> Path:
    """Same source, same output name - the assembly name comes from the file name, so two
    builds under different names are genuinely different programs."""
    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "Program.cs"
    source.write_text(SOURCE, encoding="utf-8")
    exe = folder / "program.exe"
    subprocess.run([str(CSC), "/nologo", "/target:exe", "/platform:x64", "/optimize+",
                    "/out:" + str(exe), str(source)], check=True, capture_output=True, timeout=120)
    return exe


@unittest.skipUnless(CSC.is_file(), "the in-box C# compiler is not available")
class RealCompilerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = Path(tempfile.mkdtemp())
        cls.first = compile_once(cls.folder / "a").read_bytes()
        # The timestamp has one-second resolution; make sure the two builds straddle one.
        time.sleep(1.2)
        cls.second = compile_once(cls.folder / "b").read_bytes()

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.folder, ignore_errors=True)

    def test_two_raw_builds_differ(self):
        """If this ever fails the compiler became deterministic and the normaliser is moot."""
        self.assertNotEqual(self.first, self.second)

    def test_they_differ_only_in_the_two_known_fields(self):
        offsets = normalize_pe.locate(self.first)
        self.assertEqual(offsets, normalize_pe.locate(self.second))
        allowed = set(range(offsets["timestamp"], offsets["timestamp"] + 4)) | \
            set(range(offsets["mvid"], offsets["mvid"] + 16))
        differing = {i for i, (a, b) in enumerate(zip(self.first, self.second)) if a != b}
        self.assertEqual(len(self.first), len(self.second))
        self.assertTrue(differing, "the builds should differ somewhere")
        self.assertLessEqual(differing, allowed, "a byte outside the known fields varies")

    def test_normalised_builds_are_identical(self):
        self.assertEqual(normalize_pe.normalise(self.first), normalize_pe.normalise(self.second))

    def test_normalising_is_idempotent(self):
        once = normalize_pe.normalise(self.first)
        self.assertEqual(normalize_pe.normalise(once), once)

    def test_the_normalised_program_still_runs(self):
        exe = self.folder / "normalised.exe"
        exe.write_bytes(normalize_pe.normalise(self.first))
        result = subprocess.run([str(exe), "a", "b"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout.strip(), "reproducible 2")

    def test_the_mvid_depends_on_the_content(self):
        """Different programs must not share an MVID just because both were normalised."""
        other = bytearray(normalize_pe.normalise(self.first))
        mvid = normalize_pe.locate(bytes(other))["mvid"]
        # Change one byte of IL-bearing content well away from both fields.
        target = len(other) // 2
        while mvid <= target < mvid + 16:
            target += 32
        other[target] ^= 0xFF
        renormalised = normalize_pe.normalise(bytes(other))
        self.assertNotEqual(renormalised[mvid:mvid + 16],
                            normalize_pe.normalise(self.first)[mvid:mvid + 16])

    def test_the_timestamp_is_the_fixed_value(self):
        data = normalize_pe.normalise(self.first)
        offset = normalize_pe.locate(data)["timestamp"]
        self.assertEqual(struct.unpack_from("<I", data, offset)[0], normalize_pe.FIXED_TIMESTAMP)


RANDOMLY_NAMED = """
using System;
static class Program {
    static int Code(string s) {
        switch (s) {
            case "a": return 1; case "b": return 2; case "c": return 3; case "d": return 4;
            case "e": return 5; case "f": return 6; case "g": return 7; case "h": return 8;
            case "i": return 9; case "j": return 10;
            default: return 0;
        }
    }
    static int Main(string[] args) { return Code(args.Length > 0 ? args[0] : ""); }
}
"""


@unittest.skipUnless(CSC.is_file(), "the in-box C# compiler is not available")
class RandomlyNamedClassTests(unittest.TestCase):
    """The third varying field, which stopped the first v0.6.3 release run.

    A long string switch makes the in-box compiler emit a class named with a fresh random
    GUID. The normaliser cannot make that name a function of the source, so it refuses the
    image, as required by the archived release workflow."""

    def test_an_image_with_a_randomly_named_class_is_refused(self):
        folder = Path(tempfile.mkdtemp())
        try:
            source = folder / "Program.cs"
            source.write_text(RANDOMLY_NAMED, encoding="utf-8")
            exe = folder / "program.exe"
            subprocess.run([str(CSC), "/nologo", "/target:exe", "/platform:x64", "/optimize+",
                            "/out:" + str(exe), str(source)], check=True, capture_output=True, timeout=120)
            data = exe.read_bytes()
            self.assertIn(b"<PrivateImplementationDetails>{", data,
                          "the compiler no longer emits the class; this test proves nothing")
            with self.assertRaises(normalize_pe.NotNormalisable) as caught:
                normalize_pe.normalise(data)
            self.assertIn("PrivateImplementationDetails", str(caught.exception))
        finally:
            shutil.rmtree(folder, ignore_errors=True)

# What makes the in-box compiler write a class named <PrivateImplementationDetails>{GUID}, measured on this compiler
# (v0.6.27, S6.3d): a string switch of six or more labels (five and fewer do not: it builds a Dictionary for six) and a
# constant array initializer of three or more primitive elements (one and two do not).
CONSTANT_ARRAY_ELEMENTS = 3
PRIMITIVES = r"(?:int|uint|long|ulong|short|ushort|byte|sbyte|char|bool|float|double)"
ARRAY_START = re.compile(r"new\s+" + PRIMITIVES + r"\s*\[[^\]]*\]\s*\{|new\s*\[\s*\]\s*\{|\b" + PRIMITIVES + r"\s*\[,*\]\s+\w+\s*=\s*\{")


def code_of(text: str) -> str:
    """The C# text with its comments blanked (a quote in a comment is not a literal), strings and chars kept."""
    out, at = [], 0
    while at < len(text):
        two = text[at:at + 2]
        if two == "//":
            end = text.find("\n", at)
            end = len(text) if end < 0 else end
            out.append(" " * (end - at))
            at = end
        elif two == "/*":
            end = text.find("*/", at + 2)
            end = len(text) if end < 0 else end + 2
            out.append(re.sub(r"[^\n]", " ", text[at:end]))
            at = end
        elif text[at] == "@" and text[at + 1:at + 2] == '"':
            end = at + 2
            while end < len(text) and not (text[end] == '"' and text[end + 1:end + 2] != '"'):
                end += 2 if text[end] == '"' else 1
            out.append(text[at:end + 1])
            at = end + 1
        elif text[at] in "\"'":
            end = at + 1
            while text[end] != text[at]:
                end += 2 if text[end] == "\\" else 1
            out.append(text[at:end + 1])
            at = end + 1
        else:
            out.append(text[at])
            at += 1
    return "".join(out)


def block_end(code: str, start: int, opener: str = "{", closer: str = "}") -> int:
    """The index of the bracket that closes the one at `start`, literals skipped."""
    depth, at = 0, start
    while at < len(code):
        char = code[at]
        if char in "\"'":
            at += 1
            while code[at] != char:
                at += 2 if code[at] == "\\" else 1
        else:
            depth += (char == opener) - (char == closer)
            if depth == 0:
                return at
        at += 1
    raise ValueError("unbalanced")


def top_level(code: str, start: int, end: int) -> list:
    """The pieces of code[start:end] split at the commas outside any bracket or literal."""
    pieces, depth, at, begin = [], 0, start, start
    while at < end:
        char = code[at]
        if char in "\"'":
            at += 1
            while code[at] != char:
                at += 2 if code[at] == "\\" else 1
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and depth == 0:
            pieces.append(code[begin:at])
            begin = at + 1
        at += 1
    pieces.append(code[begin:end])
    return [piece for piece in pieces if piece.strip()]


def string_switch_labels(text: str) -> list:
    """(line, number of case labels) of every switch that has a string label, from the text."""
    code = code_of(text)
    found = []
    for match in re.finditer(r"\bswitch\s*\(", code):
        opening = code.index("(", match.start())
        body = code.index("{", block_end(code, opening, "(", ")"))
        end = block_end(code, body)
        labels, depth, at = 0, 0, body + 1
        string_label = False
        while at < end:
            char = code[at]
            if char in "\"'":
                at += 1
                while code[at] != char:
                    at += 2 if code[at] == "\\" else 1
            elif char in "{([":
                depth += 1
            elif char in "})]":
                depth -= 1
            elif depth == 0 and re.match(r"case\b", code[at:at + 5]) and not (code[at - 1].isalnum() or code[at - 1] == "_"):
                labels += 1
                string_label = string_label or code[at + 4:].lstrip().startswith('"')
            at += 1
        if string_label:
            found.append((code.count("\n", 0, match.start()) + 1, labels))
    return found


def constants_of(code: str) -> set:
    """The names a `const` of a primitive type gives, in any of the sources (a string constant makes an array of strings,
    which is no primitive array)."""
    names = set()
    for match in re.finditer(r"\bconst\s+" + PRIMITIVES + r"\s+", code):
        end = code.index(";", match.end())
        for piece in top_level(code, match.start(), end):
            named = re.search(r"(\w+)\s*=", piece)
            if named:
                names.add(named.group(1))
    return names


def constant_arrays(text: str, constants: set) -> list:
    """(line, number of elements) of every array initializer of primitives that are all constants: the numbers, chars
    and booleans written out, and the names of `const` declarations (`constants`), in any arithmetic."""
    code = code_of(text)
    found = []
    for match in ARRAY_START.finditer(code):
        opening = match.end() - 1
        end = block_end(code, opening)
        elements = top_level(code, opening + 1, end)
        wholly = True
        for element in elements:
            if '"' in element:
                wholly = False
                break
            bare = re.sub(r"'(?:\\.|[^'\\])'", "0", element)
            bare = re.sub(r"\b0[xX][0-9A-Fa-f]+[uUlL]*\b|\b\d+(?:\.\d+)?(?:[eE][-+]?\d+)?[fFdDuUlLmM]?\b", "0", bare)
            names = re.findall(r"[A-Za-z_]\w*", bare)
            if any(name not in constants and name not in ("true", "false", "int", "uint", "long", "double", "byte", "char") for name in names):
                wholly = False
                break
        if wholly and len(elements) >= CONSTANT_ARRAY_ELEMENTS:
            found.append((code.count("\n", 0, match.start()) + 1, len(elements)))
    return found


class HostSourceRuleTests(unittest.TestCase):
    """Keep the compiler scanner fixtures independent of the retired managed host."""

    def test_the_scanner_finds_what_it_is_written_to_find(self):
        """The rules above are only as good as these two readers: each is shown a switch and an array it must refuse and
        ones it must let through, so a scanner that goes blind fails here and not silently."""
        six = 'class A { static int F(string s) { switch (s) { case "a": return 1; case "b": return 2; case "c": return 3; ' \
              'case "d": return 4; case "e": return 5; case "f": return 6; } return 0; } }'
        five = six.replace('case "f": return 6; ', "")
        stacked = 'class A { static int F(string s) { switch (s) { case "a": case "b": case "c": case "d": case "e": case "f": return 1; } return 0; } }'
        numbers = 'class A { static int F(int n) { switch (n) { case 1: case 2: case 3: case 4: case 5: case 6: case 7: return 1; } return 0; } }'
        commented = 'class A { // a switch (s) { case "a": ... } and an apostrophe\n static int F(string s) { return 0; } }'
        self.assertEqual(string_switch_labels(six), [(1, 6)])
        self.assertEqual(string_switch_labels(five), [(1, 5)])
        self.assertEqual(string_switch_labels(stacked), [(1, 6)])
        self.assertEqual(string_switch_labels(numbers), [], "an int switch builds no dictionary")
        self.assertEqual(string_switch_labels(commented), [])
        const = {"Tick", "Frame"}
        self.assertEqual(constant_arrays("int[] a = { 1, 2, 3 };", const), [(1, 3)])
        self.assertEqual(constant_arrays("var a = new[] { 0x10, 0x20, -3 };", const), [(1, 3)])
        self.assertEqual(constant_arrays("var a = new int[] { Tick, Frame, 2 * Tick };", const), [(1, 3)])
        self.assertEqual(constant_arrays("var a = new[] { 0, 0, 0, 0 };", const), [(1, 4)])
        self.assertEqual(constant_arrays("var a = new[] { 1, 2 };", const), [], "two elements are written one by one")
        self.assertEqual(constant_arrays("var a = new[] { x, 0, 1 };", const), [], "a variable is not a constant")
        self.assertEqual(constant_arrays('var a = new[] { "a", "b", "c" };', const), [], "strings are not primitives")
        self.assertEqual(constant_arrays("var a = new int[4];", const), [])
        self.assertEqual(constant_arrays("var a = new[] { Other, 0, 1 };", const), [], "an unknown name is not a constant")


class HostBuildTests(unittest.TestCase):
    """The release compares the host built by the standard workspace in both builds."""

    def test_the_shipped_host_is_in_the_workspace_built_twice(self):
        workspace = ROOT / "src/rust"
        cargo = (workspace / "Cargo.toml").read_text(encoding="utf-8")
        self.assertIn('members = ["crates/*"]', cargo)
        self.assertNotRegex(cargo, r"(?m)^(?:default-members|exclude)\s*=")
        tray = (workspace / "crates/car-tray/Cargo.toml").read_text(encoding="utf-8")
        self.assertIn('[[bin]]\nname = "CodexAutoResume"\npath = "src/main.rs"', tray)
        release = (ROOT / "scripts/build/rust_release.py").read_text(encoding="utf-8")
        self.assertIn('HOST_EXE = "CodexAutoResume.exe"', release)
        self.assertIn('HOST = "payload/app/bin/" + HOST_EXE', release)
        gui = release.split("GUI_EXECUTABLES = {", 1)[1].split("}", 1)[0]
        self.assertIn('"src/rust/target/release/" + HOST_EXE: HOST', gui)


class RefusalTests(unittest.TestCase):
    """A file it does not fully understand is refused, never edited."""

    def test_non_pe_input_is_refused(self):
        for junk in (b"", b"not an executable", b"MZ" + b"\0" * 100):
            with self.subTest(junk[:10]), self.assertRaises((normalize_pe.NotNormalisable, struct.error)):
                normalize_pe.normalise(junk)


class BuildScriptTests(unittest.TestCase):
    def test_the_size_baseline_builds_only_native_releases_from_this_tree(self):
        import runpy
        from unittest.mock import patch

        with patch.object(sys, "path", sys.path.copy()), patch.dict(sys.modules):
            build = runpy.run_path(str(ROOT / "tests/rustdiff/baseline_sizes.py"))["build_alpha"]
        for rebuild in (False, True):
            calls = []
            with patch.dict(build.__globals__, run=lambda command, cwd, env: calls.append((command, cwd))):
                build(Path("output"), build=rebuild)
            expected = [([sys.executable, str(ROOT / "scripts/build/rust_release.py"), "--edition", edition,
                          "--output", "output", "--setup"] + (["--build"] if rebuild else []), ROOT)
                        for edition in ("standard", "advanced")]
            self.assertEqual(calls, expected)

    def test_both_windows_link_the_manifest_version_and_description(self):
        # test_rust_version_resources reads the fields back from the actual release programs.
        crates = ROOT / "src/rust/crates"
        resource = (crates / "car-bin/version_resource.rs").read_text(encoding="utf-8")
        for field in ("ProductName", "CompanyName", "FileVersion", "ProductVersion", "LegalCopyright"):
            self.assertIn('"' + field + '"', resource)
        for edition, folder in (("Standard", crates / "car-window"),
                                ("Advanced", ROOT / "src/advanced/rust/crates/car-adv-window")):
            build = (folder / "build.rs").read_text(encoding="utf-8")
            self.assertIn("manifest_fields(", build)
            self.assertIn(".codex-plugin/plugin.json", build)
            self.assertIn("Codex Auto Resume settings (%s edition)" % edition, build)
            self.assertIn("link(stem, bytes);", build)

    def test_the_release_build_proves_it_twice(self):
        workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn("Check the executables are reproducible", workflow)
        build = workflow.index("Build each edition's settings window")
        check = workflow.index("Check the executables are reproducible")
        archive = workflow.index("Build the release archive")
        self.assertLess(build, check)
        self.assertLess(check, archive)

    def test_the_release_build_proves_both_editions_executables_twice(self):
        """Each edition builds its own window, so each is built twice and compared, with the watcher host and the MCP
        launcher the standard run builds (v0.6.27), known by folder as well as name. v0.6.29: the four are cargo's, so
        both whole workspaces are built, then built again into empty folders, and every program and DLL is compared."""
        workflow = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        start = workflow.index("- name: Build the standard Rust workspace")
        steps = workflow[start:workflow.index("- name: Build the release archive")]
        again = steps.index("- name: Build each edition's settings window again")
        compared = steps.index("- name: Check the executables are reproducible")
        self.assertLess(again, compared)
        build = ". tools/rustflags.sh release && cargo build --release --locked"
        for workspace in ("src/rust", "src/advanced/rust"):
            with self.subTest(workspace):
                self.assertEqual(steps[:again].count("working-directory: %s\n        run: %s\n" % (workspace, build)), 1)
                self.assertEqual(steps[again:compared].count(
                    '(cd %s && %s --target-dir "$repeat/%s/target")' % (workspace, build, workspace)), 1)
        self.assertEqual(steps.count("cargo build"), 4, "each workspace built once, then again, and whole")
        self.assertIn('repeat="$(pwd -W)/build/repeat"', steps[again:compared])
        # v0.6.27 (seat gate2ci): not a count but the one list of what the release ships of them (the windows, the host
        # and the MCP launcher: scripts/build/rust_release.py GUI_EXECUTABLES), exactly.
        check = steps[compared:]
        self.assertIn("$wanted = @(python scripts/build/rust_release.py --gui-executables | Sort-Object)", check)
        self.assertIn("if (($found -join '|') -cne ($wanted -join '|') -or ($firstBuild -join '|') -cne "
                      "($secondBuild -join '|')) {", check)
        self.assertIn('Get-ChildItem "$base/src/rust/target/release","$base/src/advanced/rust/target/release" -File', check)
        self.assertIn("Where-Object { $_.Extension -in '.exe','.dll' }", check)
        self.assertIn(r"$_.FullName.Substring($base.Length + 1).Replace('\', '/')", check)
        self.assertIn("$root = (Resolve-Path build/repeat).ProviderPath", check)
        self.assertIn("$firstBuild = @(Get-ReleasePrograms (Get-Location).ProviderPath)", check)
        self.assertIn("$secondBuild = @(Get-ReleasePrograms $root)", check)
        self.assertIn("foreach ($name in $secondBuild) {", check)
        self.assertIn("$first = (Get-FileHash -LiteralPath $name -Algorithm SHA256).Hash", check)
        self.assertIn("$second = (Get-FileHash -LiteralPath (Join-Path $root $name) -Algorithm SHA256).Hash", check)
        self.assertIn("if ($first -ne $second) { throw", check)
