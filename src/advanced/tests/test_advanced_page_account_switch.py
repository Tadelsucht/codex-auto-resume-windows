from __future__ import annotations

from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import advancedcase as ac  # noqa: E402
from codex_auto_resume_advanced.codex import swap  # noqa: E402
from codex_auto_resume_advanced.engine import autoswitch as engine  # noqa: E402
from codex_auto_resume_advanced.vocabulary import Refusal  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
WINDOW = ROOT / "src/advanced/rust/crates/car-adv-window/src"
STANDARD = ROOT / "src/rust/crates"


class NativeWindowTests(unittest.TestCase):
    def test_a_switch_uses_the_offered_row_under_either_card(self):
        source = (WINDOW / "accounts.rs").read_text(encoding="utf-8")
        self.assertIn('!yes(r, "in_use") && yes(m, "offered") && matches!(get(r, "state"), "ready" | "exhausted")', source)
        self.assertIn('if !matches!(self.open.as_str(), ACCOUNT | AUTO)', source)
        self.assertIn('(standing(self.row()?) || !items(m, "profiles").is_empty())', source)
        self.assertIn('self.accounts.meters.draw(c, v, panel, r);\n            if switchable(m, r)', source)
        self.assertIn('usable && get(m, "switch_state") != "switching"', source)
        self.assertIn('c.fill("confirm.accounts_switch", "account", c.mask(r, "mask"))', source)
        self.assertIn('self.ask(cmd, args, question, c.w(label), out)', source)

    def test_a_question_is_asked_only_once(self):
        source = (WINDOW / "keep_on.rs").read_text(encoding="utf-8")
        self.assertIn('if self.question.is_some()', source)
        self.assertIn('self.question = Some((cmd, args));', source)
        self.assertIn('out.push(prompts::careful(', source)

    def test_cancel_is_the_default(self):
        source = (STANDARD / "car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertIn('default = if careful || start_on_cancel {\n                    cancel', source)


class QuestionTests(unittest.TestCase):
    def test_it_says_what_closes_what_may_be_lost_what_is_saved_and_as_whom_codex_starts(self):
        import json
        words = json.loads((ac.ROOT / "src" / "advanced" / "src" / "codex_auto_resume_advanced" / "locales" / "en.json")
                           .read_text(encoding="utf-8"))["page.confirm.accounts_switch"]
        for said in ("The Codex app closes", "anything not yet sent in its window may be lost",
                     "The account in use is saved back", "Codex starts again as {account}"):
            self.assertIn(said, words)


class SaidTests(unittest.TestCase):
    def test_each_ending_the_bridge_answers_is_said(self):
        card = (WINDOW / "accounts.rs").read_text(encoding="utf-8")
        said = card.split('let key = match get(m, "switch_state")', 1)[1].split("};", 1)[0]
        for state in ("switching", swap.SWITCHED, swap.NOT_STARTED, swap.NOT_PUT_BACK) + engine.MANUAL_NOTHING:
            with self.subTest(state):
                self.assertIn('"%s"' % state, said)
        self.assertIn('_ => Some("switch_undone")', said)
        self.assertIn('get(m, "switch_state") == "switching"', card)

    def test_each_refusal_is_said(self):
        from codex_auto_resume_advanced import statement
        card = (WINDOW / "accounts.rs").read_text(encoding="utf-8")
        self.assertIn('format!("refused.{k}")', card)
        for word in (Refusal.ACCOUNT_IN_USE, Refusal.ACCOUNT_NOT_READY, Refusal.SIGN_IN_NOT_FILE, Refusal.RESTART_BUSY,
                     Refusal.OTHER_ENGINE, Refusal.ACCOUNTS_HELD):
            key = {"sign_in_not_file": "accounts.not_file", "restart_busy": "refused.accounts_switch_busy"}.get(word.value)
            if key:
                self.assertIn('"' + key + '"', card)
            self.assertIn("page." + (key or "refused." + word.value), statement.CATALOGS.words("en"))


if __name__ == "__main__":
    unittest.main()
