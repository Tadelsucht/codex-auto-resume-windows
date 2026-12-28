"""Native material inputs, panel parity and scroll routing."""
from pathlib import Path
import unittest

from codex_auto_resume import brand
from rustdiff.gen_brand import literal

ROOT = Path(__file__).resolve().parents[1]


def table(value):
    if isinstance(value, dict):
        return {"dict": [(key, table(item)) for key, item in value.items()]}
    if isinstance(value, (tuple, list)):
        return {"list": [table(item) for item in value]}
    return value


class MaterialTests(unittest.TestCase):
    def test_native_light_and_shadow_recipes_are_the_panels(self):
        source = (ROOT / "src/rust/crates/car-brand/src/tables_gen.rs").read_text(encoding="utf-8")
        lines = set(source.splitlines())
        for name in ("LIGHT", "DARK", "SHADOWS", "GLOW", "STATUS_DOT", "LAYOUT", "SPACING", "MOTION"):
            with self.subTest(name=name):
                expected = literal(table(getattr(brand, name)))
                self.assertTrue(f"pub static {name}: D = {expected};" in lines, name)


class SourceTests(unittest.TestCase):
    def test_the_scroll_target_is_bounded_and_the_thumb_follows_the_pointer(self):
        source = (ROOT / "src/rust/crates/car-ui/src/scroll.rs").read_text(encoding="utf-8")
        self.assertIn('.go(clock, self.extents.clamp(offset) as f32, TRANSITION);', source)
        self.assertIn('self.jump(self.extents.offset_at(room, length, at - grip - inset));', source)

    def test_the_thumb_tints_its_edge_by_state(self):
        source = (ROOT / "src/rust/crates/car-ui/src/scroll.rs").read_text(encoding="utf-8")
        self.assertIn('Hold::Over | Hold::Groove { .. } => towards(0.35)', source)
        self.assertIn('Hold::Pill { .. } => towards(0.6)', source)
        self.assertIn('let towards = |amount| mix(line, theme.colour(Token::Muted), amount);', source)
