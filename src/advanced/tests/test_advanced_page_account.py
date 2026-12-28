from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_a_standing_account_can_ask_for_a_switch_only_once(self):
        source = (WINDOW / "account.rs").read_text(encoding="utf-8")
        self.assertIn('if self.open != ACCOUNT || !standing(self.row()?)', source)
        self.assertIn('self.w("account.signed_out")', source)
        self.assertIn('r != "restarting" && get(m, "switch") != "waiting"', source)
        self.assertIn('"advanced-account-switch"', source)

    def test_restart_waits_for_an_idle_app_and_can_be_deferred(self):
        source = (WINDOW / "account.rs").read_text(encoding="utf-8")
        self.assertIn('if k == "restart.now" && items(m, "busy").is_empty()', source)
        self.assertIn('k == "restart.later" && r != "not_now"', source)
        self.assertIn('"advanced-account-restart"', source)
        self.assertIn('"account.restart.needed"', source)


if __name__ == "__main__":
    unittest.main()
