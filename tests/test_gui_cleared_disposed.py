"""The Dashboard has one widget tree. A refresh must not accumulate obsolete rows."""
from pathlib import Path
import unittest


CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


class RowLifetimeTests(unittest.TestCase):
    def test_recent_updates_the_same_four_rows_and_hides_every_unused_one(self):
        cards = (CRATES / "car-window/src/overview/cards.rs").read_text(encoding="utf-8")
        self.assertIn("recent: [[Id; 3]; 4]", cards)
        write = cards.split("pub fn write(", 1)[1].split("\n    }", 1)[0]
        self.assertRegex(write, r"for \(i, \[r, a, b\]\) in self\.recent\.into_iter\(\)\.enumerate\(\) \{\s*"
                                r"let data = m\.recent\.get\(i\);\s*v\.tree\.show\(r, data\.is_some\(\)\);")
        self.assertIn("value(v, a, name);", write)
        self.assertIn("value(v, b, outcome);", write)
        self.assertIn(".show(v.tree.holder(self.empty).unwrap(), m.recent.is_empty());", write)
        self.assertNotRegex(write, r"\b(?:add|push|insert_row|append)\(")

    def test_homes_releases_the_card_and_sweeps_references_before_rebuilding(self):
        settings = (CRATES / "car-window/src/settings/mod.rs").read_text(encoding="utf-8")
        redraw = settings.split("fn redraw(", 1)[1].split("\n    }", 1)[0]
        self.assertIn('"advanced" => "homes.title"', redraw)
        steps = ["v.tree.remove(card)", "Rows::sweep(v)", "self.input.sweep(v.tree)", "self.homes.build(v, stack)"]
        positions = [redraw.index(step) for step in steps]
        self.assertEqual(positions, sorted(positions))

    def test_removal_detaches_the_subtree_and_makes_every_slot_reusable(self):
        tree = (CRATES / "car-ui/src/tree.rs").read_text(encoding="utf-8")
        remove = tree.split("pub fn remove(", 1)[1].split("\n    }", 1)[0]
        self.assertIn("parent.children.retain(|child| *child != id)", remove)
        self.assertRegex(remove, r"let mut going = vec!\[id\];\s*while let Some\(next\) = going\.pop\(\)")
        self.assertRegex(remove, r"if let Some\(node\) = slot\.node\.take\(\) \{\s*going\.extend\(node\.children\)")
        self.assertIn("self.slots.iter().position(|slot| slot.node.is_none())", tree)


if __name__ == "__main__":
    unittest.main()
