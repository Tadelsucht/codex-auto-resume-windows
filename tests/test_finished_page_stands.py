"""The native update handshake connects the installer lock, finish page and deferred answer.

The lock, including abandonment, runs in car-platform sync tests. car-window app/update
and app/setup exercise the requests, user dismissal and the later installer.
"""
from __future__ import annotations

from pathlib import Path
import unittest

CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"


class SourceTests(unittest.TestCase):
    def test_only_a_live_installer_can_trigger_the_answer(self):
        sync = (CRATES / "car-platform/src/sync.rs").read_text(encoding="utf-8")
        self.assertIn("Self::running_at(&KeptMutex::new(names::INSTALL_LOCK))", sync)
        self.assertRegex(sync, r"match win::wait\(handle, 0\) \{\s*WAIT_TIMEOUT => true,")
        self.assertRegex(sync, r"WAIT_ABANDONED \| WAIT_OBJECT_0 => \{\s*gate.give\(\);\s*false")
        watch = (CRATES / "car-window/src/app/update.rs").read_text(encoding="utf-8")
        self.assertIn("UpdateNotice::install_running,", watch)
        self.assertRegex(watch, r"if first && own == Installation::Finished && other_install\(\) \{"
                                r"\s*self.after_own = true;\s*return DismissFinish;")
        self.assertRegex(watch, r"Decision::DismissFinish => \{\s*book.dismiss_finish\(\);\s*false")

    def test_no_second_dashboard_is_started_after_a_handover(self):
        versions = (CRATES / "car-window/src/versions.rs").read_text(encoding="utf-8")
        self.assertIn("if ended.dashboard && self.runner.open_dashboard(", versions)
        live = (CRATES / "car-installer/src/live.rs").read_text(encoding="utf-8")
        self.assertIn("dashboard: s.window.open_dashboard()", live)


if __name__ == "__main__":
    unittest.main()
