"""Hold native window and panel field names to the recorded bridge and MCP answers."""
from __future__ import annotations

from collections import namedtuple
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tests") not in sys.path:
    sys.path.insert(0, str(ROOT / "tests"))

GOLDEN = ROOT / "tests" / "golden"
sys.path.insert(0, str(ROOT / "src"))
import native_fields as native  # noqa: E402

Read = namedtuple("Read", "file receiver path names kind scope line")
PANEL_ROW = [("mcp:list_pending", "pending[]"), ("mcp:open_settings", "pending[]")]
RECEIVERS = {
    "panel": {
        "payload": [("@", "")],
        "row": PANEL_ROW,
        "DATA": [("mcp:open_settings", "")],
        "status": [("mcp:get_status", ""), ("mcp:open_settings", "status")],
        "view": [("mcp:get_status", "watcher.compatibility"),
                 ("mcp:open_settings", "status.watcher.compatibility")],
        "preview": [("mcp:preview_recovery_message", "preview")],
    },
}

def _golden(name):
    path = GOLDEN / name
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def roots(source: str) -> list:
    """Every answer `source` names: `bridge:<command>` (each case's reply; for `_framing` the file
    itself, whose reply lines are at `cases[].replies[]`) or `mcp:<tool>` (each case's
    structuredContent); `*` for the command or tool is all of them."""
    kind, _, name = source.partition(":")
    if kind == "bridge":
        if name == "*":
            return [reply for path in sorted((GOLDEN / "bridge").glob("*.json")) if path.stem != "_framing"
                    for reply in roots("bridge:" + path.stem)]
        document = _golden("bridge/%s.json" % name)
        if document is None:
            return []
        if name == "_framing":
            return [document]
        return [case["reply"] for case in document["cases"]]
    if kind == "mcp":
        if name == "*":
            return [content for path in sorted((GOLDEN / "mcp").glob("*.json")) if not path.stem.startswith("_")
                    for content in roots("mcp:" + path.stem)]
        document = _golden("mcp/%s.json" % name)
        if document is None:
            return []
        responses = [case["response"] for case in document.get("cases", [])]
        return [response["result"]["structuredContent"] for response in responses
                if isinstance(response.get("result"), dict) and "structuredContent" in response["result"]]
    raise ValueError(source)


def follow(values, path: str) -> list:
    """The values at `path` below each of `values`: keys by dots, `[]` a list's items, `*` an
    object's values, `{name}` a list of objects keyed by their `name`."""
    for step in re.findall(r"[^.\[\]{}]+|\[\]|\{[a-z_]+\}", path):
        if step == "[]":
            values = [item for value in values if isinstance(value, list) for item in value]
        elif step == "*":
            values = [item for value in values if isinstance(value, dict) for item in value.values()]
        elif step.startswith("{"):
            field = step[1:-1]
            values = [{entry[field]: entry for entry in value if isinstance(entry, dict) and field in entry}
                      for value in values if isinstance(value, list)]
        else:
            values = [value[step] for value in values if isinstance(value, dict) and step in value]
    return values

PANEL_RECEIVERS = ("payload", "row", "DATA", "status", "view", "preview")
CHAIN = re.compile(r"(?<![\w$.])(%s)((?:\.[A-Za-z_$][\w$]*)+)(\s*\()?" % "|".join(PANEL_RECEIVERS))
FUNCTION = re.compile(r"^function\s+([\w$]+)\s*\(", re.M)


def panel_script() -> str:
    """The panel's own script, as `mcpui.settings_page` serves it: the one script that is not data."""
    from codex_auto_resume.mcp import panel as mcpui

    page = mcpui.settings_page()
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    code = [script for script in scripts if not script.lstrip().startswith("window.__CODEX_AUTO_RESUME")]
    if len(code) != 1:
        raise AssertionError("expected one script beside the data the page carries, found %d" % len(code))
    return code[0]


def strip_js(text: str) -> str:
    """`text` with every string, template, comment and regular expression blanked to spaces, so
    what is left is code; line breaks and offsets are kept."""
    out = list(text)
    index, length = 0, len(text)
    last = ""                                            # the last significant code character

    def blank(start, end):
        for position in range(start, end):
            if out[position] != "\n":
                out[position] = " "

    while index < length:
        char = text[index]
        pair = text[index:index + 2]
        if pair == "//":
            end = text.find("\n", index)
            end = length if end < 0 else end
            blank(index, end)
            index = end
            continue
        if pair == "/*":
            end = text.find("*/", index + 2)
            end = length if end < 0 else end + 2
            blank(index, end)
            index = end
            continue
        if char in "'\"`":
            end = index + 1
            while end < length and text[end] != char:
                end += 2 if text[end] == "\\" else 1
            blank(index + 1, min(end, length))
            index = end + 1
            last = char
            continue
        if char == "/" and (last == "" or last in "(,=:[!&|?{};+-*%<>~^"):
            end, in_class = index + 1, False
            while end < length and text[end] != "\n":
                if text[end] == "\\":
                    end += 2
                    continue
                if text[end] == "[":
                    in_class = True
                elif text[end] == "]":
                    in_class = False
                elif text[end] == "/" and not in_class:
                    break
                end += 1
            blank(index + 1, end)
            index = end + 1
            last = "/"
            continue
        if not char.isspace():
            last = char
        index += 1
    return "".join(out)


def panel_reads(code=None):
    """The panel's reads: each step of each chain, with the tools its function asks for."""
    from codex_auto_resume import mcpserver

    script = panel_script()
    code = strip_js(script) if code is None else code
    tools = {tool["name"] for tool in mcpserver.TOOLS}
    starts = [(match.start(), match.group(1)) for match in FUNCTION.finditer(code)]
    spans = {name: (begun, starts[index + 1][0] if index + 1 < len(starts) else len(code))
             for index, (begun, name) in enumerate(starts)}
    # The tools each function names (they are strings, so they are read from the script as
    # served), and then the tools of every function it calls, so a `payload` read in a handler
    # of `saveSettings(...)` is update_settings' although the handler never names the tool.
    named = {name: {tool for tool in tools
                    if re.search(r"['\"]%s['\"]" % re.escape(tool), script[begun:end])}
             for name, (begun, end) in spans.items()}
    calls = {name: {other for other in spans if other != name
                    and re.search(r"(?<![\w$.])%s\s*\(" % re.escape(other), code[begun:end])}
             for name, (begun, end) in spans.items()}
    asks = {}
    for name in spans:
        seen, todo = set(), [name]
        while todo:
            current = todo.pop()
            if current not in seen:
                seen.add(current)
                todo.extend(calls[current])
        asks[name] = tuple(sorted(set().union(*(named[each] for each in seen))))
    reads = []
    for match in CHAIN.finditer(code):
        receiver, chain, called = match.groups()
        steps = chain.split(".")[1:]
        if called:
            steps = steps[:-1]                           # a method, not a field
        name = None
        for begun, function in starts:
            if begun > match.start():
                break
            name = function
        line = code.count("\n", 0, match.start()) + 1
        for depth, step in enumerate(steps):
            reads.append(Read("panel", receiver, tuple(steps[:depth]), (step,), "exact",
                              (name, asks.get(name, ())), line))
    return reads


# ------------------------------------------------------------------------------- the check
def _sources(read):
    shape = RECEIVERS.get(read.file, {}).get(read.receiver)
    if shape is None:
        return None
    _member, asked = read.scope
    resolved = []
    for source, path in shape:
        if source == "@":
            if read.file == "panel":
                asked_sources = ["mcp:" + tool for tool in asked] or ["mcp:*"]
            else:
                asked_sources = ["bridge:" + command for command in asked] or ["bridge:*"]
            resolved += [(each, path) for each in asked_sources]
        else:
            resolved.append((source, path))
    return resolved


def values_for(read) -> list:
    values = []
    for source, path in _sources(read) or []:
        values += follow(roots(source), path)
    for key in read.path:
        values = [value[key] for value in values if isinstance(value, dict) and key in value]
    return values


def carried(read, values) -> bool | None:
    """Whether the answers carry the read's name: True, False, or None when it is not a field
    read here (the value it is read off is a list or a string, so the name is JavaScript's)."""
    objects = [value for value in values if isinstance(value, dict)]
    if not objects:
        return None if values else False
    for name in read.names:
        if read.kind == "prefix":
            if any(key.startswith(name) and key != name for value in objects for key in value):
                continue
            return False
        if not any(name in value for value in objects):
            return False
    return True


def drift_key(read):
    """(file, the method or function it is in, receiver, the keys and name read)."""
    return (read.file, read.scope[0], read.receiver, ".".join(read.path + (read.names[0],)))


class ReadsAreFoundTests(unittest.TestCase):
    def test_the_window_reads_are_found(self):
        found = set(native.reads())
        for module, receiver, name in [
            ("actions", "r", "interruption_id"), ("diagnostics/health", "details", "last_tick_at"),
            ("compat", "m", "answer"), ("compat", "v", "data"),
            ("settings/continuation", "result", "refusal_code"), ("settings/model", "f", "choices"),
            ("settings/power", "status", "watcher_running"),
        ]:
            self.assertIn((module, receiver, name, False), found)
        self.assertGreater(len(found), 100)
        envelope = (native.WIRE / "envelope.rs").read_text(encoding="utf-8")
        self.assertIn('Reply::read(map.shift_remove("reply")?)?', envelope)

    def test_the_panel_reads_are_found(self):
        found = {(read.receiver, ".".join(read.path + read.names)) for read in panel_reads()}
        for expected in (("payload", "settings"), ("payload", "error_code"), ("row", "thread_enabled"),
                         ("DATA", "status.enabled"), ("view", "capabilities"), ("preview", "text")):
            self.assertIn(expected, found)

    def test_the_script_is_read_as_code(self):
        code = strip_js("var a = 'payload.nope'; // row.nope\nvar b = /row\\.x/.test(c) ? row.name : \"x\";\n"
                        "/* DATA.nope */ var d = payload.settings.theme; e = f / 2; g = row.state;")
        found = {(read.receiver, ".".join(read.path + read.names)) for read in panel_reads(code)}
        self.assertEqual(found, {("row", "name"), ("payload", "settings"), ("payload", "settings.theme"),
                                 ("row", "state")})

    def test_a_read_is_narrowed_to_what_its_method_asks(self):
        self.assertEqual(native.SOURCES["prompts", "m"][0], ["start-watcher"])
        self.assertIn("stop-watcher", native.SOURCES["maintenance", "m"][0])
        self.assertIn(("maintenance", "m", "state", False), set(native.reads()))
        # A script function is held to what the functions it calls ask too.
        read = next(read for read in panel_reads()
                    if read.receiver == "payload" and read.names == ("settings",)
                    and read.scope[0] == "saveSettings")
        self.assertEqual(read.scope[1], ("update_settings",))

    def test_a_request_the_window_builds_is_read_as_its_names(self):
        self.assertIn(("settings/continuation", "m", "continuation_style", False), set(native.reads()))
        source = (native.WINDOW / "settings/save.rs").read_text(encoding="utf-8")
        for operation in ("let delta = m.changes();", "let argument = encode(&delta);",
                          'call("save", "update", argument, Work::Action)'):
            self.assertIn(operation, source)

class ConsumerFieldTests(unittest.TestCase):
    # A failure lists reads by where they are; all of them, not the first 640 characters.
    maxDiff = None

    def setUp(self):
        for directory in ("bridge", "mcp"):
            if not any((GOLDEN / directory).glob("*.json")):
                self.fail("tests/golden/%s is empty; run python -X utf8 tests/wiregolden.py --write" % directory)
        self.reads = panel_reads()
        self.native = list(native.reads())

    def test_every_receiver_is_placed(self):
        self.assertEqual({r.receiver for r in self.reads} - RECEIVERS["panel"].keys(), set())
        unplaced = {(m, v, key) for m, v, key, dynamic in self.native
                    if not dynamic and (m, v) not in native.SOURCES
                    and key not in native.LOCAL.get((m, v), set())}
        self.assertEqual(unplaced, set())

    def test_every_computed_name_is_accounted_for(self):
        computed = {(m, v + "." + k) for m, v, k, dynamic in self.native if dynamic}
        self.assertEqual(computed, {(m, key) for m, keys in native.DYNAMIC.items() for key in keys.split()})
        self.assertFalse(any(r.kind == "dynamic" for r in self.reads))

    def test_every_field_read_is_one_the_wire_carries(self):
        for read in self.reads:
            self.assertIsNot(carried(read, values_for(read)), False, drift_key(read))
        replies = {c: roots("bridge:" + c) for commands, _ in native.SOURCES.values() for c in commands}
        self.assertFalse([c for c, answers in replies.items() if not answers])
        known = {
            receiver: {key for command in commands for path in native.PATHS[receiver]
                       for obj in follow(replies[command], path) if isinstance(obj, dict) for key in obj}
            for receiver, (commands, _) in native.SOURCES.items()
        }
        drift = {f"{m} {v} {key}" for m, v, key, dynamic in self.native
                 if not dynamic and (m, v) in known and key not in known[m, v]}
        self.assertEqual(drift, native.ABSENT)

    def test_a_row_key_in_the_same_reply_is_not_a_usage_field(self):
        self.native.append(("display", "reading", "interruption_id", False))
        with self.assertRaisesRegex(AssertionError, "display reading interruption_id"):
            self.test_every_field_read_is_one_the_wire_carries()

    def test_each_read_is_a_key_of_its_typed_contract(self):
        missing = set()
        for m, v, key, dynamic in self.native:
            if not dynamic and (m, v) in native.SOURCES:
                _, types = native.SOURCES[m, v]
                if types and not any(key in contract.__annotations__ for contract in types):
                    missing.add(f"{m} {v} {key}")
        self.assertEqual(missing, native.EXTRA)


if __name__ == "__main__":
    unittest.main()
