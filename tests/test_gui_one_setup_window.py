"""Only a visible setup program in the announced folder can take over until it leaves or the run ends."""

import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "src" / "rust" / "crates"


class NativeTests(unittest.TestCase):
    def test_the_bootstrap_and_the_visible_peer_agree(self):
        source = (ROOT / "car-installer/src/live.rs").read_text(encoding="utf-8")
        self.assertIn("peer::shown_from(folder, dashboard::PROGRAM)", source)
        self.assertIn("Duration::from_millis(250)", source)
        self.assertIn("self.consider(now, next.is_some(), running)", source)
        self.assertIn("n.handle.show(Show::Hidden)", source)
        self.assertIn("Some(false) => n.handle.show(Show::Beside)", source)
        peer = (ROOT / "car-platform/src/ui/peer.rs").read_text(encoding="utf-8")
        for guard in ("!on_screen(window)", "image.starts_with(&search.inside)",
                      "image.ends_with(&search.name)", "process == std::process::id()", "!owned"):
            self.assertIn(guard, peer)
        script = (ROOT.parents[2] / "scripts/bootstrap.ps1").read_text(encoding="utf-8")
        self.assertIn("Write-Host ('setup: start ' + $Program + ' ' + ($Handed -join ' '))", script)
