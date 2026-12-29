"""What repeats in the app, read from the code, and which action of the fast check repeats it (v0.6.28).

The fast check (tests/repeatcheck) can only find growth in what it repeats, and a list a person keeps forgets. So the code
says what repeats, including the native timers, every entry of the icon's menu and every Dashboard page,
every command of the bridge (both editions'), every state of a recovery, every kind of failure, every action the host posts to the core, and every thread
the shipped Rust crates start. tests/data/repeat_coverage.json
gives each one an answer:

* one or more actions of the Rust checks (rust_actions)
* `not yet: <why>` - it repeats, no action here repeats it, and why (after the actions, where they repeat a part);
* `excluded: <why>` - nothing that repeats in the app.

Red when the code has one the file lacks, when the file has one the code no longer has, when an answer names no action and
is neither of the other two, and when a reason is empty. The gap is printed, so it is always in sight:

    python tests/repeatcheck/repeatcheck.py --coverage    the totals, what is wrong with the file, and what is not covered yet

This module only reads files. An item is named by its kind, its file, the type it is in and its text, never by a line number.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
LIST = ROOT / "tests" / "data" / "repeat_coverage.json"
for _folder in (ROOT / "tests", ROOT / "tests" / "repeatcheck"):
    if str(_folder) not in sys.path:
        sys.path.insert(0, str(_folder))

KINDS = ("timer", "menu", "page", "bridge", "state", "failure", "post", "rust-thread")
TIMER = re.compile(r"\bSetTimer\s*\(\s*Some\([^,]*\)\s*,\s*([\w:]+)|\btray\.timer\(\s*(\w+),\s*(?!None)\w+")
RUST = re.compile(r"\bthread::spawn\s*\(|\bthread::Builder::new\s*\(|\bthread::scope\s*\(|\bscope\.spawn\s*\("
                  r"|\b(?:try_)?spawn_deep\s*\(|\brun_deep\s*\(")
NOT_YET = re.compile(r"not yet: (?!stage)\S[^,]{9,}$")
EXCLUDED = re.compile(r"excluded: \S.{9,}")


class ScanError(RuntimeError):
    pass


def bare(text: str, rust: bool = False) -> str:
    """The text with its comments and the insides of its strings made blank, every other character where it was."""
    if rust:
        token = (r'//[^\n]*|/\*.*?\*/|b?r(#*)".*?"\1|b?"(?:\\.|[^"\\])*"|\'(?:\\[^\n]{1,8}?|[^\\\'\n])\'')
    else:
        token = r'//[^\n]*|/\*.*?\*/|@"(?:""|[^"])*"|"(?:\\.|[^"\\\n])*"|\'(?:\\[^\n]{1,6}?|[^\\\'\n])\''
    return re.sub(token, lambda found: re.sub(r"[^\n]", " ", found.group()), text, flags=re.S)


def block_end(text: str, start: int) -> int:
    """Just past the brace-delimited block that opens at or after `start`."""
    depth = 0
    for brace in re.compile(r"[{}]").finditer(text, start):
        depth += 1 if brace.group() == "{" else -1
        if depth == 0:
            return brace.end()
    raise ScanError("no block that closes opens after %d" % start)


class Items:
    """The items found, each name once: the second of one text in one type is " #2"."""

    def __init__(self):
        self.names = []

    def add(self, kind: str, rest: str) -> None:
        name, count = "%s: %s" % (kind, rest), 1
        while name in self.names:
            count += 1
            name = "%s: %s #%d" % (kind, rest, count)
        self.names.append(name)


def menu(items: Items) -> None:
    tray = ROOT / "src/rust/crates/car-tray/src"
    source = (tray / "menu.rs").read_text(encoding="utf-8")
    surface = (tray / "surfaces.rs").read_text(encoding="utf-8")
    check_menu(source, surface, items)


def check_menu(source: str, surface: str, items: Items) -> None:
    code = bare(source, rust=True)
    start = code.index("pub fn items(")
    end = block_end(code, start)
    offered = re.findall(r"\bitem\(\s*(\d+),", code[start:end])
    commands = ("Status", "Open", "Toggle", "Stop", "Pending", "PowerOff", "Popup")
    if sorted(map(int, offered)) != list(range(len(commands))):
        raise ScanError("unexpected tray menu ids %s" % offered)
    # A command counts only if both its displayed item and its dispatch agree.
    labels = ("status.into()", "menu.open", "menu.resume", "menu.stop", "menu.pending",
              "menu.power_off.", "menu.open_popup")
    positions = list(re.finditer(r"\bitem\(\s*(\d+),", code[start:end]))
    for index, match in enumerate(positions):
        stop = positions[index + 1].start() if index + 1 < len(positions) else end - start
        body = source[start + match.end():start + stop]
        label = labels[int(match[1])]
        if label not in body or (match[1] == "2" and "menu.pause" not in body):
            raise ScanError("wrong label for menu id " + match[1])
    start = code.index("pub fn action(")
    dispatch = code[start:block_end(code, start)]
    actual = re.findall(r"([0-9 |]+)\s*=>\s*Action::(\w+)", dispatch)
    if {int(i): name for ids, name in actual for i in ids.split("|")} != {
            1: "Dashboard", 4: "Dashboard", 2: "Toggle", 3: "Stop", 5: "DisarmPower"}:
        raise ScanError("wrong menu dispatch")
    if not re.search(r'if id == 4\s*\{\s*"pending"', source[start:block_end(code, start)]):
        raise ScanError("missing pending destination")
    if not re.search(r"if id == 6\s*\{\s*self.open\(Open::Show\)", bare(surface, rust=True)):
        raise ScanError("missing local popup")
    for name in commands:
        items.add("menu", "Menu" + name)


def pages(items: Items) -> None:
    standard = ROOT / "src/rust/crates/car-window/src"
    advanced = ROOT / "src/advanced/rust/crates/car-adv-window/src"
    pages = (standard / "pages.rs").read_text(encoding="utf-8").split("pub const STANDARD:", 1)[1].split("];", 1)[0]
    order = (standard / "reopen.rs").read_text(encoding="utf-8").split("pub const PAGES:", 1)[1].split("];", 1)[0]
    names = re.findall(r'name: "(\w+)"', pages)
    if not names or names != re.findall(r'"(\w+)"', order):
        raise ScanError("the pages the window opens differ from those it can reopen")
    added = (advanced / "lib.rs").read_text(encoding="utf-8").split("const PAGES:", 1)[1].split("];", 1)[0]
    if "chat_page::PAGE" not in added:
        raise ScanError("the advanced window's page list changed")
    chat = (advanced / "chat_page.rs").read_text(encoding="utf-8").split("pub const PAGE:", 1)[1].split("};", 1)[0]
    for name in names + re.findall(r'name: "(\w+)"', added + chat):
        items.add("page", name)



def bridge(items: Items) -> None:
    folder = ROOT / "src" / "rust" / "crates" / "car-control" / "src"
    text = (folder / "commands.rs").read_text(encoding="utf-8")
    code = bare(text, rust=True)
    start = code.index("pub fn run(")
    # The arms of the one `match command`: at its own depth, which rustfmt writes eight spaces in.
    found = re.findall(r'(?m)^ {8}((?:Command::\w+(?:\s*\|\s*)?)+)\s*(?:if [^=]+)?=>', text[start:block_end(code, start)])
    # What each is called on the wire: its one declaration.
    declared = (folder / "bridge" / "command.rs").read_text(encoding="utf-8")
    listed = re.search(r'(?ms)^commands! \{\s*(.*?)^\}', declared)
    names = dict(re.findall(r'\b(\w+) => "([a-z-]+)"', listed.group(1) if listed else ""))
    core = [names[each] for arm in found for each in re.findall(r'Command::(\w+)', arm)]
    words = (ROOT / "src/advanced/rust/crates/car-adv-machine/src/vocabulary_gen.rs").read_text(encoding="utf-8")
    added = re.findall(r'\bBridgeCommand::\w+ => "([a-z-]+)"', words)
    if len(core) < 40 or len(added) < 30:
        raise ScanError("%d core and %d advanced bridge commands read: the sources changed shape" % (len(core), len(added)))
    for name in dict.fromkeys(core):
        items.add("bridge", name)
    for name in dict.fromkeys(added):
        items.add("bridge", name + " (advanced)")


def vocabulary(items: Items) -> None:
    """What the engine and the tray are driven by: each state a recovery can be in, each kind of failure, each action posted."""
    words = (ROOT / "src/rust/crates/car-machine/src/vocab_gen.rs").read_text(encoding="utf-8")
    for kind, name in (("state", "RecordState"), ("failure", "FailureCategory")):
        members = re.search(r'EnumDef \{ name: "%s"[^\[]*\[(.*?)\]' % name, words, re.S)
        found = re.findall(r'\("\w+", "([\w-]+)"\)', members.group(1)) if members else []
        if len(found) < 10:
            raise ScanError("%d members of %s read" % (len(found), name))
        for one in found:
            items.add(kind, one)
    abi = (ROOT / "src/rust/crates/car-host/src/abi.rs").read_text(encoding="utf-8")
    found = list(dict.fromkeys(re.findall(r'\bActionKind::\w+ => "(\w+)"', abi)))
    if len(found) < 10:
        raise ScanError("%d posted actions read" % len(found))
    for one in found:
        items.add("post", one)


def without_tests(code: str) -> str:
    """Rust code with every `#[cfg(test)]` item made blank (a `mod x;` is its file's: see test_files)."""
    at = 0
    while True:
        found = re.compile(r"#\[(?:test|cfg\((?:test|all\(test[^\]]*)\))\]").search(code, at)
        if found is None:
            return code
        semicolon, brace = code.find(";", found.end()), code.find("{", found.end())
        end = semicolon + 1 if 0 <= semicolon < brace or brace < 0 else block_end(code, found.end())
        code = code[:found.start()] + re.sub(r"[^\n]", " ", code[found.start():end]) + code[end:]
        at = end


def test_files(source: Path, text: str) -> set:
    """The files `#[cfg(test)]` modules of this source are written in."""
    found = set()
    for attributes, name in re.findall(r"#\[cfg\(test\)\]((?:\s*#\[[^\]]*\])*)\s*(?:pub(?:\([^)]*\))?\s+)?mod (\w+);", text):
        named = re.search(r'#\[path = "([^"]+)"\]', attributes)
        if named:
            found.add((source.parent / named.group(1)).resolve())
            continue
        folder = source.parent if source.name in ("mod.rs", "lib.rs", "main.rs") else source.with_suffix("")
        found.update({(folder / (name + ".rs")).resolve(), (folder / name / "mod.rs").resolve()})
    return found


def rust(items: Items) -> None:
    texts, tests = {}, set()
    for folder in ("src/rust/crates", "src/advanced/rust/crates"):
        for path in sorted((ROOT / folder).glob("*/src/**/*.rs")):
            # car-harness is the tests' own crate: no shipped program has it.
            if path.relative_to(ROOT / folder).parts[0] == "car-harness":
                continue
            texts[path] = path.read_text(encoding="utf-8")
            if "#[cfg(test)]" in texts[path]:
                tests |= test_files(path, texts[path])
    if len(texts) < 100:
        raise ScanError("only %d Rust sources read" % len(texts))
    for path, text in texts.items():
        if path.resolve() in tests or not (RUST.search(text) or TIMER.search(text)) or re.search(r"(?m)^#!\[cfg\(test\)\]", text):
            continue
        code = without_tests(bare(text, rust=True))
        for timer in TIMER.finditer(code):
            items.add("timer", "%s | %s" % (path.relative_to(ROOT).as_posix(), timer[1] or timer[2]))
        for found in RUST.finditer(code):
            if re.search(r"\bfn\s+$", code[:found.start()]):
                continue                                                    # its declaration, not a thread
            where = re.findall(r"\bfn\s+(\w+)", code[:found.start()])
            items.add("rust-thread", "%s | %s | %s" % (path.relative_to(ROOT).as_posix(), where[-1] if where else "",
                                                       found.group().rstrip("( ")))


def scan() -> list[str]:
    """Every item the code has, in a stable order."""
    items = Items()
    for read in (menu, pages, bridge, vocabulary, rust):
        read(items)
    return items.names


def listed() -> dict:
    return json.loads(LIST.read_text(encoding="utf-8"))["items"]


# The checks of the windows in Rust: what their actions are called here, how many each has at least, and where they are declared.
SURFACES = (("tray-", 10, "src/rust/crates/car-tray/tests/repeat/actions.rs"),
            ("dash-", 12, "src/rust/crates/car-window/tests/repeat/actions.rs"),
            ("adv-", 10, "src/advanced/rust/crates/car-adv-window/tests/repeat_advanced.rs"),
            ("setup-", 5, "src/rust/crates/car-installer/tests/repeat_setup.rs"))


def rust_actions() -> set:
    """The Rust side's actions, read where each is declared: the engine's events, the watcher's posts and bridge commands."""
    shared = ROOT / "src" / "rust" / "crates" / "car-harness" / "tests" / "repeat"
    events = re.findall(r'\bname: "(event-[a-z-]+)"', (shared / "events.rs").read_text(encoding="utf-8"))
    host = (shared / "host.rs").read_text(encoding="utf-8")
    added = (ROOT / "src/advanced/rust/crates/car-adv/tests/repeat_host.rs").read_text(encoding="utf-8")
    commands = re.findall(r'\bcommand\(\s*"([a-z-]+)"', host + added)
    watcher = re.findall(r'"(host-[a-z-]+)"', host)
    if len(events) < 15 or len(commands) < 40 or len(watcher) < 5:
        raise ScanError("%d events, %d commands and %d watcher actions read: the Rust checks changed shape"
                        % (len(events), len(commands), len(watcher)))
    # The simulated days (repeat/days.rs) run the watcher's own loops - its notices' thread among them - for days on end.
    days = {"days"} if "toasts.call(" in (shared / "days.rs").read_text(encoding="utf-8") else set()
    # The advanced edition's own threads, each started and ended (advanced/.../tests/repeat_threads.rs).
    threads = set(re.findall(r'"(thread-[a-z-]+)"', (ROOT / "src/advanced/rust/crates/car-adv/tests/repeat_threads.rs").read_text(encoding="utf-8")))
    # The surfaces in Rust, each on a desktop of its own (repeat_tray.rs, repeat_dashboard.rs, repeat_advanced.rs, repeat_setup.rs).
    # The offscreen page walk and the private desktop actions are separate checks.
    window = (ROOT / "src/rust/crates/car-window/tests/repeat_window.rs").read_text(encoding="utf-8")
    if not re.search(r"= PAGES\s*\.iter\(\)", window):
        raise ScanError("the offscreen Dashboard no longer walks its pages")
    surfaces = {"window-pages"}
    for prefix, fewest, where in SURFACES:
        text = (ROOT / where).read_text(encoding="utf-8")
        text = re.search(r"(?sm)^(?:pub )?const ACTIONS: .*?^\];", text).group()
        found = {prefix + name for name in re.findall(r'\(\s*"([a-z]+)",\s*\d+,\s*(?:\w+::)?\w+,', text)}
        if len(found) < fewest:
            raise ScanError("only %d actions of %s read" % (len(found), where))
        surfaces |= found
    return set(events) | {"bridge-" + name for name in commands} | (set(watcher) - set(commands)) | days | threads | surfaces


def actions() -> set:
    return rust_actions()


def problems(code: list[str], answers: dict, known: set) -> list[str]:
    """What is wrong between what the code has and what the file answers."""
    wrong = ["no answer: " + name for name in code if name not in answers]
    wrong += ["stale, the code has no such thing: " + name for name in answers if name not in set(code)]
    for name, answer in answers.items():
        named = answer.split(", ") if isinstance(answer, str) and answer else []
        # An action that repeats a part, and why nothing repeats the rest: `look, not yet: <why>`.
        part = named[:-1] if len(named) > 1 and NOT_YET.match(named[-1]) else named
        if part and all(one in known for one in part):
            continue
        if isinstance(answer, str) and (NOT_YET.match(answer) or EXCLUDED.match(answer)):
            continue
        wrong.append("neither an action nor a reason: %s -> %r" % (name, answer))
    return wrong


def totals(answers: dict) -> dict:
    found = {kind: {"covered": 0, "not yet": 0, "excluded": 0} for kind in KINDS}
    for name, answer in answers.items():
        word = "not yet" if "not yet" in answer else "excluded" if answer.startswith("excluded") else "covered"
        found[name.split(":", 1)[0]][word] += 1
    return found


def table(answers: dict) -> str:
    found = totals(answers)
    rows = ["%-12s %8d %8d %9d" % (kind, *found[kind].values()) for kind in KINDS]
    rows.append("%-12s %8d %8d %9d" % ("all", *(sum(one[word] for one in found.values()) for word in ("covered", "not yet", "excluded"))))
    return "\n".join(["%-12s %8s %8s %9s" % ("", "covered", "not yet", "excluded")] + rows)


def report() -> bool:
    """The totals, what is wrong with the file and every item not covered yet, printed; whether the file is right."""
    answers = listed()
    wrong = problems(scan(), answers, actions())
    print("\n".join([table(answers)] + wrong + sorted("%s  %s" % (answer, name) for name, answer in answers.items() if "not yet" in answer)))
    return not wrong


class CoverageTests(unittest.TestCase):
    def test_everything_that_repeats_has_an_answer_and_every_answer_is_for_something(self):
        answers = listed()
        wrong = problems(scan(), answers, actions())
        print("\n" + table(answers), file=sys.stderr)
        self.assertEqual(wrong, [], "tests/data/repeat_coverage.json and the code differ:\n" + "\n".join(wrong))

    def test_every_action_is_the_answer_to_something(self):
        named = {one for answer in listed().values() for one in answer.split(", ")}
        # A mixture is the others again, in another order, and these events end in no record: they cover nothing the list has.
        spare = {"mixed", "host-mixed", "event-tick", "event-watch", "event-new-conversation", "event-history-unreadable",
                 "event-turned-off-and-on"}
        # Mixed runs, visual variations and the tooltip have no dedicated timer or worker.
        spare |= {"tray-mixed", "tray-tip", "dash-mixed", "adv-mixed", "adv-days", "setup-looks"}
        self.assertEqual(sorted(actions() - named - spare), [], "an action that covers nothing the code has")


class DispatchTests(unittest.TestCase):
    def test_a_correct_id_with_the_wrong_action_is_not_coverage(self):
        tray = ROOT / "src/rust/crates/car-tray/src"
        source = (tray / "menu.rs").read_text(encoding="utf-8")
        surface = (tray / "surfaces.rs").read_text(encoding="utf-8")
        check_menu(source, surface, Items())
        for before, after in [("3 => Action::Stop", "3 => Action::Toggle(false)"),
                              ('"menu.pending"', '"menu.stop"'), ('"pending".into()', '"history".into()')]:
            with self.subTest(before=before), self.assertRaises(ScanError):
                check_menu(source.replace(before, after), surface, Items())


class RuleTests(unittest.TestCase):
    """The rules themselves, on small lists: each way the file can be wrong is said."""

    def test_each_way_to_be_wrong_is_said(self):
        good = {"timer: a": "popup", "timer: b": "popup, menu", "page: c": "not yet: it needs a screen", "menu: d": "excluded: it ends the program",
                "thread: e": "menu, not yet: it needs a screen"}
        self.assertEqual(problems(list(good), good, {"popup", "menu"}), [])
        self.assertEqual(len(problems(list(good) + ["timer: new"], good, {"popup", "menu"})), 1, "a new one with no answer")
        self.assertEqual(len(problems(["timer: a", "timer: b", "page: c", "thread: e"], good, {"popup", "menu"})), 1, "a stale one")
        for answer in ("", "pop", "popup, nothing", "excluded:", "excluded: ", "not yet", "not yet: ", "not yet: stage 3",
                       "not yet: later", "nothing, not yet: it needs a screen", None, []):
            with self.subTest(answer=answer):
                self.assertEqual(len(problems(["timer: a"], {"timer: a": answer}, {"popup", "menu"})), 1)

    def test_a_comment_or_a_text_is_no_timer_and_a_test_is_no_thread(self):
        code = bare('// SetTimer(Some(w), A, 5, None);\nlet a = "SetTimer(Some(w), B, 5, None)"; '
                    '/* tray.timer(OLD, pace) */ SetTimer(Some(w), C, 5, None); self.tray.timer(D, Some(3)); '
                    'self.tray.timer(D, None);', rust=True)
        self.assertEqual(TIMER.findall(code), [("C", ""), ("", "D")])
        rust_code = ('fn a<\'a>(x: &\'a str) { std::thread::spawn(|| {}); }\n// thread::spawn(\nconst T: &str = r#"thread::spawn("#;\n'
                     '#[cfg(test)]\nmod tests { fn b() { std::thread::spawn(|| { }); } }\n#[test] fn hidden() { thread::spawn(|| {}); } fn c() { try_spawn_deep("x", f); }\n')
        found = [one.group() for one in RUST.finditer(without_tests(bare(rust_code, rust=True)))]
        self.assertEqual(found, ["thread::spawn(", "try_spawn_deep("])


if __name__ == "__main__":
    unittest.main()
