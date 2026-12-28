"""Native focus observations around a card. The wire tests also use notice_event below."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


def _plain(value):
    if isinstance(value, dict):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _letters(value, found):
    if isinstance(value, str):
        found.update(value)
    elif isinstance(value, dict):
        for item in value.values():
            _letters(item, found)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _letters(item, found)
    return found


def notice_event(notice):
    """The core's `notice` event for a reference Notice: its view as notice_card.view makes it,
    its title, whether it stays, and every character its words draw."""
    from codex_auto_resume import notice_card
    if notice is None:
        return None                                  # what build gives an event with no notice: the card host refuses it
    view = _plain(notice_card.view(notice))
    return {"id": 1, "key": notice.key, "title": notice.title, "stays": notice.stays is True, "view": view,
            "letters": "".join(sorted(_letters(view, set())))}


def focus_source():
    return (CRATES / "car-platform" / "src" / "ui" / "tray" / "notice.rs").read_text(encoding="utf-8")


def cards_source():
    return (CRATES / "car-tray" / "src" / "cards.rs").read_text(encoding="utf-8")


class FocusLineOnHostTests(unittest.TestCase):
    def test_a_change_is_one_line_and_no_change_is_none(self):
        self.assertIn("(self != after).then(", focus_source())
        tick = cards_source().split("let focus = self", 1)[1].split("let frame =", 1)[0]
        self.assertRegex(tick, r"if let Some\(line\) = before\.line\(&after\) \{\s*self.actions.log.write\(line\)")
        self.assertEqual(tick.count(".log.write("), 1)

    def test_a_probe_that_fails_says_nothing(self):
        cards = cards_source()
        self.assertIn("catch(Focus::read).ok()", cards)
        self.assertRegex(cards, r"if let Some\(after\) = read\(\) \{\s*compare\(before, after\)")

    def test_only_plain_words_reach_the_log(self):
        snapshot = focus_source().split("pub fn read() -> Self", 1)[1].split("\n}", 1)[0]
        self.assertIn("plain(&String::from_utf16_lossy", snapshot)
        self.assertIn("plain(path.rsplit(", snapshot)
        self.assertNotIn("GetWindowText", snapshot)

    def test_the_probe_answers_its_three_keys_on_this_machine(self):
        source = focus_source()
        fields = source.split("pub struct Focus {", 1)[1].split("}", 1)[0]
        self.assertEqual([line.split(":")[0].strip() for line in fields.splitlines() if line.strip()],
                         ["front", "process", "focus"])
        self.assertIn("front: class(front)", source)
        self.assertIn("class(info.hwndFocus)", source)
        self.assertIn("crate::kernel::image_of(p.raw()", source)


class SecondLookOnHostTests(unittest.TestCase):
    def test_cards_shown_start_no_thread_and_the_timer_takes_one_look_from_before_the_first(self):
        cards = cards_source()
        show = cards.split("fn show(&mut self, notice:", 1)[1].split("fn tick(", 1)[0]
        self.assertLess(show.index("let before = sample()"), show.index("self.add(notice, icon)"))
        self.assertRegex(show, r"Ok\(Ok\(true\)\) => \{\s*self.focus.shown\(before, self.epoch.elapsed\(\)\)")
        self.assertNotIn("spawn", show)
        self.assertIn(".poll(self.epoch.elapsed(), sample,", cards)
        self.assertIn("frame.into_iter().chain(focus).min()", cards)


if __name__ == "__main__":
    unittest.main()
