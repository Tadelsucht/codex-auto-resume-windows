"""Require both window reply paths to use the same 64-level document reader, retaining ordinary JSON limits elsewhere."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src/rust/crates"


class NativeTests(unittest.TestCase):
    def test_stream_and_one_shot_share_the_bounded_reader(self):
        source = (ROOT / "car-window/src/bridge.rs").read_text(encoding="utf-8")
        self.assertIn("json::from_slice_bounded(bytes, 64).ok()", source)
        self.assertRegex(source, r"document\(line.as_bytes\(\)\)\s*\.and_then\(Envelope::from_value\)")
        once = (ROOT / "car-window/src/bridge/process.rs").read_text(encoding="utf-8")
        self.assertRegex(once, r"return document\(&out\?\)\s*\.and_then\(Reply::read\)")
