"""Each first visit uses a single prepared tree without constructing native child windows on the press."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_only_one_tree_is_prepared_before_the_swap(self):
        source = (ROOT / "car-window/src/app/scene.rs").read_text(encoding="utf-8")
        switch = source.split("fn rebuild(", 1)[1].split("fn route_with_menu", 1)[0]
        self.assertEqual(switch.count("self.build("), 1)
        self.assertLess(switch.index("places.give("), switch.index("s.shell = next;"))
        self.assertNotIn("CreateWindow", switch)
        self.assertNotIn("bridge", switch)
