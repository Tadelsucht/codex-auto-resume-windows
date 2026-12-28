from dataclasses import replace
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts/build"))
import rust_edition_audit as audit

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_the_standard_window_is_required_in_the_byte_comparison(self):
        source = (ROOT / "src/advanced/rust/tools/check_rebuild.sh").read_text(encoding="utf-8")
        self.assertIn('build "$work/with/${prefix}rust"', source)
        self.assertIn('build "$work/without/${prefix}rust"', source)
        self.assertIn('compare "$work/with/${prefix}rust" "$work/without/${prefix}rust" codex-auto-resume-mcp.exe CodexAutoResumeSettings.exe', source)
        self.assertIn('sha256sum "$1/target/release/$name"', source)
        self.assertIn('sha256sum "$2/target/release/$name"', source)


class StandardWindowTests(unittest.TestCase):
    def test_the_release_audit_rejects_window_literals_in_the_standard_binary(self):
        literals = set()
        for source in WINDOW.rglob("*.rs"):
            _, declared = audit.rust_declared(source.read_text(encoding="utf-8"))
            literals.update(declared)
        tree = audit.audit.Inventory.build({})
        tree = replace(tree, literals=frozenset(
            key for key in literals if key.startswith("advanced-") or len(key.strip()) >= audit.RUST_LITERAL
        ))
        core = audit.core(ROOT)
        window = audit.audit.WINDOW
        clean = dict.fromkeys(audit.RUST_EXECUTABLES, b"")
        # rust_lanes --must-run requires the launcher in the release job.
        release = ROOT / "src/rust/target/release"
        for entry in (window, audit.audit.LAUNCHER):
            binary = release / Path(entry).name
            if binary.is_file():
                clean[entry] = binary.read_bytes()
                self.assertTrue(clean[entry].startswith(b"MZ"), binary)
        self.assertEqual(audit.check_executables(clean, tree, core)[0], [])
        # The common window requests the catalog and the bundled changelog names the report command.
        shared = {"advanced-words", "advanced-report-check"}
        self.assertLessEqual(shared, tree.literals)
        self.assertEqual(core.rust_all(shared), shared)
        for literal in ("advanced-arm", "advanced-disarm-all", "advanced-prompts-clear-done"):
            self.assertIn(literal, tree.literals)
            for encoding in ("utf-8", "utf-16-le"):
                with self.subTest(literal=literal, encoding=encoding):
                    planted = {**clean, window: clean[window] + b"\0" + literal.encode(encoding)}
                    found, _ = audit.check_executables(planted, tree, core)
                    self.assertIn(f"(d) {window} holds the literal {literal!r}", found)

    def test_ci_runs_both_window_comparisons(self):
        workflow = (ROOT / ".github/workflows/rust.yml").read_text(encoding="utf-8")
        self.assertIn("run: bash src/advanced/rust/tools/check_rebuild.sh HEAD", workflow)
        self.assertIn("run: python scripts/build/rust_edition_audit.py --dist build/dist/rust", workflow)


if __name__ == "__main__":
    unittest.main()
