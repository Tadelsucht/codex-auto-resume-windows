"""Keep one-line editors centred, audit their clipping and draw nonempty home details and actions directly on their card."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_line_fields_and_home_card(self):
        source = (ROOT / "car-window/src/settings/homes.rs").read_text(encoding="utf-8")
        self.assertIn('let card = card(v, stack, "homes.title");', source)
        self.assertIn("line(v, card, shown, Token::Ink);", source)
        self.assertIn("if let Some((_, refusal)) = &self.refusal", source)
        self.assertIn("let r = buttons(v, card);", source)
        self.assertRegex(source, r"fn buttons\([^{}]+\{\s*group\(\s*v,\s*p,\s*Style::of\(Kind::Wrap")
        window = ROOT / "car-window/src"
        self.assertIn('Field::new(Kind::Line, s("logs.search"))',
                      (window / "tools/log.rs").read_text(encoding="utf-8"))
        self.assertIn("Field::new(EditKind::Line, &title)",
                      (window / "settings/dialogs.rs").read_text(encoding="utf-8"))
        advanced = ROOT.parents[1] / "advanced/rust/crates/car-adv-window/src"
        report = (advanced / "report.rs").read_text(encoding="utf-8")
        self.assertIn('.field("report.login", &title, Kind::Line, 64, "")', report)
        self.assertRegex(report, r'\.field\(\s*"report.word",\s*&c.w\("report.type"\),\s*Kind::Line,')
        rules = (advanced / "rules.rs").read_text(encoding="utf-8")
        self.assertIn('field("rule.tag", &title, Kind::Line, 64, "")', rules)
        self.assertIn("field(k, &title, Kind::Line, 3,", rules)
