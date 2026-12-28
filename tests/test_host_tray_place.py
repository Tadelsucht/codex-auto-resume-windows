"""Explorer placement gates. Runtime fixtures live in car-tray/src/render/placement.rs."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class PlacementTests(unittest.TestCase):
    def test_the_host_reads_the_keys_the_reference_does(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        from codex_auto_resume import tray_place as place
        self.assertIn(place.NOTIFY_ICON_SETTINGS, source)
        self.assertIn(place.TRAY_NOTIFY, source)
        self.assertIn(f"Duration::from_secs({int(place.IconPlacement.LOOK_AGAIN_S)})", source)

    def test_an_icon_windows_shows_on_the_taskbar_is_not_in_the_overflow_area(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('return Some(!on)', source)

    def test_an_icon_windows_has_not_promoted_is(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('None | Some(Value::Int(0) | Value::Qword(0)) => false', source)

    def test_an_icon_windows_says_nothing_about_leaves_the_rule_as_it_was(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('read(reg, &path, "IconGuid")?.is_some()', source)
        self.assertIn('read(reg, &path, "UID")?', source)
        self.assertIn('Some(Value::Int(1) | Value::Qword(1))', source)

    def test_a_registry_that_cannot_be_read_leaves_the_rule_as_it_was(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('Err(RegError::NotFound) => Some(None)', source)
        self.assertIn('_ => None,', source)
        self.assertIn('for name in list()?', source)

    def test_the_path_is_read_as_windows_writes_it(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('normcase(&normpath(path)) == exe', source)
        self.assertIn('expanded = base + rest', source)
        self.assertIn('SHGetKnownFolderPath', source)

    def test_with_the_overflow_flyout_turned_off_every_icon_is_on_the_taskbar(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertRegex(source, 'read\\(reg, NOTIFY, "SystemTrayChevronVisibility"\\)\\?,\\s+Some\\(Value::Int\\(0\\) \\| Value::Qword\\(0\\)\\)\\s+\\) \\{\\s+return Some\\(false\\)')

    def test_the_entry_is_found_once_and_read_again_every_tick(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertLess(source.index("if let Some(on) = self.promoted(reg)"), source.index("for name in list()?"))
        self.assertIn('read(reg, path, "IsPromoted")?', source)

    def test_an_icon_windows_has_not_written_yet_is_looked_for_again_but_not_every_tick(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('now.duration_since(t) < Duration::from_secs(30)', source)
        self.assertIn('self.last = Some(now)', source)

    def test_an_entry_that_goes_is_looked_for_again(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('read(reg, path, "ExecutablePath")??', source)
        self.assertIn('self.entries = entries', source)

    def test_one_promoted_entry_among_this_icon_s_is_enough(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('Some(promoted || answer.unwrap_or(false))', source)



class OverflowOpenTests(unittest.TestCase):
    def test_the_shown_flyout_is_open(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('overflowed == Some(true) && !open()', source)

    def test_a_hidden_or_cloaked_flyout_is_closed(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('shown && cloak.unwrap_or(0) == 0', source)
        self.assertIn('IsWindowVisible(hwnd).as_bool()', source)
        self.assertIn('DWMWA_CLOAKED', source)

    def test_any_taskbar_s_open_flyout_counts(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('for _ in 0..16', source)
        self.assertIn('FindWindowExW(None, after, class, None)', source)
        self.assertIn('after = Some(hwnd)', source)

    def test_no_flyout_or_no_answer_is_closed(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertRegex(source, '(?s)fn open\\(\\) -> bool .*?break;.*?\\n    false\\n}')

    def test_the_two_class_names_are_windows_own(self):
        source = (CRATES / "car-platform/src/ui/tray/placement.rs").read_text(encoding="utf-8")
        self.assertIn('w!("TopLevelWindowForOverflowXamlIsland")', source)
        self.assertIn('w!("NotifyIconOverflowWindow")', source)
        from codex_auto_resume import tray_place as place
        self.assertEqual(place.OVERFLOW_WINDOWS, ("TopLevelWindowForOverflowXamlIsland", "NotifyIconOverflowWindow"))


if __name__ == "__main__":
    unittest.main()
