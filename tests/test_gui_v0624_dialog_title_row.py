"""Native dialog title and drag area."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SourceTests(unittest.TestCase):
    def test_the_title_is_on_a_padded_strip_above_the_card(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('.add(root, column().pad(Edges::of(exact(8.), 0.)), None)', source)
        self.assertIn('let words = Words::new(prompt.title, Role::Heading, Align::Start, Margin::Kept);', source)
        self.assertIn('let from = px(16.) + px(6.);', source)
        self.assertIn('let band = tree.add(strip, band, None).unwrap();', source)

    def test_the_caption_distinguishes_the_close_button_and_the_client_card(self):
        source = (ROOT / "src/rust/crates/car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('let close = add(&mut tree, band, leaf, button(Command::Close, prompt.close));', source)
        self.assertIn('at: self.tree.pixels(self.close),', source)
        self.assertIn('solid: vec![self.tree.pixels(self.card)],', source)
        self.assertIn('modal.dialog.set_caption(self.caption());', source)
