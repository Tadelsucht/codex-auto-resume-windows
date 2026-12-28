"""How pending work reaches the native Dashboard header.

The reply and tick transitions run in car-window/page/tests.rs and the
starting headline in diagnostics/tests.rs. Check the callers here too.
"""
from pathlib import Path
import unittest


WINDOW = Path(__file__).resolve().parents[1] / "src/rust/crates/car-window/src"


class SourceTests(unittest.TestCase):
    def test_retry_and_rescan_are_counted_and_the_header_reads_both_kinds_of_work(self):
        actions = (WINDOW / "actions.rs").read_text(encoding="utf-8")
        self.assertIn('Retry => "retry-now"', actions)
        self.assertIn('Rescan => return Call::read("rescan")', actions)
        self.assertIn('Effect::Call("record", r.action.call(&r.row), Work::Action)', actions)
        hero = (WINDOW / "hero.rs").read_text(encoding="utf-8")
        self.assertRegex(hero, r"if data\.busy\.waiting\(\) \|\| data\.busy\.reading_card\(\) \{\s*"
                               r"hero\.light = working\(hero\.light\);")

    def test_reopening_puts_the_working_light_on_the_waiting_window(self):
        app = (WINDOW / "app.rs").read_text(encoding="utf-8")
        handoff = app.split("handoff = Some(next);", 1)[1].split("return Ok(None)", 1)[0]
        self.assertIn("state.borrow_mut().at_work()", handoff)
        scene = (WINDOW / "app/scene.rs").read_text(encoding="utf-8")
        self.assertIn("light: crate::hero::working(self.hero.light)", scene.split("fn at_work(", 1)[1])


if __name__ == "__main__":
    unittest.main()
