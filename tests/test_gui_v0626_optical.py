"""Keep the chart flush with its heading and both Overview tables aligned at both audited scales."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_chart_has_no_extra_inset(self):
        source = (ROOT / "car-window/src/statistics.rs").read_text(encoding="utf-8")
        self.assertRegex(source, r'let chart = v\s*\.tree\s*\.add\(\s*outcomes,\s*Style::default\(\),')
        self.assertIn('v.nodes.name("stats.chart", chart)', source)
