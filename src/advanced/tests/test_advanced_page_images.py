from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_each_picture_has_a_thumbnail_and_remove_button_in_input_order(self):
        source = (WINDOW / "compose.rs").read_text(encoding="utf-8")
        self.assertIn('for (i, image) in b.images.iter().enumerate()', source)
        self.assertIn('c.w("editor.images.remove")', source)
        self.assertIn('w.show(image.small())', source)
        self.assertIn('b.images.len() < b.limit("images")', source)

    def test_an_edit_retains_existing_pictures_and_reports_a_full_list(self):
        source = (WINDOW / "editor.rs").read_text(encoding="utf-8")
        self.assertIn('maps(r, "images").filter_map(Image::kept).collect()', source)
        self.assertIn('if self.had_images || !self.images.is_empty()', source)
        self.assertIn('refused.get_or_insert("refused.images_full")', source)


if __name__ == "__main__":
    unittest.main()
