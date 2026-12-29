from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_send_only_the_channel_being_saved_and_clear_its_fields(self):
        source = (WINDOW / "courier.rs").read_text(encoding="utf-8")
        self.assertIn('if channel != k', source)
        self.assertIn('args.insert(field.into(), self.fields.value(name).trim().into());', source)
        self.assertIn('self.fields.edits.remove(name);', source)
        self.assertIn('self.act("advanced-courier-save", args, out);', source)
        self.assertIn('key == test && saved', source)
        self.assertIn('self.act("advanced-courier-test", args, out)', source)
        self.assertIn('text(r, "outcome").unwrap_or("no_answer")', source)

    def test_pair_with_a_saved_token_and_show_the_answer(self):
        source = (WINDOW / "courier.rs").read_text(encoding="utf-8")
        self.assertIn('key == "courier.pair" && object(r, "telegram").is_some_and(|t| yes(t, "token_saved"))', source)
        self.assertIn('fields([("channel", "telegram".into()), ("pair", true.into())])', source)
        self.assertIn('self.courier.code = text(r, "code").map(String::from)', source)
        self.assertIn('c.fill("courier.pair_code", "code", code)', source)


if __name__ == "__main__":
    unittest.main()
