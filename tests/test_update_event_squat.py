"""The Dashboard reaches the checked listener tested in car-platform/tests/squatted.rs."""
from pathlib import Path
import unittest


class WatchForUpdateTests(unittest.TestCase):
    def test_an_event_that_existed_before_is_checked_before_it_is_listened_to(self):
        crates = Path(__file__).resolve().parents[1] / "src/rust/crates"
        window = (crates / "car-window/src/app/update.rs").read_text(encoding="utf-8")
        self.assertIn("UpdateNotice::listen(&name(p.to_str()?))", window)
        self.assertIn("self.event.as_ref().is_some_and(UpdateNotice::raised)", window)
        sync = (crates / "car-platform/src/sync.rs").read_text(encoding="utf-8")
        listen = sync.split("impl UpdateNotice {", 1)[1].split("pub fn raised", 1)[0]
        self.assertIn("let (made, existed) = win::create_event(true, false,", listen)
        self.assertTrue(listen.rstrip().endswith("refuse_if_squatted(handle, existed).ok().map(Self)\n    }"))


if __name__ == "__main__":
    unittest.main()
