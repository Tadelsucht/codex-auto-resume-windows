"""Wiring of waits in the native Dashboard. Timing, motion, pixels and sizing are tested in
car-ui/src/{skeleton,list/held_tests}.rs and car-window/src/page/fact.rs with a controlled clock.
"""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


def source(module):
    return (CRATES / "car-window/src" / (module + ".rs")).read_text(encoding="utf-8")


class SourceTests(unittest.TestCase):
    def test_the_snapshot_releases_every_group_in_the_same_update(self):
        self.assertIn("self.snapshot_wait = false", source("data"))
        self.assertIn("rows::waiting(v, &self.snapshot, v.data.snapshot_wait)", source("diagnostics/health"))
        cards = source("overview/cards")
        self.assertLess(cards.index("if v.data.snapshot_wait"), cards.index("wait.end(v.clock)"))
        self.assertIn("v.tree.change_all(Change::Size)", cards[cards.index("wait.end(v.clock)"):])
        table = source("actions/table")
        self.assertIn("if v.data.snapshot_wait", table)
        self.assertIn("l.wait.waiting() && !v.data.snapshot_wait", table)
        self.assertLess(table.index("l.wait.end(v.clock)"), table.index("if !same {", table.index("let ended =")))

    def test_supplement_errors_also_end_the_wait(self):
        data = source("data")
        for name in ("compat", "stats"):
            self.assertIn(f"self.{name}_wait = false", data)
        self.assertIn("rows::waiting(v, &p.wait, data.stats_wait)", source("statistics"))

    def test_waits_are_paint_only_and_have_no_new_spoken_name(self):
        self.assertIn("self.label.name()", source("page/fact"))
        self.assertIn('"status.loading"', source("statistics"))
        self.assertIn('"status.loading"', source("hero"))
        bars = (CRATES / "car-ui/src/skeleton.rs").read_text(encoding="utf-8")
        for forbidden in ("l10n::", "PrintWindow", "BitBlt", "CopyFromScreen", "DrawToBitmap"):
            self.assertNotIn(forbidden, bars)


class NetworkWaitTests(unittest.TestCase):
    def test_update_speaks_before_starting_work(self):
        maintenance = source("maintenance")
        self.assertLess(maintenance.index('self.fact(w.s("diag.update_asking"))'), maintenance.index("worker::launch"))
        self.assertIn("rows::waiting(v, &self.update, checking)", source("diagnostics/health"))

    def test_listing_begins_only_when_asked_and_ends_in_fill(self):
        picker = source("versions")
        self.assertIn('s("pick.asking")', picker)
        self.assertLess(picker.index("p.wait(t, true)"), picker.index("self.runner.listing()"))
        self.assertIn("self.wait(t, false)", picker[picker.index("fn fill("):picker.index("parse::listing(")])
        self.assertIn("l.wait.end(c)", picker)

    def test_the_refresh_covers_all_eight_facts_and_retains_the_spoken_note(self):
        card = source("compat/card")
        self.assertIn("FACTS.map(|k| Row::add(v, card, k, &wait, 120.))", card)
        self.assertIn("rows::waiting(v, &self.wait, waiting)", card)
        refresh = source("compat")
        self.assertIn("self.refreshing || waiting", refresh)
        self.assertLess(refresh.index('w.s("diag.compat_refreshing")'), refresh.index('"compat-refresh"'))
