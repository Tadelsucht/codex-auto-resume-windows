"""The settings fields share the native edit menu, including after a rebuild.

car-ui/tests/ledger/w1a.rs exercises states, actions, clipboard, keyboard
placement and mnemonics. Here we check how a real page reaches that menu.
"""
from pathlib import Path
import unittest


CRATES = Path(__file__).resolve().parents[1] / "src/rust/crates"
PLATFORM = CRATES / "car-platform/src/ui"
WINDOW = CRATES / "car-window/src"
UI = CRATES / "car-ui/src"


class SourceTests(unittest.TestCase):
    def test_both_field_types_use_the_menu_of_the_current_tree(self):
        settings = (WINDOW / "settings/input.rs").read_text(encoding="utf-8")
        self.assertRegex(settings, r"if v.tree.get::<Editor>\(id\).is_some\(\) \|\| "
                                   r"v.tree.get::<Number>\(id\).is_some\(\) \{\s*"
                                   r"let taken = match v.edit_menu\(id, e\)")
        self.assertIn("EditReply::Menu => return true", settings)
        menu = (WINDOW / "page/edit_menu.rs").read_text(encoding="utf-8")
        self.assertIn("FieldMenu::from_tree(self.tree, id, *mouse, self.room, self.nodes.owner)", menu)
        self.assertIn("field::apply(self.tree, id, action, self.nodes.owner)", menu)
        field = (UI / "menu/field.rs").read_text(encoding="utf-8")
        self.assertIn("tree.change::<Editor>(id, f)", field)
        self.assertIn("tree.change::<Number>(id, |n| f(n.editor()))", field)
        self.assertIn("e.run(action, &mut System(owner)).then_some(Change::Look)", field)

    def test_the_window_consumes_the_message_and_replays_the_choice_on_the_same_field(self):
        events = (PLATFORM / "window/input.rs").read_text(encoding="utf-8")
        handling = events.split("WM_CONTEXTMENU =>", 1)[1].split("WM_CAPTURECHANGED", 1)[0]
        self.assertIn("Event::Menu(None)", handling)
        self.assertIn("Event::Menu(Some(self.point(to_client(window, l))))", handling)
        self.assertRegex(events, r"self\.tell\(event\);\s*\}\s*DONE")
        scene = (WINDOW / "app/scene.rs").read_text(encoding="utf-8")
        self.assertIn("menu.track(window, self.skin.theme(), self.locale, menu_clock)", scene)
        self.assertRegex(scene, r"menu_choice = Some\(\(id, choice\)\);\s*self.route\(&mut s, data, event, target\);")

    def test_paste_availability_never_reads_the_clipboard(self):
        field = (UI / "menu/field.rs").read_text(encoding="utf-8")
        request = field.split("pub fn from_tree(", 1)[1].split("fn build(", 1)[0]
        self.assertIn("System(owner).available()", request)
        self.assertNotIn(".get()", request)
        clipboard = (PLATFORM / "clipboard.rs").read_text(encoding="utf-8")
        self.assertIn("const UNICODE: u32 = 13;", clipboard)
        available = clipboard.split("fn available(&self) -> bool {", 1)[1].split("\n    }", 1)[0]
        self.assertIn("IsClipboardFormatAvailable(UNICODE)", available)
        self.assertNotRegex(available, r"OpenClipboard|GetClipboardData|\.get\(")

    def test_windows_words_are_lazy_and_selected_by_command(self):
        words = (PLATFORM / "edit_words.rs").read_text(encoding="utf-8")
        self.assertIn("EnumResourceNamesExW", words)
        self.assertIn("match GetMenuItemID(menu, i)", words)
        for i, code in enumerate(("0xc7 | 0x304", "0x300", "0x301", "0x302", "0x303", "0xb1")):
            self.assertIn(f"{code} => {i},", words)
        self.assertIn('["&Undo","Cu&t","&Copy","&Paste","&Delete","Select &All"]', words.replace(", ", ","))
        self.assertIn("thread_local!", words)
        menu = (UI / "edit/menu.rs").read_text(encoding="utf-8")
        self.assertIn("edit_words::words()", menu.split("pub fn menu(", 1)[1])
        self.assertNotIn("edit_words::words()", (WINDOW / "settings/input.rs").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
