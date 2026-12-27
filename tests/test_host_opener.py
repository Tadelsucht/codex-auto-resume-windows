"""Keep the native tray commands aligned with the watcher dispatch."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
TRAY = ROOT / "src" / "rust" / "crates" / "car-tray" / "src"


def code(text: str) -> str:
    """The text without its comments, and its runs of space as one."""
    text = re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", text, flags=re.S))
    return re.sub(r"\s+", " ", text)


def arm(text: str, start: str, end: str) -> str:
    """The match arm of api/act.rs `Watcher::act` that begins with `start`, up to the arm that follows it (`end`)."""
    at = text.index(start)
    return text[at:text.index(end, at)]


def api() -> str:
    return code((ROOT / "src" / "rust" / "crates" / "car-watcher" / "src" / "api" / "act.rs").read_text(encoding="utf-8"))


class PauseResumeTwinTests(unittest.TestCase):
    """Twins of tests/test_tray_reuses_window.py PauseResumeTests."""

    def test_pause_and_resume_from_the_menu_act_directly_and_open_no_window(self):
        """Pause and Resume are the icon's own toggle with the state the menu was drawn in, and open no window: the
        choice posts Toggle with `paused` and nothing else."""
        menu = code((TRAY / "menu.rs").read_text(encoding="utf-8"))
        self.assertIn("2 => Action::Toggle(was_paused),", menu)
        wire = code((TRAY / "wire.rs").read_text(encoding="utf-8"))
        self.assertIn('Self::Toggle(paused) => { put("paused", paused.into()); "toggle" }', wire)

    def test_the_watchers_toggle_changes_the_paused_state_and_starts_nothing(self):
        """The watcher's toggle (on_toggle(paused): paused -> resume, running -> pause) sets the enabled state to the drawn
        `paused` and does nothing else: no hand-over, no start."""
        toggle = arm(api(), 'Act::Toggle(fields) | Act::DisarmPower(fields) =>', 'Act::Popup(fields) =>')
        self.assertIn('let paused = fields.get("paused").is_some_and(car_machine::pyval::truthy); '
                      'control.set_enabled(paused).is_ok()', toggle)
        for never in ("dashboard", "hand_over", "start", "Spawn"):
            self.assertNotIn(never, toggle)


class RowWiringTwinTests(unittest.TestCase):
    """Twin of tests/test_popup_row_menu_parity.py OpensTheDashboardTests' "the watcher wires the popup to the opener with
    its row" (runtime/app.py: `on_dashboard=lambda row=None: tray.open_dashboard(home, "pending", row=row)`)."""

    def test_the_watcher_wires_the_popup_to_the_opener_with_its_row(self):
        fields = code((TRAY / "popup/input.rs").read_text(encoding="utf-8"))
        self.assertIn('("dashboard", []) => Action::Dashboard { page: "pending".into(), row: Value::Null, }', fields)
        self.assertIn('("dashboard_row", [Value::Str(dialog), _, _]) '
                      'if matches!(dialog.as_str(), Some("message" | "once_words")) => '
                      '{ Action::Dashboard { page: "pending".into(), row: Value::Array(args.to_vec()), } }', fields)
        opener = arm(api(), 'Act::OpenDashboard(fields) | Act::OpenChat(fields) =>', 'Act::NoticeAction(fields) =>')
        self.assertIn('let row = fields.get("row").filter(|row| !matches!(row, Value::Null)); '
                      'crate::dashboard::open_dashboard(home, page, row)', opener)
        self.assertIn('Some(Value::Str(page)) => page.as_str(),', opener)


if __name__ == "__main__":
    unittest.main()
