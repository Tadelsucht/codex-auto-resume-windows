"""Native control events, transitions and source hygiene."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceRuleTests(unittest.TestCase):
    def test_no_guid_shaped_text_but_made_up_ones_even_before_it_is_tracked(self):
        """Apply the repository allowlist to window sources even before Git tracks them."""
        import test_repo_hygiene as hygiene
        found = []
        crates = ROOT / "src/rust/crates"
        files = list((ROOT / "tests").glob("test_gui*.py"))
        for name in ("car-ui", "car-window", "car-platform/src/ui", "car-installer"):
            files.extend((crates / name).rglob("*.rs"))
        for path in sorted(files):
            if path.relative_to(ROOT).as_posix() in hygiene.GUID_ALLOWLIST:
                continue
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                for value in hygiene.UUID.findall(line):
                    if not hygiene.SYNTHETIC_UUID.match(value):
                        found.append("%s:%d %s" % (path.name, number, value))
        self.assertEqual(found, [])


class SourceTests(unittest.TestCase):
    def test_combo_keyboard_open_search_and_cancel(self):
        source = (ROOT / "src/rust/crates/car-ui/src/combo.rs").read_text(encoding="utf-8")
        self.assertIn('Command::F4 | Command::AltArrow if !self.open => self.expand(clock, true),', source)
        self.assertIn('Command::Letter(c) => {', source)
        self.assertIn('Command::Outside => self.close(clock, false),', source)
        self.assertIn('Input::KeyDown(Key::Space) => self.command(clock, Command::F4),', source)

    def test_focus_can_follow_an_accessible_choice_during_the_fade(self):
        source = (ROOT / "src/rust/crates/car-ui/src/combo.rs").read_text(encoding="utf-8")
        self.assertIn('(Act::Choose | Act::Focus, Some(i)) if self.open && i < self.items.len() => self.go(i),', source)
        self.assertIn('self.alpha.go(clock, 1., TRANSITION);', source)
        self.assertIn('self.alpha.go(clock, 0., PRESS);', source)

    def test_the_knob_and_check_use_their_partial_positions(self):
        source = (ROOT / "src/rust/crates/car-ui/src/controls/switch.rs").read_text(encoding="utf-8")
        self.assertIn('let x = size("knob_inset") + (size("knob_travel") - wider) * turned as f32;', source)
        source = (ROOT / "src/rust/crates/car-ui/src/controls/check.rs").read_text(encoding="utf-8")
        self.assertIn('let line = tick(at, length);', source)
