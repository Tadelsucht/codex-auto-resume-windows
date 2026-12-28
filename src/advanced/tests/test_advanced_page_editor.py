from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_the_message_uses_reading_type_and_the_dialog_grows_with_the_fields(self):
        source = (WINDOW / "compose.rs").read_text(encoding="utf-8")
        self.assertIn('field.role = Role::Reading;', source)
        self.assertIn('let after = b.trigger == "after_turn";', source)
        self.assertIn('size.height = d.tree.tall(size.width, m).clamp(', source)

    def test_saved_row_selected_and_refusal_keeps_the_draft(self):
        source = (WINDOW / "editor.rs").read_text(encoding="utf-8")
        self.assertIn('"advanced-prompt-edit"', source)
        self.assertIn('"advanced-prompt-add"', source)
        self.assertIn('state.saved = Some(format!("prompt {}", int(&r, "prompt")))', source)
        self.assertIn('let msg = self.draft.borrow().refusal(c, &r);', source)


if __name__ == "__main__":
    unittest.main()
