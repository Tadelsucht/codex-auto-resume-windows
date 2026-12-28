"""Native window checks and the corresponding desktop observations."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_the_edge_shows_and_fades_with_its_owner(self):
        source = (ROOT / "src/rust/crates/car-platform/src/ui/window.rs").read_text(encoding="utf-8")
        self.assertIn('self.inner.edge().map_or(Ok(()), |edge| edge.show(content))', source)
        self.assertIn('self.inner.edge().map_or(Ok(()), |edge| edge.fade(alpha))', source)

    def test_only_resizable_dialogs_grip_the_edges(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('sizable: matches!(self.sizing, Sizing::Resizable { .. }),', source)
        source = (ROOT / "src/rust/crates/car-platform/src/ui/frame.rs").read_text(encoding="utf-8")
        self.assertIn('Grip::Fixed | Grip::Maximised => return None,', source)

    def test_live_observations_are_preserved(self):
        import json
        data = json.loads((ROOT / "tests/data/window_screen_cases.json").read_text(encoding="utf-8"))
        cases = [r["case"] for r in data["cases"] if r["source"] == "tests/test_gui_v0624_dialog_corner.py" and r["observe"].strip()]
        self.assertEqual(cases, [
            'ScreenTests.test_the_companion_is_held_off_with_the_dialog_and_fades_in_with_it',
            'ScreenTests.test_with_motion_reduced_the_companion_is_opaque_as_soon_as_the_dialog_is_seen',
        ])
