from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_about_ends_in_an_example(self):
        source = (WINDOW / "frame.rs").read_text(encoding="utf-8")
        self.assertIn('crate::keep_on::button(v, about, "examples", &c.w("example.button"), true);', source)

    def test_both_panes_use_local_words_and_the_current_feature(self):
        source = (WINDOW / "examples.rs").read_text(encoding="utf-8")
        self.assertIn('let [before, after] = scenes(c, w)?;', source)
        self.assertIn('pane(c, w, "example.before", before)', source)
        self.assertIn('pane(c, w, "example.after", after)', source)
        self.assertIn('c.fill("example.title", "name", c.name(&c.open))', source)
        self.assertIn('let note = c.w("example.note");', source)
        self.assertIn('Some(Effect::Ask(', source)


if __name__ == "__main__":
    unittest.main()
