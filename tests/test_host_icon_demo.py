"""A signal is consumed once by the watcher while tray surfaces are running."""
from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class DemoTrayOnHostTests(unittest.TestCase):
    def test_the_icon_draws_it_only_when_its_event_was_signalled(self):
        watcher = CRATES / "car-watcher" / "src"
        app = (watcher / "app.rs").read_text(encoding="utf-8")
        start = app.split("self.tray = self.events.start_surfaces(", 1)[1].split("fn update_tray(", 1)[0]
        self.assertEqual(app.count("DemoLook::start("), 1)
        self.assertRegex(start, r"if self.tray \{\s*let log = self.log.clone\(\);\s*"
                                r"self.demo = Some\(crate::demo::DemoLook::start\(")
        demo = (watcher / "demo.rs").read_text(encoding="utf-8")
        look = demo.split("fn look(", 1)[1].split("\n}", 1)[0]
        self.assertIn("DemoEvent::new(name)", look)
        self.assertIn("if let Err(error) = event.enter()", look)
        self.assertEqual(look.count("demo(events,"), 1)
        self.assertRegex(look, r"if event.taken\(\) \{\s*demo\(events, settings, log, probe\);\s*\}")
        sync = (CRATES / "car-platform" / "src" / "sync.rs").read_text(encoding="utf-8")
        event = sync.split("impl DemoEvent {", 1)[1].split("\n}", 1)[0]
        self.assertIn("create_event(&self.name, false,", event, "one signal must reset after the first read")
        self.assertIn("win::wait(handle.raw(), 0) == WAIT_OBJECT_0", event)
        wire = (CRATES / "car-tray" / "src" / "wire.rs").read_text(encoding="utf-8")
        self.assertRegex(wire, r'if kind == "demo" \{\s*ui.demo\(notice\)')


if __name__ == "__main__":
    unittest.main()
