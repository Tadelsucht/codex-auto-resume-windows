from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"


class NativeWindowTests(unittest.TestCase):
    def test_pace_and_tokens_need_a_reading_and_projects_open_on_request(self):
        source = (WINDOW / "analytics.rs").read_text(encoding="utf-8")
        self.assertIn('let Some(m) = c.analytics() else { return };', source)
        self.assertIn('c.pace(&numbers, v, p, m);', source)
        self.assertIn('c.fill("analytics.tokens", "n", int(m, "days"))', source)
        self.assertIn('key.starts_with("project.")', source)

    def test_saving_uses_the_chosen_path_and_reports_the_answer(self):
        source = (WINDOW / "analytics.rs").read_text(encoding="utf-8")
        self.assertIn('ResultOf::Windows(Picked::File(path))', source)
        self.assertIn('"advanced-analytics-csv"', source)
        self.assertIn('("path", s.into())', source)
        self.assertIn('self.c.w("report.saved")', source)
        self.assertIn('self.c.report_error(m)', source)


if __name__ == "__main__":
    unittest.main()
