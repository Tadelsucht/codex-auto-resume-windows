"""Owned dialogs have neither an application icon nor a separate taskbar button."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
CRATES = ROOT / "src/rust/crates"
WINDOW = CRATES / "car-window/src"


class DialogIconTests(unittest.TestCase):
    def test_dialog_builders_leave_the_caption_and_icons_to_the_shared_dialog(self):
        builders = 0
        for folder in (WINDOW, ROOT / "src/advanced/rust/crates/car-adv-window/src"):
            for path in folder.rglob("*.rs"):
                if any(part in path.stem for part in ("test", "gaps", "audit", "hunt")):
                    continue
                source = path.read_text(encoding="utf-8")
                if "Dialog::build(" in source:
                    builders += source.count("Dialog::build(")
                    self.assertNotRegex(source, r"WM_SETICON|Icon::installed|\.originals\(", str(path))
        self.assertGreaterEqual(builders, 14)

    def test_top_level_and_nested_dialogs_have_an_owner_and_no_icon(self):
        own = (WINDOW / "app/dialogs/own.rs").read_text(encoding="utf-8")
        self.assertIn("Session::ask(owner,", own)
        self.assertIn(".nested(&mail, d, work, theme)", own)
        dialog = (CRATES / "car-ui/src/dialog.rs").read_text(encoding="utf-8")
        self.assertRegex(dialog, r"kind: WindowKind::Dialog \{\s*owner,")
        self.assertIn("title: self.tree.get::<Root>", dialog)
        window = (CRATES / "car-platform/src/ui/window.rs").read_text(encoding="utf-8")
        self.assertRegex(window, r"match kind \{\s*Kind::Main \| Kind::Installer \{ owner: None \} => Class::Main,"
                                 r"\s*_ => Class::Beside,")
        self.assertIn("owner: kind.owner()", window)
        self.assertIn("d.tree.paint(", own)
        for source in (own, dialog):
            self.assertNotRegex(source, r"(?i)icon|WM_SETICON|taskbar::")

    def test_the_dashboard_and_standalone_installer_keep_the_product_icon(self):
        dashboard = (WINDOW / "app.rs").read_text(encoding="utf-8")
        self.assertIn("kind: Kind::Main", dashboard)
        self.assertIn("taskbar.originals(icons)", dashboard)
        setup = (CRATES / "car-installer/src/live.rs").read_text(encoding="utf-8")
        self.assertIn("(icons.as_ref(), owner)", setup)
        for program in (dashboard, setup):
            self.assertIn('taskbar::Icon::installed(&root.join("codex-auto-resume.ico"))', program)


if __name__ == "__main__":
    unittest.main()
