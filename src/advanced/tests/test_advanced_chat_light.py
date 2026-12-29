from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_a_waiting_message_and_one_in_flight_have_distinct_words(self):
        source = (WINDOW / "chat.rs").read_text(encoding="utf-8")
        self.assertIn('let full = object(view, "limit").is_some_and(|l| yes(l, "full"))', source)
        self.assertIn('"waiting" if !full => return Some("chat.sending")', source)
        self.assertIn('"in_flight" => flying = true', source)
        self.assertIn('_ => {}', source)
        self.assertIn('flying.then_some("chat.sent")', source)

    def test_the_light_tracks_the_message_even_after_leaving_the_page(self):
        source = (WINDOW / "chat.rs").read_text(encoding="utf-8")
        self.assertIn('light::State::Idle | light::State::Attention', source)
        self.assertIn('h.headline = title', source)
        self.assertIn('h.light = light::State::Checking', source)
        self.assertIn('d.page == "chat" || saying(m).is_some()', source)
        self.assertIn('self.next = d.now + 2.;\n                self.update_saying()', source)


if __name__ == "__main__":
    unittest.main()
