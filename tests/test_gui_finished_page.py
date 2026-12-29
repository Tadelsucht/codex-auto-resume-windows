"""Finish-page wiring for native updates and version picks.

car-installer live::delivery and live::visibility exercise both flows without a
desktop. car-platform ui::installer checks the Windows messages. Keep their
connections to the live loop here so disconnected handlers also fail.
"""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


class FinishedPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        live = (CRATES / "car-installer/src/live.rs").read_text(encoding="utf-8")
        cls.opening = live.split("impl Live {", 1)[1].split("fn keep(", 1)[0]
        cls.step = live.split("fn step(&mut self)", 1)[1].split("if s.window.closed {", 1)[0]
        cls.live = live

    def test_minimising_the_owner_does_not_hide_the_finished_page(self):
        self.assertIn("window.modal = owner.is_some();", self.opening)
        self.assertIn("installer::Watch::attach(&native.handle)", self.opening)
        self.assertIn("live.keep();", self.opening)
        self.assertIn("self.keep();", self.step)
        self.assertIn(".keep_visible(s.window.running() || s.window.modal)", self.live)
        platform = (CRATES / "car-platform/src/ui/installer.rs").read_text(encoding="utf-8")
        self.assertRegex(platform, r"SW_PARENTCLOSING\.0 as isize && self\.keep\.get\(\) => \{\s*return Some\(0\);")

    def test_external_close_is_not_an_explicit_user_close(self):
        self.assertRegex(self.step, r"Event::Close\) \{\s*let effect = n\.close_from\(self\.watch\.take\(\)\);")
        window = (CRATES / "car-installer/src/window.rs").read_text(encoding="utf-8")
        self.assertRegex(window, r"self\.modal && !self\.flow\.relay && matches!\(why, Close::Owner \| "
                                 r"Close::TaskManager\) \{\s*return Effect::None;")

    def test_the_owner_stays_held_and_its_close_is_forwarded_as_an_owner_request(self):
        self.assertIn("o.observe(&observer, true);", self.opening)
        self.assertIn("o.hold_input()", self.opening)
        self.assertIn("for why in self.parent.0.take()", self.step)
        self.assertIn("n.deliver(|w, _| w.close(why));", self.step)

    def test_directly_hidden_modal_is_reshown_before_returning_to_the_caller(self):
        self.assertIn("self.follow.tick(n, now);", self.step)
        self.assertIn("self.restore(&s.window, !n.handle.is_shown())", self.live)
        self.assertRegex(self.live, r"if restore \{\s*drop\(s\);\s*n\.handle\.show\(Show::Beside\);\s*return;")
        self.assertIn("if s.window.closed {", self.live)


if __name__ == "__main__":
    unittest.main()
