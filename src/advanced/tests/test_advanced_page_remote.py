from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_address_copy_requires_running_saved_and_private(self):
        source = (WINDOW / "remote.rs").read_text(encoding="utf-8")
        self.assertIn('if kept && get(m, "state") == "running" && self.remote.private_copy.is_some()', source)
        self.assertIn('if !hosts(m).contains(&host)', source)
        self.assertIn('args.insert("host".into(), Value::from(host))', source)
        self.assertIn('c.fill("api.address", "url", get(r, "url"))', source)

    def test_token_replacement_requires_confirmation(self):
        source = (WINDOW / "remote.rs").read_text(encoding="utf-8")
        self.assertIn('"api.new_token" if kept => self.ask(', source)
        self.assertIn('"advanced-api-token-new"', source)
        self.assertIn('c.w("confirm.api_token")', source)

    def test_pair_only_when_configured(self):
        source = (WINDOW / "remote.rs").read_text(encoding="utf-8")
        self.assertIn('if yes(m, "token_saved")', source)
        self.assertIn('self.act("advanced-remote-pair-start", Map::new(), out)', source)
        self.assertIn('"remote.open_notices"', source)
        self.assertIn('if !matches!(k, "continue" | "lift_pause") || yes(r, "continue")', source)


if __name__ == "__main__":
    unittest.main()
