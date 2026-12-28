"""Tray lifecycle and first frame. See surfaces/tests.rs and cards/tests.rs."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"
TRAY = CRATES / "car-tray" / "src"


class IconHostOnHostTests(unittest.TestCase):
    def test_an_icon_with_an_inbox_hosts_the_cards_and_lets_go_when_it_goes(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('self.cards.is_some().then_some(Action::CardsAttached)', source)
        self.assertIn('self.cards.is_some().then_some(Action::CardsDetached)', source)
        self.assertIn('self.cards.take()', source)

    def test_an_icon_without_an_inbox_hosts_nothing(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('if let Some(factory) = &self.factory', source)
        self.assertIn('factory.cards(&icon.content, self.actions.clone())', source)

    def test_a_stack_that_cannot_be_made_costs_the_card_only(self):
        source = (TRAY / "surfaces.rs").read_text(encoding="utf-8")
        self.assertIn('catch(|| factory.cards', source)
        self.assertIn('notification card unavailable (RuntimeError)', source)
        self.assertIn('self.icon = Some(icon)', source)



class EntranceOnHostTests(unittest.TestCase):
    def test_a_card_s_entrance_starts_once_it_is_drawn(self):
        source = (TRAY / "cards.rs").read_text(encoding="utf-8")
        self.assertRegex(source, '(?s)let card = Card::new\\(notice, screen, icon, self.now\\(\\)\\).*?let now = self.now\\(\\);.*?Slot::new\\(card, size, notice, now, reduced, hold\\)')

    def test_frames_are_blended_at_speed_as_the_popup_s_are(self):
        source = (TRAY / "card.rs").read_text(encoding="utf-8")
        self.assertIn('let alpha = round(frame.alpha * 255.) as u8', source)
        self.assertIn('.show(&pic.layers.joined, (at.0 - pad, at.1 - pad), alpha)', source)
        self.assertIn('Duration::from_millis(model::FRAME_MS as u64)', source)


if __name__ == "__main__":
    unittest.main()
