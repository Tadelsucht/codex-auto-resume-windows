"""Guard detached builds once, dispose replaced settings controls and keep idle turns free of deferred editor work."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_build_and_fill_are_one_guarded_mount_without_an_idle_queue(self):
        source = (ROOT / "car-window/src/page.rs").read_text(encoding="utf-8")
        mount = source.split("pub fn mount(", 1)[1].split("pub fn remember(", 1)[0]
        self.assertRegex(mount, r"guard\(\|\| \{\s*page.build\(v\);\s*page.update\(v\);\s*\}\);")
        self.assertEqual(mount.count("self.warm(v);"), 1)
        scene = (ROOT / "car-window/src/app/scene.rs").read_text(encoding="utf-8")
        swap = scene.split("fn rebuild(", 1)[1].split("fn route_with_menu", 1)[0]
        self.assertLess(swap.index("let mut next = self.build("), swap.index("s.shell = next;"))
        loop = (ROOT / "car-window/src/app.rs").read_text(encoding="utf-8")
        self.assertNotIn(".warm(", loop)
        self.assertNotIn(".build_editors(", loop)
