"""Custom values in both front ends.

car-window/src/settings/own_tests.rs holds the native amounts, labels,
ranges, option order, dialog inputs and layout after accepting a value.
settings/held_tests.rs exercises the five retry steps below.
"""
import json
from pathlib import Path
import re
import unittest

import languages
from codex_auto_resume import l10n, ladder, ownvalues, settings
from codex_auto_resume.mcp import panel as mcpui
from test_mcpui_v064 import NODE, run_page, say, snapshot

ROOT = Path(__file__).resolve().parents[1]
DESCRIBED = {entry["name"]: entry for entry in settings.describe()}
CRATES = ROOT / "src/rust/crates"
WINDOW = CRATES / "car-window/src"
OWN_SOURCE = (WINDOW / "settings/own.rs").read_text(encoding="utf-8")
STEPS = ["s90", "m45", "h1", "m300", "h5"]
PANEL = (ROOT / "src" / "codex_auto_resume" / "mcp" / "assets" / "panel.js").read_text(encoding="utf-8")
# The panel's Custom... functions, from its section's heading to the next function outside it.
PANEL_OWN = PANEL[PANEL.index("Custom... (v0.6.11)"):PANEL.index("function segmented(")]

class SourceTests(unittest.TestCase):
    """Neither front end judges a value: the window takes one only from check-setting's answer."""

    def test_the_window_takes_a_value_only_from_the_bridges_answer(self):
        code = " ".join(OWN_SOURCE.split())
        self.assertEqual(code.count('out.push(call( "check-setting", "check-setting",'), 1)
        self.assertIn('if let Some(stored) = ok(a) .and_then(|o| object(o, "result")) '
                      '.and_then(|r| text(r, "value"))', code)
        self.assertEqual(re.findall(r"m\.set\(([^;]+)\);", code), ["&self.name, stored.into()"])

    def test_dialog_actions_and_bounds(self):
        source = (WINDOW / "settings/dialogs.rs").read_text(encoding="utf-8")
        for token in ['own.title.clone()', 'w.s("own.use")', 'w.s("action.cancel")',
                      'Button::new(yes, Weight::Primary)', 'Button::new(no, Weight::Plain)',
                      'spin(tree, line, title.clone(), count, 999999999, step, wide)']:
            self.assertIn(token, source)
        self.assertEqual(len(re.findall(r"\b99,", source)), 2)
        self.assertEqual(l10n.catalog("en")["own.use"], "Use this value")
        self.assertEqual(l10n.catalog("en")["action.cancel"], "Cancel")

    def test_no_bound_of_the_rule_is_written_into_either_front_end(self):
        for spec in settings.OWN.values():
            for bound in (spec.low, spec.high):
                if bound < 1000:
                    continue       # small numbers are everywhere; the large ones are the rule's own
                written = re.compile(r"(?<![0-9])%d(?![0-9])" % bound)
                with self.subTest(bound=bound):
                    self.assertIsNone(written.search(OWN_SOURCE))
                    self.assertIsNone(written.search(PANEL_OWN))

    def test_every_other_drop_down_in_the_window_holds_no_setting_s_value(self):
        built = {}
        for root in (WINDOW, CRATES / "car-installer/src"):
            for path in root.rglob("*.rs"):
                calls = re.findall(r"\bCombo::new\(", path.read_text(encoding="utf-8"))
                if calls:
                    built[path.relative_to(CRATES).as_posix()] = len(calls)
        self.assertEqual(built, {
            "car-window/src/settings/dropdown.rs": 1,
            "car-window/src/history.rs": 4,
            "car-window/src/history/period.rs": 2,
            "car-window/src/statistics/period.rs": 1,
            "car-installer/src/sheet.rs": 1,
        })
        # main has no Korean documents, and the generated ko branch writes GUIDE.md in Korean.
        english = ("### Values of your own", "**Period** on the Statistics page")
        korean = ("### 직접 정한 값", "통계 페이지의 **기간**")
        guides = [("GUIDE.md",) + (korean if languages.generated_ko_branch() else english)]
        if languages.both_languages():
            guides.append(("GUIDE.ko.md",) + korean)
        for name, heading, words in guides:
            with self.subTest(name):
                guide = (ROOT / "docs" / name).read_text(encoding="utf-8")
                section = guide[guide.index(heading):]
                self.assertIn(words, section[:section.index("\n### ")])

    def test_every_drop_down_with_a_value_of_its_own_is_one_the_schema_says(self):
        self.assertEqual({name for name, entry in DESCRIBED.items() if "custom" in entry}, set(settings.OWN))


def _panel(body, **settings_values):
    return run_page(body, data=snapshot(**settings_values))


SAVE = """
  saveButton().onclick();
  await settle();
"""
SENT = "CALLS.filter(function (c) { return c[0] === 'update_settings'; }).map(function (c) { return c[1]; })"


@unittest.skipUnless(NODE, "needs Node to run the panel's own code")
class PanelTests(unittest.TestCase):
    def pick(self, name, value):
        return ("var s = byId('car-%s'); s.value = %s; s.fire('change');" % (name, json.dumps(value)))

    def test_custom_is_last_and_a_value_of_the_persons_own_is_the_item_before_it(self):
        observed = _panel("OPEN.limits = true; render();" + say("""['stall_after', 'quiet_hours_days', 'context_guard']
          .map(function (name) { var s = byId('car-' + name);
            return {values: s.options.map(function (o) { return o.value; }), texts: s.options.map(function (o) { return o.textContent; }),
                    value: s.value}; })"""), stall_after="m45", quiet_hours_days="mon,fri", context_guard="above_300k")
        for entry, stored, label in zip(observed, ("m45", "mon,fri", "above_300k"), ("45m", "Mon, Fri", "Hold above 300,000")):
            with self.subTest(stored):
                self.assertEqual(entry["texts"][-1], "Custom...")
                self.assertEqual(entry["values"][-2], stored)
                self.assertEqual(entry["texts"][-2], label)
                self.assertEqual(entry["value"], stored)

    def test_custom_opens_its_editor_at_the_value_held_and_save_sends_the_words(self):
        observed = _panel("OPEN.limits = true; render();" + self.pick("stall_after", "\u0001own") + """
          var editor = byId('car-stall_after').parentNode.parentNode.parentNode.children
            .filter(function (n) { return n.className === 'own'; })[0];
          var shown = !editor.hidden, hint = editor.children[0].textContent;
          var number = editor.all(function (n) { return n.tagName === 'input'; })[0];
          var start = number.value, unit = byId('car-stall_after-unit').value;
          number.value = '36'; number.fire('input');
          var u = byId('car-stall_after-unit'); u.value = 'h'; u.fire('change');
          """ + SAVE + say("{shown: shown, hint: hint, start: start, unit: unit, sent: " + SENT + "}"), stall_after="m30")
        self.assertTrue(observed["shown"])
        self.assertEqual(observed["hint"], "From 5m to 7d.")
        self.assertEqual((observed["start"], observed["unit"]), ("30", "m"))
        self.assertEqual(observed["sent"][-1]["stall_after"], "h36")

    def test_the_page_judges_nothing_and_sends_what_was_typed(self):
        observed = _panel("OPEN.limits = true; render();" + self.pick("stall_after", "\u0001own") + """
          var number = byId('car-stall_after').parentNode.parentNode.parentNode.all(function (n) { return n.tagName === 'input'; })[0];
          number.value = '1'; number.fire('input');
          """ + SAVE + say(SENT))
        self.assertEqual(observed[-1]["stall_after"], "m1", "update_settings refuses it; the page does not")

    def test_days_and_a_time_of_day_are_composed_as_the_settings_spell_them(self):
        observed = _panel("OPEN.limits = true; render();" + self.pick("quiet_hours_days", "\u0001own")
                          + self.pick("quiet_hours_start", "\u0001own") + """
          var days = byId('car-quiet_hours_days').parentNode.parentNode.parentNode.all(function (n) { return n.className === 'check'; });
          var start = days.map(function (d) { return d.checked; });
          days.forEach(function (d, i) { d.checked = i === 1 || i === 5; d.fire('change'); });
          var clock = byId('car-quiet_hours_start').parentNode.parentNode.parentNode.all(function (n) { return n.tagName === 'input'; });
          clock[0].value = '7'; clock[0].fire('input'); clock[1].value = '5'; clock[1].fire('input');
          """ + SAVE + say("{start: start, sent: " + SENT + "}"), quiet_hours_days="weekends")
        self.assertEqual(observed["start"], [False] * 5 + [True, True], "the days a choice names")
        self.assertEqual(observed["sent"][-1]["quiet_hours_days"], "tue,sat")
        self.assertEqual(observed["sent"][-1]["quiet_hours_start"], "07:05")

    def test_a_count_and_a_choice_picked_again_after_custom(self):
        observed = _panel("OPEN.limits = true; render();" + self.pick("context_guard", "\u0001own") + """
          var number = byId('car-context_guard').parentNode.parentNode.parentNode.all(function (n) { return n.tagName === 'input'; })[0];
          number.value = '300000'; number.fire('input');
          """ + SAVE + self.pick("chain_time_ceiling", "\u0001own") + self.pick("chain_time_ceiling", "h3") + SAVE
                          + say(SENT))
        self.assertEqual(observed[0]["context_guard"], "above_300000")
        self.assertEqual(observed[-1]["chain_time_ceiling"], "h3")

    def test_the_retry_preview_reads_waits_of_the_persons_own(self):
        values = {"retry_timing": "custom", **{field: step for field, step in zip(ladder.STEP_FIELDS, STEPS)}}
        observed = _panel("OPEN.limits = true; render();" + say(
            "ROOT_NODE.all(function (n) { return n.tagName === 'p' && n.textContent.indexOf('Waits before') === 0; })"
            ".map(function (n) { return n.textContent; })"), **values)
        self.assertEqual(len(observed), 1)
        self.assertIn("1m 30s · 45m · 1h · 5h · 5h", observed[0])

    def test_a_count_is_grouped_as_the_choices_beside_it_are(self):
        # 300,000 reads as 300 with decimals in German; the choices beside it say 100.000, and so does the Dashboard.
        def spaced(text):
            return re.sub("[\u00a0\u202f]", " ", text)
        for locale in sorted(mcpui.panel_catalogs()):
            catalog = l10n.catalog(locale)
            apart = re.search(r"100(\D+)000", catalog["choice.above_100k"]).group(1)
            observed = _panel("OPEN.limits = true; render();" + say("""(function () {
              var s = byId('car-context_guard');
              var editor = s.parentNode.parentNode.parentNode.children.filter(function (n) { return n.className === 'own'; })[0];
              return {item: s.options[s.options.length - 2].textContent, hint: editor.children[0].textContent}; })()"""),
                              interface_language=str(locale), context_guard="above_300k")
            with self.subTest(str(locale)):
                self.assertEqual(spaced(observed["item"]),
                                 spaced(catalog["own.hold_above"].replace("{n}", "300" + apart + "000")))
                self.assertEqual(spaced(observed["hint"]), spaced(catalog["own.range"].replace(
                    "{low}", "10" + apart + "000").replace("{high}", "10" + apart + "000" + apart + "000")))

    def test_the_retry_preview_promises_no_wait_past_its_bounds(self):
        # Typed and not yet saved: update_settings refuses s1, m1 and h99 at Save, and the watcher keeps the waits
        # it has. The line under the switch says nothing until every wait is one it would keep.
        def typed(name, unit, number):
            return (self.pick(name, "\u0001own") + """
              var editor = byId('car-%s').parentNode.parentNode.parentNode;
              var number = editor.all(function (n) { return n.tagName === 'input'; })[0];
              number.value = %s; number.fire('input');
              var u = byId('car-%s-unit'); u.value = %s; u.fire('change');
              """ % (name, json.dumps(number), name, json.dumps(unit)))
        line = say("ROOT_NODE.all(function (n) { return n.tagName === 'p' && !n.hidden"
                   " && n.textContent.indexOf('Waits before') === 0; }).map(function (n) { return n.textContent; })")
        observed = _panel("OPEN.limits = true; render();" + typed("retry_wait_1", "s", "1") + typed("retry_wait_2", "m", "1")
                          + typed("retry_wait_3", "h", "99") + "var past = " + line.replace("process.stdout.write(", "(")
                          + typed("retry_wait_1", "s", "5") + typed("retry_wait_2", "m", "45")
                          + typed("retry_wait_3", "h", "6") + "var kept = " + line.replace("process.stdout.write(", "(")
                          + say("{past: JSON.parse(past), kept: JSON.parse(kept)}"), retry_timing="custom")
        self.assertEqual(observed["past"], [])
        self.assertEqual(len(observed["kept"]), 1)
        self.assertIn("5s · 45m · 6h · 15m · 15m", observed["kept"][0])
        for name, step in (("retry_wait_1", "s1"), ("retry_wait_2", "m1"), ("retry_wait_3", "h99")):
            with self.subTest(step):
                self.assertIsNone(ownvalues.canonical(settings.OWN[name], step), "the rule refuses it too")


if __name__ == "__main__":
    unittest.main()
