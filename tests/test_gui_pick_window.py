"""The version picker shares setup's progress protocol and keeps its own title and refusal words."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from codex_auto_resume import l10n  # noqa: E402

CRATES = ROOT / "src/rust/crates"


class PickTests(unittest.TestCase):
    def test_the_window_names_it_an_install_of_another_version(self):
        english = l10n.catalog("en")
        self.assertEqual(english["installer.progress.another"], "Installing another version")
        self.assertEqual(english["installer.done.installed_version"], "Installed v{version}")
        for locale in l10n.LOCALES:
            catalog = l10n.catalog(locale)
            with self.subTest(locale=locale):
                self.assertTrue(catalog.get("installer.progress.another", "").strip())
                self.assertIn("{version}", catalog.get("installer.done.installed_version", ""))
                self.assertNotEqual(catalog["installer.progress.another"], catalog["installer.progress.updating"])
                self.assertNotEqual(catalog["installer.done.installed_version"], catalog["installer.done.updated_to"])

    def test_the_bar_reads_the_picks_own_ask_line(self):
        script = (ROOT / "scripts/bootstrap.ps1").read_text(encoding="utf-8")
        self.assertIn("Step 'Asking api.github.com for this repository''s whole list of releases again", script)
        bar = (CRATES / "car-installer/src/progress.rs").read_text(encoding="utf-8")
        self.assertIn('Asking api.github.com for this repository\'s whole list of releases", 0.05, "ask"',
                      " ".join(bar.split()))

    def test_the_pick_routes_progress_without_asking_for_notes(self):
        runner = (CRATES / "car-window/src/versions/runner.rs").read_text(encoding="utf-8")
        self.assertIn("bootstrap::run(&root, &request, Some((window, &|_| None)))", runner)
        launch = (CRATES / "car-window/src/bootstrap.rs").read_text(encoding="utf-8")
        self.assertIn("let ours = [HOME, OWNER, PAGE, progress::VARIABLE, start::VARIABLE]", launch)
        token = launch.split("if let Some(token) = token {", 1)[1].split("}", 1)[0]
        self.assertIn('env.push((progress::VARIABLE.into(), "1".into()))', token)
        self.assertEqual(launch.count("progress::VARIABLE.into()"), 1)

    def test_the_picker_keeps_the_outcomes_for_installation_conversion_and_refusal(self):
        words = (CRATES / "car-window/src/versions/words.rs").read_text(encoding="utf-8")
        card = (CRATES / "car-window/src/maintenance/answer.rs").read_text(encoding="utf-8")
        self.assertIn('w.field("diag.update_installed", "version", &self.latest)', card)
        for key in ("diag.update_done", "pick.watcher_restarted", "pick.watcher_same",
                    "diag.update_watcher_unknown", "pick.done_converted", "pick.reopen", "diag.repair_busy",
                    "pick.refused.watcher_running", "pick.refused.state", "diag.update_incomplete",
                    "pick.refused.changed", "diag.update_running", "pick.failed", "pick.failed_converted"):
            self.assertIn('"' + key + '"', words)
        self.assertIn("Outcome::Unavailable => unavailable(w, printed, false)", words)
        version = (CRATES / "car-window/src/versions.rs").read_text(encoding="utf-8")
        report = version.split("fn report(", 1)[1].split("fn installed(", 1)[0]
        self.assertLess(report.index("ended.dashboard && self.runner.open_dashboard("), report.index("CLOSE.set(true)"))
        self.assertLess(report.index("CLOSE.set(true)"), report.index("self.after = Some("))
