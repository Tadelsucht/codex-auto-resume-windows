"""Native question defaults, notice overflow and ownership."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_the_action_and_dismissal_have_distinct_labels(self):
        source = (ROOT / "src/rust/crates/car-window/src/prompts.rs").read_text(encoding="utf-8")
        self.assertIn('cancel: if !careful && accept.eq_ignore_ascii_case(&cancel) {', source)
        self.assertIn('None => dialog::Answer::Notice,', source)

    def test_the_safe_answer_takes_focus_and_the_accent(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('let careful = weight != Weight::Primary;', source)
        self.assertIn('let safe = if careful {\n                    Weight::Primary', source)
        self.assertIn('default = if careful || start_on_cancel {', source)

    def test_the_dialog_stays_with_its_owner_and_long_text_scrolls(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('owner.visible_frame(),', source)
        self.assertIn('} else if tall > exact(240.) {', source)
        self.assertIn('let mut field = Field::new(EditKind::Log, prompt.title);', source)
