"""Native setup uses the working area and DPI of the monitor under the pointer."""
import unittest

from setup_native import source


class SourceTests(unittest.TestCase):
    def test_the_program_asks_the_monitor_it_opens_on(self):
        live = source("live")
        self.assertIn("let bounds = owner.map(Handle::place).unwrap_or_else(desktop::pointer);", live)
        self.assertIn("screens.of(bounds)", live)
        self.assertIn("dress.on(monitor)", live)
        self.assertIn("monitor.work", live)
        look = source("look")
        self.assertIn("let work = (m.dpi.dips(m.work.w), m.dpi.dips(m.work.h));", look)
        self.assertIn("m.dpi.scale() * text.fitting(work, (600., 600.)).factor()", look)
