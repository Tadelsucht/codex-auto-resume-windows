from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pagecase import Bridge, native_request

WRAP = "usage_wrap_up"
FIVE, WEEKLY = "wrap_custom_five_hour", "wrap_custom_weekly"


def custom_wording(bridge, five_hour=None):
    """The wrap-up's Wording set to Custom through the real bridge - and the five-hour window's words, where given."""
    generation = bridge("advanced-list", {})["result"]["generation"]
    done = bridge("advanced-option", {"capability": WRAP, "key": "wrap_style", "value": 5, "generation": generation})
    assert done["result"]["done"], done
    if five_hour is not None:
        done = bridge("advanced-wording", {"capability": WRAP, "key": FIVE, "words": five_hour,
                                           "generation": done["result"]["generation"]})
        assert done["result"]["done"], done



ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_custom_values_require_acceptance_and_in_range_numbers(self):
        source = (WINDOW / "usage.rs").read_text(encoding="utf-8")
        self.assertIn('ResultOf::Dialog(Outcome::Accept, _)) && custom.id == self.c.open', source)
        self.assertIn('(self.low..=self.high).contains(n)', source)
        self.assertIn('self.act("advanced-option", self.c.option(&custom.key, n), out)', source)
        self.assertIn('custom.refused = true;', source)
        self.assertIn('out.push(custom.ask(&self.c));', source)

    def test_separate_wording_for_each_window(self):
        source = (WINDOW / "usage.rs").read_text(encoding="utf-8")
        self.assertIn('("wrap_custom_five_hour", "save.five")', source)
        self.assertIn('("wrap_custom_weekly", "save.week")', source)
        self.assertIn('self.act("advanced-wording", args, out);', source)


class BridgeTests(unittest.TestCase):
    def test_what_save_words_sends_is_what_the_real_bridge_takes(self):
        with tempfile.TemporaryDirectory() as home:
            bridge = Bridge(Path(home))
            try:
                custom_wording(bridge, "Finish at {percent}% of {window}.")
                words = "Weekly: stop at {stop_at}%."
                args = native_request(bridge, "wording", WRAP, words=words)
                self.assertTrue(bridge("advanced-wording", args)["result"]["done"])
                read = bridge("advanced-wordings", {"capability": WRAP})["result"]
                self.assertEqual(read["wordings"][WEEKLY], words)
            finally:
                bridge.close()


if __name__ == "__main__":
    unittest.main()
